# Schémas de données, clés Redis et contrat API

Ce document définit les schémas cibles **proposés**. Les index, la TTL Redis et les frameworks API/dashboard restent à valider (D-08, D-10, D-09). Redis est un cache optionnel : le fonctionnement des requêtes ne doit pas en dépendre.

Schémas Archify associés :
- Modèle documentaire MongoDB : [SVG](../diagrams/mongodb-collections.svg) · HTML interactif local dans `.archify/` (ignoré par Git) · source JSON locale dans `.archify/`
- Séquence cache-aside Redis : [SVG](../diagrams/cache-aside-sequence.svg) · HTML interactif local dans `.archify/` (ignoré par Git) · source JSON locale dans `.archify/`

![Modèle documentaire MongoDB](../diagrams/mongodb-collections.svg)

![Séquence cache-aside Redis](../diagrams/cache-aside-sequence.svg)

## 1. Modèle MongoDB

### 1.1 Principes

- Une collection = un grain analytique clair.
- Chaque document analytique porte `run_id` et `dataset_version`.
- Les documents sont publiés par upsert idempotent sur une clé logique.
- Les dates sont stockées de manière cohérente (ISO 8601 ou BSON Date) avec le fuseau documenté (D-06).
- Ne pas dupliquer les lignes brutes dans MongoDB sans besoin démontré.

### 1.2 Collections

#### `pipeline_runs`

```json
{
  "_id": "run_20261215_001",
  "run_id": "run_20261215_001",
  "dataset_version": "yellow_2022_2025_v001",
  "started_at": "2026-12-15T10:00:00Z",
  "completed_at": "2026-12-15T10:42:00Z",
  "status": "SUCCEEDED",
  "code_version": "git:abcdef0",
  "config_hash": "sha256:...",
  "input_files": 48,
  "raw_rows": 167858646,
  "valid_rows": null,
  "flagged_rows": null,
  "rejected_rows": null,
  "stage_metrics": {},
  "notes": "Valeurs finales à produire par le pipeline"
}
```

#### `zones`

```json
{
  "_id": 1,
  "location_id": 1,
  "borough": "EWR",
  "zone": "Newark Airport",
  "service_zone": "EWR"
}
```

#### `demand_hourly_zone`

```json
{
  "_id": "yellow_2022_2025_v001|2025-01-01T08:00|161",
  "dataset_version": "yellow_2022_2025_v001",
  "run_id": "run_20261215_001",
  "hour_start": "2025-01-01T08:00:00",
  "timezone": "America/New_York",
  "pickup_location_id": 161,
  "borough": "Manhattan",
  "pickup_count": 1234
}
```

#### `performance_hourly_zone`

```json
{
  "_id": "yellow_2022_2025_v001|2025-01-01T08:00|161",
  "dataset_version": "yellow_2022_2025_v001",
  "run_id": "run_20261215_001",
  "hour_start": "2025-01-01T08:00:00",
  "timezone": "America/New_York",
  "pickup_location_id": 161,
  "borough": "Manhattan",
  "trip_count": 1200,
  "sum_duration_min": 18000.0,
  "mean_duration_min": 15.0,
  "median_duration_min": null,
  "sum_distance_mi": 3600.0,
  "mean_distance_mi": 3.0,
  "speed_valid_count": 1150,
  "sum_speed_mph": 13800.0,
  "mean_speed_mph": 12.0,
  "flagged_count": 12
}
```

> `median_duration_min` est `null` tant que le calcul exact n'est pas retenu/implémenté (D-07). Ne pas publier une médiane approximative sans l'indiquer explicitement.

#### `od_flows`

```json
{
  "_id": "yellow_2022_2025_v001|day|2025-01-01|161|236",
  "dataset_version": "yellow_2022_2025_v001",
  "run_id": "run_20261215_001",
  "period_start": "2025-01-01T00:00:00",
  "period_grain": "day",
  "pickup_location_id": 161,
  "dropoff_location_id": 236,
  "trip_count": 321
}
```

#### `forecast_hourly_zone`

```json
{
  "_id": "yellow_2022_2025_v001|model_v1|2025-02-01T08:00|161",
  "dataset_version": "yellow_2022_2025_v001",
  "run_id": "run_forecast_001",
  "model_version": "model_v1",
  "target_hour": "2025-02-01T08:00:00",
  "timezone": "America/New_York",
  "pickup_location_id": 161,
  "predicted_pickups": 1180.5
}
```

### 1.3 Index proposés (à valider par `explain`)

| Collection | Index candidat | Usage |
|---|---|---|
| `demand_hourly_zone` | `{dataset_version: 1, pickup_location_id: 1, hour_start: 1}` unique | filtre zone + période |
| `demand_hourly_zone` | `{dataset_version: 1, hour_start: 1}` | agrégation toutes zones |
| `performance_hourly_zone` | `{dataset_version: 1, pickup_location_id: 1, hour_start: 1}` unique | filtre zone + période |
| `performance_hourly_zone` | `{dataset_version: 1, hour_start: 1}` | agrégation toutes zones |
| `od_flows` | `{dataset_version: 1, period_grain: 1, period_start: 1, pickup_location_id: 1, dropoff_location_id: 1}` unique | top flux / filtre OD |
| `forecast_hourly_zone` | `{dataset_version: 1, model_version: 1, pickup_location_id: 1, target_hour: 1}` unique | prévisions par zone |
| `pipeline_runs` | `{status: 1, started_at: -1}` | dernier run réussi |
| `zones` | `{borough: 1}` | filtre borough |

## 2. Clés Redis et politique de cache

### 2.1 Pattern de clé

```text
nyc-mob:{dataset_version}:{endpoint}:{paramètres_normalisés}
```

Exemples :

```text
nyc-mob:yellow_2022_2025_v001:demand:hourly:zone=161:from=2025-01-01:to=2025-01-07
nyc-mob:yellow_2022_2025_v001:performance:zone=161:from=2025-01-01:to=2025-01-07
nyc-mob:yellow_2022_2025_v001:overview:from=2025-01-01:to=2025-01-31:borough=Manhattan
nyc-mob:yellow_2022_2025_v001:forecast:model=model_v1:zone=161:from=2025-02-01:to=2025-02-07
```

### 2.2 Valeur et métadonnées

Valeur JSON contenant la réponse API et des métadonnées :
```json
{
  "cached_at": "2026-12-15T11:00:00Z",
  "dataset_version": "yellow_2022_2025_v001",
  "run_id": "run_20261215_001",
  "payload": {}
}
```

### 2.3 Règles

- **TTL :** configurable ; valeur de départ proposée à évaluer (ex. 300 s) mais **non décidée** (D-10).
- **Invalidation :** un nouveau `dataset_version` produit de nouvelles clés ; les anciennes expirent par TTL ou sont supprimées explicitement lors de la publication (à choisir).
- **Isolation :** les paramètres sont normalisés (tri, format de dates, minuscules) avant construction de la clé.
- **Fallback :** si Redis est indisponible, l'API lit MongoDB et retourne `cached: false` ; ne pas faire échouer la requête.
- **Métriques :** exposer/mesurer `cache_hit`, `cache_miss`, latence cache vs MongoDB, taux d'erreur Redis.
- **Non-indispensabilité :** les endpoints simples ou peu sollicités lisent directement MongoDB ; le dashboard reste fonctionnel sans Redis.
- **Disponibilité :** aucune image Redis locale n'a été trouvée le 2026-12-15 ; l'usage et l'environnement Redis restent à confirmer (D-10).
- **Sécurité :** Redis non exposé publiquement ; mot de passe via variables d'environnement si déployé.

## 3. Contrat API proposé

### 3.1 Enveloppe commune

```json
{
  "meta": {
    "dataset_version": "yellow_2022_2025_v001",
    "run_id": "run_20261215_001",
    "generated_at": "2026-12-15T11:00:05Z",
    "cached": true,
    "timezone": "America/New_York",
    "data_period": {"from": "2025-01-01", "to": "2025-01-31"},
    "warnings": [
      "Les volumes représentent les courses enregistrées (demande observée), pas la demande non satisfaite."
    ]
  },
  "filters": {},
  "data": []
}
```

### 3.2 Endpoints

| Méthode | Endpoint | Rôle | Cache |
|---|---|---|---|
| GET | `/health` | état API, MongoDB, Redis | Non |
| GET | `/api/v1/meta/runs?limit=` | métadonnées des runs | Non |
| GET | `/api/v1/zones` | référentiel des zones | Oui possible |
| GET | `/api/v1/analytics/overview?from=&to=&borough=` | synthèse KPI période | Oui |
| GET | `/api/v1/analytics/demand?from=&to=&zone_id=&borough=&granularity=hour\|day` | série de pickups observés | Oui |
| GET | `/api/v1/analytics/performance?from=&to=&zone_id=&borough=&granularity=hour\|day` | durée/distance/vitesse | Oui |
| GET | `/api/v1/analytics/od-flows?from=&to=&origin_zone_id=&dest_zone_id=&limit=` | flux OD | Oui |
| GET | `/api/v1/analytics/forecast?from=&to=&zone_id=&model_version=` | prévisions de pickups | Oui |

### 3.3 Validation des paramètres

- `from`, `to` : dates ISO valides, `from <= to`, plage maximale bornée (valeur `TBD`).
- `zone_id`, `origin_zone_id`, `dest_zone_id` : entier dans 1..265 ; les zones inconnues retournent 404 ou une erreur de validation.
- `granularity` : liste blanche `hour`, `day` (selon implémentation) ; sinon 400.
- `limit` : entier borné (ex. 1..1000) ; sinon 400.
- `borough` : liste blanche issue du référentiel, normalisée.
- Réponses d'erreur : JSON structuré `{error: {code, message, details}}` ; codes 400, 404, 503.
- Aucun paramètre n'est interpolé directement dans une requête sans validation/typage.

### 3.4 Exemple de réponse demand

```json
{
  "meta": {
    "dataset_version": "yellow_2022_2025_v001",
    "run_id": "run_20261215_001",
    "generated_at": "2026-12-15T11:00:05Z",
    "cached": false,
    "timezone": "America/New_York",
    "data_period": {"from": "2025-01-01", "to": "2025-01-07"},
    "warnings": ["Demande observée uniquement."]
  },
  "filters": {"zone_id": 161, "granularity": "hour"},
  "data": [
    {"hour_start": "2025-01-01T08:00:00", "pickup_location_id": 161, "pickup_count": 1234}
  ]
}
```

## 4. Modèle de prévision (contrat de données)

- Grain : `target_hour` × `pickup_location_id`.
- Cible : `predicted_pickups` (float >= 0).
- Séparation temporelle stricte : train < validation < test ; aucune donnée future dans les features.
- Baseline naïve évaluée avant le modèle candidat (D-11).
- Les prévisions publiées portent `model_version`, `run_id`, `dataset_version`, et la période d'entraînement dans les métadonnées du run.
- Les limites d'interprétation sont exposées dans l'API/dashboard : prévision de pickups observés, pas de demande totale.
