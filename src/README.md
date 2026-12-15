# Source code — placeholder

Aucun code de pipeline n'est implémenté dans cette livraison (contrainte : ne pas commencer par coder le pipeline avant validation de la faisabilité et des décisions ouvertes).

Structure future proposée :
- `ingestion/` : chargement HDFS, manifest de run ;
- `quality/` : harmonisation, règles qualité, quarantaine ;
- `features/` : features temporelles/trajet, format d'échange Streaming ;
- `hadoop/mappers/` : demand, performance, od ;
- `hadoop/reducers/` : réduction/agrégation ;
- `mongodb/` : publication idempotente, requêtes ;
- `cache/` : cache-aside Redis ;
- `api/` : endpoints, validation ;
- `forecasting/` : séries, baseline, modèle, évaluation ;
- `dashboard/` : UI (framework TBD).

Voir `specs/001-core-analytics/tasks.md` pour les tâches d'implémentation.
