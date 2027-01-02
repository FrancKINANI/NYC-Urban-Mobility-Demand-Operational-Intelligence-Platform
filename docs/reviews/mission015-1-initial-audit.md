# Mission 015.1 — Audit initial (Phase 0)

**Date :** 2027-01-02  
**Base :** `main`, HEAD `9b27039751ac8d503fb88a20d01a50b732009c0d` (Mission 014.2), modifications et fichiers non suivis de la Mission 015 préservés localement ; aucun commit ni push effectué.  
**Objet :** vérifier l'état réel avant toute publication de `seasonal_blend_v2` dans `forecast_hourly_zone`, auditer le code/contrats/preuves, et statuer sur les 8 préconditions de la mission.  
**Nature :** Phase 0 en lecture seule ; aucune donnée MongoDB/Redis n'a été modifiée. Preuve d'état : `reports/evidence/mission015-1/prepublication-state.json`.

---

## 1. État Git, livrables et périmètre

| Élément | Observation |
|---|---|
| Branche / HEAD | `main` / `9b27039751ac8d503fb88a20d01a50b732009c0d` |
| Modifications Mission 015 présentes | `docs/10`, `docs/12`, `docs/README.md`, `docs/reviews/README.md`, registre, `reports/README.md`, `src/forecasting/{evaluation,publish,run_forecast}.py` |
| Non suivis Mission 015 préservés | rapports `mission015-*`, `docs/runbooks/`, `reports/evidence/mission015/`, `src/forecasting/adaptive.py`, `tests/unit/test_forecasting_v2.py`, scripts HDFS/analyse |
| Preuves historiques | `reports/evidence/mission014*` et `mission015/` non modifiées pendant cette phase |
| Gouvernance | aucun commit/push ; aucun changement de statut de réserve pendant la Phase 0 |

### État MongoDB `nyc_mobility` observé (2027-01-02)

| Élément | Valeur observée |
|---|---|
| Collections | `demand_hourly_zone`, `forecast_hourly_zone`, `od_flows`, `performance_hourly_zone`, `pipeline_runs`, `zones` |
| Run actif | `run_20261229T1842Z_m009_c`, `dataset_version=yellow_2025_v001`, `status=SUCCEEDED` |
| `forecast_hourly_zone` | **6 288 documents**, tous `seasonal_blend_v1`, `model_type=seasonal_profile_blend`, run actif, origine `2025-10-31T23:00:00`, cibles `2025-11-01T00:00:00` → `2025-11-01T23:00:00`, 262 zones, 24 horizons |
| `forecast_timestamp` V1 | `2026-12-31T13:01:35Z` |
| Index | `_id_`, `forecast_unique_logical_key` (unique), `forecast_query_by_run_target`, `forecast_latest_model` |
| Empreinte canonique V1 | `sha256=d78cbb31dc66d942fa0569702af51f031607ca9cc892341784048bbe49ed7765` |
| `dbHash` | `648613804afda36048787bb7b92b247b` |
| Redis | `DBSIZE=0` (cache vide, volatile, TTL 300 s) |
| Services | `nyc-mobility-mongodb` et `nyc-mobility-redis` healthy ; API/frontend non lancés ; Lab B healthy et non touché |

---

## 2. Audit du code et des contrats

### 2.1 Publication MongoDB (`src/forecasting/publish.py`, `run_forecast.py`)

- Clé logique unique : `(dataset_version, model_version, pickup_location_id, target_hour)` ; `_id = dataset_version|model_version|target_hour[:16]|pickup_location_id`. La coexistence V1/V2 est donc **native** dans le schéma.
- `plan_publication` : `insert` / `noop` (contenu métier `CORE_FIELDS` identique, horodatages ignorés) / refus si divergence sans `replace_existing=True` / `replace` explicite.
- `publish_forecast` actuel écrit par lots `bulk_write(ReplaceOne, upsert=True)` **non transactionnels** (MongoDB local standalone, pas de replica set : transactions multi-documents indisponibles). Un échec en cours d'écriture laisserait des documents V2 partiels visibles par une requête explicite et potentiellement comme défaut si le timestamp est déjà le plus récent.
- `run_forecast --publish` : génère 6 288 documents V2, appelle `publish_forecast`, puis un second appel `noop` (idempotence), puis `explain_forecast_queries`. Il exécute aussi l'évaluation complète (validation/test) avant publication.
- Le CLI accepte `--model-version seasonal_blend_v1` et `seasonal_blend_v2` ; `DEFAULT_MODEL_VERSION=MODEL_VERSION_V2` depuis la Mission 015.

### 2.2 Résolution du modèle par défaut et API

- `ForecastRepository.find_latest_model_version(dataset_version, run_id)` sélectionne le document trié par `forecast_timestamp` décroissant puis `model_version` décroissant. **Publier V2 avec un `forecast_timestamp` postérieur à V1 fait donc basculer le défaut API vers V2**, sans changement de contrat.
- `model_version` explicite : validé par `validate_model_version` (format), vérifié par `model_version_exists`, puis filtre exact dans `find_forecast`.
- Endpoint `GET /api/v1/analytics/forecast` : `from`, `to`, `zone_id` optionnel, `model_version` optionnel ; enveloppe standard avec `meta.dataset_version`, `meta.run_id`, `meta.warnings` et `filters.model_version`.
- Contrat `ForecastRow` : `target_hour`, `pickup_location_id`, `predicted_pickups`, `horizon_hour`, `forecast_origin`, `forecast_timestamp`, `model_version`, `model_type`, `dataset_version`, `run_id`, `generated_at`. Aucun champ `model_params` exposé par l'API (documenté côté MongoDB uniquement).
- Erreurs : 400 `INVALID_PARAMETER` (format/période/zone), 404 `FORECAST_NOT_FOUND` (version inconnue ou aucune prévision), 503 `MONGODB_UNAVAILABLE` ; Redis indisponible → fallback MongoDB `meta.cached=false`.

### 2.3 Cache Redis

- Clé : `prefix:dataset_version:run_id:forecast:from=...:model_version=<résolu>:to=...[zone_id=...]`, paramètres triés, `model_version` **toujours inclus après résolution** → pas de collision V1/V2.
- TTL 300 s ; cache-aside ; miss → MongoDB → SET ; hit → payload validé Pydantic `meta.cached=true` ; entrée invalide supprimée et recalculée ; panne Redis absorbée (`fallback`).
- `RedisCache.delete(key)` existe ; il n'y a pas de méthode d'administration ni de `FLUSHDB`. Toute invalidation doit être **ciblée** (`SCAN` + `DEL` limité au préfixe/endpoint concerné).
- Risque identifié : des entrées Redis V1 créées avant la bascule pourraient rester en cache pour une requête **explicite V1** (comportement normal) ou pour un ancien défaut si la résolution du défaut n'était pas dans la clé. Ici la résolution est effectuée avant construction de clé ; après bascule, le défaut utilise une nouvelle clé V2. Malgré cela, une invalidation ciblée des clés `forecast` du dataset/run est exigée après bascule (et lors d'un rollback) pour éviter toute provenance périmée.

### 2.4 Dashboard

- `ForecastPage.tsx` appelle `/api/v1/analytics/forecast` **sans `model_version`** → affiche le défaut résolu par l'API.
- Affiche `metadata.modelVersion`, `modelType`, `forecastOrigin`, `forecastTimestamp`, `horizonHours` ; `ProvenanceBar` affiche dataset/run/période/généré/fuseau + indicateur cache.
- Absence ≠ zéro : `buildForecastSeries` laisse `observed=null` si l'heure n'est pas retournée par `/demand`, tableau et infobulle affichent « Aucune observation », `connectNulls={false}`, compteurs `observedHours`/`missingObservedHours`.
- États loading/empty/error/retry présents (`StatePanel`). Aucun sélecteur V1/V2 dans l'UI ; l'API explicite reste disponible pour les tests et l'exploitation.
- Tests frontend existants (45) utilisent des fixtures `seasonal_blend_v1` ; le rendu est dynamique sur `model_version`.

### 2.5 Preuves Mission 015 de référence

- Modèle V2 : `0,6·profil + 0,1·lag24 + 0,3·lag168`, `MODEL_TYPE_V2="seasonal_two_lag_blend"`, poids figés avant évaluation finale, repli par renormalisation puis profil, jamais de zéro implicite.
- Performances : validation fixe MAE `7,835036` (v1 `7,925703`, naïve `13,520315`) ; rolling pré-décembre `8,174108` (v1 `8,307459`, n=901 611, 328 origines) ; décembre fixe `11,752431` / rolling `11,631090` (v1 `12,498587`/`12,331129`, naïve `12,185056`) ; décembre encore derrière naïve sur sous-segments semaine, 15–22 h et buckets 51+ (documenté).
- Paramètres attendus dans chaque document V2 : `alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`, `lag_hours=168`, `profile_weight=0.6`, `lag24_weight=0.1`, `lag168_weight=0.3`, `fallback_policy=renormalisation sur composantes disponibles, sinon profil`.
- Dates attendues : `forecast_origin=2025-10-31T23:00:00`, cibles `2025-11-01T00:00:00..23:00:00`, `training_start=2025-01-01T00:00:00`, `training_end=2025-08-31T23:00:00`, `timezone=America/New_York`.

---

## 3. Vérification des 8 préconditions

| # | Précondition | Verdict | Preuve / observation |
|---|---|---|---|
| 1 | `seasonal_blend_v2` est le modèle par défaut du code | **PASS** | `src/forecasting/evaluation.py` : `DEFAULT_MODEL_VERSION = MODEL_VERSION_V2` ; `run_forecast --model-version` par défaut V2 ; preuves Mission 015 (`mission015-forecast-model-selection.md`) |
| 2 | `seasonal_blend_v1` reste sélectionnable | **PASS** | branche V1 conservée dans `run_forecast.py` ; `MODEL_VERSION="seasonal_blend_v1"` ; API `model_version` optionnel ; tests unitaires/intégration prévus ; 6 288 docs V1 actuellement publiés |
| 3 | Paramètres V2 conformes aux preuves Mission 015 | **PASS** | `TwoLagBlendParams` 0.6/0.1/0.3 + alphas 1.0/1.0 ; `MODEL_TYPE_V2="seasonal_two_lag_blend"` ; `predict_seasonal_blend_v2` renormalise sans zéro ; tests `test_forecasting_v2.py` (163 tests unitaires PASS en Mission 015) |
| 4 | Sources identiques à la référence | **PASS** | run actif unique `run_20261229T1842Z_m009_c`, `dataset_version=yellow_2025_v001`, `demand_hourly_zone` 1 430 167 docs inchangés ; série construite par `load_demand_series` sur ce run |
| 5 | Périmètre exact (dataset/run/origine/cibles/262 zones) | **PASS** | V1 observé : 262 zones, origine `2025-10-31T23:00:00`, cibles `2025-11-01T00:00:00..23:00:00`, même run/dataset ; le pipeline V2 reprend `FORECAST_ORIGIN`, `HORIZON_HOURS=24`, mêmes `series.zones` |
| 6 | 6 288 documents attendus pour V2 | **PASS (attendu)** | 262 zones × 24 horizons = 6 288 ; `validate_forecast_documents` exige `zones × targets` ; vérification effective après génération en Lot A3 |
| 7 | Couverture 262 zones × 24 horizons par zone | **PASS (attendu)** | même série et même fonction de construction que V1 ; vérification explicite en A3/A5 |
| 8 | Absence ≠ zéro | **PASS** | séries `NaN` pour cellules absentes ; `predict_seasonal_blend_v2` renormalise/retombe sur profil sans remplacer un lag absent par 0 ; API ne fabrique pas d'observation ; UI affiche « Aucune observation » ; A3 vérifiera les compteurs de repli et valeurs |

**Conclusion Phase 0 :** les 8 préconditions sont satisfaites ou vérifiables sans échec bloquant. La publication peut être conçue comme une **opération de déploiement** avec staging et bascule atomique, sans changement de contrat API/UI ni modification du schéma MongoDB.

---

## 4. Risques et contraintes identifiés avant publication

1. **Atomicité** : `publish_forecast` écrit par lots non transactionnels ; une publication directe de V2 peut laisser un état partiel visible. Décision à formaliser : staging + bascule atomique, ou collection de remplacement échangée par `renameCollection`.
2. **Bascule du défaut** : le défaut API dépend du `forecast_timestamp` maximal du run actif. La publication V2 doit porter un timestamp de déploiement postérieur à V1 et être prouvée ; le rollback doit restaurer un état antérieur cohérent sans supprimer V1.
3. **Cache** : Redis est vide actuellement mais la cohérence future ne doit pas en dépendre ; invalidation ciblée obligatoire, jamais `FLUSHDB`/`FLUSHALL`.
4. **Provenance** : conserver le même `run_id` source (`run_20261229T1842Z_m009_c`) et `dataset_version` ; distinguer V1/V2 par `model_version`, `model_type`, `model_params`, `forecast_timestamp` ; ne pas fabriquer de run.
5. **Rollback** : définir et tester la procédure avant la bascule de production (base isolée), conserver une sauvegarde pré-publication hors dépôt ou vérifiable.
6. **Gouvernance** : ne pas modifier les preuves Missions 014/014.1/014.2/015 ; ne pas changer les statuts de réserves sans preuve ; aucun commit/push.

## 5. Suite prévue

- **Lot A** : rédiger `mission015-1-publication-architecture.md`, implémenter le déploiement staged/atomique et ses tests, générer/valider les 6 288 documents V2 avant publication (`v2-prepublication-validation.json`), publier, vérifier (`v2-publication-validation.json`).
- **Lot B** : scénarios Redis (`redis-version-coherence.json`).
- **Lot C** : validation API (`api-version-validation.json`).
- **Lot D** : validation dashboard/E2E réelle (`dashboard-e2e-validation.json` + captures/traces).
- **Lot E** : runbook de publication/rollback et test isolé (`rollback-validation.json`).
- **Phase finale** : tests, lint, build, liens, `git diff --check`, rapport final en 12 sections.
