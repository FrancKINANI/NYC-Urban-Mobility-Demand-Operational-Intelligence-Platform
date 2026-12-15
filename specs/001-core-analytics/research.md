# Research — Core NYC Mobility Analytics

**Date:** 2026-12-15 (révisé lors de la finalisation documentaire)
**Statut :** synthèse des vérifications et alternatives ; les choix marqués ouverts ne sont pas décidés. Voir le registre central `docs/10-open-decisions-and-risks.md`.

## 1. Faisabilité des données TLC Yellow Taxi

**Mesuré :**
- 48/48 fichiers mensuels 2022–2025 accessibles (HTTP 200), 167 858 646 lignes ; 2 773 818 293 octets compressés ; 4 494 265 491 octets non compressés (chunks Parquet).
- Tailles mensuelles : 38,1–77,8 Mo ; 8 fichiers > 64 MiB.
- Trois variantes de schéma :
  - A : 2022-01 → 2023-01 (13 mois) ;
  - B : 2023-02 → 2024-12 (23 mois), `Airport_fee` majuscule + types modifiés ;
  - C : 2025 (12 mois), ajout `cbd_congestion_fee`.
- Taxi Zone Lookup : 265 lignes, IDs 1..265 contigus ; zones spéciales 1 (EWR), 264 (Unknown/N/A), 265 (Outside NYC).
- Échantillons complets 2022-01, 2024-01, 2025-01 : anomalies temporelles (dates 2002/2008, dates hors mois), durées nulles/négatives, distances nulles, vitesses > 100 mph, nulls `passenger_count` ; aucun LocationID hors 1..265 dans ces échantillons.

**Distinction du niveau de preuve :**
- disponibilité = HTTP/métadonnées des 48 fichiers ;
- métadonnées = footers Parquet (lignes, tailles, schémas) ;
- échantillons = 3 fichiers complets inspectés ;
- profilage complet = **non fait** (doublons, nulls financiers, distributions complètes, zones 264/265) ;
- règles de qualité validées = **aucune** (règles candidates seulement, D-05).

**Conséquences :** schéma canonique obligatoire ; flags/quarantaine obligatoires ; seuils à fixer après profilage complet ; ne pas confondre trajets observés et demande non satisfaite.

## 2. Environnement d'exécution — Docker (D-02 retenue)

**Inventaire local réel (2026-12-15) :**
- `tp-hadoop:3.5.0` : Apache Hadoop 3.5.0 (JDK 17), pseudo-distribué, `fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=128 MiB`, YARN local (4096 Mo, 2 vCores), entrypoint démarrant sshd/NameNode/HDFS/YARN, `hadoop-streaming-3.5.0.jar` présent ; données sous `/home/ubuntu/.data/hadoop`.
- `apache/hadoop:3.5.0` : image amont de référence, non configurée pseudo-distribuée.
- `mongo:8.0` et `tp04-mongodb:8.0` : MongoDB 8.0.38, port 27017, `/data/db`.
- `python:3.14-slim`, `ubuntu:24.04`.
- **Aucune image Redis locale.**
- Aucun conteneur de la stack projet n'a été démarré ou testé.

**Architecture envisagée :** réseau bridge dédié, volumes nommés NameNode/DataNode HDFS et `/data/db` MongoDB, healthchecks à définir, ports MongoDB/Redis non exposés, UI Hadoop liée à loopback en développement, configurations développement/démonstration séparées. Détails dans `docs/12-docker-environment.md` et ADR-009.

**Limites :** configuration mono-nœud RF=1 → pas de tolérance aux pannes ; Hadoop/HDFS/MongoDB non vérifiés en exécution.

## 3. Parquet et Hadoop Streaming

Hadoop Streaming standard lit des **lignes texte** via stdin ; il ne lit pas directement un fichier Parquet colonne. Options évaluées (`docs/13-processing-and-parquet-analysis.md`) :
- **A. Conversion préalable Parquet → format d'échange texte** (Python/pyarrow) : simple, compatible mappers Python, reproductible ; coût de stockage/I/O et de conversion ; **candidat principal**.
- **B. InputFormat Parquet Java** : performant mais complexité/build Java, sort du schéma Streaming simple ; écarté sauf besoin démontré.
- **C. Moteur tiers (Hive/Spark)** : hors technologies prévues ; non retenu.
- **D. Lecture Parquet dans le mapper** : non conforme au contrat Streaming ; rejeté.

Conséquence : l'étape de conversion fait partie du pipeline (`features/exchange/`), avec comptage `exchange_rows` et test de contrat. Le format d'échange reste **ouvert (D-13)**.

## 4. Architecture Hadoop (D-03 ouverte)

Analyse complète dans `docs/13-processing-and-parquet-analysis.md` et ADR-004. Points clés :
- Distinguer fonction logique de mapping, classe Mapper, tâche mapper, job MapReduce, fonction logique de réduction et tâche reducer.
- Traitements candidats : demande observée `(hour_start, pickup_location_id)` ; performance `(hour_start, pickup_location_id)` (sommes/comptages, moyennes dérivées, médiane non additive) ; flux OD `(period_grain, period_start, origin, dest)`.
- Options évaluées : jobs indépendants (relisent le flux), jobs chaînés (seulement si dépendance réelle), job composite à clés préfixées (un seul reducer possible mais partitionnement/skew), map-only (transformations déjà couvertes en Python), combiner (opérations additives, attention flottants), partitionnement/skew.
- **Architecture candidate non définitive :** Job A = Demande + Performance (même clé, additif) ; Job B = OD ; variante composite si contrainte pédagogique. Nombre de jobs et de tâches reducer **non figé**.
- Décision D-03 à trancher après clarification du professeur, profilage (volumes/cardinalité) et mesure des ressources.

## 5. Format d'échange Hadoop Streaming (D-13)

| Critère | JSON Lines | TSV | Hybride `clé\tvaleur_json` |
|---|---|---|---|
| Lisibilité / évolution | Élevée | Faible (schéma figé) | Moyenne |
| Volume / vitesse | Plus lourd | Plus léger | Intermédiaire |
| Typage | Explicite | Parsing manuel | Clé texte + valeur typée |
| Risque d'erreur | Séparateurs robustes | Tabulations/échappement | Double sérialisation |

**Décision ouverte** ; benchmark sur échantillon après profilage. Aucun format imposé avant analyse.

## 6. Modèle MongoDB (D-07, D-08)

- Grain agrégé préféré aux lignes brutes (167,86 M lignes).
- `demand_hourly_zone` et `performance_hourly_zone` au grain `(hour_start, pickup_location_id)`.
- Sommes et comptages permettent le rollup des moyennes (`sum/count`) ; la médiane exacte n'est pas additive et reste optionnelle/différée en job séparé (D-07).
- `od_flows` : grain journalier proposé, à confirmer.
- Index candidats dans `docs/06-data-schemas-and-api.md` ; validation par `explain` requise.

## 7. Cache Redis (D-10)

- **Redis est obligatoire pour la démonstration** (exigence du professeur) et sera déployé dans Docker ; l'omission n'est pas une option.
- Pattern cache-aside sur endpoints répétés/coûteux, clés versionnées par `dataset_version`, TTL et invalidation à fixer après benchmark.
- Fallback MongoDB obligatoire ; Redis n'est jamais la source de vérité et n'est pas requis pour la disponibilité des données ni pour toutes les requêtes.
- **Aucune image Redis locale** au 2026-12-15 : l'image officielle doit être tirée dans le compose Docker (tag à confirmer).
- Benchmark obligatoire : mêmes requêtes avec/sans cache, hit/miss + latences ; rapporter honnêtement un bénéfice faible ou nul sans simuler de gain.

## 8. Prévision (D-11)

- Cible : pickups horaires observés par zone ; fonctionnalité secondaire.
- Baseline naïve : même heure la veille ou moyenne historique zone × heure × jour de semaine.
- Examiner les séries avant de choisir un modèle ; ne choisir aucun modèle avant.
- Split chronologique strict ; features passées uniquement (pas de leakage).
- Métriques MAE/RMSE globales et par zone ; MAPE évitée/complétée si volumes nuls ; zones à faible volume traitées explicitement.

## 9. Fuseau horaire et DST (D-06)

Les timestamps TLC sont sans fuseau explicite (`timestamp[us]`). L'hypothèse courante est l'heure locale de New York. Deux politiques possibles :
- conserver l'heure locale pour les analyses horaires et documenter les heures DST ambiguës/inexistantes ;
- convertir en UTC pour le stockage et dériver l'heure locale pour l'affichage/agrégation.
Le choix doit être fait avant les features et la prévision ; il n'est pas tranché ici.
