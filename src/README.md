# Source code — placeholder

Aucun code de pipeline n'est implémenté dans cette livraison (contrainte : ne pas commencer par coder le pipeline avant validation de la faisabilité et des décisions ouvertes).

Structure future proposée (adaptable à l'architecture D-03 retenue, sans nombre de jobs/mappers figé) :
- `ingestion/` : chargement HDFS, manifest de run ;
- `quality/` : profilage, harmonisation, règles qualité, quarantaine ;
- `features/` : features temporelles/trajet et **conversion Parquet → format d'échange** (D-13) ;
- `hadoop/` : transformations logiques de mapping, reducer(s) et orchestration (à structurer après décision D-03, par exemple `transforms/`, `jobs/`, `reducers/`) ;
- `mongodb/` : publication idempotente, requêtes ;
- `cache/` : cache-aside Redis (obligatoire en démonstration) ;
- `api/` : endpoints, validation ;
- `forecasting/` : séries, baseline, modèle candidat, évaluation ;
- `dashboard/` : UI (framework D-09 ouvert).

Voir `specs/001-core-analytics/tasks.md` pour les tâches d'implémentation.
