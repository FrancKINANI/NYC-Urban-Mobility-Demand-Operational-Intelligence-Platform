# API analytique FastAPI — Missions 011–014

API **en lecture seule** sur les agrégats MongoDB existants (`nyc_mobility`), avec **cache-aside Redis** (D-10, Mission 012) : TTL 300 s configurable, clés déterministes isolées par `dataset_version` et `run_id`, fallback MongoDB si Redis est indisponible ou qu'une entrée est invalide. Elle ne lance aucun job Hadoop et n'écrit pas dans MongoDB. Depuis la **Mission 014**, elle expose aussi la prévision horaire 24 h par zone (`GET /api/v1/analytics/forecast`), lue depuis la collection publiée `forecast_hourly_zone` (prévision **rétrospective 2025**, aucune prévision 2026) et mise en cache Redis.

## 1. Démarrage local

Prérequis : Python 3.12, dépendances installées dans `.venv` (`fastapi==0.170.7`, `pydantic==2.14.4`, `uvicorn==0.58.0`, `pymongo==4.18.3`, `redis==5.2.1`, `httpx==0.29.0` en dev), et MongoDB accessible sur `127.0.0.1:27017` (conteneur `nyc-mobility-mongodb`). Redis local (`nyc-mobility-redis`, `127.0.0.1:6379`) est **recommandé pour le cache** mais **non critique** : s'il est absent ou indisponible, l'API répond via MongoDB avec `meta.cached=false` ; `NYC_REDIS_URL=""` désactive explicitement le cache.

```bash
cp .env.example .env  # optionnel : valeurs par défaut identiques
set -a; . ./.env; set +a
.venv/bin/python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

- Écoute par défaut sur **`127.0.0.1:8000`** uniquement (D-15) ; ne pas exposer sur `0.0.0.0` dans le MVP.
- Documentation interactive locale : `http://127.0.0.1:8000/docs` (OpenAPI).
- Variables lues dans l'environnement (`src/core/config.py`, exemple dans `.env.example`) : `NYC_MONGODB_URI`, `NYC_MONGODB_DB`, `NYC_DATASET_VERSION` (défaut `yellow_2025_v001`), `NYC_MONGODB_TIMEOUT_MS` (défaut 3000), `NYC_REDIS_URL` (défaut `redis://127.0.0.1:6379/0` ; vide = cache désactivé), `NYC_REDIS_CACHE_TTL_SECONDS` (défaut 300), `NYC_REDIS_TIMEOUT_MS` (défaut 500), `NYC_REDIS_KEY_PREFIX` (défaut `nyc-mob`), `NYC_API_HOST`, `NYC_API_PORT`, `NYC_API_CORS_ORIGINS` (origines séparées par des virgules ; défaut `http://127.0.0.1:5173,http://localhost:5173`). Aucun secret n'est versionné.

```bash
curl -s http://127.0.0.1:8000/health
curl -s 'http://127.0.0.1:8000/api/v1/analytics/overview?from=2025-01-01&to=2025-01-07'
```

## 2. Endpoints (tous `GET`)

| Endpoint | Paramètres | Notes |
|---|---|---|
| `/health` | — | `200 {"status":"ok","mongodb":"ok","redis":"ok"\|"unavailable"}` ; Redis non critique (`unavailable` si désactivé/injoignable) ; `503 MONGODB_UNAVAILABLE` si MongoDB est injoignable |
| `/api/v1/meta/runs` | `limit` (1..100, défaut 20) | Runs triés par `started_at` décroissant, projection sans `stage_metrics` ni `_id` ; ne requiert pas de run actif ; **non caché** |
| `/api/v1/zones` | — | 265 zones triées par `location_id` ; **non caché** (265 docs, `COLLSCAN` 0 ms mesuré) |
| `/api/v1/analytics/overview` | `from`, `to`, `borough` | KPI de la période + comparaison D-12 sur les pickups ; **caché** |
| `/api/v1/analytics/demand` | `from`, `to`, `zone_id`, `borough`, `granularity` (`hour`\|`day`, défaut `hour`) | `pickup_count` par heure×zone ou agrégé par jour×zone ; **caché** |
| `/api/v1/analytics/performance` | `from`, `to`, `zone_id`, `borough`, `granularity` (`hour`\|`day`, défaut `hour`) | Sommes, comptages et moyennes recalculées depuis les sommes/counts ; `median_duration_min` toujours `null` ; **caché** |
| `/api/v1/analytics/od-flows` | `from`, `to`, `origin_zone_id`, `dest_zone_id`, `limit` (1..500, défaut 100), `page` (1..100, défaut 1) | Tri déterministe `(period_start, pickup_location_id, dropoff_location_id)` ; pagination dans `meta.pagination` ; **caché** |
| `/api/v1/analytics/forecast` | `from`, `to`, `zone_id` (optionnel), `model_version` (optionnel) | Prévisions horaires 24 h par zone lues dans `forecast_hourly_zone` ; sans `model_version`, résout la dernière version publiée pour `(dataset_version, run_id)` ; 404 `FORECAST_NOT_FOUND` (`details.reason` = `NO_PUBLISHED_FORECAST` ou version demandée) ; période sans cible → `200 data: []` ; `meta.warnings` = avertissement historique 2025≠2026 + demande observée ; **caché** |

### Validation et conventions

- `from`/`to` : dates strictes `YYYY-MM-DD`, `from <= to`, période **inclusive** de **31 jours maximum** (`from=2025-01-01&to=2025-01-31` accepté, `to=2025-02-01` refusé en 400).
- `zone_id`, `origin_zone_id`, `dest_zone_id` : entier **1..265** ; hors plage ou non entier → 400 ; entier valide absent du référentiel `zones` → 404 `ZONE_NOT_FOUND`. Si `zone_id` et `borough` sont fournis, l'intersection est appliquée (aucune donnée si la zone n'appartient pas au borough).
- `borough` : normalisé en minuscules et comparé sans casse au référentiel (`Manhattan`, `Brooklyn`, `Queens`, `Bronx`, `Staten Island`, `EWR`, `Unknown`, `N/A`) ; valeur hors référentiel → 400. Le filtre est résolu en liste de `location_id` via `zones`.
- `granularity` : `hour` ou `day` ; toute autre valeur → 400.
- `limit`/`page` : bornes ci-dessus ; hors bornes → 400.
- `forecast` : `from`/`to` mêmes règles (ISO strict, `from <= to`, max 31 jours) ; `zone_id` optionnel 1..265 (404 `ZONE_NOT_FOUND` si absent du référentiel) ; `model_version` optionnel, regex `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}` (400 si invalide) ; `filters` = `{from, to, model_version[, zone_id]}` avec `model_version` résolu ; lignes exposées : `target_hour`, `pickup_location_id`, `predicted_pickups`, `horizon_hour`, `forecast_origin`, `forecast_timestamp`, `model_version`, `model_type`, `dataset_version`, `run_id`, `generated_at`.
- Filtrage Mongo : `dataset_version` **et** `run_id` du run actif, plus bornes temporelles naïves `[from T00:00:00, (to+1) T00:00:00)` (timestamps naïfs `America/New_York`, D-06).

### Run actif et provenance

Le run actif est le document `pipeline_runs` le plus récent (`started_at` décroissant) avec `status="SUCCEEDED"` et `dataset_version=NYC_DATASET_VERSION`. Les lectures analytiques filtrent strictement ce couple `(dataset_version, run_id)` ; aucun mélange inter-runs. Sans run valide, les endpoints analytiques renvoient `404 NO_ACTIVE_RUN` avec `details.dataset_version`. `meta` expose `dataset_version`, `run_id`, `generated_at`, `cached` (`true` uniquement sur un hit Redis, `false` sur un miss/fallback/cache désactivé), `timezone=America/New_York`, `data_period`, `warnings` (avertissement « demande observée ») et `pagination` (OD uniquement).

### Cache Redis (D-10, Mission 012)

- **Périmètre caché** : `overview`, `demand`, `performance`, `od-flows`, `forecast` (Mission 014). `/health`, `/api/v1/meta/runs` et `/api/v1/zones` ne sont pas cachés.
- **Clé** : `{NYC_REDIS_KEY_PREFIX}:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` (défaut `nyc-mob:...`). Les valeurs par défaut de l'API sont appliquées avant construction (`granularity=hour`, `limit=100`, `page=1`), les paramètres sont triés alphabétiquement, les chaînes passées en minuscules et encodées sans espace, les identifiants numériques débarrassés des zéros superflus ; les paramètres absents/nuls ne figurent pas dans la clé. Un nouvel `run_id` ou un autre `dataset_version` produit un espace de clés distinct (aucune invalidation complexe ; expiration naturelle par TTL).
- **Valeur** : JSON `{"cached_at", "dataset_version", "run_id", "payload"}`. Le payload stocké conserve `meta.cached=false` ; sur un hit, l'API force `meta.cached=true` après désérialisation/validation Pydantic. Une entrée corrompue ou de forme invalide est supprimée, comptée en erreur/miss, puis recalculée depuis MongoDB et réécrite.
- **TTL** : `NYC_REDIS_CACHE_TTL_SECONDS` (300 s par défaut), appliqué à chaque `SET`.
- **Panne Redis** : toute exception `GET`/`SET`/`DELETE` est absorbée ; la requête lit MongoDB et renvoie `meta.cached=false` sans erreur 5xx ni détail Redis. Après un échec de `GET`, l'écriture cache est sautée pour cette requête. MongoDB indisponible conserve le `503 MONGODB_UNAVAILABLE` existant. Les erreurs de validation/404/5xx ne sont jamais mises en cache.
- **Désactivation** : `NYC_REDIS_URL=""` (ou une URL invalide) désactive le cache sans erreur ; `/health` rapporte alors `redis="unavailable"`. Redis n'est jamais requis pour la disponibilité des données.
- **Observabilité** : compteurs en mémoire du processus (`cache_hit`, `cache_miss`, `cache_error`, `cache_fallback`, moyennes de latence lecture/écriture Redis et MongoDB) via `CacheMetrics` ; logs structurés `cache_hit`/`cache_miss`/`cache_fallback`/`cache_error` avec `endpoint`, `source` (`redis`, `mongodb` calculé ou fallback) et `error_type` uniquement — jamais d'URI, de credentials ni de payload analytique. Aucun endpoint d'administration n'est ajouté (D-15).
- **Benchmark** : voir `reports/evidence/mission012-redis-benchmark.json` et `docs/reviews/mission012-redis-cache-report.md` (résultats réels, sans simulation).

### Prévision (D-11, Mission 014)

- **Source** : collection `forecast_hourly_zone` publiée par `src/forecasting/run_forecast.py` (modèle `seasonal_blend_v1`, `model_type=seasonal_profile_blend`), filtrée par `dataset_version`, `run_id` actif, `model_version`, `target_hour` dans `[from T00:00:00, (to+1) T00:00:00)` et éventuellement `pickup_location_id` ; tri déterministe `(target_hour, pickup_location_id, horizon_hour)`.
- **Provenance** : chaque ligne porte `model_version`, `model_type`, `forecast_origin` (dernière heure observée utilisée, ex. `2025-10-31T23:00:00`), `forecast_timestamp`, `horizon_hour` (1..24), `dataset_version`, `run_id`, `generated_at` ; `meta` conserve le run actif et les avertissements.
- **Avertissements obligatoires** : `meta.warnings` contient toujours « Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026. » et l'avertissement « demande observée ».
- **Limites** : la prévision publiée est **rétrospective** (origine `2025-10-31T23:00:00`, cibles `2025-11-01T00:00..23:00`, 262 zones × 24 h = 6 288 docs) ; aucune prévision 2026 n'est produite ni servie ; les zones à faible volume sont documentées dans `docs/reviews/mission014-forecasting-report.md`.
- **Erreurs** : aucune prévision publiée → `404 FORECAST_NOT_FOUND` (`details.reason=NO_PUBLISHED_FORECAST`) ; `model_version` inexistant → `404 FORECAST_NOT_FOUND` ; dépôt forecast non injecté → `503 FORECAST_UNAVAILABLE` ; validation → `400 INVALID_PARAMETER`.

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
| `src/core/config.py` | `Settings` depuis l'environnement (loopback, dataset, CORS, timeouts MongoDB/Redis, TTL, préfixe de clés) |
| `src/core/db.py` | `MongoConnection` (client PyMongo, timeout) et `execute_mongo` (traduction `PyMongoError` → 503) |
| `src/core/errors.py` | `AppError` et charge JSON `{error:{code,message,details}}` |
| `src/cache/keys.py` | Normalisation et construction déterministe des clés (`build_cache_key`, `normalize_cache_value`) |
| `src/cache/redis_cache.py` | Client Redis isolé (cycle de vie, timeouts, sérialisation JSON, lecture/écriture/suppression, statut `hit`/`miss`/`fallback`/`invalid`, `CacheMetrics`) — aucune logique Redis dans les routes ni les repositories |
| `src/repositories/` | Accès MongoDB **lecture seule** : projections explicites, filtres `dataset_version`+`run_id`, agrégats `$match`/`$group`, pagination OD, `forecast_repository.py` (lecture `forecast_hourly_zone`, résolution dernière `model_version`, vérification d'existence) ; indépendants de Redis |
| `src/services/validation.py` | Validation des paramètres, bornage, normalisation borough, période précédente, règle D-12 |
| `src/services/catalog_service.py` | Enveloppe `meta/runs` et `zones` (non cachés) |
| `src/services/analytics_service.py` | Run actif, filtres de zone/borough, overview/demand/performance/OD/forecast, recalcul des moyennes, orchestration cache-aside (`_cache_or_compute`) |
| `src/forecasting/` | Pipeline batch de prévision (hors requête HTTP) : `series.py` (grille DST, `NaN` jamais zéro), `evaluation.py` (splits, baselines, modèle, métriques, anti-leakage), `publish.py` (documents, index, publication idempotente/versionnée, vérification, `explain`), `run_forecast.py` (CLI audit/évaluation/publication) |
| `src/schemas/api.py` | Modèles Pydantic de réponse/erreur |
| `src/api/routes.py`, `dependencies.py`, `app.py` | Routes GET, injection des services et du cache, CORS restreint, gestionnaires d'erreurs, cycle de vie MongoDB + Redis (`lifespan`) |

Principes : aucune écriture MongoDB/HDFS, aucune commande admin/Hadoop, logique Redis confinée à `src/cache/` et injectée dans `AnalyticsService`, requêtes toujours bornées (période maximale, pagination), expressions Mongo construites uniquement à partir de valeurs typées/validées (pas d'interpolation de chaîne utilisateur dans un opérateur).

## 4. Tests

```bash
# Unitaires (sans MongoDB ni Redis : faux clients/dépôts ou URI injoignable) + tous les tests
.venv/bin/python -m pytest -q

# Intégration MongoDB/API sur base éphémère `nyc_mobility_it_<uuid>` (jamais la base réelle)
NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest -q \
  tests/integration/test_mongodb_api_integration.py -m integration

# Intégration Redis réel + MongoDB éphémère + API (préfixe Redis unique, cleanup ciblé)
NYC_RUN_REDIS_INTEGRATION=1 .venv/bin/python -m pytest -q \
  tests/integration/test_redis_cache_integration.py -m integration

# Intégration forecast (publication idempotente/versionnement, API 24 h, explain)
NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest -q \
  tests/integration/test_forecast_integration.py -m integration
```

Le test d'intégration MongoDB crée sa propre base isolée, la peuple, vérifie index/explain, isolation inter-runs, absence de run, données manquantes, contrats et erreurs HTTP, puis supprime uniquement cette base `nyc_mobility_it_*`. Il utilise un préfixe Redis unique et supprime uniquement ses clés (`SCAN`+`DEL`), jamais `FLUSHDB`/`FLUSHALL`. Le test d'intégration Redis crée une base éphémère `nyc_mobility_it_redis_*` et un préfixe Redis unique par test, couvre miss/hit, paramètres différents, autre run/dataset, TTL réel, corruption/récupération, fallback puis rétablissement. La base analytique `nyc_mobility` n'est ni lue ni modifiée par les tests. Les tests d'intégration HDFS existants (`NYC_RUN_INTEGRATION=1`) restent indépendants. Benchmark reproductible : `scripts/benchmark_redis_cache.py` (API Uvicorn réelle + MongoDB + Redis, `no_cache`/`miss`/`hits`/`fallback`). Le test d'intégration forecast crée une base éphémère isolée et un préfixe Redis unique, publie une prévision de test, vérifie l'idempotence (`noop`), le versionnement/remplacement explicite, l'API 24 h/provenance/avertissements/404, l'index unique et `explain` ; il ne touche pas la base `nyc_mobility`. État au 2026-12-31 (Mission 014.1) : `pytest -q` **159 passed, 27 skipped** ; intégrations MongoDB/Redis/forecast opt-in **22 passed** (12 MongoDB/API, 6 Redis réel, 4 forecast) ; ajout du test d'isolation entre deux `model_version` (`test_two_model_versions_are_isolated_and_latest_resolves`) et d'un autre `dataset_version` ; scénarios réels de fiabilité et benchmark concurrent dans `reports/evidence/mission014-1/` (rapport `docs/reviews/mission014-1-final-report.md`). Le job CI `e2e` exécute ces intégrations sur services éphémères et est vert sur GitHub Actions (run `53087975299`, 2027-01-01 ; R-001 `CLOSED`).
