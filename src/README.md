# Code source

**Implémenté (Mission 004, 2026-12-25)** : `ingestion/` — étape A de l'architecture `docs/14`, chargement HDFS des 12 Parquet Yellow Taxi 2025 + Taxi Zone Lookup, contrôles d'intégrité, manifeste de run et vérification indépendante (`ingest_hdfs.py`, `verify_hdfs.py`). Voir `ingestion/README.md` et `docs/reviews/mission004-hdfs-ingestion-report.md`.

**Implémenté (Mission 005, 2026-12-28) — socle seulement** : `quality/` — étape B de l'architecture `docs/14` **sans règles qualité de production** : harmonisation variante C → `canonical_v1` (20 champs + 5 de provenance = 25 colonnes), profilage par lots (nulls/bornes/zones 264/265), lecture/écriture bornée PyArrow, téléchargement HDFS nettoyé, mécanique de partition/réconciliation pilotée par masques explicites, CLI d'échantillon borné (`prepare_batches.py`, `--max-rows` obligatoire en HDFS) et création idempotente des répertoires HDFS dérivés (`hdfs_layout.py`). 18 tests unitaires sur fixtures (`18 passed`), échantillon HDFS borné 100 000 lignes. **Aucune règle D-05/D-06/D-14, aucun `trip_id`/features, aucune écriture HDFS `staging/`/`clean/`/`quarantine/`, aucun traitement B de production.** Voir `quality/README.md`, `docs/reviews/mission005-batch-quality-report.md` et preuves `reports/evidence/mission005_batch_quality_2026-12-28.txt`.

Le reste du pipeline n'est pas implémenté (décisions ouvertes D-03/D-05/D-06/D-13/D-14). Structure future proposée (adaptable à l'architecture D-03 retenue, sans nombre de jobs/mappers figé) :
- `ingestion/` : chargement HDFS, manifest de run *(fait Mission 004)* ;
- `quality/` : socle profilage/harmonisation/mécanique de quarantaine *(fait Mission 005, sans règles de production)* ; restent règles qualité D-05/D-06/D-14, écriture HDFS de production, features, `trip_id` et manifeste de préparation ;
- `features/` : features temporelles/trajet et **conversion Parquet → format d'échange** (D-13) ;
- `hadoop/` : transformations logiques de mapping, reducer(s) et orchestration (à structurer après décision D-03, par exemple `transforms/`, `jobs/`, `reducers/`) ;
- `mongodb/` : publication idempotente, requêtes ;
- `cache/` : cache-aside Redis (obligatoire en démonstration) ;
- `api/` : endpoints, validation ;
- `forecasting/` : séries, baseline, modèle candidat, évaluation ;
- `dashboard/` : UI (framework D-09 ouvert).

Voir `specs/001-core-analytics/tasks.md` pour les tâches d'implémentation.
