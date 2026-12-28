# Quickstart — Core NYC Mobility Analytics

**Statut :** squelette de démarrage. Seules les étapes déjà exécutées et vérifiées sont décrites (infrastructure Docker, PoC Parquet, ingestion HDFS 2025, WordCount Java, socle B par lots sans règles de production) ; le pipeline analytique B de production à F n'est **pas encore implémenté**. Ne pas inventer de commandes non testées.

## 1. État actuel vérifié (2026-12-22, stack Docker validée le 2026-12-25, PoC Parquet Mission 002 et Mission 004 ingestion HDFS/WordCount exécutés le 2026-12-25, socle B Mission 005 testé le 2026-12-28)

- Dépôt documentaire finalisé + Spec Kit CLI 1.1.0 initialisé (fichiers `.specify/`/`.opencode/` ignorés par Git).
- **Périmètre de travail acté (D-01) : 2025 uniquement** — 12 fichiers mensuels, 48 722 602 lignes, 829 973 299 octets compressés (0,83 GB), variante C unique ; **2022–2024 différé**.
- Faisabilité vérifiée le 2026-12-15 sur métadonnées et 3 fichiers complets ; **profilage complet 2025 exécuté le 2026-12-22** (`reports/data-profile-2026-12-22.md`, `reports/evidence/data_profile_2026-12-22.json`). Le profilage étendu 2022–2025 du 2026-12-20 est conservé pour les années différées. Seuils et politiques D-05/D-06/D-14 encore ouverts.
- **Mission 004 (2026-12-25)** : `src/ingestion/` a chargé et vérifié les 12 fichiers Parquet 2025 + lookup dans HDFS (`raw/`, `reference/`, `runs/`) — 48 722 602 lignes, 829 973 299 octets, manifeste `run_20261225T225052Z_3b7f14` `SUCCEEDED` vérifié indépendamment (31 checks PASS), idempotence `ALREADY_INGESTED` et refus d'écrasement testés (`reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`). **Job pilote WordCount Java implémenté, compilé et exécuté sur YARN/HDFS** (`poc/wordcount/`, `nyc-mobility-wordcount.jar`, `application_1798188482141_0008` `SUCCEEDED`). **Mission 005 (2026-12-28)** : socle B de préparation/qualité par lots sans règles de production — `pyproject.toml` (Python 3.12, `pyarrow==17.0.0`, `pymongo==4.10.1`, `redis==5.2.1`, dev `pytest==8.3.4`), `.python-version`, `src/quality/` (harmonisation variante C → `canonical_v1` 25 colonnes, profilage par lots, lecture/écriture bornée, partition/réconciliation sur masques explicites, CLI d'échantillon borné avec `--max-rows` obligatoire en HDFS, layout HDFS dérivé idempotent), fixtures 12 lignes et **18 tests unitaires** (`18 passed`), 5 répertoires HDFS dérivés créés et vides, échantillon HDFS borné 100 000 lignes / 2 lots (`raw == staged`, 4,411 s, pic RSS 144,07 MiB) ; **aucune règle D-05/D-06/D-14, aucune écriture HDFS `staging/`/`clean/`/`quarantine/`, aucun traitement B de production, aucun job C** (`reports/evidence/mission005_batch_quality_2026-12-28.txt`, `docs/reviews/mission005-batch-quality-report.md`). Aucun code de pipeline analytique C–F, aucune API, aucun dashboard, aucun modèle ; le PoC isolé de lecture Parquet map-only de la Mission 002 reste distinct (`poc/parquet-hadoop/`, non analytique).
- **Docker retenu (D-02) ; stack de développement stabilisée et validée par 10 tests réels le 2026-12-25** : `docker compose -f docker-compose.dev.yml up -d` démarre `nyc-mobility-hadoop` (`nyc-mobility-hadoop:3.5.0`, HDFS/YARN), `nyc-mobility-mongodb` (`nyc-mobility-mongodb:8.0`) et `nyc-mobility-redis` (`redis:8.8`, **cache volatile sans persistance**), tous `healthy` ; persistance HDFS/MongoDB vérifiée après `down`/`up --force-recreate` sans `-v`, Redis volatile attendu (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`). Les données 2025 + lookup sont chargées dans HDFS et le WordCount Java exécuté le 2026-12-25 (Mission 004) ; `nyc-mobility-api:dev` future.
- Données locales non versionnées dans `data/raw/yellow_taxi/` (48 fichiers mensuels présents localement 2022–2025, dont **12 fichiers 2025 actifs** ; les 36 fichiers 2022–2024 sont différés) et `data/reference/taxi_zone_lookup.csv`.

## 2. Décisions à trancher avant de démarrer

1. D-01 : **tranchée** (2025 uniquement, 2022–2024 différé).
2. D-03 : architecture des jobs/mappers/reducers (analyse faite ; clarification du professeur — Hadoop Streaming Python vs Java MapReduce — requise ; Mission 002 : PoC Java natif Parquet validé, recommandation soumise à validation ; aucun nombre figé).
3. D-05/D-06 : seuils qualité, zones 264/265 et politique temporelle/DST.
4. D-13 : format d'échange Parquet → Hadoop Streaming (ou lecture native Java sans échange) ; conversion locale mesurée par la Mission 002 sur 100 000 lignes (TSV recommandé si Streaming), validation humaine et parsing Streaming requis.
5. D-09 : framework API/dashboard ; D-10 : TTL/invalidation/tag d'image/benchmark Redis (Redis étant obligatoire en démonstration via Docker) ; D-11 : prévision.
6. D-04 : dimensionnement HDFS après inventaire des ressources Docker (inventaire fait ; décision en attente des couches dérivées).

## 3. Prérequis futurs (à installer selon D-02)

- Docker (CLI/daemon déjà présents) + Docker Compose : stack, réseau, volumes et healthchecks écrits et validés le 2026-12-25 (`docker-compose.dev.yml`, `docs/12-docker-environment.md`).
- Python 3.12 (`pyproject.toml`, `.python-version`) + `pyarrow==17.0.0`, `pymongo==4.10.1`, `redis==5.2.1`, dev `pytest==8.3.4` — installés dans `.venv` (Mission 005) via `uv venv --python 3.12 .venv` puis `uv pip install --python .venv/bin/python -e ".[dev]"` ; tests : `.venv/bin/python -m pytest -q` (`18 passed`).
- Image Redis officielle `redis:8.8` présente localement et service `nyc-mobility-redis` déjà déployé (cache volatile obligatoire en démonstration) ; configuration de démonstration séparée restant à créer.
- Hadoop/HDFS + Hadoop Streaming fournis par l'image cible `nyc-mobility-hadoop:3.5.0` (base Hadoop 3.5.0 inspectée, jar Streaming présent) ; JDK 17 pour compiler le job pilote WordCount Java (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`).

## 4. Étapes futures (à implémenter)

1. **Phase 0/1 — Déploiement, profilage, ingestion et WordCount :** faits — compose et stack Docker validés (2026-12-23/25), profilage 2025 (2026-12-22), PoC Parquet (Mission 002), ingestion HDFS des 12 fichiers 2025 + lookup et job pilote WordCount Java exécutés (Mission 004, 2026-12-25) ; restent le benchmark du parsing Streaming et la clarification D-03/D-13.
2. **Phase 1 — Qualité/préparation et conversion :** harmoniser `raw/` vers le schéma canonique ; appliquer qualité/quarantaine ; vérifier `raw_rows = valid_rows + rejected_rows` ; produire features et **conversion Parquet → échange texte** (si Option B) ou lecture native validée (Option A) ; créer `staging/`, `clean/`, `quarantine/`, `features/`. *(Socle B fait le 2026-12-28, Mission 005 : harmonisation variante C, mécanique de partition/réconciliation, 18 tests unitaires, échantillon HDFS borné, répertoires HDFS dérivés créés vides ; restent les règles qualité de production bloquées par D-05/D-06/D-14, l'écriture HDFS dérivée, les features, `trip_id` et le manifeste de préparation.)*
3. **Phase 2 — Hadoop MapReduce/Streaming :** exécuter les transformations retenues (Demande, Performance, OD) et la réduction selon l'architecture D-03 ; réconcilier les comptages.
4. **Phase 3 — MongoDB :** créer collections/index ; publier les agrégats par upsert idempotent versionné.
5. **Phase 4 — API + cache Redis (obligatoire en démonstration) :** lancer l'API et Redis, vérifier validation des filtres, fallback ; vérifier miss/hit, TTL, invalidation et mesurer les latences.
6. **Phase 5 — Prévision :** construire et examiner les séries, baseline naïve, split chronologique, modèle candidat après baseline, MAE/RMSE.
7. **Phase 6 — Dashboard :** lancer l'UI (framework D-09) et vérifier les 4 vues + avertissements.
8. **Phase 7 — Validation :** exécuter tests et checklist `docs/09-testing-and-validation-criteria.md`.

## 5. Vérifications de faisabilité déjà réalisées

Les mesures sont reproductibles à partir de :
- la page officielle TLC : https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page ;
- des URL `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_YYYY-MM.parquet` ;
- du lookup `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv` ;
- des preuves archivées : `reports/evidence/tlc_yellow_2022_2025_metadata.json` (contient les 48 fichiers ; sous-ensemble 2025 = 12), `reports/evidence/sample_quality_3_months.json` (historique 2026-12-15), `reports/evidence/data_profile_2026-12-22.json` (profilage 2025) et `reports/evidence/data_profile_2026-12-20.json` (profilage étendu différé) ;
- du script `scripts/profile_data.py` (profilage DuckDB reproductible) ;
- de l'inventaire Docker local et du rapport Mission 001 : `reports/evidence/mission001_docker_2026-12-25.txt`, `docs/reviews/audit-infrastructure-docker-2026-12-25.md` (voir `docs/12-docker-environment.md`).

> Les commandes exactes d'installation et d'exécution du pipeline seront ajoutées ici lors de l'implémentation, avec les versions réellement utilisées et leurs sorties observées. Ne pas inventer de commande non testée.
