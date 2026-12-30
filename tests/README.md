# Tests — état actuel

**État au 2026-12-30 (Mission 010)** : **80 tests unitaires** exécutés avec succès (`.venv/bin/python -m pytest -q` → `80 passed`), sur fixtures déterministes (`tests/fixtures/build_fixtures.py`, 12 lignes variante C, 2 row groups 7+5, anomalies contrôlées) et fichiers Parquet temporaires. Dont 39 tests paramétrés ajoutés en clôture Mission 010 pour la validation des identifiants et chemins HDFS (S-09).

| Fichier | Nb | Couverture |
|---|---:|---|
| `tests/unit/test_quality_batches.py` | 6 | bornes/offsets des lots, `batch_size` invalide, writer borné, mauvais schéma refusé, nettoyage du téléchargement HDFS (faux client, succès et erreur) |
| `tests/unit/test_quality_canonical.py` | 3 | schéma staging 25 colonnes (20 canoniques + 5 provenance), harmonisation sans perte/anomalies préservées, schéma non variante C refusé |
| `tests/unit/test_quality_cli_and_layout.py` | 5 | CLI échantillon borné avec sortie Parquet/JSON, CLI répertoire fixtures, `--max-rows` obligatoire en HDFS, layout HDFS idempotent, refus d'un chemin non répertoire |
| `tests/unit/test_quality_partition.py` | 3 | réconciliation 12 = 10 + 2 avec masques **synthétiques** `TEST_ONLY_*`, motifs multiples, flags comptés sur lignes valides, partition unique, erreur de réconciliation, masques invalides refusés |
| `tests/unit/test_quality_profile.py` | 1 | profilage lot par lot (2 lots) identique au profilage en un lot ; nulls, bornes, zones 264/265 |
| `tests/unit/test_quality_production_policy.py` | 8 | règles D-05/D-06/D-14 (`src/quality/policy.py`), hash doublon, features, schéma clean, et régressions Mission 010 : refus d'écrasement `--local-output` sans `--overwrite-local-output`, rejet mois inconnu/doublon, échec précoce non masqué (`output_root` non lié) |
| `tests/unit/test_analytics_validation.py` | 7 | validation/réconciliation des sorties Job A/Job B, échantillon indépendant, et régressions Mission 010 : rejet distance/durée non finie (NaN), comptage OD non partitionné sans double comptage |
| `tests/unit/test_publish_mongodb.py` | 8 | publication MongoDB idempotente/versionnée, index, rédaction URI dans les manifestes, échec structuré sur manifeste invalide |
| `tests/unit/test_hdfs_utils.py` | 39 | validation des composants et chemins (S-09, Mission 010) : `validate_run_id`, `validate_dataset_version`, `validate_hdfs_path` — valeurs sûres acceptées ; `..`, chemins relatifs, `/./`, `//`, espaces, métacaractères, longueurs excessives et types non texte rejetés |

**Limites (état réel, non masquées) :**

- les codes `TEST_ONLY_*` des tests de partition ne sont pas des règles D-05 ;
- aucun test d'intégration HDFS automatisé (les transferts réels sont exécutés manuellement et prouvés dans `reports/evidence/`) ;
- aucun test d'orchestration `run_analytics.py` avec faux YARN/WebHDFS ;
- aucun test JUnit pour les classes Java (`jobs/analytics-mapreduce`, `poc/`) ;
- aucun test API/dashboard/Redis applicatif/prévision (non implémentés) ;
- `tests/integration/`, `tests/contract/`, `tests/e2e/` n'existent pas encore.

**CI** (`.github/workflows/ci.yml`) : `compileall`, `pytest -q`, `bash -n` des entrypoints, `docker compose config` dev + Lab B, compilation Maven Java (JDK 17) des trois modules. Le workflow n'a pas encore été observé sur GitHub Actions après sa réécriture Mission 010 (preuve locale uniquement).

Structure cible :
- `tests/unit/` : transformations, règles qualité, validation analytique, publication, prévision, WordCount Java ;
- `tests/integration/` : HDFS, MongoDB, Redis (obligatoire en démonstration), API, Docker ;
- `tests/contract/` : contrats d'échange et de sortie ;
- `tests/e2e/` : parcours dashboard ;
- `tests/fixtures/` : jeux canoniques et cas limites (variante C active 2025 ; variantes A/B différées ; zones 264/265 ; durées nulles/négatives ; corpus WordCount).
