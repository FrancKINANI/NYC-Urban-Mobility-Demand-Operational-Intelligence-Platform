# Research — Core NYC Mobility Analytics

**Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, profilages, nommage projet, WordCount Java ; révisé le 2026-12-25 : Mission 001 — stack Docker stabilisée et validée, Redis volatile ; révisé le 2026-12-29 : décisions D-01 à D-16 closes, Mission 008-A, puis pipeline exécuté Mission 009 ; révisé le 2026-12-30 : clôture technique définitive Mission 010)
**Statut :** synthèse des vérifications et alternatives, **mise à jour des décisions closes définitivement (Mission 010) et de l'état exécuté en Mission 009** ; les conditions résiduelles d'implémentation/mesure sont distinguées des décisions (voir `docs/10-open-decisions-and-risks.md`).

## 1. Faisabilité des données TLC Yellow Taxi (périmètre 2025, D-01 tranchée)

**Périmètre actif : 2025 uniquement — 12 fichiers `yellow_tripdata_2025-01` → `2025-12`.**

**Mesuré (2026-12-15 pour les métadonnées, 2026-12-22 pour le profilage complet 2025) :**
- 12/12 fichiers 2025 accessibles (HTTP 200) ; **48 722 602 lignes** ; **829 973 299 octets compressés (0,83 GB)** ; **1 292 228 587 octets non compressés** (1,29 GB, chunks Parquet).
- Tailles mensuelles 2025 : 59,2–77,8 Mo (56,4–74,2 MiB) ; 8 fichiers > 64 MiB, aucun > 128 MiB.
- **Une seule variante de schéma sur 2025 : C** (20 colonnes, avec `cbd_congestion_fee`).
- Taxi Zone Lookup : 265 lignes, IDs 1..265 contigus ; zones spéciales 1 (EWR), 264 (Unknown/N/A), 265 (Outside NYC).
- Profilage 2025 (`reports/data-profile-2026-12-22.md`, preuve JSON `reports/evidence/data_profile_2026-12-22.json`, script `scripts/profile_data.py`, DuckDB 2.0.1, aucun échantillonnage, 178,2 s) : 29 pickups hors 2025, 214 hors mois ; 2 235 incohérences dures (dropoff < pickup), 544 069 durées nulles, 1 402 958 distances nulles, 371 657 lignes PU/DO en 264/265, 27 846 lignes extrêmes, 11 611 894 `passenger_count` NULL (= lignes `payment_type=0`), 2 848 620 fares négatifs, 1 doublon strict (2025-07) / 2 sur clé réduite, 11 687 pickups dans l'heure DST fall-back (novembre), 0 spring-forward ; quantiles durée médiane 13,48 min / p99 70,85 ; distance médiane 1,85 mi / p99 19,55 ; vitesse médiane 9,49 mph / p99 34,45.

**Contexte étendu différé :** 2022–2024 (36 fichiers) est hors périmètre de travail actuel. L'historique 2026-12-15/2026-12-20 sur 48 fichiers (167 858 646 lignes, 2,77 GB compressés, 3 variantes A/B/C) est conservé dans `archive/profils-historiques/data-profile-2026-12-20.md` pour une éventuelle extension future.

**Distinction du niveau de preuve :**
- disponibilité = HTTP/métadonnées (2026-12-15) ;
- métadonnées = footers Parquet (lignes, tailles, schémas) ;
- échantillons = 3 fichiers complets inspectés (2026-12-15, historique) ;
- profilage complet 2025 = **fait le 2026-12-22** sur les 12 fichiers (doublons, nulls financiers, distributions, quantiles, zones 264/265, DST) ;
- **règles de qualité décidées le 2026-12-29 (D-05)** : rejet minimal + flags + sous-ensembles valides par métrique + seuils configurables justifiés par le profilage ; **implémentées, testées et exécutées en Mission 009** (360 min / 100 mi / 100 mph / zones 1..265).

**Conséquences :** schéma canonique conservé par robustesse (une seule variante active) ; flags/quarantaine obligatoires ; seuils d'implémentation configurables justifiés par le profilage (aucun seuil inventé) ; ne pas confondre trajets observés et demande non satisfaite.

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

**Limites :** une seule machine ne démontre **aucune tolérance aux pannes physiques** ; **D-04** distingue configuration métier/dev (blocksize 128 MiB, RF adapté à l'environnement) et profil B expérimental du Lab B (`dfs.blocksize=1 MiB` par surcharge explicite, RF=2 sur 2 DataNodes, petit corpus synthétique ; Lab B permanent en profil A 128 MiB/RF=2) ; la stack est validée en exécution le 2026-12-25 (10 tests), un job d'exemple Hadoop fourni (`wordcount`) et un PoC Java map-only de lecture Parquet (Mission 002) ont réussi sur YARN, le job pilote WordCount Java est exécuté le 2026-12-25 (Mission 004) et les données 2025 sont chargées dans HDFS ; **Mission 009 (2026-12-29)** : préparation B de production, Job A/Job B Java MapReduce et publication MongoDB exécutés sur le Lab B (`48 720 153` lignes valides, `1 430 167` clés heure×zone, `4 349 888` clés OD, `265` zones, `8` `explain` IXSCAN) ; **implémentés/testés depuis** : API FastAPI lecture seule (Mission 011), cache Redis applicatif avec fallback et benchmark réel (Mission 012), dashboard React/TypeScript/Recharts 5 vues (Mission 013) et prévision D-11 publiée avec vue Forecast (Mission 014) ; **restent** : tests E2E complets en CI, charge concurrente et orchestration YARN/WebHDFS ; migration Kiri à venir (`docs/17`).

## 3. Parquet et Hadoop MapReduce (D-03/D-13 retenues)

Hadoop Streaming standard lit des **lignes texte** via stdin ; il ne lit pas directement un fichier Parquet colonne. Options évaluées (Mission 002, 2026-12-25 ; `docs/13-processing-and-parquet-analysis.md`, rapport détaillé `docs/reviews/parquet-hadoop-ingestion-study.md`) :
- **A. InputFormat Parquet Java natif** (`parquet-hadoop 1.15.2` / `ParquetInputFormat` + `GroupReadSupport`) : **PoC validé en exécution réelle sur Hadoop 3.5.0/YARN** ; **retenu par D-03/D-13 le 2026-12-29** — lecture directe, types exacts, projection, aucun échange texte ; build Maven hors image (pas de Maven dans l'image), jar shaded ~15 Mo, dépendances gouvernées (snappy/javax fournis par Hadoop, zstd-jni embarqué).
- **B. Conversion préalable Parquet → format d'échange texte** (Python/pyarrow) : mesurée sur 100 000 lignes (conversion locale, pas Streaming) : TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet ; **étude historique de repli**, non retenue (D-03/D-13 closes définitivement en Mission 010) ; TSV recommandé dans ce cas.
- **C. Moteur tiers (Hive/Spark, DuckDB local)** : Spark/Hive absents de l'image et hors technologies prévues ; DuckDB reste un outil local de profilage ; non retenu.
- **D. Lecture Parquet dans le mapper Streaming** : non conforme au contrat Streaming ; rejeté.

Conséquence : **D-13** — aucune conversion de production dans le MVP ; les jobs Java lisent directement `clean/` Parquet. La conversion `features/exchange/` et le benchmark de parsing Streaming restent une étude de repli non requise.

## 4. Architecture Hadoop (D-03 retenue, implémentée et exécutée)

Analyse complète dans `docs/13-processing-and-parquet-analysis.md` et ADR-004. Points clés :
- Distinguer fonction logique de mapping, classe Mapper, tâche mapper, job MapReduce, fonction logique de réduction et tâche reducer.
- **D-03 (2026-12-29) : Option A Java MapReduce natif Parquet retenue** — **Job A Demande + Performance** clé `(hour_start, pickup_location_id)` et **Job B OD** clé `(period_grain, period_start, origin, destination)` ; **D-07** : `period_grain=day`, `median_duration_min=null`, moyennes = sommes/comptages. Variante composite **non retenue** (toute révision relèverait d'une nouvelle décision documentée).
- Nombre de mappers/reducers **non figé a priori** : dimensionnement par mesures (splits ≠ blocksize ≠ reducers) ; **12 maps / 2 reduces par job mesurés et exécutés (Mission 009)**, combiner additif implémenté.
- **Job pilote WordCount Java** séparé (validation Java/YARN/HDFS, sans rôle analytique).
- **Clôture technique définitive (Mission 010, 2026-12-30)** : D-03/D-13 closes sur critères techniques et exécution Mission 009 ; T008 close ; aucune validation externe requise. Toute contrainte externe incompatible notifiée ferait l'objet d'une nouvelle décision documentée.

## 5. Format d'échange Hadoop Streaming (étude historique de repli, D-13)

| Critère | JSON Lines | TSV | Hybride `clé\tvaleur_json` |
|---|---|---|---|
| Lisibilité / évolution | Élevée | Faible (schéma figé) | Moyenne |
| Volume / vitesse | Plus lourd (23,31× le Parquet mesuré ; ~37k lignes/s locaux) | Plus léger (6,10× ; ~44k lignes/s locaux) | Intermédiaire (non mesuré) |
| Typage | Explicite | Parsing manuel (conventions ISO micros, `repr`, `\N`) | Clé texte + valeur typée |
| Risque d'erreur | Séparateurs robustes | Tabulations/échappement ; CSV ambigu vide/NULL | Double sérialisation |

**Mesures Mission 002 (2026-12-25, 100 000 lignes, conversion locale pyarrow, hors Streaming)** : CSV 6,03× et ambigu vide/NULL ; TSV 6,10× et round-trip exact avec `\N` ; JSONL 23,31× et round-trip exact avec `null`. Extrapolation indicative 2025 (non mesurée) : ~5,0–5,1 GB CSV/TSV, ~19,3 GB JSONL. **D-13 (2026-12-29)** : **pas de conversion texte de production** — Option A Java native retenue ; TSV recommandé uniquement pour le repli historique non retenu. JSONL possible pour les agrégats intermédiaires si les contrats existants le prévoient.

## 6. Modèle MongoDB (D-07, D-08 retenues)

- Grain agrégé préféré aux lignes brutes (48,7 M lignes sur 2025).
- **D-08** : six collections `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`.
- **D-07** : `demand_hourly_zone` et `performance_hourly_zone` au grain `(hour_start, pickup_location_id)` ; `od_flows` au grain `day` × origine × destination.
- Sommes et comptages permettent le rollup des moyennes (`sum/count`, jamais moyenne de moyennes) ; **`median_duration_min = null` dans le MVP** (D-07).
- Index ciblés alignés sur les contrats dans `docs/06-data-schemas-and-api.md` ; créés et validés par 8 `explain("executionStats")` en `IXSCAN` en Mission 009 (collection `forecast_hourly_zone` différée avec la prévision ; revalidation sur 9 requêtes API réelles faite en Mission 011).

## 7. Cache Redis (D-10 retenue)

- **Redis est obligatoire pour la démonstration** (exigence du professeur) et déployé dans Docker ; l'omission n'est pas une option.
- **D-10 (2026-12-29)** : cache-aside sur endpoints répétés/coûteux ; clés `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` avec `run_id` actif ; **TTL initial 300 s** configurable ; **MongoDB source de vérité** ; **fallback MongoDB** ; Redis dérivé/volatil/non critique.
- **Redis `redis:8.8`** (image officielle, présente localement et déployée les 2026-12-23 et 2026-12-25 dans `nyc-mobility-redis`, **cache volatile sans persistance AOF/RDB**, `redis_data` conservé non monté) ; tests SET/GET/expiration et indisponibilité infra validés le 2026-12-25 ; **cache applicatif, fallback et entrée corrompue implémentés/testés en Mission 012** (`src/cache/`, 21 tests unitaires + 6 intégrations Redis réelles isolées).
- **Benchmark réel exécuté (Mission 012)** : avec l'API et des requêtes réelles, 5 catégories × 4 modes (`no_cache`/`miss`/`hits`/`fallback`), 30 répétitions, p95, SHA-256 métier identique, latences Redis/MongoDB séparées ; gains médians hits vs no_cache −21,4 % à −95,1 % selon l'endpoint, coût résiduel des métadonnées MongoDB sur hit documenté ; preuve `reports/evidence/mission012-redis-benchmark.json`.

## 8. Prévision (D-11 retenue)

- Cible : pickups horaires observés par zone ; **horizon 24 h** (D-11) ; fonctionnalité secondaire.
- **Baselines comparées** : naïve (même heure le jour précédent, `t-24 h`) et saisonnière (même heure la semaine précédente, `t-168 h`).
- Construire/inspecter les séries (trous, saisonnalités) ; un modèle plus complexe **seulement s'il est justifié** par l'évaluation.
- Split chronologique strict sans fuite ; features passées uniquement.
- Métriques MAE/RMSE globales et par zone ; MAPE évitée/complétée si volumes nuls ; zones à faible volume traitées explicitement.

## 9. Fuseau horaire et DST (D-06 retenue)

Les timestamps TLC sont sans fuseau explicite (`timestamp[us]`). **D-06 (2026-12-29)** : fuseau métier `America/New_York` ; timestamps naïfs conservés tels quels ; buckets horaires en heure locale ; les deux occurrences de l'heure répétée d'hiver (fall-back, 11 687 pickups mesurés) sont fusionnées dans le même bucket mural ; limite documentée, aucune reconstruction d'instant UTC exact. Politique implémentée (T027, Mission 009) et documentée dans les résultats ; limite fall-back à rappeler dans l'API.
