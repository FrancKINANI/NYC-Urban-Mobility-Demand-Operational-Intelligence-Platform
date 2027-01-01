# Mission 014 — Prévision horaire 24 h par zone et intégration au dashboard

**Date :** 2026-12-31
**Périmètre :** Yellow Taxi 2025 uniquement (D-01/D-16), décision D-11 (prévision horaire par zone à 24 h), API FastAPI, cache-aside Redis D-10, 5e vue React `Forecast`.
**Verdict :** **GO WITH RESERVATIONS** — la Phase 5 (Prévision, T060–T065) est **terminée** ; réserves explicitées au point 12 (prévision rétrospective 2025 uniquement, aucune prévision 2026 ; zones à faible volume ; décembre ; T076 non terminée à la clôture Mission 014, clôturée en Mission 014.1 après run CI vert `53087975299`).
**Contraintes respectées :** aucune modification des volumes Docker, aucune suppression de données, aucun pipeline complet relancé, aucun rebuild Hadoop, aucun service exposé, aucune donnée fictive, aucune nouvelle dépendance. **Livraison :** travail commité au `0b340623` et poussé sur `main` (rapport et modifications Mission 014 présents sur GitHub).

---

## 1. Objectif, état initial et livrables

Construire la chaîne complète `demand_hourly_zone` → séries horaires → baselines naïve (t-24 h) et saisonnière (t-168 h) → modèle candidat seulement si justifié → évaluation chronologique sans fuite → collection MongoDB `forecast_hourly_zone` → endpoint `GET /api/v1/analytics/forecast` → cache Redis → vue Forecast.

**État initial (audit lecture seule)** : aucun code de prévision n'existait (`src/forecasting/` absent), la collection `forecast_hourly_zone` était absente, `forecast` renvoyait `404 NOT_FOUND`, le dashboard comptait 4 vues. L'audit réel `demand_hourly_zone` a confirmé : 1 430 167 documents, 262 zones, 8 759 heures, 0 doublon, couverture 62,3205 % (1 430 167 / 2 294 858 cellules), heure absente jamais assimilée à zéro, DST `America/New_York` (2025-03-09 : 23 h sans 02:00 ; 2025-11-02 : 24 h, heure répétée fusionnée). Preuve : `reports/evidence/mission014/phase-a-audit.json`.

**Livrables** : `src/forecasting/` (`series.py`, `evaluation.py`, `publish.py`, `run_forecast.py`), `src/repositories/forecast_repository.py`, extension API/service/schemas/validation, vue `frontend/src/features/forecast/ForecastPage.tsx` + `utils/forecast.ts`, tests backend/frontend, documentation synchronisée, preuves `reports/evidence/mission014/`.

## 2. Séries horaires par zone et politique des heures manquantes (T060)

`src/forecasting/series.py` construit une grille murale complète `America/New_York` (8 759 heures 2025, 23 h le 2025-03-09, 24 h le 2025-11-02) et aligne chaque zone sur cette grille. **Une cellule absente reste `NaN` et n'est jamais remplacée par zéro.** `inspect_series` documente trous, heures observées par zone (min 6, médiane 5 842, max 8 759) et zones faible volume. Aucune donnée brute 2026 n'est utilisée ni simulée.

## 3. Split chronologique strict et absence de fuite

- **Train** : `2025-01-01 00:00` → `2025-08-31 23:00` (5 831 h, 944 289 cellules observées), utilisé seul pour l'entraînement.
- **Validation** : `2025-09-01 00:00` → `2025-10-31 23:00` (1 464 h), utilisé pour la sélection d'hyperparamètres.
- **Test** : `2025-11-01 00:00` → `2025-12-31 23:00` (1 464 h), tenu à l'écart jusqu'à l'évaluation finale.

Aucun mélange aléatoire ; les lags t-24 h et t-168 h pointent strictement vers le passé. Les 9 contrôles `leakage_checks` sont tous vrais (`all_passed=true`) : ordre et contiguïté des splits, disjonction, fin d'entraînement avant validation, exclusion du test, sources des lags strictement antérieures aux cibles, jamais de futur.

## 4. Baselines naïve (t-24 h) et saisonnière (t-168 h) (T061)

Les deux baselines sont évaluées **sur exactement le même ensemble d'observations** que le candidat (masque commun = cible observée ET lags t-24 h ET t-168 h observés), pour une comparaison équitable :

| Split | Masque commun | Baseline A t-24 h MAE / RMSE | Baseline B t-168 h MAE / RMSE |
|---|---|---|---|
| Validation | 183 291 obs. | 13,520315 / 34,536795 | 9,837008 / 23,020479 |
| Test | 189 056 obs. | 12,973309 / 32,623905 | 12,986692 / 32,625574 |

La baseline saisonnière B domine nettement A en validation (MAE −27,2 %), mais les deux se rejoignent en test. Sur toutes les cibles observées (lags manquants non imputés) : VAL A 12,394263 / 32,930214 (n=201 784), B 8,993732 / 21,907410 (n=203 097) ; TEST A 11,882055 / 31,073836 (n=208 682), B 11,868885 / 31,038014 (n=209 092).

## 5. Modèle candidat et sélection sur validation (T062)

Le candidat retenu est **`seasonal_blend_v1`** (`model_type="seasonal_profile_blend"`) : profil saisonnier hiérarchique zone×heure×jour lissé (`alpha_zone_hour`, `alpha_zone_hour_dow`) blendé avec `observed(t-168 h)` (`weekly_lag_weight`), avec repli exact sur le profil si le lag est absent. Entraîné sur le train uniquement. Sélection sur **validation seule** (`validation_mae_common_mask`) parmi 42 combinaisons (6 couples de lissage × 7 poids de lag 0,0..0,7) : `alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`, `lag_hours=168` ; MAE validation 7,925703 / RMSE 18,378963. Le profil seul (poids 0,0) donne 8,340280 / 19,407180 en validation : le lag hebdomadaire apporte un gain mesurable (MAE −5,0 %), ce qui justifie le blend plutôt que le profil seul.

## 6. Évaluation globale validation et test (T063)

| Split (masque commun) | Baseline A t-24 h | Baseline B t-168 h | Profil seul | **Candidat blend** |
|---|---|---|---|---|
| Validation (n=183 291) MAE / RMSE | 13,520315 / 34,536795 | 9,837008 / 23,020479 | 8,340280 / 19,407180 | **7,925703 / 18,378963** |
| Test (n=189 056) MAE / RMSE | 12,973309 / 32,623905 | 12,986692 / 32,625574 | 11,544840 / 28,310284 | **11,021532 / 27,243379** |

Le candidat améliore la baseline B de **−19,4 % MAE en validation** et **−15,1 % MAE en test** (et la baseline A de −41,4 % / −15,0 %). Toutes cibles observées : VAL candidat 6,259231 / 16,097361 (n=239 839), TEST 8,687889 / 23,904898 (n=246 039) — les métriques « toutes cibles » ne sont pas comparables aux baselines (lags manquants), elles décrivent le modèle déployé.

## 7. Évaluation par zone et zones à faible volume

- **Par zone (masque commun)** : validation, 240 zones évaluées, médiane MAE candidat 1,515539 (profil 1,490921 ; B 1,933127 ; A 1,979387), p90 14,889131, pire zone 132 (MAE 43,99053) ; **225/240 zones améliorées vs baseline B**. Test, 238 zones évaluées, médiane MAE candidat 1,577167 (B 1,986568 ; A 1,946407), p90 22,884276, pire zone 237 (65,962563) ; **224/238 zones améliorées vs B**. Les écarts par zone sont détaillés dans `forecast-evaluation.json` (`per_zone_common_mask`).
- **Zones à faible volume** (seuil : < 1 000 pickups observés sur le split) : **72 zones en validation**, MAE candidat 0,675365 / RMSE 0,926293 (n=3 247) vs B 0,789960 / 1,238560 et A 0,781645 / 1,226190 ; **66 zones en test**, MAE candidat 0,649350 / 0,942215 (n=2 481) vs B 0,759774 / 1,246519 et A 0,744055 / 1,235639. **Limite explicite** : ces MAE portent uniquement sur les heures observées (les cellules absentes restent `NaN`) ; le volume moyen par heure observée est donc biaisé à la hausse pour les zones très creuses, et la prévision publiée produit des valeurs non nulles pour toutes les heures cibles — à interpréter avec prudence sur ces zones.

## 8. Diagnostics mensuels et limites de performance

| Mois | Baseline A MAE / RMSE | Baseline B MAE / RMSE | Candidat blend MAE / RMSE |
|---|---|---|---|
| VAL 2025-09 | 13,688249 / 34,923362 | 10,614493 / 25,391713 | 8,286409 / 19,320096 |
| VAL 2025-10 | 13,353838 / 34,149265 | 9,066272 / 20,399567 | 7,568128 / 17,395817 |
| TEST 2025-11 | 13,806716 / 35,029078 | 11,228182 / 27,894719 | 9,459869 / 23,603607 |
| TEST 2025-12 | 12,185056 / 30,173132 | 14,649928 / 36,540783 | 12,498587 / 30,286072 |

Le candidat reste meilleur que B chaque mois, mais en **décembre 2025** la baseline naïve A (12,185) fait mieux que le candidat (12,499) : le lag hebdomadaire est moins fiable sur cette période (fêtes), le profil seul fait 13,079. C'est une limite documentée du modèle, non masquée. Évaluation sur un seul découpage chronologique (pas de validation croisée temporelle) : la variance des estimations n'est pas quantifiée.

## 9. Reproductibilité et tests de prévision (T065)

Le pipeline est déterministe (même run, mêmes données, même `model_version` → mêmes documents). Tests unitaires ajoutés : `tests/unit/test_forecasting_series.py` (grille DST, `NaN` jamais zéro), `test_forecasting_evaluation.py` (splits, lags, masque commun, métriques, sélection, anti-leakage), `test_forecasting_publish.py` (documents, validation, planification insert/noop/conflit, index, vérification), `test_api_forecast.py` (validation, résolution de version, 404, warnings, cache). Total **28 tests** ; tests d'intégration `tests/integration/test_forecast_integration.py` (**3 tests** opt-in `NYC_RUN_MONGO_INTEGRATION=1`) : publication idempotente/versionnement/remplacement explicite, API 24 h/provenance/avertissements/404, `explain` des index. Preuve : `reports/evidence/mission014/forecast-evaluation.json`, `forecast-publication-manifest.json`.

## 10. Publication MongoDB `forecast_hourly_zone` (T064)

Publication réelle exécutée sur `nyc_mobility` : `dataset_version=yellow_2025_v001`, `run_id=run_20261229T1842Z_m009_c`, `model_version=seasonal_blend_v1`, `model_type=seasonal_profile_blend`, **`forecast_origin=2025-10-31T23:00:00`**, horizon 24 h, cibles `2025-11-01T00:00:00..23:00:00` (prévision **rétrospective hors échantillon 2025**, **pas** une prévision 2026), 262 zones × 24 h = **6 288 documents**. Champs : `_id = "{dataset_version}|{model_version}|{target_hour[:16]}|{pickup_location_id}"`, `dataset_version`, `run_id`, `model_version`, `model_type`, `forecast_origin`, `forecast_timestamp`, `horizon_hour` (1..24), `target_hour`, `timezone`, `pickup_location_id`, `predicted_pickups` (arrondi 3 décimales, ≥ 0), `generated_at`, `training_start`, `training_end`, `model_params`.

- **Index** : `forecast_unique_logical_key` unique `{dataset_version, model_version, pickup_location_id, target_hour}`, `forecast_query_by_run_target` `{dataset_version, run_id, model_version, target_hour, pickup_location_id}`, `forecast_latest_model` `{dataset_version, run_id, forecast_timestamp:-1, model_version:-1}`. `explain` réel : zone/jour 24 docs `IXSCAN` 19 ms, toutes zones 6 288 docs `IXSCAN` 18 ms, dernière version 1 clé / 0 doc `PROJECTION_COVERED` 0 ms.
- **Politique de publication** : `insert` si vide ; `noop` si contenu métier identique malgré horodatages neufs ; sinon `ForecastPublicationError` sauf `replace_existing=True` explicite. Première publication `action=insert` (6 288 écrits, intégrité 9/9) ; réexécution `action=noop` (0 écrit, 6 288 ignorés, intégrité 9/9).
- **Vérification indépendante** : `reports/evidence/mission014/mongodb-forecast-verification.json` — 6 288 docs, 24 heures cibles, 262 zones, horizons 1..24, 0 champ requis manquant, 0 prédiction négative, 3 index présents.

## 11. API, cache Redis et vue Forecast

- **API** : `GET /api/v1/analytics/forecast?from=&to=&zone_id=&model_version=` ; `from`/`to` dates ISO, `from <= to`, max 31 jours ; `zone_id` optionnel 1..265 (404 `ZONE_NOT_FOUND` si absent du référentiel) ; `model_version` optionnel (regex `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`, 400 si invalide) ; sans `model_version`, résout la dernière version publiée pour `(dataset_version, run_id)` ; 404 `FORECAST_NOT_FOUND` (`details.reason=NO_PUBLISHED_FORECAST` ou version demandée) ; période sans cible → `200 data: []` ; `filters = {from, to, model_version[, zone_id]}` ; `meta.warnings` contient toujours l'avertissement obligatoire 2025≠2026 et l'avertissement demande observée. Chaque ligne expose `target_hour`, `pickup_location_id`, `predicted_pickups`, `horizon_hour`, `forecast_origin`, `forecast_timestamp`, `model_version`, `model_type`, `dataset_version`, `run_id`, `generated_at`.
- **Cache Redis** : endpoint `forecast` mis en cache-aside (clé avec `model_version` résolu, TTL 300 s, fallback MongoDB) ; vérifié en réel : premier appel `cached=false`, second `cached=true`. Preuve : `forecast-api-sample.json`, `real-backend-verification.json`.
- **Vue React `Forecast`** (`/forecast`, 5e entrée de navigation, chargée en `React.lazy`) : sélection de zone (défaut 161) et de journée cible (défaut `2025-11-01`, bornes 2025), série Recharts 24 h « pickups prédits » vs « demande observée » de la même journée, une heure sans observation restant vide/« Aucune observation » (jamais zéro), KPI (total prédit 24 h, pic horaire, nombre d'heures, MAE rétrospective sur heures observées uniquement), provenance modèle/type/origine/horizon/dataset/run, **mention obligatoire** « Les prévisions reposent sur les données historiques disponibles de 2025. Elles ne représentent pas une estimation de la demande actuelle de 2026. », états loading/empty/error/retry, comparaison historique indisponible sans masquer la prévision. Le filtre de période globale ne s'applique pas à cette vue (horizon 24 h).

## 12. Tests, non-régression, documentation, verdict et Phase 5

- **Backend** : `pytest -q` → **157 passed, 25 skipped** (dont 28 nouveaux tests forecasting/API forecast) ; intégrations opt-in `NYC_RUN_MONGO_INTEGRATION=1 NYC_RUN_REDIS_INTEGRATION=1 pytest -q -m integration` → **20 passed** (5 HDFS non lancés car Lab B non requis, 11 MongoDB/API + Redis + 3 forecast). Les 2 échecs antérieurs de `test_api_app_errors.py` sont corrigés.
- **Frontend** : `npm run lint` 0 problème, `npm test` **45 passed / 6 fichiers**, `npm run build` OK (dont chunk `ForecastPage`). Vérification réelle Playwright `npm run test:real` contre API/MongoDB/Redis : **25/25 vérifications passées** (endpoint forecast 24 lignes, horizons 1..24, avertissement 2025≠2026, cache hit au 2e appel, modèle inconnu 404, vue Forecast 24 lignes + provenance + zone 161, absence de débordement desktop/mobile, 0 erreur console/page), **11 captures** dans `reports/evidence/mission014/`. Preuves : `real-backend-verification.json`, `verification-summary.txt`. **Cette vérification a été exécutée manuellement (opt-in) ; elle ne constitue pas une suite E2E automatisée dans la CI — T076 reste à terminer.**
- **Non-régression** : les 4 vues existantes, le cache Redis des endpoints existants, les contrats existants et les tests d'intégration MongoDB/API/Redis restent verts. Aucun volume Docker modifié, aucune donnée supprimée, aucun pipeline complet relancé, aucun rebuild Hadoop, aucune nouvelle dépendance.
- **Documentation synchronisée** : `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, `docs/10-open-decisions-and-risks.md`, `docs/14-analytical-pipeline-architecture.md`, `docs/16-frontend-dashboard.md`, `frontend/README.md`, `src/api/README.md`, `specs/001-core-analytics/tasks.md` (T040, T060–T065, T074 faites ; T076 reste ouverte ; Phase 5 terminée), `specs/001-core-analytics/contracts/api.md`, `specs/001-core-analytics/contracts/mongodb-collections.md`, index `docs/reviews/README.md`, `reports/README.md`, `docs/README.md`.
- **Verdict : GO WITH RESERVATIONS**. La **Phase 5 est terminée** (checkpoint : baseline et modèle évalués sur le même holdout, limites documentées, prévisions publiées ; T060–T065 faits) et la vue Forecast (T074) est livrée. **Réserves** : (1) prévision publiée **rétrospective 2025 uniquement** (origine 2025-10-31T23:00, cibles 2025-11-01) — aucune prévision 2026, mention obligatoire dans l'API et l'UI ; (2) zones à faible volume : MAE calculée sur heures observées seulement, biais haussier possible, prédictions non nulles sur heures creuses ; (3) décembre 2025 : le blend (12,499) est moins bon que la baseline naïve A (12,185) ; (4) évaluation sur un seul découpage chronologique ; (5) **T076 reste à terminer** : la vérification Playwright réelle a réussi (25/25) mais elle est opt-in et exécutée manuellement ; il n'existe pas encore de suite E2E lancée automatiquement à chaque modification en CI, et une vérification E2E manuelle ne doit pas être confondue avec cette automatisation.
- **Prochaines étapes recommandées** : terminer T076 en intégrant une suite E2E automatisée en CI si un environnement le permet, mesurer la charge concurrente, planifier la validation de restauration/exploitation ; ne pas produire de prévision 2026 avec l'historique 2025. La Mission 014 est commitée (`0b340623`) et poussée sur `main`.

---

## Preuves

- `reports/evidence/mission014/phase-a-audit.json`
- `reports/evidence/mission014/forecast-evaluation.json`
- `reports/evidence/mission014/forecast-publication-manifest.json`
- `reports/evidence/mission014/mongodb-forecast-verification.json`
- `reports/evidence/mission014/forecast-api-sample.json`
- `reports/evidence/mission014/real-backend-verification.json`
- `reports/evidence/mission014/verification-summary.txt`
- Captures : `01-overview-desktop.png` … `11-forecast-mobile.png` (dont `10-forecast-desktop.png`, `11-forecast-mobile.png`)

---

## Addendum daté — 2026-12-31 (Mission 014.1 — réserves de la Mission 014)

Le rapport ci-dessus reste la référence datée de la Mission 014 ; aucune de ses valeurs n'est réécrite. La Mission 014.1 traite les réserves identifiées au point 12 :

- **Validation temporelle (R-020/R-023)** : évaluation rolling-origin à paramètres figés (`seasonal_blend_v1` inchangé : `alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`, `lag_hours=168`), 32 origines du 2025-02-05T23:00 au 2025-12-12T23:00, cibles 24 h strictement postérieures, masque commun n=97 252 ; `leakage_checks.all_passed=true` ; agrégat blend MAE/RMSE 8,121385/18,544398 vs A 13,413493/34,398429 et B 9,799223/22,749146 ; blend meilleur que B sur 26/32 fenêtres et que A sur 30/32 ; segments complets (mois, pointe/creux, semaine/week-end, paliers de volume). Preuve : `reports/evidence/mission014-1/forecast-rolling-origin.json`.
- **Décembre (R-021)** : sur les cibles rolling-origin de décembre (n=6 268), le blend obtient MAE 10,757 contre B 12,246 et A 13,262 ; il reste néanmoins battu par B sur 2 fenêtres et par le profil sur 2 mois (avril, septembre) → limite documentée, **aucune modification du modèle**.
- **Zones à faible volume (R-022)** : la source publiée ne contient **aucune cellule observée à 0 pickup** (minimum observé = 1 ; 22,66 % des cellules observées à 1 pickup, 35,74 % ≤ 2) ; le blend prédit une valeur finie non nulle sur 100 % des cellules cibles (y compris 36,33 % de cellules non observées) et surestime en moyenne les cellules observées à 1 pickup (prédiction moyenne 1,868, biais +0,868) ; hors pointe en semaine et zones faible volume, le biais est toutefois légèrement négatif (−0,145). **Précaution d'usage** : les prévisions des zones à faible volume et des heures creuses sont à interpréter comme une tendance haute, pas comme une garantie de pickups ; aucune cellule manquante n'est assimilée à zéro.
- **Test E2E/CI (T076)** : 30 contrôles Playwright reproductibles (fixture déterministe, états vides/erreur, valeurs nulles, absence d'observation) et job CI `e2e` ajoutés en Mission 014.1 ; preuve locale `reports/evidence/mission014-1/e2e-local/real-backend-verification.json` (30/30 PASS), exécution GitHub verte (run `53087975299` : 22 intégrations opt-in + E2E 30/30) le 2027-01-01, R-001 `CLOSED`, T076 cochée.
- Détail complet et verdict : `docs/reviews/mission014-1-final-report.md`.
