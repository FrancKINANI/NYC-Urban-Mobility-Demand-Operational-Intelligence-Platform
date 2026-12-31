# Code source

État vérifié au 2026-12-31 (Mission 012). Chaque dossier correspond à une responsabilité identifiable ; les modules non encore implémentés sont listés comme tels.

| Dossier / module | Rôle | État |
|---|---|---|
| `src/ingestion/` | Étape A — chargement HDFS 2025 + lookup, vérification indépendante, manifeste (`ingest_hdfs.py`, `verify_hdfs.py`, `hdfs_utils.py`, `contracts.py`) | Implémenté, testé, exécuté (Mission 004 ; réutilisé Mission 009) |
| `src/quality/` | Étape B — socle par lots (harmonisation, profilage, partition/réconciliation, layout HDFS) et **règles de production D-05/D-06/D-14** (`policy.py`, `prepare_production.py`) ; `prepare_batches.py` = outil d'échantillon borné | Implémenté, testé, exécuté sur 2025 (Mission 009 : 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés) |
| `jobs/analytics-mapreduce/` | Étape C — Job A Demande+Performance et Job B OD en Java 17 MapReduce natif Parquet (`ParquetInputFormat`, `parquet-hadoop 1.15.2`) | Implémenté, compilé, exécuté sur YARN (Mission 009 : 12 maps / 2 reduces par job) |
| `src/analytics/` | Étape C/D/E — orchestration YARN (`run_analytics.py`), validation/réconciliation (`validate_outputs.py`), publication MongoDB idempotente (`publish_mongodb.py`) | Implémenté, testé, exécuté (Mission 009) ; `explain('executionStats')` sur 8 requêtes représentatives (IXSCAN) |
| `src/features/` | — | Non créé : les features D-06 sont produites dans `src/quality/policy.py` avec `clean/` (choix documenté Mission 009, T027) |
| `src/api/` | Étape F — API **FastAPI** lecture seule : routes GET, cycle de vie MongoDB + cache Redis (lifespan), CORS restreint, erreurs structurées, gestionnaires | **Implémenté et testé (Missions 011–012)** : 7 endpoints (`/health`, `meta/runs`, `zones`, `overview`, `demand`, `performance`, `od-flows`) ; `forecast` non implémenté → 404 ; `/health` `redis: ok\|unavailable` ; guide `src/api/README.md` |
| `src/core/`, `src/repositories/`, `src/services/`, `src/schemas/` | Configuration env, connexion MongoDB/503, dépôts lecture seule filtrés `dataset_version`+`run_id`, validation/D-12, services catalogue/analytique, schémas Pydantic | **Implémentés et testés (Missions 011–012)** ; orchestration cache-aside dans `AnalyticsService` |
| `src/cache/` | Étape F — cache-aside Redis (D-10) : clés normalisées, lecture/écriture JSON+TTL, statuts hit/miss/fallback/invalid, métriques, erreurs non bloquantes | **Implémenté et testé (Mission 012)** : `keys.py`, `redis_cache.py` ; 21 tests unitaires + 6 intégrations Redis réelles isolées ; benchmark réel versionné |
| `src/forecasting/`, `src/dashboard/` | Étape F — prévision D-11, dashboard React/TypeScript | **Non implémentés** (missions ultérieures) |
| `scripts/profile_data.py` | Profilage complet DuckDB (hors pipeline) | Exécuté 2026-12-20/22 ; dépendance optionnelle `profile` (`duckdb==2.0.1`) |
| `poc/parquet-hadoop/`, `poc/wordcount/` | PoC Java de lecture Parquet et job pilote WordCount | Conservés (validation/expérimentation, catégorie C) |

Les constantes réellement partagées entre modules (`DATASET_VERSION`, `DEFAULT_HDFS_ROOT`, `TIMEZONE`) sont centralisées dans `src/ingestion/contracts.py` ; les seuils qualité restent dans `QualityPolicy` et les ressources Hadoop dans les fichiers Compose/conf.

Le code Java analytique n'est pas dans `src/` mais dans `jobs/analytics-mapreduce/` ; la publication MongoDB n'a pas de paquet `src/mongodb/` dédié (elle vit dans `src/analytics/publish_mongodb.py`). Les décisions D-01 à D-16 sont closes et justifiées dans `docs/10-open-decisions-and-risks.md` et `docs/adr/`.

Voir les README de chaque dossier (`ingestion/README.md`, `quality/README.md`, `analytics/README.md`, `api/README.md`), `specs/001-core-analytics/tasks.md` et `docs/README.md` (index documentaire).
