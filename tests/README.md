# Tests — placeholder

Aucun test de pipeline n'est encore implémenté. La stratégie complète est dans `docs/09-testing-and-validation-criteria.md`.

Structure future proposée :
- `tests/unit/` : transformations logiques, mappers/reducers, conversion Parquet→échange, prévision ;
- `tests/integration/` : HDFS/Hadoop Streaming, MongoDB, Redis (obligatoire en démonstration), API, Docker ;
- `tests/contract/` : vérification des contrats d'échange et de sortie ;
- `tests/e2e/` : parcours dashboard ;
- `tests/fixtures/` : petits jeux de données canoniques et cas limites (3 variantes de schéma, zones 264/265, durées nulles/négatives, etc.).
