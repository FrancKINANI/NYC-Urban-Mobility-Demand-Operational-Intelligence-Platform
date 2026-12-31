# Mission 011 — Rapport final : API FastAPI en lecture seule

**Date :** 2026-12-30
**Périmètre :** API FastAPI lecture seule sur les agrégats MongoDB existants (`nyc_mobility`) — sans dashboard, Redis, prévision ni écriture analytique.
**Décisions appliquées :** D-06 (timestamps naïfs `America/New_York`), D-07 (sommes/counts, `median_duration_min=null`), D-08 (source MongoDB/index), D-09 (FastAPI), D-10 (Redis hors périmètre, API fonctionnelle sans Redis), D-12 (variation période précédente/seuil 20), D-15 (loopback, CORS restreint, secrets env, sans auth MVP, aucun endpoint admin/Hadoop/écriture). Aucune décision D-01..D-16 n'a été modifiée.

## 1. État initial (Phase A, lecture seule)

- Dépôt : `HEAD=4c48c0a` (`Fix Hadoop runtime snappy-java vulnerability and document remediation`), branche `main`, arbre propre ; Mission 010-C et correctif runtime livrés.
- Code existant : `src/ingestion/`, `src/quality/`, `src/analytics/` (publication/validation MongoDB) ; **aucun module `src/api/`, `src/core/`, `src/repositories/`, `src/services/`, `src/schemas/`, `src/cache/`, `src/forecasting/`, `src/dashboard/`**.
- Dépendances : `pymongo==4.18.3`, `redis==5.2.1`, `numpy==2.5.5`, `pyarrow==23.0.1`, dev `pytest==9.0.3` ; `fastapi`, `uvicorn`, `pydantic`, `httpx` absents du venv ; `pip` absent du venv (`uv pip` utilisé).
- MongoDB réel (`127.0.0.1:27017`, base `nyc_mobility`, lecture seule) :
  - `pipeline_runs` : 1 run `run_20261229T1842Z_m009_c`, `dataset_version=yellow_2025_v001`, `status=SUCCEEDED`, `started_at=2026-12-29T18:38:55.316485+00:00` ; champs `stage_metrics` volumineux à exclure par projection ; index `{status:1, started_at:-1}`.
  - `demand_hourly_zone` : 1 430 167 docs (`dataset_version`, `run_id`, `hour_start`, `pickup_location_id`, `pickup_count`, `timezone`) ; index uniques/date existants `{dataset_version, pickup_location_id, hour_start}` et `{dataset_version, hour_start}` ; heures 2025-01-01 → 2025-12-31.
  - `performance_hourly_zone` : 1 430 167 docs (`trip_count`, `sum_duration_min`, `mean_duration_min`, `median_duration_min` toujours `null`, `sum_distance_mi`, `mean_distance_mi`, `speed_valid_count`, `sum_speed_mph`, `mean_speed_mph`, `flagged_count`) ; mêmes index.
  - `od_flows` : 4 349 888 docs, `period_grain=day`, `period_start` 2025-01-01 → 2025-12-31, `pickup_location_id`, `dropoff_location_id`, `trip_count` ; index unique 5 champs existant.
  - `zones` : 265 docs (`location_id` 1..265, `borough`, `zone`, `service_zone`) ; boroughs réels `Bronx`, `Brooklyn`, `EWR`, `Manhattan`, `N/A`, `Queens`, `Staten Island`, `Unknown` ; index `{borough:1}`.
- Contrats lus : `docs/06-data-schemas-and-api.md`, `specs/001-core-analytics/contracts/api.md`, `specs/001-core-analytics/tasks.md`, `docs/05`, `docs/10`, `docs/14`, `src/analytics/publish_mongodb.py`, tests existants (`tests/unit/`, `tests/integration/test_hdfs_lab_integration.py`).
- Écarts initiaux identifiés : `performance_hourly_zone` ne porte pas `borough` (filtre résolu via `zones`) ; `pipeline_runs.stage_metrics` à projeter hors réponse ; plusieurs `TBD` de contrat (plage max, bornes `limit`/`page`) à fixer avant code ; prévision/Redis hors périmètre.

## 2. Architecture implémentée

Séparation en couches, sans écriture ni dépendance Redis dans le code API :

| Module | Rôle |
|---|---|
| `src/core/config.py` | `Settings` depuis l'environnement : URI/base MongoDB, `dataset_version` (défaut `yellow_2025_v001`), timeout, host/port API (défaut `127.0.0.1:8000`), origines CORS locales configurables ; aucun secret versionné |
| `src/core/db.py` | `MongoConnection` (client PyMongo, timeouts) ; `execute_mongo` traduit toute `PyMongoError` en `AppError(503, "MONGODB_UNAVAILABLE")` sans détail interne |
| `src/core/errors.py` | `AppError` + enveloppe `{error:{code,message,details}}` |
| `src/repositories/` | Accès MongoDB **lecture seule** : projections explicites (`_id:0`, pas de `stage_metrics`/moyennes stockées inutiles), filtres systématiques `dataset_version`+`run_id`, agrégats `$match`/`$group` par sommes/counts, tri et pagination OD (`skip`/`limit` bornés), comptage total |
| `src/services/validation.py` | Validation ISO stricte, ordre/période max, bornes zones/granularité/limit/page, normalisation borough, calcul période précédente et règle D-12 |
| `src/services/catalog_service.py` | Enveloppe `meta/runs` et `zones` (avertissement « demande observée ») |
| `src/services/analytics_service.py` | Résolution du run actif, filtre zone/borough, overview/demand/performance/OD, recalcul des moyennes depuis sommes/counts, `median_duration_min=null`, pagination |
| `src/schemas/api.py` | Modèles Pydantic (enveloppe générique, `Meta`/`DataPeriod`/`Pagination`, lignes demand/performance/OD, `OverviewData`/`PeriodComparison`, erreurs, health) |
| `src/api/routes.py`, `dependencies.py`, `app.py` | 7 routes GET, injection des services, CORS restreint (`GET`/`OPTIONS` seulement), gestionnaires d'erreurs 400/404/405/500/503, cycle de vie MongoDB, OpenAPI |

Dépendances ajoutées à `pyproject.toml` (justifiées) : `fastapi==0.170.7`, `pydantic==2.14.4`, `uvicorn==0.58.0` (runtime D-09) et `httpx==0.29.0` (dev, `TestClient`). Aucune dépendance de cache/prévision/dashboard ajoutée.

## 3. Endpoints et contrats

| Endpoint | Paramètres / bornes | Comportement |
|---|---|---|
| `GET /health` | — | `200 {"status":"ok","mongodb":"ok","redis":"not_implemented"}` ; MongoDB injoignable → 503 structuré |
| `GET /api/v1/meta/runs` | `limit` 1..100 (défaut 20) | Runs triés `started_at` décroissant, projection sans `stage_metrics`/`_id` ; pas de run actif requis |
| `GET /api/v1/zones` | — | 265 zones triées `location_id`, champs `location_id, borough, zone, service_zone` |
| `GET /api/v1/analytics/overview` | `from`, `to`, `borough` | `data[0]` : `pickups_total`, `trips_total`, `mean_duration_min`, `median_duration_min=null`, `mean_distance_mi`, `mean_speed_mph`, `speed_valid_count`, `flagged_count`, `comparison` D-12 |
| `GET /api/v1/analytics/demand` | `from`, `to`, `zone_id`, `borough`, `granularity` (`hour` défaut / `day`) | Lignes `hour_start`×zone (`pickup_count`) ou `day_start`×zone agrégées par somme |
| `GET /api/v1/analytics/performance` | idem demand | Sommes/counts + moyennes recalculées (`trip_count` pour durée/distance, `speed_valid_count` pour vitesse) ; `median_duration_min=null` ; vitesse `null` si 0 valide |
| `GET /api/v1/analytics/od-flows` | `from`, `to`, `origin_zone_id`, `dest_zone_id`, `limit` 1..500 (défaut 100), `page` 1..100 (défaut 1) | Tri déterministe `(period_start, pickup_location_id, dropoff_location_id)`, `meta.pagination` (`page`, `limit`, `total_items`, `total_pages`, `has_next`, `has_previous`) |
| `GET /api/v1/analytics/forecast` | — | **Non implémenté** (D-11, mission ultérieure) : absent des routes → `404 NOT_FOUND` structuré, documenté dans `src/api/README.md`, `docs/06`, `README.md` |

Règles transverses : enveloppe `{meta, filters, data}` ; `meta` porte `dataset_version`, `run_id`, `generated_at`, `cached=false`, `timezone=America/New_York`, `data_period`, `warnings` (« demande observée »), `pagination` (OD uniquement) ; `filters` reflète les paramètres normalisés ; run actif = dernier `SUCCEEDED` pour `NYC_DATASET_VERSION`, absence → `404 NO_ACTIVE_RUN` ; toutes les lectures analytiques filtrent `dataset_version` **et** `run_id` (aucun mélange inter-runs).

### Résolution des `TBD` et conventions (signalées avant/avec implémentation)

- **Dates** : format strict `YYYY-MM-DD`, `from <= to`, période **inclusive** ; borne MongoDB `[from T00:00:00, (to+1) T00:00:00)` en timestamp naïf local (D-06).
- **Plage maximale** : **31 jours inclus** (exemple de contrat sur un mois respecté ; évite les réponses massives ; au-delà → 400 `range_exceeds_max_days`).
- **Pagination** : runs `limit` **1..100**, défaut **20** ; OD `limit` **1..500**, défaut **100** ; `page` **1..100**, défaut **1** ; hors bornes → 400. L'exemple de contrat 1..1000 n'était pas une décision.
- **Zone/borough** : zone entière 1..265 (hors plage/format → 400 ; valide absent du référentiel → 404) ; borough normalisé minuscules/espaces via `zones`, hors référentiel → 400 ; `zone_id` + `borough` = intersection.
- **Granularité** : `hour` (défaut) ou `day` ; `day` agrège les heures par préfixe `day_start=YYYY-MM-DD` (heure locale) avec sommes/counts.
- **D-12** : période de référence = immédiatement précédente de même nombre de jours (`from_ref = to_ref - (duration-1)` avec `to_ref = from - 1 jour`) ; référence 0 → `variation_pct=null`, `masked=false`, `mask_reason="REFERENCE_ZERO"` ; référence < 20 pickups → `variation_pct=null`, `masked=true`, `mask_reason="REFERENCE_BELOW_THRESHOLD_20"`, valeurs absolues conservées ; sinon pourcentage arrondi 2 décimales. La comparaison porte sur les pickups (seul KPI périodique existant), aucune autre variation n'est inventée.
- **Écarts/ajouts contractuels mineurs (non-breaking)** : codes d'erreur détaillés (`INVALID_PARAMETER`, `ZONE_NOT_FOUND`, `NO_ACTIVE_RUN`, `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `MONGODB_UNAVAILABLE`, `INTERNAL_ERROR`) ; ajout de `meta.pagination` et de `comparison.reference_period`/`mask_reason` ; pour `meta/runs` et `zones`, `meta.dataset_version`/`run_id` à `null` (pas de provenance analytique). Aucune modification de D-01..D-16.

## 4. Tests réels exécutés

| Suite | Commande | Résultat réel |
|---|---|---|
| Unitaires API (validation, services, erreurs/CORS/routes) | `.venv/bin/python -m pytest -q tests/unit/test_api_validation.py tests/unit/test_api_services.py tests/unit/test_api_app_errors.py` | **21 passed** (6 + 9 + 6) |
| Suite unitaire complète | `.venv/bin/python -m pytest -q` | **108 passed, 16 skipped** (87 existants + 21 API ; 16 = 5 HDFS + 11 MongoDB/API opt-in ignorés par défaut) |
| Intégration MongoDB/API réelle isolée | `NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest -q tests/integration/test_mongodb_api_integration.py -m integration` | **11 passed** sur base éphémère `nyc_mobility_it_<uuid>` créée/peuplée/supprimée ; la base `nyc_mobility` n'est jamais lue ni écrite par ces tests |
| Smoke API réel (lecture seule) | `TestClient` contre `nyc_mobility` (`/health`, `meta/runs`, `zones`, `overview`, `demand`, `performance`, `od-flows`) | réponses 200 conformes, provenance `run_20261229T1842Z_m009_c`/`yellow_2025_v001`, avertissement présent |
| JUnit Java / intégration HDFS | non relancés | aucun code Java/HDFS modifié ; 37 JUnit et 5 HDFS déjà validés (Mission 010) |

Couverture des 11 tests d'intégration réels : connexion/`health`, projection `meta/runs`, tri référentiel zones, overview run actif + période précédente/D-12, filtre borough + isolation inter-runs, demand `hour`/`day`/zone/borough/isolation, performance sommes/counts sans moyenne de moyennes + vitesse `null`/médiane `null`, données manquantes sans invention, OD filtres/pagination/tri, 404 zone/`NO_ACTIVE_RUN` et 400 via HTTP, `explain` des requêtes demand/OD sur index existants.

Les tests unitaires n'ont besoin d'aucun service ; le seul test « MongoDB indisponible » cible `127.0.0.1:1` avec timeout 100 ms et vérifie un 503 structuré sans fuite de trace/URI. Les 16 tests d'intégration restent opt-in et ne sont pas exécutés par la CI (pas de MongoDB/Lab B en CI).

## 5. Performance et `explain("executionStats")`

Requêtes exécutées en lecture seule sur `nyc_mobility` réel (`run_20261229T1842Z_m009_c`, `yellow_2025_v001`), preuves versionnées dans `reports/evidence/mission011_mongodb_explain.json` (9 requêtes, 2026-12-30T18:21Z) :

| Requête | Index / plan | `nReturned` | `totalKeysExamined` | `totalDocsExamined` | Temps |
|---|---|---:|---:|---:|---:|
| Run actif dernier `SUCCEEDED` | `status_1_started_at_-1` (IXSCAN, LIMIT) | 1 | 1 | 1 | 0 ms |
| Demand une zone, un jour | `dataset_version_1_pickup_location_id_1_hour_start_1` (IXSCAN) | 24 | 24 | 24 | 1 ms |
| Demand toutes zones, un jour | `dataset_version_1_hour_start_1` (IXSCAN + SORT borné) | 2 768 | 2 768 | 2 768 | 24 ms |
| Performance une zone, un jour | `dataset_version_1_pickup_location_id_1_hour_start_1` (IXSCAN) | 24 | 24 | 24 | 0 ms |
| Performance toutes zones, un jour | `dataset_version_1_hour_start_1` (IXSCAN + SORT borné) | 2 768 | 2 768 | 2 768 | 25 ms |
| OD un jour, page `limit=100` | index unique OD 5 champs (IXSCAN, LIMIT) | 100 | 100 | 100 | 0 ms |
| OD origine 1 → destination 1, un jour | index unique OD 5 champs (IXSCAN, LIMIT) | 1 | 4 | 1 | 0 ms |
| Référentiel `zones` complet | `COLLSCAN` (265 docs) | 265 | 0 | 265 | 0 ms |
| Agrégation journalière demand (un jour, toutes zones) | `dataset_version_1_hour_start_1` (IXSCAN) | 2 768 entrées `$group` (230 sorties) | 2 768 | 2 768 | 9 ms |

Analyse : toutes les requêtes analytiques utilisent les index D-08 existants ; `totalKeysExamined == totalDocsExamined == nReturned` pour les lectures ciblées ; les tris « toutes zones » portent sur un ensemble borné par la période (2 768 docs pour 1 jour, ~85 000 max sur 31 jours) et restent en mémoire en 24–25 ms pour 1 jour ; `zones` (265 documents) est scanné en entier sans index supplémentaire, coût négligeable. Le filtre `run_id` (hors index) est appliqué en filtre résiduel après l'index `dataset_version` ; en pratique un seul run par dataset_version est actif (le publisher refuse un second run sur une version publiée). **Aucun index supplémentaire créé faute de justification mesurée** ; limite à surveiller : `count_documents` OD sur une plage de 31 jours sans filtre peut examiner beaucoup de clés (bornée par la plage), à mesurer si un usage dashboard l'exige.

## 6. Sécurité (D-15)

- Écoute par défaut **`127.0.0.1:8000`** (variable `NYC_API_HOST` surchargeable, documentée loopback uniquement) ; MongoDB/Redis restent non exposés.
- **CORS restreint** aux origines frontend locales configurées (défaut `http://127.0.0.1:5173`, `http://localhost:5173`), méthodes `GET`/`OPTIONS`, en-têtes `Content-Type`, `allow_credentials=false` ; testé (origine autorisée reçoit l'en-tête, origine tierce non).
- **Aucune authentification** (MVP local D-15, documenté et à revoir avant tout déploiement partagé/public) ; **aucun endpoint d'écriture** (POST/DELETE → 405 structuré), aucun endpoint admin/Hadoop/pipeline/ingestion/publication/forecast, testé par inventaire OpenAPI (`set(operations) == {"get"}`).
- Secrets/configuration uniquement par variables d'environnement ; `.env.example` sans secret et `.env` ignoré par Git ; aucune URI/credential dans les réponses d'erreur ; gestionnaire 500 générique ; erreurs 400/404/405/503 structurées `{error:{code,message,details}}` ; aucune trace Python renvoyée.
- Aucune exécution Hadoop/MapReduce, aucune écriture MongoDB/HDFS, aucun Redis utilisé dans le code ; `meta.cached=false` toujours, `redis="not_implemented"` dans `/health`.
- Limites résiduelles : pas de rate limiting ni d'auth (assumés MVP local), documentation OpenAPI `/docs` exposée en local, sécurité dépendant du bind loopback ; `uvicorn` doit être lancé avec `--host 127.0.0.1` (valeur par défaut de la config, mais non imposée par le binaire si l'opérateur surcharge).

## 7. Documentation et fichiers

Créés : `src/core/{__init__,config,db,errors}.py`, `src/repositories/{__init__,runs_repository,zones_repository,analytics_repository}.py`, `src/services/{__init__,validation,catalog_service,analytics_service}.py`, `src/schemas/{__init__,api}.py`, `src/api/{__init__,app,routes,dependencies,README.md}`, `.env.example`, `tests/unit/test_api_validation.py`, `tests/unit/test_api_services.py`, `tests/unit/test_api_app_errors.py`, `tests/integration/test_mongodb_api_integration.py`, `reports/evidence/mission011_mongodb_explain.json`, `docs/reviews/mission011-api-foundation-report.md`.

Modifiés : `pyproject.toml` (dépendances API/dev + description marqueur), `README.md`, `src/README.md`, `tests/README.md`, `docs/README.md`, `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, `docs/07-implementation-plan.md`, `docs/09-testing-and-validation-criteria.md`, `docs/10-open-decisions-and-risks.md`, `docs/14-analytical-pipeline-architecture.md`, `docs/reviews/README.md`, `reports/README.md`, `specs/001-core-analytics/contracts/api.md`, `specs/001-core-analytics/tasks.md`.

Aucun fichier Java/Hadoop/Compose/image/Docker/volume modifié ; aucune donnée MongoDB/HDFS modifiée ; aucun rapport historique réécrit (seuls les ajouts/statuts courants et le rapport Mission 011 font foi).

## 8. Problèmes restants et limites

- **Redis/cache applicatif non implémenté** (hors périmètre) : `meta.cached=false` toujours ; fallback Redis, TTL 300 s, invalidation par `run_id` et benchmark réel restent T052–T055.
- **Prévision non implémentée** : `forecast` → 404 ; collection `forecast_hourly_zone` et index associé absents ; baselines D-11 à évaluer.
- **Dashboard React/TypeScript/Recharts non commencé** ; D-12 devra y être affichée (masquage du pourcentage, valeurs absolues conservées).
- **Intégrations opt-in hors CI** : les 11 tests MongoDB/API nécessitent MongoDB local et `NYC_RUN_MONGO_INTEGRATION=1` ; la CI exécute uniquement les 108 tests unitaires (dont les tests API sans service). Avertissement non bloquant `StarletteDeprecationWarning` sur `TestClient`/`httpx` à surveiller lors d'une future mise à jour FastAPI/Starlette.
- **Correctif post-CI** : le premier run CI (`52813452161`, commit `d947a02`) a échoué sur `test_validation_errors_are_structured_400_without_internal_details` car le cas `borough=Boston` déclenchait une lecture MongoDB (référentiel `zones`) avant validation, donnant 503 sans MongoDB en CI (test masqué localement par MongoDB présent). Corrigé sans changer le contrat : les tests unitaires sans service utilisent désormais une URI MongoDB injoignable (garantit l'absence de dépendance accidentelle), le cas borough invalide est testé via une référence `zones` injectée, et le comportement serveur reste 503 si MongoDB est indisponible lors de la résolution du référentiel.
- **Performance OD** : `count_documents` exact sur 31 jours peut être coûteux sans filtre ; période bornée à 31 jours incluse, pagination bornée, aucun cache ; à mesurer si le dashboard élargit les usages.
- **Pas de test de charge/benchmark API** ni de test de contrat OpenAPI automatisé ; `median_duration_min` reste `null` par D-07.
- Aucun commit ni push effectué dans cette mission (autorisation explicite requise).

## 9. État Git et CI

Commit initial Mission 011 : `d947a02` (`Implement Mission 011 read-only FastAPI foundation`), poussé sur `origin/main`. Le run CI `52813452161` associé a échoué sur un seul test unitaire (dépendance cachée à MongoDB local pour la validation du borough, voir §8) ; le correctif de test (sans changement de contrat ni de code applicatif) a été poussé dans le commit `fa755ac`, et le run CI `52948134883` est **`success`** (jobs `Repository checks` et `Build Java jobs and PoCs`). `git diff --check`, compilation Python, `pytest -q` (108 passed, 16 skipped), tests d'intégration MongoDB/API (11 passed) et vérification des liens documentaires exécutés.

## 10. Verdict pour Mission 012

**GO WITH RESERVATIONS** pour la fondation API et le passage à la suite (cache Redis/dashboard/prévision) :

- **Go** : API FastAPI lecture seule conforme au périmètre, sans écriture ni Redis, testée (21 tests unitaires API + 11 tests d'intégration réels isolés), contrats/erreurs/D-12/pagination documentés, `explain` revalidé sur 9 requêtes réelles avec index existants, sécurité D-15 appliquée localement, aucune régression des 87 tests existants ni des données.
- **Réservations** : Mission 012 devra (1) implémenter le cache-aside Redis avec clé `dataset_version`+`run_id`, TTL 300 s, fallback MongoDB `cached=false` et benchmark réel T052–T055 sans casser l'API existante ; (2) ne pas exposer de nouvelles routes d'écriture/admin et conserver le bind loopback ; (3) ajouter les tests des nouveaux composants (Redis/dashboard/prévision) et, si possible, rendre les intégrations MongoDB/API rejouables en CI ou dans une preuve reproductible ; (4) surveiller le coût des requêtes OD larges avant tout usage dashboard intensif ; (5) réévaluer D-15 avant toute exposition non locale. La prévision D-11 et la collection `forecast_hourly_zone` restent entièrement à faire.
