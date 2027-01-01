# Schémas de données, clés Redis et contrat API

Ce document définit les schémas et contrats **décidés** par D-06, D-07, D-08, D-09, D-10, D-11, D-12 (Mission 008-A, 2026-12-29). **État au 2026-12-31 (Missions 011–014) : les 6 collections D-08 sont créées/peuplées — `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows` (Mission 009) et `forecast_hourly_zone` (Mission 014, 6 288 documents, 3 index, publication idempotente/versionnée) ; API FastAPI en lecture seule implémentée et testée (`src/api/`, 8 endpoints GET dont `forecast`, erreurs structurées, D-12, pagination bornée), `explain("executionStats")` revalidé sur les requêtes réelles de l'API (`reports/evidence/mission011_mongodb_explain.json` + 3 requêtes forecast `reports/evidence/mission014/forecast-publication-manifest.json`) ; cache-aside Redis D-10 implémenté et testé (TTL 300 s, clés `dataset_version`+`run_id`, fallback MongoDB, entrées invalides récupérées, métriques/logs) et benchmark réel exécuté (`reports/evidence/mission012-redis-benchmark.json`, `docs/reviews/mission012-redis-cache-report.md`) ; dashboard React/TypeScript/Recharts 5 vues (Missions 013–014) et prévision D-11 (séries, baselines, modèle `seasonal_blend_v1`, évaluation sans fuite, publication, endpoint, vue Forecast) implémentés/testés (`docs/reviews/mission014-forecasting-report.md`).** Les schémas de documents et clés logiques sont alignés sur les contrats existants sans champ inventé. Le rôle de MongoDB comme source de vérité analytique, la publication idempotente/versionnée depuis HDFS et le comportement Redis/API (cache-aside, fallback si Redis indisponible) sont détaillés dans [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) §4.E–4.F et §9. **Redis est obligatoire pour la démonstration (exigence du professeur) et déployé via Docker** en cache volatile sans persistance (`redis:8.8`, `nyc-mobility-redis`) ; il n'est pas la source de vérité et le fonctionnement des requêtes n'en dépend pas (fallback MongoDB implémenté et testé). **Frameworks décidés (D-09)** : API **FastAPI**, dashboard **React/TypeScript + Recharts**, **Streamlit exclu**. **Sécurité locale décidée (D-15)** : MVP sans auth, API/frontend sur `127.0.0.1`, MongoDB/Redis non exposés, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin.

Schémas Archify associés :
- Modèle documentaire MongoDB : [SVG](../diagrams/mongodb-collections.svg) · source JSON versionnée [`diagrams/sources/mongodb-collections.candidate.json`](../diagrams/sources/mongodb-collections.candidate.json) · HTML interactif local dans `.archify/` (ignoré par Git)
- Séquence cache-aside Redis : [SVG](../diagrams/cache-aside-sequence.svg) · source JSON versionnée [`diagrams/sources/cache-aside-sequence.candidate.json`](../diagrams/sources/cache-aside-sequence.candidate.json) · HTML interactif local dans `.archify/` (ignoré par Git)

![Modèle documentaire MongoDB](../diagrams/mongodb-collections.svg)

![Séquence cache-aside Redis](../diagrams/cache-aside-sequence.svg)

## 1. Modèle MongoDB

### 1.1 Principes

- Une collection = un grain analytique clair.
- Chaque document analytique porte `run_id` et `dataset_version`.
- Les documents sont publiés par upsert idempotent sur une clé logique.
- Les champs temporels sont typés conceptuellement `datetime` dans les schémas et sérialisés en chaînes ISO 8601 en **heure locale sans offset** (ex. `2025-01-01T08:00:00`) accompagnées du champ `timezone` (`America/New_York`), de manière cohérente entre MongoDB et l'API. **D-06 (2026-12-29)** : timestamps naïfs conservés tels quels, buckets horaires en heure locale, les deux occurrences de l'heure répétée d'hiver (fall-back) sont **fusionnées dans le même bucket mural** ; limite documentée, aucune reconstruction d'instant UTC exact.
- Ne pas dupliquer les lignes brutes dans MongoDB sans besoin démontré.

### 1.2 Collections

#### `pipeline_runs`

```json
{
  "_id": "run_20261215_001",
  "run_id": "run_20261215_001",
  "dataset_version": "yellow_2025_v001",
  "started_at": "2026-12-15T10:00:00Z",
  "completed_at": "2026-12-15T10:42:00Z",
  "status": "SUCCEEDED",
  "code_version": "git:abcdef0",
  "config_hash": "sha256:...",
  "input_files": 12,
  "raw_rows": 48722602,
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
  "_id": "yellow_2025_v001|2025-01-01T08:00|161",
  "dataset_version": "yellow_2025_v001",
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
  "_id": "yellow_2025_v001|2025-01-01T08:00|161",
  "dataset_version": "yellow_2025_v001",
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

> **D-07 (2026-12-29)** : `median_duration_min` vaut **`null` dans le MVP** ; ne jamais publier de médiane approximative. Grain décidé : heure × zone de pickup. Les sommes et comptages sont publiés ; les moyennes se recalculent par `somme / comptage`, jamais par moyenne de moyennes.

#### `od_flows`

```json
{
  "_id": "yellow_2025_v001|day|2025-01-01|161|236",
  "dataset_version": "yellow_2025_v001",
  "run_id": "run_20261215_001",
  "period_start": "2025-01-01T00:00:00",
  "period_grain": "day",
  "pickup_location_id": 161,
  "dropoff_location_id": 236,
  "trip_count": 321
}
```

#### `forecast_hourly_zone`

Schéma publié en Mission 014 (modèle `seasonal_blend_v1`, `model_type="seasonal_profile_blend"`) :

```json
{
  "_id": "yellow_2025_v001|seasonal_blend_v1|2025-11-01T00:00|161",
  "dataset_version": "yellow_2025_v001",
  "run_id": "run_20261229T1842Z_m009_c",
  "model_version": "seasonal_blend_v1",
  "model_type": "seasonal_profile_blend",
  "forecast_origin": "2025-10-31T23:00:00",
  "forecast_timestamp": "2026-12-31T13:01:35Z",
  "horizon_hour": 1,
  "target_hour": "2025-11-01T00:00:00",
  "timezone": "America/New_York",
  "pickup_location_id": 161,
  "predicted_pickups": 118.429,
  "generated_at": "2026-12-31T13:01:35Z",
  "training_start": "2025-01-01T00:00:00",
  "training_end": "2025-08-31T23:00:00",
  "model_params": {
    "alpha_zone_hour": 1.0,
    "alpha_zone_hour_dow": 1.0,
    "weekly_lag_weight": 0.3,
    "lag_hours": 168
  }
}
```

- Clé logique : `(dataset_version, model_version, pickup_location_id, target_hour)` ; `_id = "{dataset_version}|{model_version}|{target_hour[:16]}|{pickup_location_id}"`.
- `forecast_origin` : dernière heure observée utilisée comme origine (ici `2025-10-31T23:00:00`) ; `forecast_timestamp` / `generated_at` : horodatage UTC `Z` de génération ; `horizon_hour` ∈ 1..24 ; `predicted_pickups` arrondi 3 décimales et ≥ 0 ; `training_start`/`training_end` = split d'entraînement (2025-01-01 → 2025-08-31).
- **Politique de publication** : `plan_publication` → `insert` si la clé logique est vide ; `noop` si le contenu métier (`CORE_FIELDS`) est identique malgré des horodatages neufs ; sinon `ForecastPublicationError` sauf `replace_existing=True` explicite. Vérification d'intégrité après écriture (total, par run, zones, heures, horizons, unicité, champs requis, prédictions valides, index unique). Publication réelle : `origin=2025-10-31T23:00:00`, cibles `2025-11-01T00:00..23:00` (prévision rétrospective hors échantillon 2025, **pas** une prévision 2026), 262 zones × 24 h = 6 288 documents ; réexécution `noop` (0 écrit). Preuve : `reports/evidence/mission014/forecast-publication-manifest.json`.

### 1.3 Index décidés (D-08 — créés en Mission 009 ; `explain` représentatif validé, à rejouer sur requêtes API réelles)

**D-08 (2026-12-29)** : collections et clés logiques alignées sur les contrats existants, sans inventer de champ ; index ciblés ci-dessous créés par `publish_mongodb.py` (Mission 009) et validés par `explain("executionStats")` sur 8 requêtes représentatives (toutes `IXSCAN`) ; **revalidation effectuée en Mission 011 (2026-12-30)** sur les requêtes réelles de l'API (`reports/evidence/mission011_mongodb_explain.json`, 9 requêtes : `IXSCAN`, `nReturned == totalKeysExamined == totalDocsExamined` sauf référence `zones` de 265 documents en `COLLSCAN` assumée) ; la collection `forecast_hourly_zone` et ses 3 index sont créés et validés en Mission 014 (`reports/evidence/mission014/forecast-publication-manifest.json`, `mongodb-forecast-verification.json`) : requêtes zone/jour (24 docs) et toutes zones (6 288 docs) en `IXSCAN`.

| Collection | Index ciblé | Usage |
|---|---|---|
| `demand_hourly_zone` | `{dataset_version: 1, pickup_location_id: 1, hour_start: 1}` unique | filtre zone + période |
| `demand_hourly_zone` | `{dataset_version: 1, hour_start: 1}` | agrégation toutes zones |
| `performance_hourly_zone` | `{dataset_version: 1, pickup_location_id: 1, hour_start: 1}` unique | filtre zone + période |
| `performance_hourly_zone` | `{dataset_version: 1, hour_start: 1}` | agrégation toutes zones |
| `od_flows` | `{dataset_version: 1, period_grain: 1, period_start: 1, pickup_location_id: 1, dropoff_location_id: 1}` unique | top flux / filtre OD |
| `forecast_hourly_zone` | `forecast_unique_logical_key` : `{dataset_version: 1, model_version: 1, pickup_location_id: 1, target_hour: 1}` unique | clé logique / prévisions par zone |
| `forecast_hourly_zone` | `forecast_query_by_run_target` : `{dataset_version: 1, run_id: 1, model_version: 1, target_hour: 1, pickup_location_id: 1}` | lecture API par run, modèle et cible |
| `forecast_hourly_zone` | `forecast_latest_model` : `{dataset_version: 1, run_id: 1, forecast_timestamp: -1, model_version: -1}` | résolution de la dernière version publiée |
| `pipeline_runs` | `{status: 1, started_at: -1}` | dernier run réussi |
| `zones` | `{borough: 1}` | filtre borough |

## 2. Clés Redis et politique de cache

### 2.1 Pattern de clé

**D-10 (2026-12-29)** : clé versionnée par le dataset, le **run actif**, l'endpoint et les paramètres normalisés :

```text
nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}
```

Exemples :

```text
nyc-mob:yellow_2025_v001:run_20261215_001:demand:from=2025-01-01:granularity=hour:to=2025-01-07:zone_id=161
nyc-mob:yellow_2025_v001:run_20261215_001:performance:from=2025-01-01:granularity=hour:to=2025-01-07:zone_id=161
nyc-mob:yellow_2025_v001:run_20261215_001:overview:borough=manhattan:from=2025-01-01:to=2025-01-31
nyc-mob:yellow_2025_v001:run_forecast_001:forecast:from=2025-02-01:model_version=model_v1:to=2025-02-07:zone_id=161
```

Règles de construction (identiques à `contracts/redis-cache.md`) : `endpoint` = segment final de l'URL (`overview`, `demand`, `performance`, `od-flows`, `forecast`, `zones`) ; granularité paramètre `granularity=hour|day` ; valeurs par défaut appliquées puis paramètres triés alphabétiquement ; chaînes en minuscules ; identifiants sans zéros superflus.

### 2.2 Valeur et métadonnées

Valeur JSON contenant la réponse API et des métadonnées :
```json
{
  "cached_at": "2026-12-15T11:00:00Z",
  "dataset_version": "yellow_2025_v001",
  "run_id": "run_20261215_001",
  "payload": {}
}
```

### 2.3 Règles

- **TTL :** **D-10 (2026-12-29)** : TTL initial **300 s**, configurable (`NYC_REDIS_CACHE_TTL_SECONDS`, défaut 300) ; appliqué à chaque `SET`. Benchmark réel exécuté en Mission 012.
- **Invalidation :** un nouveau `dataset_version` ou un nouveau `run_id` actif (clé incluant le `run_id`) produit de nouvelles clés ; les anciennes expirent par TTL ou peuvent être supprimées à la publication. Ne jamais servir une clé d'un autre dataset/run.
- **Isolation :** les paramètres sont normalisés (tri alphabétique, dates ISO, minuscules, IDs sans zéros superflus, valeurs par défaut appliquées avant clé, paramètres absents exclus) avant construction de la clé.
- **Fallback :** si Redis est indisponible (lecture ou écriture), l'API lit MongoDB et retourne `cached: false` sans faire échouer la requête ni exposer d'erreur Redis ; erreur MongoDB → 503 existant ; aucune mise en cache des 4xx/5xx. **Implémenté et testé (Mission 012).**
- **Métriques :** compteurs en mémoire par processus (`cache_hit`, `cache_miss`, `cache_error`, `cache_fallback`) et moyennes de latence lecture/écriture Redis et récupération MongoDB, sans labels à cardinalité élevée ; logs structurés avec source (`redis`, `mongodb` calculé, fallback MongoDB) sans URI/credentials/payload ; aucun endpoint d'administration ajouté. Benchmark avec l'API et des requêtes réelles : `reports/evidence/mission012-redis-benchmark.json` (condition résiduelle D-10 levée).
- **Distinction obligatoire :** Redis est requis pour la démonstration (exigence du professeur) mais non requis pour le fonctionnement ou la disponibilité des données ; `/health`, `/meta/runs` et `/zones` lisent directement MongoDB et le dashboard reste fonctionnel sans Redis.
- **Déploiement :** Redis est déployé dans Docker (`redis:8.8`, `nyc-mobility-redis`, cache volatile sans persistance AOF/RDB) ; image et conteneur vérifiés.
- **Sécurité (D-15) :** Redis non exposé publiquement ; mot de passe via variables d'environnement ; MVP local sans auth sur `127.0.0.1`.

### 2.4 Implémentation Mission 012 (vérifiée)

- **Couche dédiée** : `src/cache/keys.py` (`build_cache_key`, `normalize_cache_value`) et `src/cache/redis_cache.py` (`RedisCache`, `CacheReadResult`, `CacheMetrics`) ; client créé/fermé dans le `lifespan` FastAPI, injecté dans `AnalyticsService` (`_cache_or_compute`). Aucune logique Redis dans les routes ni dans les repositories MongoDB.
- **Endpoints cachés** : `overview`, `demand`, `performance`, `od-flows`. Non cachés : `/health`, `/api/v1/meta/runs`, `/api/v1/zones` (265 docs, `COLLSCAN` 0 ms mesuré, bénéfice cache non démontré).
- **Miss** : `GET` Redis → MongoDB → enveloppe Pydantic → `SET` JSON avec TTL → `meta.cached=false`. **Hit** : désérialisation/validation Pydantic → `meta.cached=true` → aucune requête analytique MongoDB. Le payload stocké conserve `meta.cached=false` ; `cached=true` est forcé à la réponse.
- **Entrée corrompue/invalide** (JSON illisible, métadonnées `dataset_version`/`run_id` divergentes, forme ou schéma Pydantic invalide) : supprimée, comptée `cache_error` + `cache_miss`, recalculée MongoDB et réécrite.
- **Redis indisponible** : statut `fallback`, `cache_error` + `cache_fallback`, pas de seconde tentative d'écriture dans la même requête ; réponse MongoDB `cached=false`. Redis rétabli : le cache se repeuple paresseusement (miss puis hit).
- **Cache désactivé** : `NYC_REDIS_URL=""` → aucun `GET`/`SET`, aucun compteur hit/miss/erreur, `/health` renvoie `redis="unavailable"`.
- **Configuration** : `NYC_REDIS_URL`, `NYC_REDIS_CACHE_TTL_SECONDS`, `NYC_REDIS_TIMEOUT_MS`, `NYC_REDIS_KEY_PREFIX` (voir `.env.example`). Préfixe isolé pour tests/benchmark ; nettoyage ciblé par `SCAN`+`DEL` du préfixe uniquement (jamais `FLUSHDB`/`FLUSHALL`).
- **Tests** : unitaires sans Redis/MongoDB (faux clients/dépôts), intégration Redis réel opt-in (`NYC_RUN_REDIS_INTEGRATION=1`) sur base MongoDB éphémère et préfixes uniques, intégration MongoDB/API existante adaptée sans masquer de régression. Détails et résultats dans `docs/reviews/mission012-redis-cache-report.md` et `tests/README.md`.

## 3. Contrat API (FastAPI, D-09)

**D-09 (2026-12-29)** : API **FastAPI**, dashboard **React/TypeScript + Recharts**, **Streamlit exclu**. **D-15** : MVP local sans auth, API/frontend liés à `127.0.0.1`, MongoDB/Redis non exposés, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop ou de commandes admin ; revoir avant tout déploiement partagé/public.

### 3.1 Enveloppe commune

```json
{
  "meta": {
    "dataset_version": "yellow_2025_v001",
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

| Méthode | Endpoint | Rôle | Cache / état Mission 012 |
|---|---|---|---|
| GET | `/health` | état API, MongoDB, Redis | Non ; implémenté (`redis: "ok"` ou `"unavailable"`) |
| GET | `/api/v1/meta/runs?limit=` | métadonnées des runs | Non ; implémenté |
| GET | `/api/v1/zones` | référentiel des zones | Non (265 docs, `COLLSCAN` 0 ms) ; implémenté (lecture directe MongoDB) |
| GET | `/api/v1/analytics/overview?from=&to=&borough=` | synthèse KPI période | **Oui** (cache-aside Redis, fallback MongoDB) ; implémenté |
| GET | `/api/v1/analytics/demand?from=&to=&zone_id=&borough=&granularity=hour\|day` | série de pickups observés | **Oui** (cache-aside Redis, fallback MongoDB) ; implémenté |
| GET | `/api/v1/analytics/performance?from=&to=&zone_id=&borough=&granularity=hour\|day` | durée/distance/vitesse | **Oui** (cache-aside Redis, fallback MongoDB) ; implémenté |
| GET | `/api/v1/analytics/od-flows?from=&to=&origin_zone_id=&dest_zone_id=&limit=&page=` | flux OD | **Oui** (cache-aside Redis, fallback MongoDB) ; implémenté paginé |
| GET | `/api/v1/analytics/forecast?from=&to=&zone_id=&model_version=` | prévisions horaires de pickups par zone (24 h) | **Oui** (cache-aside Redis, fallback MongoDB) ; implémenté Mission 014 : résolution dernière version publiée, 404 `FORECAST_NOT_FOUND`, avertissements 2025≠2026 + demande observée |

Guide de démarrage, exemples et architecture backend : [`../src/api/README.md`](../src/api/README.md).

### 3.3 Validation des paramètres (valeurs `TBD` résolues en Mission 011)

- `from`, `to` : dates ISO strictes `YYYY-MM-DD`, `from <= to`, période **inclusive** de **31 jours maximum** (valeur `TBD` résolue : 31 jours inclus, par ex. `2025-01-01`..`2025-01-31` ; au-delà → 400 `range_exceeds_max_days`). Bornes MongoDB : `[from T00:00:00, (to+1) T00:00:00)` en timestamp naïf `America/New_York` (D-06).
- `zone_id`, `origin_zone_id`, `dest_zone_id` : entier dans 1..265 ; format invalide ou hors plage → 400 ; identifiant au format valide absent du référentiel → 404 `ZONE_NOT_FOUND`.
- `granularity` : liste blanche `hour`, `day`, défaut `hour` ; sinon 400. `day` agrège les documents horaires par préfixe de date locale (`day_start = YYYY-MM-DD`) avec sommes/counts.
- `limit` (résolu) : `meta/runs` **1..100** (défaut 20) ; `od-flows` **1..500** (défaut 100) ; `page` **1..100** (défaut 1) ; hors bornes → 400. Tri OD déterministe `(period_start, pickup_location_id, dropoff_location_id)`.
- `borough` : liste blanche issue du référentiel, normalisée en minuscules (`manhattan`, `staten island`, `ewr`, `unknown`, `n/a`, etc.) ; comparaison insensible à la casse et aux espaces ; hors référentiel → 400 ; filtre résolu en `location_id` via `zones`.
- Réponses d'erreur : JSON structuré `{error: {code, message, details}}` ; codes 400 `INVALID_PARAMETER` (validation), 404 `ZONE_NOT_FOUND` / `NO_ACTIVE_RUN` / `NOT_FOUND` (ressource ou route inexistante) / `FORECAST_NOT_FOUND` (aucune prévision publiée pour le dataset/run ou le `model_version` demandé, `details.reason` = `NO_PUBLISHED_FORECAST` ou `model_version`), 405 `METHOD_NOT_ALLOWED` (écriture HTTP), 503 `MONGODB_UNAVAILABLE` (backend MongoDB indisponible) ou `FORECAST_UNAVAILABLE` (service de prévision non configuré), 500 `INTERNAL_ERROR` générique sans trace ni credentials. Une indisponibilité de Redis seule ne produit pas 503 (fallback MongoDB, `cached=false`) — **implémenté et testé en Mission 012**.
- `forecast` (Mission 014) : `from`/`to` mêmes règles (dates ISO, `from <= to`, max 31 jours) ; `zone_id` optionnel 1..265 (404 `ZONE_NOT_FOUND` si absent du référentiel) ; `model_version` optionnel, regex `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}` (400 si invalide) ; sans `model_version`, résolution de la dernière version publiée pour `(dataset_version, run_id)` ; période sans cible → `200 data: []` ; `meta.warnings` contient toujours l'avertissement historique 2025≠2026 et l'avertissement demande observée ; `filters` = `{from, to, model_version[, zone_id]}` avec `model_version` résolu.
- Aucun paramètre n'est interpolé directement dans une requête sans validation/typage.
- Run actif : dernier `pipeline_runs` `status="SUCCEEDED"` pour `NYC_DATASET_VERSION` (tri `started_at` décroissant) ; toutes les lectures analytiques filtrent `dataset_version` **et** `run_id` ; absence de run → 404 `NO_ACTIVE_RUN` documenté dans `details.dataset_version`.

### 3.4 Règle de variation périodique (D-12)

- **D-12 (2026-12-29)** : la période de référence est la **période précédente de même durée**.
- Si la référence est nulle, la variation vaut `null` (aucune division par zéro, aucun pourcentage inventé).
- Si le volume de référence est **< 20 pickups**, masquer le pourcentage de variation et **conserver les valeurs absolues** ; le seuil 20 est la règle initiale d'affichage (configurable).
- La règle s'applique dans l'API et le dashboard ; **implémentée et testée côté API (Mission 011)** : période de référence = `duration = to - from + 1` jours, `reference_to = from - 1 jour`, `reference_from = reference_to - (duration - 1) jours` ; comparaison exposée dans `data[0].comparison` de `overview` avec `current_pickups`, `previous_pickups`, `variation_pct`, `variation_pct_masked`, `mask_reason` (`REFERENCE_ZERO` ou `REFERENCE_BELOW_THRESHOLD_20`). La comparaison porte sur les pickups (seul KPI périodique existant) ; les autres KPI portent sur la période courante. Reste à afficher dans le dashboard (mission ultérieure).

### 3.5 Exemple de réponse demand

```json
{
  "meta": {
    "dataset_version": "yellow_2025_v001",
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

## 4. Modèle de prévision (contrat de données, D-11 — implémenté en Mission 014)

- Grain : `target_hour` × `pickup_location_id` ; **horizon 24 h** (prévision horaire des pickups par zone, D-11).
- Cible : `predicted_pickups` (float >= 0).
- **Analyse préalable** : construire et inspecter les séries, mesurer trous et saisonnalités.
- **Baselines comparées** : baseline naïve (même heure le jour précédent, t-24 h) et baseline saisonnière (même heure la semaine précédente, t-168 h).
- Séparation temporelle chronologique stricte : train < validation < test ; aucune séparation aléatoire ; aucune donnée future dans les features (anti-leakage).
- **Modèle complexe retenu seulement s'il est justifié** par l'évaluation par rapport aux baselines (D-11).
- Les prévisions publiées portent `model_version`, `run_id`, `dataset_version`, et la période d'entraînement dans les métadonnées du run.
- Les limites d'interprétation sont exposées dans l'API/dashboard : prévision de pickups observés, pas de demande totale.
- **Sémantique des cellules horaires absentes (R-022, Mission 014.2) :** une heure sans document dans `demand_hourly_zone` est **non observée** (cellule `NaN` dans les séries), jamais interprétée comme une demande égale à 0. L'API `demand` omet les heures non observées (aucun `pickup_count=0` inventé) ; l'API `forecast` expose des **prédictions** pour toutes les cellules cibles (`predicted_pickups`, séparé des observations) ; la vue Forecast joint la demande observée et laisse `observed=null` / « Aucune observation » pour une heure absente (`connectNulls=false`), affiche `observedHours`/`missingObservedHours` et n'assimile jamais un `null` à zéro. La source publiée ne contenant aucune cellule observée à 0 pickup (minimum 1 ; 36,33 % de cellules cibles non observées), l'incertitude entre « zéro réel » et « donnée manquante » est une limite structurelle **acceptée** (R-022 `ACCEPTED`).
- **Implémentation Mission 014** : `src/forecasting/series.py` (grille murale `America/New_York`, DST, heure absente = `NaN` jamais zéro), `evaluation.py` (splits train 2025-01→2025-08 / validation 2025-09→2025-10 / test 2025-11→2025-12, lags t-24 h et t-168 h, masque commun, métriques MAE/RMSE, profil saisonnier hiérarchique zone×heure×jour, blend lag hebdomadaire, sélection d'hyperparamètres sur validation, contrôles anti-leakage), `publish.py` (documents, planification, index, vérification, `explain`), `run_forecast.py` (CLI). Modèle retenu `seasonal_blend_v1` (`seasonal_profile_blend`, poids lag hebdomadaire 0,3, lissages 1,0) : validation MAE 7,925703 vs baseline t-168 h 9,837008 et t-24 h 13,520315 ; test MAE 11,021532 vs 12,986692 et 12,973309 ; `leakage_checks.all_passed=true` ; zones faible volume documentées ; prévision publiée **rétrospective 2025** (origine 2025-10-31T23:00, cibles 2025-11-01), **aucune prévision 2026**. Preuves : `reports/evidence/mission014/` (`phase-a-audit.json`, `forecast-evaluation.json`, `forecast-publication-manifest.json`, `forecast-api-sample.json`, `mongodb-forecast-verification.json`, `real-backend-verification.json`).
