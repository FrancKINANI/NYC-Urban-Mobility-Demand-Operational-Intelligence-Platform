# Research — Core NYC Mobility Analytics

**Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, profilages, nommage projet, WordCount Java ; révisé le 2026-12-25 : Mission 001 — stack Docker stabilisée et validée, Redis volatile)
**Statut :** synthèse des vérifications et alternatives ; les choix marqués ouverts ne sont pas décidés. Voir le registre central `docs/10-open-decisions-and-risks.md`.

## 1. Faisabilité des données TLC Yellow Taxi (périmètre 2025, D-01 tranchée)

**Périmètre actif : 2025 uniquement — 12 fichiers `yellow_tripdata_2025-01` → `2025-12`.**

**Mesuré (2026-12-15 pour les métadonnées, 2026-12-22 pour le profilage complet 2025) :**
- 12/12 fichiers 2025 accessibles (HTTP 200) ; **48 722 602 lignes** ; **829 973 299 octets compressés (0,83 GB)** ; **1 292 228 587 octets non compressés** (1,29 GB, chunks Parquet).
- Tailles mensuelles 2025 : 59,2–77,8 Mo (56,4–74,2 MiB) ; 8 fichiers > 64 MiB, aucun > 128 MiB.
- **Une seule variante de schéma sur 2025 : C** (20 colonnes, avec `cbd_congestion_fee`).
- Taxi Zone Lookup : 265 lignes, IDs 1..265 contigus ; zones spéciales 1 (EWR), 264 (Unknown/N/A), 265 (Outside NYC).
- Profilage 2025 (`reports/data-profile-2026-12-22.md`, preuve JSON `reports/evidence/data_profile_2026-12-22.json`, script `scripts/profile_data.py`, DuckDB 2.0.1, aucun échantillonnage, 178,2 s) : 29 pickups hors 2025, 214 hors mois ; 2 235 incohérences dures (dropoff < pickup), 544 069 durées nulles, 1 402 958 distances nulles, 371 657 lignes PU/DO en 264/265, 27 846 lignes extrêmes, 11 611 894 `passenger_count` NULL (= lignes `payment_type=0`), 2 848 620 fares négatifs, 1 doublon strict (2025-07) / 2 sur clé réduite, 11 687 pickups dans l'heure DST fall-back (novembre), 0 spring-forward ; quantiles durée médiane 13,48 min / p99 70,85 ; distance médiane 1,85 mi / p99 19,55 ; vitesse médiane 9,49 mph / p99 34,45.

**Contexte étendu différé :** 2022–2024 (36 fichiers) est hors périmètre de travail actuel. L'historique 2026-12-15/2026-12-20 sur 48 fichiers (167 858 646 lignes, 2,77 GB compressés, 3 variantes A/B/C) est conservé dans `reports/data-profile-2026-12-20.md` pour une éventuelle extension future.

**Distinction du niveau de preuve :**
- disponibilité = HTTP/métadonnées (2026-12-15) ;
- métadonnées = footers Parquet (lignes, tailles, schémas) ;
- échantillons = 3 fichiers complets inspectés (2026-12-15, historique) ;
- profilage complet 2025 = **fait le 2026-12-22** sur les 12 fichiers (doublons, nulls financiers, distributions, quantiles, zones 264/265, DST) ;
- règles de qualité validées = **aucune** (règles candidates seulement, D-05).

**Conséquences :** schéma canonique conservé par robustesse (une seule variante active) ; flags/quarantaine obligatoires ; seuils à fixer après exploitation du profilage 2025 ; ne pas confondre trajets observés et demande non satisfaite.

## 2. Environnement d'exécution — Docker (D-02 retenue)

**Inventaire local réel (2026-12-15) :**
- **Convention projet** : images `nyc-mobility-hadoop:3.5.0` (construite), `nyc-mobility-mongodb:8.0` (tag de `mongo:8.0`), `redis:8.8` (image officielle), `nyc-mobility-api:dev` (future) ; conteneurs `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` vérifiés les 2026-12-23 et 2026-12-25, `nyc-mobility-api` future.
- Image projet `nyc-mobility-hadoop:3.5.0` (base `apache/hadoop:3.5.0`) : Apache Hadoop 3.5.0 (JDK 17), pseudo-distribué mono-conteneur, `fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=128 MiB`, YARN local (4096 Mo, 2 vCores), entrypoint démarrant sshd/HDFS/YARN, garde de non-formatage du NameNode (`ALLOW_NAMENODE_FORMAT=1` requis), piège SIGTERM pour arrêt propre YARN/HDFS ; `hadoop-streaming-3.5.0.jar` et `hadoop-mapreduce-examples-3.5.0.jar` présents ; données sous `/home/ubuntu/.data/hadoop`.
- `apache/hadoop:3.5.0` : image amont de référence, non configurée pseudo-distribuée.
- Base locale `mongo:8.0` (MongoDB 8.0.38, port 27017, `/data/db`) ; image projet `nyc-mobility-mongodb:8.0` taguée et conteneur vérifié les 2026-12-23 et 2026-12-25.
- `python:3.14-slim`, `ubuntu:24.04`.
- Redis : image officielle `redis:8.8` présente localement (Redis 8.8.6), déployée et vérifiée les 2026-12-23 et 2026-12-25 en **cache volatile sans persistance AOF/RDB**.
- **Stack de développement construite le 2026-12-23, auditée, stabilisée et validée par 10 tests réels le 2026-12-25** : 3 conteneurs `healthy`, HDFS/YARN opérationnels (job d'exemple Hadoop `wordcount` `SUCCEEDED`, test d'infrastructure), MongoDB et Redis testés, persistance HDFS/MongoDB après `down`/`up --force-recreate` sans `-v`, Redis volatile attendu (`reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`). Mission 004 (2026-12-25) : les 12 fichiers 2025 + lookup sont ingérés et vérifiés dans HDFS (`reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`).

**Architecture réalisée :** réseau bridge dédié `nyc-mob-net`, volumes nommés HDFS/YARN et `mongo_data` (volume historique `redis_data` conservé non monté), healthchecks HDFS+YARN (JMX/REST), `mongosh ping`, `redis-cli ping`, ports publiés sur loopback uniquement, `restart: unless-stopped`, limites mémoire 8g/2g/512m, configurations développement/démonstration séparées (démo à créer). Détails dans `docs/12-docker-environment.md` et ADR-009.

**Job pilote WordCount Java :** conçu (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, `hadoop jar ... org.nycmobility.WordCount <input> <output>`) pour valider Java/YARN/HDFS ; **implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (Mission 004, T019a, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme ; `reports/evidence/mission004_hdfs_ingestion_2025.txt` §7)** ; non analytique.

**Limites :** configuration mono-nœud RF=1 → pas de tolérance aux pannes ; la stack est validée en exécution le 2026-12-25 (10 tests), un job d'exemple Hadoop fourni (`wordcount`) et un PoC Java map-only de lecture Parquet (Mission 002, fixture 120 lignes + échantillon réel limité 100 000 lignes) ont réussi sur YARN, le job pilote WordCount Java est exécuté le 2026-12-25 (Mission 004) et les données 2025 sont chargées dans HDFS ; les jobs Hadoop Streaming analytiques et le pipeline B–F ne sont pas encore exécutés ; repli applicatif Redis non testable sans API.

## 3. Parquet et Hadoop Streaming

Hadoop Streaming standard lit des **lignes texte** via stdin ; il ne lit pas directement un fichier Parquet colonne. Options évaluées (Mission 002, 2026-12-25 ; `docs/13-processing-and-parquet-analysis.md`, rapport détaillé `docs/reviews/parquet-hadoop-ingestion-study.md`) :
- **A. InputFormat Parquet Java natif** (`parquet-hadoop 1.15.2` / `ParquetInputFormat` + `GroupReadSupport`) : **PoC validé en exécution réelle sur Hadoop 3.5.0/YARN** (fixture 120 lignes + échantillon réel limité 100 000 lignes ; NULL, timestamps micros et 400 000 doubles vérifiés bit à bit ; projection 11/20 colonnes = -9,4 % d'octets lus). Coût : build Maven hors image (pas de Maven dans l'image), jar shaded ~15 Mo, dépendances à gouverner (snappy/javax fournis par Hadoop, zstd-jni embarqué), et suppose des jobs Java MapReduce. **Recommandé si Java MapReduce est retenu** ; non adopté à ce stade.
- **B. Conversion préalable Parquet → format d'échange texte** (Python/pyarrow) : compatible mappers Python/Streaming ; mesurée sur 100 000 lignes (conversion locale, pas Streaming) : TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet ; round-trip exact sous conventions explicites ; CSV ambigu vide/NULL. **Obligatoire si Hadoop Streaming est conservé** ; TSV recommandé parmi les formats mesurés ; candidat historique principal, désormais à valider humainement.
- **C. Moteur tiers (Hive/Spark, DuckDB local)** : Spark/Hive absents de l'image et hors technologies prévues ; DuckDB reste un outil local de profilage ; non retenu.
- **D. Lecture Parquet dans le mapper Streaming** : non conforme au contrat Streaming ; rejeté.

Conséquence : si Option B/Streaming est retenu, l'étape de conversion fait partie du pipeline (`features/exchange/`), avec comptage `exchange_rows` et test de contrat ; si Option A/Java est retenu, le Parquet est lu directement sans échange texte. Le choix D-03/D-13 reste **ouvert** après validation humaine ; aucun format imposé.

## 4. Architecture Hadoop (D-03 ouverte)

Analyse complète dans `docs/13-processing-and-parquet-analysis.md` et ADR-004. Points clés :
- Distinguer fonction logique de mapping, classe Mapper, tâche mapper, job MapReduce, fonction logique de réduction et tâche reducer.
- Traitements candidats : demande observée `(hour_start, pickup_location_id)` ; performance `(hour_start, pickup_location_id)` (sommes/comptages, moyennes dérivées, médiane non additive) ; flux OD `(period_grain, period_start, origin, dest)`.
- Options évaluées : jobs indépendants (relisent le flux), jobs chaînés (seulement si dépendance réelle), job composite à clés préfixées (un seul reducer possible mais partitionnement/skew), map-only (transformations déjà couvertes en Python), combiner (opérations additives, attention flottants), partitionnement/skew.
- **Architecture candidate non définitive :** Job A = Demande + Performance (même clé, additif) ; Job B = OD ; variante composite si contrainte pédagogique. Nombre de jobs et de tâches reducer **non figé**.
- **Job pilote WordCount Java** séparé (validation Java/YARN/HDFS, sans rôle analytique) ; ne tranche pas D-03.
- Décision D-03 à trancher après clarification du professeur, exploitation du profilage 2025 (volumes/cardinalité) et mesure des ressources.

## 5. Format d'échange Hadoop Streaming (D-13)

| Critère | JSON Lines | TSV | Hybride `clé\tvaleur_json` |
|---|---|---|---|
| Lisibilité / évolution | Élevée | Faible (schéma figé) | Moyenne |
| Volume / vitesse | Plus lourd (23,31× le Parquet mesuré ; ~37k lignes/s locaux) | Plus léger (6,10× ; ~44k lignes/s locaux) | Intermédiaire (non mesuré) |
| Typage | Explicite | Parsing manuel (conventions ISO micros, `repr`, `\N`) | Clé texte + valeur typée |
| Risque d'erreur | Séparateurs robustes | Tabulations/échappement ; CSV ambigu vide/NULL | Double sérialisation |

**Mesures Mission 002 (2026-12-25, 100 000 lignes, conversion locale pyarrow, hors Streaming)** : CSV 6,03× et ambigu vide/NULL ; TSV 6,10× et round-trip exact avec `\N` ; JSONL 23,31× et round-trip exact avec `null`. Extrapolation indicative 2025 (non mesurée) : ~5,0–5,1 GB CSV/TSV, ~19,3 GB JSONL. **Décision ouverte (D-13)** : TSV recommandé si l'Option B/Streaming est retenue ; l'Option A (lecture native Java sans échange texte) est validée techniquement et recommandée si les jobs passent en Java MapReduce. Aucun format imposé avant validation humaine et test de parsing Streaming (T018/T019).

## 6. Modèle MongoDB (D-07, D-08)

- Grain agrégé préféré aux lignes brutes (48,7 M lignes sur 2025).
- `demand_hourly_zone` et `performance_hourly_zone` au grain `(hour_start, pickup_location_id)`.
- Sommes et comptages permettent le rollup des moyennes (`sum/count`) ; la médiane exacte n'est pas additive et reste optionnelle/différée en job séparé (D-07).
- `od_flows` : grain journalier proposé, à confirmer.
- Index candidats dans `docs/06-data-schemas-and-api.md` ; validation par `explain` requise.

## 7. Cache Redis (D-10)

- **Redis est obligatoire pour la démonstration** (exigence du professeur) et sera déployé dans Docker ; l'omission n'est pas une option.
- Pattern cache-aside sur endpoints répétés/coûteux, clés versionnées par `dataset_version`, TTL et invalidation à fixer après benchmark.
- Fallback MongoDB obligatoire ; Redis n'est jamais la source de vérité et n'est pas requis pour la disponibilité des données ni pour toutes les requêtes.
- **Redis `redis:8.8`** (image officielle, présente localement et déployée les 2026-12-23 et 2026-12-25 dans `nyc-mobility-redis`, **cache volatile sans persistance AOF/RDB**, `redis_data` conservé non monté) ; tests SET/GET/expiration et indisponibilité infra validés le 2026-12-25 ; fallback applicatif, TTL/invalidation/benchmark restent à implémenter/tester (D-10).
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
