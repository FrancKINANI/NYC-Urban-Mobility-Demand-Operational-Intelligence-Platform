# Analyse du traitement Parquet et conception des jobs Hadoop

**Date :** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, job pilote WordCount Java)
**Statut :** analyse de conception — décisions D-03 (architecture MapReduce), D-07 (grain/médiane) et D-13 (format d'échange) encore ouvertes.
**Portée :** aucune implémentation ni exécution de job Hadoop n'a été réalisée. Ce document sert à fonder la conception avant le développement. Le job pilote **WordCount Java** est décrit en §7 : conçu mais non compilé/exécuté.

## 1. Prérequis terminologiques

Ces notions ne sont pas interchangeables et ne doivent pas être confondues dans la documentation ou le rapport :

| Notion | Définition |
|---|---|
| **Fonction logique de mapping** | Transformation élémentaire « un enregistrement → zéro ou plusieurs paires clé/valeur ». C'est une responsabilité analytique, indépendante de Hadoop. |
| **Classe `Mapper` Hadoop** | Implémentation Java (ou script déclaré comme mapper pour Hadoop Streaming) qui matérialise une fonction de mapping dans un job. |
| **Tâche mapper (map task)** | Exécution parallèle d'un mapper sur une portion d'entrée (split). Un job peut lancer plusieurs tâches mapper. |
| **Job MapReduce** | Exécution complète d'un mapper, d'un shuffle/sort et d'un (ou plusieurs) reduce. Un job Hadoop Streaming configure **un** mapper et **un** reducer (éventuellement absent en map-only), mais peut lancer plusieurs tâches mapper et plusieurs tâches reducer selon la configuration (`mapreduce.job.reduces`). |
| **Fonction logique de réduction** | Agrégation associative d'une clé vers un résultat. |
| **Tâche reducer (reduce task)** | Exécution parallèle d'un reducer sur une partition des clés ; le nombre de tâches reducer est un paramètre d'exécution, pas le nombre de fonctions logiques. |

Conséquence : plusieurs responsabilités analytiques peuvent être implémentées dans un ou plusieurs jobs, via des jobs séparés, des clés préfixées dans un job composite ou une chaîne de jobs. Le nombre de jobs, de scripts mapper et de tâches reducer doit découler de l'analyse ci-dessous, et non d'un nombre figé a priori.

## 2. Parquet et Hadoop Streaming

### 2.1 Contrainte réelle

Les fichiers sources TLC sont au format **Parquet** (colonne, compressé, avec footer de métadonnées). Hadoop Streaming standard lit son entrée comme un flux de lignes texte via `TextInputFormat` : chaque ligne `stdin` est passée au script mapper. **Un mapper Python recevant des lignes JSON ne lit donc pas directement des fichiers Parquet.** La documentation antérieure, qui supposait implicitement des lignes JSON en entrée, est corrigée par cette analyse.

### 2.2 Options d'intégration

| Option | Description | Simplicité | Coût | Compatibilité | Reproductibilité | Statut |
|---|---|---|---|---|---|---|
| **A. Conversion préalable Parquet → format d'échange en lignes** | Étape Python/pyarrow hors Hadoop lit les Parquet de `staging/`/`clean/`, applique le schéma canonique et écrit un format texte ligne par ligne dans HDFS (`features/exchange/`). Hadoop Streaming consomme ensuite ce texte. | Élevée | Stockage supplémentaire + temps de conversion + I/O | Compatible Streaming standard, mappers Python sans dépendance Parquet | Bonne si format, tri et précision documentés ; conversion rejouable | **Candidat principal** à évaluer par benchmark |
| **B. InputFormat Parquet natif (Java)** | Job MapReduce Java avec `ParquetInputFormat`/Parquet-MR, ou composant tiers ; le mapper lit des colonnes. | Faible | Dépendances Java et build plus lourds | Sort du Streaming « script stdin » | Bonne mais complexité accrue | À écarter sauf besoin de performance démontré ou exigence explicite |
| **C. Autre moteur Hadoop (Hive, Spark)** | Lire Parquet directement avec un moteur tiers. | Moyenne | Introduction d'une technologie non prévue | Hors contrainte Hadoop Streaming du cours | Dépend de l'outil | Non retenu pour le MVP ; ne pas multiplier les technologies |
| **D. Lecture Parquet dans le mapper** | Le script mapper lirait lui-même les fichiers Parquet. | Faible en apparence | Non standard : le mapper reçoit des lignes, pas des fichiers ; chaque tâche devrait connaître les chemins et gérer les splits, ce qui contourne le streaming | Mauvaise | Mauvaise | Rejeté |

### 2.3 Conséquences retenues (sous réserve D-13)

- Une **étape de conversion explicite** est nécessaire entre Parquet et Hadoop Streaming. Elle fait partie du pipeline (et non du mapper).
- La conversion doit :
  - n'écrire que des trajets valides (`is_valid=true`) ; les rejets restent en `quarantine/` et aucune ligne invalide n'est envoyée aux mappers (contrat `specs/001-core-analytics/contracts/mapper-reducer-contracts.md`) ;
  - respecter le schéma canonique et la politique temporelle (D-06) ;
  - être déterministe et compter les lignes émises (`exchange_rows`) pour la réconciliation ;
  - être séparée de la qualité afin de pouvoir être rejouée indépendamment.
- Le format d'échange (JSON Lines, TSV ou hybride `clé\tvaleur_json`) reste **ouvert (D-13)**. Il sera tranché après benchmark sur un échantillon et selon les contraintes de volume et de sérialisation des nombres (voir `specs/001-core-analytics/research.md`).
- Les lignes invalides ne sont pas envoyées aux mappers ; la trace de quarantaine reste dans `quarantine/` et dans le manifest de run.
- Le périmètre actif est **2025 uniquement** (12 fichiers, 48 722 602 lignes) ; le flux d'échange est produit pour ces 12 fichiers. Le profilage 2025 du 2026-12-22 fournit les volumes et anomalies à prendre en compte pour D-03/D-05/D-07/D-13.

## 3. Traitements analytiques candidats

Chaque traitement est décrit par son entrée, sa transformation, sa clé de sortie, ses valeurs intermédiaires, son besoin de regroupement, son résultat attendu et ses contraintes de distribution.

### 3.1 Demande observée par zone et heure

| Élément | Description |
|---|---|
| **Entrée** | Trajets valides canoniques : `pickup_datetime`, `pickup_location_id`, `is_valid`. |
| **Transformation** | Tronquer `pickup_datetime` au début d'heure ; ne garder que les trajets valides ; émettre une unité de comptage. |
| **Clé de sortie** | `(hour_start, pickup_location_id)`. |
| **Valeurs intermédiaires** | `{pickup_count: 1}` par ligne. |
| **Regroupement** | Oui : somme des compteurs par clé. |
| **Résultat attendu** | `demand_hourly_zone` : un document par `(hour, zone)` avec `pickup_count`. |
| **Contraintes de distribution** | Cardinalité élevée (nombre d'heures × zones actives) ; un reducer par défaut suffit sur petit volume, mais des zones très actives (ex. aéroports/manhattan) peuvent concentrer des clés chaudes ; le nombre de tâches reducer et le partitionnement seront choisis après mesure. |
| **Combinaison possible** | Opération additive et commutative ; combiner possible ; **même clé** que 3.2, ce qui rend la combinaison avec la performance naturelle. |

### 3.2 Statistiques de performance par zone et heure

| Élément | Description |
|---|---|
| **Entrée** | Trajets valides : `pickup_datetime`, `pickup_location_id`, `duration_minutes`, `trip_distance_mi`, `estimated_speed_mph`, `quality_flags`. |
| **Transformation** | Pour chaque trajet : `trip_count=1`, `sum_duration_min=duration_minutes`, `sum_distance_mi=trip_distance_mi`, `speed_valid_count`/`sum_speed_mph` si la vitesse est calculable, `flagged_count=1` si `quality_flags` non vide. |
| **Clé de sortie** | `(hour_start, pickup_location_id)`. |
| **Valeurs intermédiaires** | Compteurs et sommes additifs ; les moyennes ne sont **pas** émises par le mapper. |
| **Regroupement** | Oui : somme des compteurs et des sommes ; calcul des moyennes après réduction (`sum / count`). |
| **Résultat attendu** | `performance_hourly_zone` : moyennes dérivées, jamais moyenne de moyennes. |
| **Cas médiane** | La **médiane n'est pas reconstruisible** à partir de sommes et effectifs. Options : (a) l'omettre explicitement (`median_duration_min: null`), (b) la calculer par une méthode exacte dédiée (tri des durées par clé, coût mémoire/shuffle supplémentaire, job ou flux séparé). Aucune approximation silencieuse. Choix D-07. |
| **Contraintes de distribution** | Sommes de flottants non strictement associatives : le résultat peut varier à la marge selon l'ordre de combinaison/réduction. Documenter une tolérance de réconciliation ou une représentation déterministe (arrondi/micro-unités) avant de promettre un déterminisme à l'octet. |
| **Combinaison possible** | Additive ; **même clé** que 3.1 → un seul job peut produire les deux agrégats sans mélanger les logiques de calcul ; attention aux champs de sortie distincts. |

### 3.3 Flux origine-destination

| Élément | Description |
|---|---|
| **Entrée** | Trajets valides : `pickup_datetime`, `pickup_location_id`, `dropoff_location_id`. |
| **Transformation** | Tronquer le pickup au grain de période retenu (journalier proposé, D-07) ; émettre un compteur par couple. |
| **Clé de sortie** | `(period_grain, period_start, pickup_location_id, dropoff_location_id)`. |
| **Valeurs intermédiaires** | `{trip_count: 1}`. |
| **Regroupement** | Oui : somme par clé. |
| **Résultat attendu** | `od_flows`. |
| **Contraintes de distribution** | Cardinalité beaucoup plus élevée que les agrégats horaires par zone (nombre de couples OD × jours) ; risque de skew sur les paires très fréquentes ; le choix du grain (jour vs heure) et le nombre de reducers doivent être mesurés. |
| **Combinaison possible** | Clé différente de 3.1/3.2 : séparation naturelle, ou job composite avec clés préfixées (voir §4). |

### 3.4 Traitements supplémentaires justifiés

| Traitement | Justification | Emplacement recommandé |
|---|---|---|
| Profilage et comptages qualité | Nécessaire à la validation et au manifest ; pas besoin de shuffle distribué à ce stade. | Étape Python hors MapReduce (avant conversion). |
| Enrichissement référentiel zones (borough, service_zone) | Jointure sur 265 lignes ; peut être faite à la conversion ou à la publication MongoDB, sans job distribué dédié. | Hors MapReduce. |
| Agrégats journaliers/mensuels par zone | Dérivables par rollup des agrégats horaires si les sommes/comptages sont conservés ; ne pas dupliquer sans besoin de requête démontré. | Publication MongoDB / requêtes d'agrégation. |
| Médiane exacte | Non additive ; coûteuse en shuffle. | Job séparé optionnel si D-07 l'exige, avec stockage des durées par clé. |
| Prévision | Dépend des agrégats de demande validés ; exécutée en Python après publication. | Phase 5, hors MapReduce. |

## 4. Architecture Hadoop : options évaluées

### 4.1 Jobs indépendants

Un job par famille d'agrégat (demande, performance, OD). Chaque job a son mapper/reducer et relit le flux d'échange.

- **Avantages :** logique claire, testable, isolation des erreurs.
- **Inconvénients :** relit le flux d'échange plusieurs fois ; peut multiplier les tâches et le temps d'orchestration sans bénéfice si les clés sont identiques.

### 4.2 Jobs enchaînés avec sorties intermédiaires

Job 1 produit une sortie intermédiaire consommée par Job 2.

- **Pertinent uniquement** si une agrégation dépend réellement d'une autre (par exemple médiane exacte nécessitant un pré-tri, ou calcul d'un KPI dérivé d'un agrégat).
- **Non nécessaire** pour demande, performance et OD : les trois partent des mêmes trajets valides et sont indépendants en entrée. Ajouter une chaîne artificielle augmenterait les I/O et la complexité.

### 4.3 Clés préfixées et agrégations combinées

Un job unique avec un seul reducer dispatche selon un préfixe de clé (`D|`, `P|`, `O|`), ou un mapper enveloppe appelle des modules logiques.

- **Avantages :** une seule lecture du flux ; répond littéralement à une contrainte de « un reducer » si le professeur l'exige ; mutualise l'infrastructure.
- **Inconvénients :** toutes les clés partagent le même espace de partitionnement ; les clés OD (très nombreuses) côtoient les clés horaires ; un reducer unique (si `reduces=1`) devient un goulot d'étranglement ; logique de dispatch à tester ; un « mapper enveloppe » reste une seule classe mapper physique, ce qui peut ne pas correspondre à une attente de scripts mappers distincts.
- **Usage recommandé :** envisageable pour **Demand + Performance** (même clé, opérations additives, combiner possible), ou comme variante imposée par le barème. Pour OD, une séparation est préférable si le volume de clés est élevé.

### 4.4 Map-only

Pertinent lorsqu'aucune réduction n'est nécessaire : projection/filtrage, harmonisation, conversion Parquet → échange, enrichissement référentiel. Dans ce projet, ces opérations sont réalisées en Python avant Streaming (ou en job map-only si une exécution Hadoop est exigée pour cette étape) ; il n'y a pas de raison de créer un job map-only pour une transformation déjà couverte en Python, sauf exigence pédagogique.

### 4.5 Combiner

- Utilisable pour Demand, Performance et OD : sommes de compteurs et de sommes sont associatives et commutatives (aux arrondis flottants près).
- Réduit le volume de shuffle ; ne remplace pas le reducer logique et ne change pas le contrat de sortie.
- À valider par benchmark/profiling ; ne pas l'activer par défaut sans vérifier la cohérence des sorties.

### 4.6 Partitionnement et skew (biais)

- Le partitionnement par défaut (hash) répartit les clés entre tâches reducer. Le nombre de tâches reducer est un paramètre d'exécution (`-D mapreduce.job.reduces=N`), pas une décision de conception figée.
- Les clés très fréquentes (zones aéroports/manhattan, paires OD majeures) peuvent créer du skew. Un partitionneur personnalisé n'est justifié que si le profiling/mesure le démontre ; sinon préférer un nombre de reducers adapté et surveiller le temps par tâche.
- Les agrégats dont la clé est différente (OD) ne devraient pas partager un partitionnement contraint par les clés horaires si cela concentre les données.

## 5. Architecture candidate (à confirmer)

Sur la base de l'analyse ci-dessus, l'architecture **candidate** est :

1. **Hors Hadoop (Python)** : profilage, harmonisation, qualité/quarantaine, features et **conversion Parquet → échange texte** ; manifest de run.
2. **Job MapReduce A (candidat)** : traite `Demand` + `Performance` sur la clé `(hour_start, pickup_location_id)` (deux sorties logiques ou un document combiné publié en deux collections distinctes) ; combiner candidat ; reducer(s) paramétrables.
3. **Job MapReduce B (candidat)** : traite `OD` sur la clé `(period_grain, period_start, origin, destination)`.
4. **Option C** : si une contrainte du professeur impose un seul job/un seul reducer, regrouper A et B dans un job composite à clés préfixées, sans changer les contrats logiques.
5. **Médiane exacte** : omise ou job séparé selon D-07, jamais approximée silencieusement.

Ce nombre de deux jobs (ou un job composite) est une **hypothèse de conception issue de l'analyse**, pas une décision validée. La conception finale reste **D-03 ouverte** jusqu'à :
- l'examen des exigences exactes du professeur (sans en inventer) ;
- le profilage de la période retenue (volumes, cardinalité, skew) ;
- l'inventaire des ressources de l'environnement Docker (D-04/D-02) ;
- le benchmark du format d'échange (D-13).

Aucune architecture ne doit être retenue uniquement parce qu'elle « paraît plus simple sur le papier ».

## 6. Réconciliation et traçabilité

Quel que soit le découpage retenu :
- chaque mapper reçoit exactement les trajets valides du flux d'échange ;
- `sum(demand.pickup_count) = sum(performance.trip_count) = sum(od.trip_count) = valid_rows` (à condition que toutes les lignes valides soient émises et qu'aucun filtrage supplémentaire ne soit appliqué dans les mappers) ;
- si une règle métier explicite conduit à exclure une ligne valide d'un traitement (cas exceptionnel, à décider et documenter), la condition d'égalité n'est plus vraie : le motif doit être documenté et le comptage spécifique ajouté au manifest. Les champs requis du schéma canonique (dont `dropoff_location_id`) étant bloquants, un dropoff manquant ne constitue pas une ligne valide ;
- la réconciliation `raw_rows = valid_rows + rejected_rows` est vérifiable si et seulement si chaque ligne brute est classée exactement une fois (valide ou rejetée), sans filtrage silencieux, sur le même périmètre de fichiers et avec les mêmes règles. Les lignes hors période ou dupliquées doivent être soit rejetées avec motif, soit comptées séparément, jamais ignorées.

## 7. Job pilote WordCount Java (validation Java/YARN/HDFS)

En complément des agrégats analytiques (Hadoop Streaming, Python), un **job pilote WordCount Java** valide la chaîne d'exécution Java → compilation → YARN → HDFS dans l'image `nyc-mobility-hadoop:3.5.0`.

| Élément | Valeur prévue |
|---|---|
| Rôle | Validation technique de Java/YARN/HDFS (job MapReduce classique) ; **aucun rôle analytique** |
| Classe | `org.nycmobility.WordCount` (API `org.apache.hadoop.mapreduce`, JDK 17) |
| Jar | `nyc-mobility-wordcount.jar` |
| Entrée | Corpus texte de validation chargé dans HDFS (par ex. sous `validation/wordcount/input/`) |
| Sortie | Répertoire HDFS de sortie (par ex. `validation/wordcount/output/`) : paires `mot\toccurrences` |
| Commande prévue | `hadoop jar nyc-mobility-wordcount.jar org.nycmobility.WordCount <input_hdfs> <output_hdfs>` |
| Statut | **Non implémenté, non compilé, non exécuté** ; à réaliser en Phase 1 (T019a) |

Ce job est **distinct** des traitements Hadoop Streaming : il ne consomme pas le flux d'échange Parquet et ne produit ni `demand_hourly_zone`, ni `performance_hourly_zone`, ni `od_flows`. Il ne tranche pas D-03 et ne compte pas comme un job analytique. Son exécution réussie (sortie observée + statut YARN) sera archivée comme preuve d'environnement, séparément des benchmarks analytiques.
