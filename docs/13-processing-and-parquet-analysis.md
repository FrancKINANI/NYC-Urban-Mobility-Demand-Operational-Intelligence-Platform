# Analyse du traitement Parquet et conception des jobs Hadoop

**Date :** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, job pilote WordCount Java ; révisé le 2026-12-25 : étude et PoC de lecture Parquet, Mission 002 ; révisé le 2026-12-25 : architecture complète du pipeline, Mission 003 ; révisé le 2026-12-29 : décisions D-03/D-07/D-13 closes, Mission 008-A)
**Statut :** analyse de conception **historique**, à jour des décisions : **D-03/D-13 (2026-12-29) retiennent l'Option A Java MapReduce natif avec lecture directe Parquet** (Job A Demande+Performance, Job B OD, nombre de mappers/reducers non figé ; condition académique résiduelle : vérifier les exigences effectives du professeur) et **D-07** fixe les grains heure×zone pickup / jour×OD avec `median_duration_min=null` dans le MVP. L'étude Mission 002 (`docs/reviews/parquet-hadoop-ingestion-study.md`) et son PoC de lecture natif Parquet sont **réalisés** ; la Mission 003 (`14-analytical-pipeline-architecture.md`) a formalisé l'architecture complète A–F. Les sections ci-dessous conservent le raisonnement d'origine (comparaison Option A/Option B, formats d'échange) ; l'Option B/TSV reste une étude de repli, hors MVP.
**Portée :** aucun job Hadoop **analytique** n'a été implémenté ou exécuté. Le **PoC de lecture Parquet map-only** de la Mission 002 (fixture synthétique 120 lignes + échantillon réel limité 100 000 lignes, YARN/Hadoop 3.5.0) valide la lecture et non les agrégats. Le job pilote **WordCount Java** (§7) a été implémenté, compilé et exécuté sur YARN/HDFS le 2026-12-25 (Mission 004, T019a : `application_1798188482141_0008` `SUCCEEDED`) ; il reste une validation technique Java/YARN/HDFS sans rôle analytique.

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

| Option | Description | Simplicité | Coût | Compatibilité | Reproductibilité | Statut (2026-12-25) |
|---|---|---|---|---|---|---|
| **A. InputFormat Parquet natif (Java)** | Job MapReduce Java avec `ParquetInputFormat`/parquet-hadoop (`GroupReadSupport` ou `ReadSupport` typé) ; le mapper lit directement les colonnes Parquet. | Faible (dépendances/build Java) | Aucun stockage intermédiaire ; projection de colonnes ; jar shaded ~15 Mo ; build Maven hors image | **Validée en exécution réelle sur Hadoop 3.5.0/YARN** (Mission 002) ; sort du Streaming « script stdin » | Bonne : types/NULL/timestamps/doubles préservés au bit près (PoC) ; dépendances à gouverner | **PoC validé** ; recommandé si les jobs passent en Java MapReduce ; décision non prise (D-03/D-13) |
| **B. Conversion préalable Parquet → format d'échange en lignes** | Étape Python/pyarrow lit les Parquet de `staging/`/`clean/`, applique le schéma canonique et écrit un format texte ligne par ligne dans HDFS (`features/exchange/`). Hadoop Streaming consomme ensuite ce texte. | Élevée | Stockage intermédiaire (6,0–23,3× le Parquet sur l'échantillon mesuré) + conversion + I/O | Compatible Streaming standard, mappers Python sans dépendance Parquet | Bonne si format, tri et précision documentés ; conversion rejouable ; round-trip exact sous conventions explicites | **Mesurée sur 100 000 lignes** (TSV/CSV/JSONL locaux, pas de test Streaming) ; **obligatoire si Streaming Python est conservé** ; TSV recommandé parmi les formats mesurés ; D-13 ouverte |
| **C. Autre moteur Hadoop (Hive, Spark, autre)** | Lire Parquet directement avec un moteur tiers (Spark, Hive) ou un outil local (DuckDB). | Moyenne | Introduction d'une technologie non prévue / nouvelle image | Spark/Hive absents de l'image actuelle et non testés ; DuckDB ne tourne pas sur YARN/HDFS | Dépend de l'outil | Non retenu pour le MVP ; ne pas multiplier les technologies ; DuckDB reste un outil local de profilage |
| **D. Lecture Parquet dans le mapper Streaming** | Le script mapper lirait lui-même les fichiers Parquet. | Faible en apparence | Non standard : le mapper reçoit des lignes, pas des fichiers ; chaque tâche devrait connaître les chemins et gérer les splits, ce qui contourne le streaming | Mauvaise | Mauvaise | Rejeté |

Référence complète de l'étude et des mesures : `docs/reviews/parquet-hadoop-ingestion-study.md` et `reports/evidence/mission002_parquet_poc_2026-12-25.txt`.

### 2.3 Conséquences retenues (sous réserve D-13 et validation humaine)

- Si l'architecture reste **Hadoop Streaming avec mappers Python**, une **étape de conversion explicite** est nécessaire entre Parquet et Streaming. Elle fait partie du pipeline (et non du mapper). Si les concurrents sont **Java MapReduce**, l'Option A supprime cette couche texte et lit directement le Parquet (PoC validé le 2026-12-25).
- La conversion (Option B) doit :
  - n'écrire que des trajets valides (`is_valid=true`) ; les rejets restent en `quarantine/` et aucune ligne invalide n'est envoyée aux mappers (contrat `specs/001-core-analytics/contracts/mapper-reducer-contracts.md`) ;
  - respecter le schéma canonique et la politique temporelle (D-06) ;
  - être déterministe et compter les lignes émises (`exchange_rows`) pour la réconciliation ;
  - être séparée de la qualité afin de pouvoir être rejouée indépendamment.
- Benchmark Mission 002 (100 000 lignes, conversion locale) : JSONL 23,31× le Parquet, TSV 6,10×, CSV 6,03× ; round-trip exact sous conventions explicites ; CSV ambigu vide/NULL. **TSV** est le candidat recommandé si Option B est retenue, mais le format d'échange (JSON Lines, TSV, hybride `clé\tvaleur_json`) reste **ouvert (D-13)** jusqu'à validation humaine et test de parsing/clause Streaming.
- Si Option A est retenue, la projection `parquet.read.schema` (11/20 colonnes dans le PoC) réduit déjà les octets lus (-9,4 % sur l'échantillon réel) et aucun échange texte n'est écrit ; la qualité/quarantaine restent à situer (Python avant Parquet propre relu par Java, ou portage Java — D-03).
- Les lignes invalides ne sont pas envoyées aux mappers ; la trace de quarantaine reste dans `quarantine/` et dans le manifest de run.
- Le périmètre actif est **2025 uniquement** (12 fichiers, 48 722 602 lignes) ; le flux d'échange (si Option B) est produit pour ces 12 fichiers. Le profilage 2025 du 2026-12-22 fournit les volumes et anomalies à prendre en compte pour D-03/D-05/D-07/D-13.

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

## 5. Architecture retenue (D-03/D-13/D-07, 2026-12-29)

**Décision D-03/D-13 (2026-12-29, Mission 008-A)** : Option A **Java MapReduce natif** avec lecture directe des Parquet de `clean/` via `ParquetInputFormat`/`parquet-hadoop 1.15.2`, sans conversion texte de production. **D-07** : grain heure × zone de pickup pour Demande+Performance, grain jour × origine × destination pour OD, `median_duration_min = null` dans le MVP. Le raisonnement ci-dessus reste la justification d'origine.

1. **Hors Hadoop (Python)** : profilage, harmonisation, qualité/quarantaine, features, provenance (`source_file + source_row_number`, D-14) ; manifest de run ; **aucune conversion Parquet → échange texte dans le MVP**. Le flux `features/exchange/` ne serait produit qu'en repli si le professeur imposait Hadoop Streaming (escalade D-03).
2. **Job A Demande+Performance (retenu)** : clé `(hour_start, pickup_location_id)`, lit directement les Parquet valides ; valeurs additives ; moyennes = sommes/comptages ; `median_duration_min=null` ; combiner candidat à tester.
3. **Job B OD (retenu)** : clé `(period_grain, period_start, origin, destination)` avec `period_grain=day` (D-07).
4. **Variante composite** : **non retenue** ; elle ne serait envisagée que si une contrainte académique confirmée l'imposait, via une nouvelle décision documentée.
5. **Médiane exacte** : hors MVP (`median_duration_min=null`, D-07) ; jamais approximée silencieusement.

**Condition académique résiduelle D-03** : vérifier les exigences effectives du professeur (T008), ne jamais inventer de validation ; si une contrainte incompatible (Hadoop Streaming Python imposé) est confirmée, escalader et rouvrir D-03/D-13 par une décision documentée. Ne pas publier de benchmark Streaming de production tant que cette condition n'est pas tranchée.

**Complément Mission 003 (2026-12-25, mis à jour 2026-12-29) :** l'architecture complète du pipeline A–F est dans [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) (§3–§5, §7, §12–§13). Elle précise la préparation/qualité par lots Python/PyArrow comparée à Java MapReduce HDFS (§4.B), sépare B (validité/quarantaine, `clean/` unique entrée de C) de C (agrégats), et place l'orchestration/validation/publication en Python sans transférer l'exécution des agrégats hors de Hadoop/YARN. Les recommandations correspondant à D-01..D-16 sont reprises comme décisions ; les détails de mise en œuvre restent à réaliser.

## 6. Réconciliation et traçabilité

Quel que soit le découpage retenu :
- chaque mapper reçoit exactement les trajets valides du flux d'échange (Option B/Streaming) ou lit directement exactement les trajets valides depuis Parquet (Option A/Java) ;
- `sum(demand.pickup_count) = sum(performance.trip_count) = sum(od.trip_count) = valid_rows` (à condition que toutes les lignes valides soient émises et qu'aucun filtrage supplémentaire ne soit appliqué dans les mappers) ;
- si une règle métier explicite conduit à exclure une ligne valide d'un traitement (cas exceptionnel, à décider et documenter), la condition d'égalité n'est plus vraie : le motif doit être documenté et le comptage spécifique ajouté au manifest. Les champs requis du schéma canonique (dont `dropoff_location_id`) étant bloquants, un dropoff manquant ne constitue pas une ligne valide ;
- la réconciliation `raw_rows = valid_rows + rejected_rows` est vérifiable si et seulement si chaque ligne brute est classée exactement une fois (valide ou rejetée), sans filtrage silencieux, sur le même périmètre de fichiers et avec les mêmes règles. Les lignes hors période ou dupliquées doivent être soit rejetées avec motif, soit comptées séparément, jamais ignorées.

## 7. Job pilote WordCount Java (validation Java/YARN/HDFS)

En complément des agrégats analytiques (Hadoop Streaming, Python), un **job pilote WordCount Java** valide la chaîne d'exécution Java → compilation → YARN → HDFS dans l'image `nyc-mobility-hadoop:3.5.0`.

| Élément | Valeur |
|---|---|
| Rôle | Validation technique de Java/YARN/HDFS (job MapReduce classique) ; **aucun rôle analytique** |
| Classe | `org.nycmobility.WordCount` (API `org.apache.hadoop.mapreduce`, JDK 17) |
| Sources | `poc/wordcount/` (`pom.xml`, `src/main/java/org/nycmobility/WordCount.java`, `corpus.txt`) |
| Jar | `nyc-mobility-wordcount.jar` (shaded, construit hors image) |
| Entrée | Corpus texte de validation chargé dans HDFS sous `validation/wordcount/input/` |
| Sortie | Répertoire HDFS de sortie `validation/wordcount/output/` : paires `mot\toccurrences` |
| Commande exécutée | `hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount <input_hdfs> <output_hdfs>` |
| Statut | **Implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (T019a)** — statut YARN `SUCCEEDED`, compteurs et sortie vérifiés ; preuves : `reports/evidence/mission004_hdfs_ingestion_2025.txt` (§7) ; rapport : `docs/reviews/mission004-hdfs-ingestion-report.md` |

Ce job est **distinct** des traitements Hadoop Streaming : il ne consomme pas le flux d'échange Parquet et ne produit ni `demand_hourly_zone`, ni `performance_hourly_zone`, ni `od_flows`. Il ne tranche pas D-03 et ne compte pas comme un job analytique. Son exécution réussie (sortie observée + statut YARN) est archivée comme preuve d'environnement, séparément des benchmarks analytiques.

**PoC de lecture Parquet (Mission 002, 2026-12-25)** : job Java map-only distinct, `org.nycmobility.poc.ParquetReadPoC` (`poc/parquet-hadoop/`, `ParquetInputFormat`/`GroupReadSupport`, `parquet-hadoop 1.15.2`, jar shaded 15 Mo compilé hors image), exécuté avec succès sur YARN/Hadoop 3.5.0 sur une fixture synthétique de 120 lignes et un échantillon réel limité de 100 000 lignes (NULL, timestamps microsecondes et doubles vérifiés bit à bit, projection 11/20 colonnes = -9,4 % d'octets lus). Il valide la lecture Parquet native (Option A) et **aucun agrégat** ; il ne remplace ni le WordCount Java ni un job analytique. Rapport : `docs/reviews/parquet-hadoop-ingestion-study.md` ; preuves : `reports/evidence/mission002_parquet_poc_2026-12-25.txt`.


---

## 8. Architecture complète du pipeline analytique (Mission 003 — conception, sans implémentation)

La Mission 003 (2026-12-25) formalise dans [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) le pipeline complet de bout en bout :

- **A — Ingestion HDFS** : 12 Parquet 2025 + lookup dans `raw/`/`reference/`, originaux immuables, contrôles taille/schéma/lignes/checksums, manifeste — **implémentée et exécutée le 2026-12-25 (Mission 004)** : `hdfs://localhost:9000/data/nyc_mobility/raw/yellow_taxi/year=2025/month=MM/` (12 fichiers, 829 973 299 octets, 48 722 602 lignes), `reference/taxi_zone_lookup/` (265 lignes), manifeste `runs/run_20261225T225052Z_3b7f14/ingestion_manifest.json` `SUCCEEDED` vérifié indépendamment (31 checks PASS) ; détail et preuves dans `docs/reviews/mission004-hdfs-ingestion-report.md` et `reports/evidence/mission004_hdfs_ingestion_2025.txt`.
- **B — Préparation/qualité par lots** : Python/PyArrow lit/écrit fichier par fichier, row group par row group, lot par lot (jamais 48,7 M de lignes en RAM) ; alternative Java MapReduce HDFS comparée dans `docs/14` §4.B.1 ; recommandation (soumise à validation) : séparer B de C, `clean/` étant l'unique entrée des jobs analytiques.
- **C — Jobs Hadoop** : **Option A Java MapReduce natif Parquet retenue (D-03/D-13)** — Job A Demande+Performance / Job B OD, sans figer nombre de mappers/reducers ; dimensionnement par mesure uniquement (mesures disponibles : PoC Mission 002 ; protocole dans `docs/14` §4.C.4 et §10.3) ; condition académique D-03 à vérifier.
- **D — Python** : orchestration/soumission/suivi YARN (WebHDFS + CLI, sans `libhdfs` par défaut), validation HDFS, prévision, préparation applicative ; Python n'exécute pas MapReduce.
- **E — Publication MongoDB** : validation complète des sorties HDFS, upserts idempotents/versionnés, activation d'un run seulement après succès ; Redis indisponible sans impact.
- **F — Flux frontend** : API → Redis (cache-aside) → MongoDB, dashboard sans MapReduce lourd à l'interaction.

Ce document reste l'analyse de référence historique pour Parquet, Streaming, les contrats logiques et le PoC ; il ne remplace pas `docs/14` pour l'architecture d'exécution, les erreurs, performances/mémoire et les prochaines étapes. Aucun code n'a été implémenté par la Mission 003 ni par la Mission 008-A (clôture documentaire des décisions).
