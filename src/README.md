# Code source

**Implémenté (Mission 004, 2026-12-25)** : `ingestion/` — étape A de l'architecture `docs/14`, chargement HDFS des 12 Parquet Yellow Taxi 2025 + Taxi Zone Lookup, contrôles d'intégrité, manifeste de run et vérification indépendante (`ingest_hdfs.py`, `verify_hdfs.py`). Voir `ingestion/README.md` et `docs/reviews/mission004-hdfs-ingestion-report.md`.

Le reste du pipeline n'est pas implémenté (décisions ouvertes D-03/D-05/D-06/D-13/D-14). Structure future proposée (adaptable à l'architecture D-03 retenue, sans nombre de jobs/mappers figé) :
- `ingestion/` : chargement HDFS, manifest de run *(fait Mission 004)* ;
- `quality/` : profilage, harmonisation, règles qualité, quarantaine ;
- `features/` : features temporelles/trajet et **conversion Parquet → format d'échange** (D-13) ;
- `hadoop/` : transformations logiques de mapping, reducer(s) et orchestration (à structurer après décision D-03, par exemple `transforms/`, `jobs/`, `reducers/`) ;
- `mongodb/` : publication idempotente, requêtes ;
- `cache/` : cache-aside Redis (obligatoire en démonstration) ;
- `api/` : endpoints, validation ;
- `forecasting/` : séries, baseline, modèle candidat, évaluation ;
- `dashboard/` : UI (framework D-09 ouvert).

Voir `specs/001-core-analytics/tasks.md` pour les tâches d'implémentation.
