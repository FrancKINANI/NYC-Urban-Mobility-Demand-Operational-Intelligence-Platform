# Contrats MongoDB

Voir les schémas détaillés, exemples JSON et index ciblés dans `docs/06-data-schemas-and-api.md`. Ce fichier résume les obligations contractuelles. **D-08 (2026-12-29)** : les six collections ci-dessous sont retenues ; clés/index alignés sur les contrats et le versionnement existants, sans inventer de champs ; les index ciblés ont été créés et validés par 8 `explain("executionStats")` en `IXSCAN` en Mission 009 ; revalidation sur 9 requêtes API réelles en Mission 011 ; collection `forecast_hourly_zone` et ses 3 index créés/publiés/validés (`explain` IXSCAN) en Mission 014 (6 288 documents, prévision rétrospective 2025).

## Collections retenues (D-08) et clés logiques

| Collection | Clé logique d'idempotence | Champs obligatoires |
|---|---|---|
| `pipeline_runs` | `run_id` | `run_id`, `dataset_version`, `status`, `started_at`, comptages |
| `zones` | `location_id` | `location_id`, `borough`, `zone`, `service_zone` |
| `demand_hourly_zone` | `(dataset_version, hour_start, pickup_location_id)` | `run_id`, `dataset_version`, `hour_start`, `pickup_location_id`, `pickup_count` |
| `performance_hourly_zone` | `(dataset_version, hour_start, pickup_location_id)` | `run_id`, `dataset_version`, `hour_start`, `pickup_location_id`, `trip_count`, `sum_duration_min`, `mean_duration_min`, `sum_distance_mi`, `mean_distance_mi`, `speed_valid_count`, `sum_speed_mph`, `mean_speed_mph`, `flagged_count` |
| `od_flows` | `(dataset_version, period_grain, period_start, pickup_location_id, dropoff_location_id)` | `run_id`, `dataset_version`, `period_grain`, `period_start`, `pickup_location_id`, `dropoff_location_id`, `trip_count` |
| `forecast_hourly_zone` | `(dataset_version, model_version, pickup_location_id, target_hour)` (index unique `forecast_unique_logical_key`) | `run_id`, `dataset_version`, `model_version`, `model_type`, `forecast_origin`, `forecast_timestamp`, `horizon_hour` (1..24), `target_hour`, `timezone`, `pickup_location_id`, `predicted_pickups`, `generated_at`, `training_start`, `training_end`, `model_params` |

## Règles

- Chaque document analytique porte `run_id` et `dataset_version` ; les enregistrements source peuvent porter `schema_version`.
- Publication par upsert idempotent sur la clé logique ; un re-run du même run/version ne crée pas de doublon.
- **Versionnement des résultats** : un nouveau `dataset_version` ou `model_version` ne doit pas écraser silencieusement une version publiée ; la version active est identifiable et exposée par l'API/dashboard.
- **D-07** : `median_duration_min = null` dans le MVP ; les champs `sum_*`/`*_count` publiés permettent de recalculer les moyennes (`sum/count`, jamais moyenne de moyennes).
- **D-08** : index ciblés alignés sur les requêtes contractuelles, créés et validés en Mission 009 par 8 `explain("executionStats")` en `IXSCAN` (revalidation sur requêtes API réelles à faire) ; ne pas ajouter de champ hors contrats existants.
- **D-15** : MongoDB non exposé (loopback/réseau interne), MVP local sans authentification ; revoir avant déploiement partagé/public.
- `predicted_pickups >= 0` (arrondi 3 décimales) ; les prévisions portent `model_version` et `model_type` ; clé logique unique `forecast_unique_logical_key` ; index de lecture `forecast_query_by_run_target` et `forecast_latest_model` (Mission 014).
- **Politique de publication `forecast_hourly_zone` (Mission 014)** : `insert` si la clé logique est vide ; `noop` si le contenu métier est identique (horodatages neufs ignorés) ; sinon refus (`ForecastPublicationError`) sauf remplacement explicite `replace_existing=True`. Contrôle d'intégrité après écriture (total, run, zones, heures, horizons, unicité, champs requis, prédictions valides, index unique). Prévision publiée : origine `2025-10-31T23:00:00`, horizon 24 h, cibles `2025-11-01T00:00..23:00`, 262 zones × 24 h = 6 288 docs, `model_version=seasonal_blend_v1`, `model_type=seasonal_profile_blend`, `run_id=run_20261229T1842Z_m009_c` — **prévision rétrospective 2025, aucune prévision 2026**.
- Les types/noms de champs doivent rester cohérents avec `data-model.md` et l'API.
- Requêtes attendues (à couvrir par les index et `explain`) : overview par période/borough, séries demande/performance par zone et période, top flux OD, prévisions par zone/modèle, métadonnées du dernier run réussi.
