# `src/quality/` — socle de préparation/qualité par lots (Mission 005, étape B)

**Statut :** socle technique implémenté et testé sur fixtures + échantillon HDFS borné (Mission 005,
2026-12-28). **Aucun traitement B de production** n'a été lancé : les règles D-05 (seuils/flags),
D-06 (fuseau/DST) et D-14 (déduplication/`trip_id`) restent ouvertes. Aucune règle métier n'est
codée en dur dans ce paquet.

## Contenu

| Module | Rôle |
|---|---|
| `canonical.py` | Schéma `canonical_v1` (20 champs canoniques + 5 champs de provenance = 25 colonnes) et harmonisation variante C → canonique, sans filtrage ni décision de validité. `source_row_number` est l'index physique base 0 dans le fichier source. |
| `batches.py` | Lecture Parquet locale par lots bornés (`iter_local_parquet_batches`), téléchargement HDFS borné via `HdfsClient` (`downloaded_hdfs_parquet`, fichier supprimé après usage), écriture Parquet au fil de l'eau (`BoundedParquetWriter`). |
| `profile.py` | Profilage incrémental par lots : nulls, bornes min/max (numériques et timestamps), comptages zones 264/265. Les distributions détaillées et doublons exacts restent couverts par le profilage DuckDB complet du 2026-12-22 (`scripts/profile_data.py`). |
| `partition.py` | Mécanique de séparation valide/rejeté pilotée par des masques booléens fournis par l'appelant, réconciliation `raw_rows = valid_rows + rejected_rows`, motifs de rejet et flags. **Aucune règle par défaut** : la politique D-05/D-06/D-14 validée devra fournir les masques. |
| `prepare_batches.py` | CLI d'échantillon borné : lecture → harmonisation → profilage → écriture locale optionnelle → mesures (temps, RSS, tailles) et JSON. En mode HDFS, `--max-rows` est obligatoire (garde contre un run de production). |
| `hdfs_layout.py` | Création idempotente (`hdfs dfs -mkdir -p`) et vérification des répertoires HDFS dérivés ADR-003 (`staging/`, `clean/`, `quarantine/`, `features/exchange/`, `aggregates/`). |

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

## Limites et suite

- Aucun writer HDFS pour `staging/`, `clean/` ou `quarantine/` n'est encore implémenté : l'écriture
  locale sert uniquement à valider le mécanisme et mesurer les tailles/temps sur échantillon.
- Le profilage par lots ne calcule ni quantiles ni doublons exacts (voir profilage DuckDB existant).
- La classification de production (`clean/`/`quarantine/` HDFS), les features (D-06) et `trip_id`
  (D-14) attendent la validation des décisions D-05/D-06/D-14 et l'exécution de production B.
- Aucun job analytique (C) tant que D-03/D-13 ne sont pas tranchées.

Preuves : `reports/evidence/mission005_batch_quality_2026-12-28.txt` (+ 3 JSON de mesures), rapport :
`docs/reviews/mission005-batch-quality-report.md`.
