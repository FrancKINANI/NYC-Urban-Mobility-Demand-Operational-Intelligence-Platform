# Tests — placeholder

Aucun test de pipeline n'est encore implémenté. La stratégie complète est dans `docs/09-testing-and-validation-criteria.md`.

Structure future proposée :
- `tests/unit/` : transformations logiques, mappers/reducers, conversion Parquet→échange, prévision, WordCount Java (comptage de mots) ;
- `tests/integration/` : HDFS/Hadoop Streaming, MongoDB, Redis (obligatoire en démonstration), API, Docker ;
- `tests/contract/` : vérification des contrats d'échange et de sortie ;
- `tests/e2e/` : parcours dashboard ;
- `tests/fixtures/` : petits jeux de données canoniques et cas limites (variante C active 2025 ; variantes A/B pour l'extension différée 2022–2024 ; zones 264/265 ; durées nulles/négatives ; corpus texte pour le job pilote WordCount Java).
