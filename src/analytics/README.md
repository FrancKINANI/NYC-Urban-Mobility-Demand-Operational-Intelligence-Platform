# `src/analytics/` et `jobs/analytics-mapreduce/` — orchestration, validation et publication (Mission 009)

**Statut :** implémenté, testé (unitaires + fixtures) et exécuté sur Yellow Taxi 2025 dans le Lab B
le 2026-12-29 (`run_20261229T1842Z_m009_c`). Rapport : `docs/reviews/mission009-production-pipeline-report.md`.

## Contenu

| Élément | Rôle |
|---|---|
| `jobs/analytics-mapreduce/` | Jobs Java 17 MapReduce natifs Parquet (`parquet-hadoop 1.15.2`, `ParquetInputFormat` + projection) : `JobA` Demande+Performance (clé heure×zone pickup, sorties JSONL `demand_hourly_zone` et `performance_hourly_zone`) et `JobB` OD (clé jour×origine×destination, sortie `od_flows`). Combiner additif, moyennes calculées en reducer (`sum/count`), `median_duration_min=null` (D-07). |
| `run_analytics.py` | Orchestration YARN : préflight mémoire Mission 007 (avec réévaluation documentée si BORDERLINE), copie du jar, soumission Job A puis Job B (répertoires HDFS neufs, refus d'écrasement), collecte des compteurs et ressources observées, validation/contrôle indépendant, manifeste local + HDFS. |
| `validate_outputs.py` | Validation en flux des JSONL (schéma, types, clés strictement croissantes par partition, invariants) et réconciliation complète contre le manifeste B ; contrôle indépendant Python/PyArrow sur échantillon borné de `clean/`. Tolérances flottantes documentées (`sum 1e-6 abs + 1e-9 rel`, `mean 2e-6 abs + 1e-9 rel`, sorties Java à 6 décimales). |
| `publish_mongodb.py` | Publication MongoDB refusée si un manifeste est non `SUCCEEDED` ou non réconcilié : création des index D-08, chargement `zones` (265), stream des JSONL HDFS, upserts idempotents sur `_id` logique, comptages vérifiés par collection/version, `pipeline_runs` `RUNNING`→`SUCCEEDED`. Refuse un autre `run_id` pour un `dataset_version` déjà publié sauf option explicite. |

## Commandes (Lab B, variables HDFS par défaut Lab B)

```bash
# Compiler le jar avec Maven + JDK 17 (absent du PATH hôte ; utiliser un JDK/Maven 17
# ou une image de build). Le jar exécuté est jobs/analytics-mapreduce/target/nyc-mobility-analytics-mapreduce.jar
# (SHA-256 a5c0a864…).
mvn -q -f jobs/analytics-mapreduce/pom.xml -DskipTests package

# Soumettre Job A + Job B, valider et réconcilier (sortie HDFS neuve)
NYC_WEBHDFS_URL=http://127.0.0.1:19870/webhdfs/v1 \
.venv/bin/python -m src.analytics.run_analytics \
  --run-id run_20261229T1842Z_m009_c \
  --prep-manifest reports/evidence/mission009_preparation_manifest.json \
  --jar jobs/analytics-mapreduce/target/nyc-mobility-analytics-mapreduce.jar \
  --clean-local-root /tmp/opencode/m009_clean_local \
  --sample-months 2025-01 \
  --sample-od-days 2025-01-01,2025-01-15,2025-01-31 \
  --manifest-local-out /tmp/opencode/m009_analytics_manifest.json

# Publier dans MongoDB (après validation réussie)
.venv/bin/python -m src.analytics.publish_mongodb \
  --analytics-manifest /tmp/opencode/m009_analytics_manifest.json \
  --prep-manifest /tmp/opencode/m009_prep_manifest.json \
  --mongo-db nyc_mobility \
  --manifest-local-out /tmp/opencode/m009_mongodb_publication_manifest.json
```

## Limites

- Hôte physique unique et topologie Lab B logique (1 master + 2 workers, RF=2 non HA).
- La validation en flux vérifie toutes les lignes des sorties ; le recalcul indépendant Python/PyArrow
  est limité à un échantillon borné (mois 2025-01 et 3 jours OD).
- `median_duration_min=null` (D-07) n'est pas calculée.
- La publication MongoDB est un premier flux batch contrôlé ; l'API, le cache Redis, le dashboard,
  la prévision et `explain("executionStats")` sur requêtes API restent à implémenter.
