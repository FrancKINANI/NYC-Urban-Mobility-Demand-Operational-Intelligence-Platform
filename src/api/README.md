# API analytique FastAPI — Mission 011

API **en lecture seule** sur les agrégats MongoDB existants (`nyc_mobility`). Elle ne lance aucun job Hadoop, n'écrit pas dans MongoDB, n'utilise pas Redis et n'implémente pas la prévision. Redis (cache-aside D-10, fallback inclus), la prévision et le dashboard relèvent des missions suivantes ; `meta.cached` vaut donc toujours `false` et `GET /api/v1/analytics/forecast` renvoie une erreur JSON 404 `NOT_FOUND`.

## 1. Démarrage local

Prérequis : Python 3.12, dépendances installées dans `.venv` (`fastapi==0.170.7`, `pydantic==2.14.4`, `uvicorn==0.58.0`, `pymongo==4.18.3`, `httpx==0.29.0` en dev), et MongoDB accessible sur `127.0.0.1:27017` (conteneur `nyc-mobility-mongodb`).

```bash
cp .env.example .env  # optionnel : valeurs par défaut identiques
set -a; . ./.env; set +a
.venv/bin/python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

- Écoute par défaut sur **`127.0.0.1:8000`** uniquement (D-15) ; ne pas exposer sur `0.0.0.0` dans le MVP.
- Documentation interactive locale : `http://127.0.0.1:8000/docs` (OpenAPI).
- Variables lues dans l'environnement (`src/core/config.py`, exemple dans `.env.example`) : `NYC_MONGODB_URI`, `NYC_MONGODB_DB`, `NYC_DATASET_VERSION` (défaut `yellow_2025_v001`), `NYC_MONGODB_TIMEOUT_MS` (défaut 3000), `NYC_API_HOST`, `NYC_API_PORT`, `NYC_API_CORS_ORIGINS` (origines séparées par des virgules ; défaut `http://127.0.0.1:5173,http://localhost:5173`). Aucun secret n'est versionné.

```bash
curl -s http://127.0.0.1:8000/health
curl -s 'http://127.0.0.1:8000/api/v1/analytics/overview?from=2025-01-01&to=2025-01-07'
```

## 2. Endpoints (tous `GET`)

| Endpoint | Paramètres | Notes |
|---|---|---|
| `/health` | — | `200 {"status":"ok","mongodb":"ok","redis":"not_implemented"}` ; `503 MONGODB_UNAVAILABLE` si MongoDB est injoignable |
| `/api/v1/meta/runs` | `limit` (1..100, défaut 20) | Runs triés par `started_at` décroissant, projection sans `stage_metrics` ni `_id` ; ne requiert pas de run actif |
| `/api/v1/zones` | — | 265 zones triées par `location_id` |
| `/api/v1/analytics/overview` | `from`, `to`, `borough` | KPI de la période + comparaison D-12 sur les pickups |
| `/api/v1/analytics/demand` | `from`, `to`, `zone_id`, `borough`, `granularity` (`hour`\|`day`, défaut `hour`) | `pickup_count` par heure×zone ou agrégé par jour×zone |
| `/api/v1/analytics/performance` | `from`, `to`, `zone_id`, `borough`, `granularity` (`hour`\|`day`, défaut `hour`) | Sommes, comptages et moyennes recalculées depuis les sommes/counts ; `median_duration_min` toujours `null` |
| `/api/v1/analytics/od-flows` | `from`, `to`, `origin_zone_id`, `dest_zone_id`, `limit` (1..500, défaut 100), `page` (1..100, défaut 1) | Tri déterministe `(period_start, pickup_location_id, dropoff_location_id)` ; pagination dans `meta.pagination` |
| `/api/v1/analytics/forecast` | — | **Non implémenté** (Mission ultérieure, D-11) : toute requête renvoie `404 NOT_FOUND` |

### Validation et conventions

- `from`/`to` : dates strictes `YYYY-MM-DD`, `from <= to`, période **inclusive** de **31 jours maximum** (`from=2025-01-01&to=2025-01-31` accepté, `to=2025-02-01` refusé en 400).
- `zone_id`, `origin_zone_id`, `dest_zone_id` : entier **1..265** ; hors plage ou non entier → 400 ; entier valide absent du référentiel `zones` → 404 `ZONE_NOT_FOUND`. Si `zone_id` et `borough` sont fournis, l'intersection est appliquée (aucune donnée si la zone n'appartient pas au borough).
- `borough` : normalisé en minuscules et comparé sans casse au référentiel (`Manhattan`, `Brooklyn`, `Queens`, `Bronx`, `Staten Island`, `EWR`, `Unknown`, `N/A`) ; valeur hors référentiel → 400. Le filtre est résolu en liste de `location_id` via `zones`.
- `granularity` : `hour` ou `day` ; toute autre valeur → 400.
- `limit`/`page` : bornes ci-dessus ; hors bornes → 400.
- Filtrage Mongo : `dataset_version` **et** `run_id` du run actif, plus bornes temporelles naïves `[from T00:00:00, (to+1) T00:00:00)` (timestamps naïfs `America/New_York`, D-06).

### Run actif et provenance

Le run actif est le document `pipeline_runs` le plus récent (`started_at` décroissant) avec `status="SUCCEEDED"` et `dataset_version=NYC_DATASET_VERSION`. Les lectures analytiques filtrent strictement ce couple `(dataset_version, run_id)` ; aucun mélange inter-runs. Sans run valide, les endpoints analytiques renvoient `404 NO_ACTIVE_RUN` avec `details.dataset_version`. `meta` expose `dataset_version`, `run_id`, `generated_at`, `cached=false`, `timezone=America/New_York`, `data_period`, `warnings` (avertissement « demande observée ») et `pagination` (OD uniquement).

### Règle D-12 (overview)

- Période de référence : période précédente de **même durée en jours**, immédiatement antérieure (`from_ref = to_ref - (duration - 1)`).
- Référence nulle (`previous_pickups == 0`) : `variation_pct = null`, `variation_pct_masked = false`, `mask_reason = "REFERENCE_ZERO"`.
- Référence `< 20` pickups : `variation_pct = null`, `variation_pct_masked = true`, `mask_reason = "REFERENCE_BELOW_THRESHOLD_20"`, valeurs absolues `current_pickups`/`previous_pickups` conservées.
- Sinon : `(current - previous) / previous * 100`, arrondi à 2 décimales.
- La comparaison porte sur les pickups totaux de la période (seul indicateur comparable à la demande existante) ; les autres KPI portent sur la période courante. Aucune donnée n'est inventée : période sans document → totaux 0 et moyennes/variations `null`.

### Format des réponses et erreurs

Enveloppe commune : `{"meta": {...}, "filters": {...}, "data": [...]}` (métadonnées de run dans `meta`, filtres normalisés dans `filters`). Pour `overview`, `data` contient un seul objet. Pour `meta/runs` et `zones`, `meta.dataset_version`/`meta.run_id` valent `null` (pas de provenance analytique) et `meta/data_period` est `null`.

Erreurs JSON structurées, sans trace ni URI/credentials :

```json
{"error": {"code": "INVALID_PARAMETER", "message": "...", "details": {}}}
```

Codes : `400 INVALID_PARAMETER` (paramètres/validation), `404 ZONE_NOT_FOUND`, `404 NO_ACTIVE_RUN`, `404 NOT_FOUND` (route ou ressource), `405 METHOD_NOT_ALLOWED` (toute écriture HTTP), `503 MONGODB_UNAVAILABLE` (MongoDB injoignable/timeout), `500 INTERNAL_ERROR` (message générique).

## 3. Architecture backend

| Module | Responsabilité |
|---|---|
| `src/core/config.py` | `Settings` depuis l'environnement (loopback, dataset, CORS, timeout) |
| `src/core/db.py` | `MongoConnection` (client PyMongo, timeout) et `execute_mongo` (traduction `PyMongoError` → 503) |
| `src/core/errors.py` | `AppError` et charge JSON `{error:{code,message,details}}` |
| `src/repositories/` | Accès lecture seule : projections explicites, filtres `dataset_version`+`run_id`, agrégats `$match`/`$group`, pagination OD |
| `src/services/validation.py` | Validation des paramètres, bornage, normalisation borough, période précédente, règle D-12 |
| `src/services/catalog_service.py` | Enveloppe `meta/runs` et `zones` |
| `src/services/analytics_service.py` | Run actif, filtres de zone/borough, overview/demand/performance/OD, recalcul des moyennes |
| `src/schemas/api.py` | Modèles Pydantic de réponse/erreur |
| `src/api/routes.py`, `dependencies.py`, `app.py` | Routes GET, injection des services, CORS restreint, gestionnaires d'erreurs, cycle de vie MongoDB |

Principes : aucune écriture MongoDB/HDFS, aucune commande admin/Hadoop, aucune dépendance Redis dans le code, requêtes toujours bornées (période maximale, pagination), expressions Mongo construites uniquement à partir de valeurs typées/validées (pas d'interpolation de chaîne utilisateur dans un opérateur).

## 4. Tests

```bash
# Unitaires (sans MongoDB) + tous les tests (intégration ignorée par défaut)
.venv/bin/python -m pytest -q

# Intégration MongoDB/API sur base éphémère `nyc_mobility_it_<uuid>` (jamais la base réelle)
NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest -q \
  tests/integration/test_mongodb_api_integration.py -m integration
```

Le test d'intégration crée sa propre base isolée, la peuple, vérifie index/explain, isolation inter-runs, absence de run, données manquantes, contrats et erreurs HTTP, puis supprime uniquement cette base `nyc_mobility_it_*`. La base analytique `nyc_mobility` n'est ni lue ni modifiée par les tests. Les tests d'intégration HDFS existants (`NYC_RUN_INTEGRATION=1`) restent indépendants.
