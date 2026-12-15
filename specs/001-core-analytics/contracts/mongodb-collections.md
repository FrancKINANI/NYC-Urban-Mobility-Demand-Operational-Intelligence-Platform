# Contrats MongoDB

Voir les schémas détaillés, exemples JSON et index candidats dans `docs/06-data-schemas-and-api.md`. Ce fichier résume les obligations contractuelles.

## Collections et clés logiques

| Collection | Clé logique d'idempotence | Champs obligatoires |
|---|---|---|
| `pipeline_runs` | `run_id` | `run_id`, `dataset_version`, `status`, `started_at`, comptages |
| `zones` | `location_id` | `location_id`, `borough`, `zone`, `service_zone` |
| `demand_hourly_zone` | `(dataset_version, hour_start, pickup_location_id)` | `run_id`, `dataset_version`, `hour_start`, `pickup_location_id`, `pickup_count` |
| `performance_hourly_zone` | `(dataset_version, hour_start, pickup_location_id)` | `run_id`, `dataset_version`, `hour_start`, `pickup_location_id`, `trip_count`, `sum_duration_min`, `mean_duration_min`, `sum_distance_mi`, `mean_distance_mi`, `speed_valid_count`, `sum_speed_mph`, `mean_speed_mph`, `flagged_count` |
| `od_flows` | `(dataset_version, period_grain, period_start, pickup_location_id, dropoff_location_id)` | `run_id`, `dataset_version`, `period_grain`, `period_start`, `pickup_location_id`, `dropoff_location_id`, `trip_count` |
| `forecast_hourly_zone` | `(dataset_version, model_version, target_hour, pickup_location_id)` | `run_id`, `dataset_version`, `model_version`, `target_hour`, `pickup_location_id`, `predicted_pickups` |

## Règles

- Chaque document analytique porte `run_id` et `dataset_version` ; les enregistrements source peuvent porter `schema_version`.
- Publication par upsert idempotent sur la clé logique ; un re-run du même run/version ne crée pas de doublon.
- **Versionnement des résultats** : un nouveau `dataset_version` ou `model_version` ne doit pas écraser silencieusement une version publiée ; la version active est identifiable et exposée par l'API/dashboard.
- `median_duration_min` est nullable et ne doit être renseignée que si une méthode exacte est implémentée (D-07).
- Les index candidats sont à valider par `explain` (D-08).
- `predicted_pickups >= 0` ; les prévisions portent `model_version`.
- Les types/noms de champs doivent rester cohérents avec `data-model.md` et l'API.
- Requêtes attendues (à couvrir par les index et `explain`) : overview par période/borough, séries demande/performance par zone et période, top flux OD, prévisions par zone/modèle, métadonnées du dernier run réussi.
