# Tests — état actuel

**Implémenté (Mission 005, 2026-12-28)** : **18 tests unitaires** du socle B (`tests/unit/test_quality_*.py`), exécutés avec succès (`.venv/bin/python -m pytest -q` → `18 passed`), sur des fixtures déterministes (`tests/fixtures/build_fixtures.py`, 12 lignes variante C, 2 row groups 7+5, anomalies contrôlées).

| Fichier | Nb | Couverture |
|---|---:|---|
| `tests/unit/test_quality_batches.py` | 6 | bornes/offsets des lots, `batch_size` invalide, writer borné, mauvais schéma refusé, nettoyage du téléchargement HDFS (faux client, succès et erreur) |
| `tests/unit/test_quality_canonical.py` | 3 | schéma staging 25 colonnes (20 canoniques + 5 provenance), harmonisation sans perte/anomalies préservées, schéma non variante C refusé |
| `tests/unit/test_quality_cli_and_layout.py` | 5 | CLI échantillon borné avec sortie Parquet/JSON, CLI répertoire fixtures, `--max-rows` obligatoire en HDFS, layout HDFS idempotent, refus d'un chemin non répertoire |
| `tests/unit/test_quality_partition.py` | 3 | réconciliation 12 = 10 + 2 avec masques **synthétiques** `TEST_ONLY_*`, motifs multiples, flags comptés sur lignes valides, partition unique, erreur de réconciliation, masques invalides refusés |
| `tests/unit/test_quality_profile.py` | 1 | profilage lot par lot (2 lots) identique au profilage en un lot ; nulls, bornes, zones 264/265 |

**Limites :** les codes `TEST_ONLY_*` des tests de partition ne sont pas des règles D-05 ; aucun test d'intégration HDFS automatisé du téléchargement réel (exécution manuelle unique sur 100 000 lignes, voir preuves Mission 005) ; aucun test de règles qualité de production, de contrat C, MongoDB, Redis, API ou dashboard. La stratégie complète est dans `docs/09-testing-and-validation-criteria.md`.

Structure future :
- `tests/unit/` : transformations logiques, mappers/reducers, conversion Parquet→échange, prévision, WordCount Java (comptage de mots) ; **socle B partiellement fait (Mission 005)** ;
- `tests/integration/` : HDFS/Hadoop Streaming, MongoDB, Redis (obligatoire en démonstration), API, Docker ;
- `tests/contract/` : vérification des contrats d'échange et de sortie ;
- `tests/e2e/` : parcours dashboard ;
- `tests/fixtures/` : petits jeux de données canoniques et cas limites (variante C active 2025 ; variantes A/B pour l'extension différée 2022–2024 ; zones 264/265 ; durées nulles/négatives ; corpus texte pour le job pilote WordCount Java) — **fixture variante C 12 lignes faite (Mission 005)**.
