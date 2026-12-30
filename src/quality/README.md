# `src/quality/` — socle de préparation/qualité par lots (Mission 005, étape B)

**Statut :** socle technique implémenté et testé sur fixtures + échantillon HDFS borné (Mission 005,
2026-12-28) puis **règles de production D-05/D-06/D-14 implémentées et exécutées sur les 48 722 602
lignes 2025 (Mission 009, 2026-12-29)** : `policy.py` (rejet minimal, flags, features temporelles
naïves NYC, speed, hash 128 bits candidat doublon) et `prepare_production.py` (lecture HDFS par
fichier, lots bornés, hash en 2 passes/buckets disque, publication temporaire puis renommage
HDFS staging/clean/quarantine, manifeste et réconciliation complète).

## Contenu

| Module | Rôle |
|---|---|
| `canonical.py` | Schéma `canonical_v1` (20 champs canoniques + 5 champs de provenance = 25 colonnes) et harmonisation variante C → canonique, sans filtrage ni décision de validité. `source_row_number` est l'index physique base 0 dans le fichier source. |
| `batches.py` | Lecture Parquet locale par lots bornés (`iter_local_parquet_batches`), téléchargement HDFS borné via `HdfsClient` (`downloaded_hdfs_parquet`, fichier supprimé après usage), écriture Parquet au fil de l'eau (`BoundedParquetWriter`). |
| `profile.py` | Profilage incrémental par lots : nulls, bornes min/max (numériques et timestamps), comptages zones 264/265. Les distributions détaillées et doublons exacts restent couverts par le profilage DuckDB complet du 2026-12-22 (`scripts/profile_data.py`). |
| `partition.py` | Mécanique de séparation valide/rejeté pilotée par des masques booléens fournis par l'appelant, réconciliation `raw_rows = valid_rows + rejected_rows`, motifs de rejet et flags. **Aucune règle par défaut** : la politique D-05/D-06/D-14 est fournie par `policy.py` (Mission 009). |
| `prepare_batches.py` | CLI d'échantillon borné : lecture → harmonisation → profilage → écriture locale optionnelle → mesures (temps, RSS, tailles) et JSON. En mode HDFS, `--max-rows` est obligatoire (garde contre un run de production). |
| `hdfs_layout.py` | Création idempotente (`hdfs dfs -mkdir -p`) et vérification des répertoires HDFS dérivés ADR-003 (`staging/`, `clean/`, `quarantine/`, `features/exchange/`, `aggregates/`). |
| `policy.py` | Politique de qualité de production D-05/D-06/D-14 : masques de rejet/flags explicites, seuils configurables (360 min, 100 mi, 100 mph, zones 1..265), features de trajet et temporelles, hash doublon déterministe, schémas clean/quarantine de production. |
| `prepare_production.py` | CLI de production par lots : téléchargement HDFS fichier par fichier, harmonisation, hash doublon borné (32 buckets disque), écriture staging/clean/quarantine, réconciliation et manifeste HDFS/local. |

## Garanties

- **Mémoire bornée** : un seul lot Arrow est matérialisé à la fois ; `batch_size` est un paramètre.
  Aucun chargement des 48 722 602 lignes en RAM. Le téléchargement HDFS porte sur un fichier
  Parquet compressé (56–74 MiB pour un mois 2025), supprimé ensuite.
- **Brut immuable** : `raw/` n'est jamais modifié ; le module n'écrit pas dans HDFS.
- **Pas de décision masquée** : l'harmonisation conserve les NULL, valeurs négatives, zones 264/265,
  timestamps manquants ou incohérents et ajoute seulement la provenance. La classification
  valide/rejeté exige des masques explicites issus d'une politique validée.
- **Réconciliation** : `raw_rows_read == staged_rows_written` vérifié par le CLI ; la réconciliation
  `raw_rows = valid_rows + rejected_rows` est vérifiée par `partition_batch` et ses tests fixtures.

## Commandes (environnement Python 3.12 du dépôt)

```bash
# Dépendances fixées par pyproject.toml (Python 3.12)
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"

# Tests unitaires sur fixtures
.venv/bin/python -m pytest -q

# Structure HDFS dérivée (idempotent)
.venv/bin/python -m src.quality.hdfs_layout

# Échantillon borné local (fixtures) avec sortie harmonisée locale
.venv/bin/python -m src.quality.prepare_batches \
  --input-dir /tmp/opencode/mission005_fixtures \
  --batch-size 5 --max-rows 8 \
  --output-dir /tmp/opencode/mission005_local_out

# Échantillon borné depuis HDFS (téléchargement fichier + lecture plafonnée ; pas de production)
.venv/bin/python -m src.quality.prepare_batches \
  --hdfs-path /data/nyc_mobility/raw/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.parquet \
  --batch-size 50000 --max-rows 100000
```

## Production exécutée (Mission 009)

`.venv/bin/python -m src.quality.prepare_production` lit les 12 Parquet HDFS et publie
staging/clean/quarantine ; le run réel `run_20261229T181713Z_m009_b` (Lab B, 2026-12-29) a donné
48 722 602 lus, 48 720 153 valides, 2 449 rejetés (2 235 dropoff<pickup + negative duration,
214 hors période), 13 710 295 valides flaggés, 1 groupe doublon (2 lignes flaggées sans
suppression), réconciliation complète, 813,1 s, pic RSS 247,6 MiB.

## Limites et suite

- Le profil est calibré sur Yellow Taxi 2025 (variante C) uniquement ; les variantes A/B restent
  hors périmètre (D-16).
- Le profilage par lots ne calcule ni quantiles ni distributions détaillées (voir profilage DuckDB).
- `trip_id` n'est pas ajouté (D-14 : provenance `source_file + source_row_number`, hash = flag).
- Le contrôle indépendant Python/PyArrow porte sur un échantillon borné ; les jobs analytiques C
  sont dans `jobs/analytics-mapreduce/` et la validation/publication dans `src/analytics/`.

Preuves : `reports/evidence/mission005_batch_quality_2026-12-28.txt` (+ 3 JSON de mesures) et
`reports/evidence/mission009_preparation_manifest.json` ; rapports :
`docs/reviews/mission005-batch-quality-report.md` et `docs/reviews/mission009-production-pipeline-report.md`.
