# Mission 015.1 — Rapport final : publication opérationnelle de `seasonal_blend_v2`

**Date :** 2027-01-02  
**Base :** `main`, HEAD `9b27039751ac8d503fb88a20d01a50b732009c0d` (Mission 014.2) — **aucun commit ni push effectué**.  
**Périmètre :** publier `seasonal_blend_v2` dans `forecast_hourly_zone` comme opération de déploiement (staging + bascule atomique), assurer la cohérence MongoDB → Redis → API → dashboard, conserver V1, tracer la provenance, définir/tester le rollback, préserver toutes les preuves historiques.  
**Verdict :** **GO WITH RESERVATIONS** — publication réelle validée (`forecast_hourly_zone` = 12 576 docs, V2 par défaut, V1 conservée), Redis/API/dashboard/E2E cohérents, rollback testé **uniquement en environnement isolé** ; toutes les réserves du registre restent inchangées (**22 CLOSED / 10 ACCEPTED / 5 DEFERRED / 0 OPEN**).

---

## 1. Contexte, objectif et principes de gouvernance

La Mission 015 avait sélectionné `seasonal_blend_v2` (`0,6·profil + 0,1·lag24 + 0,3·lag168`, `model_type="seasonal_two_lag_blend"`, repli par renormalisation puis profil sans zéro implicite) et l'avait intégré comme modèle par défaut du code, **sans republier** `forecast_hourly_zone` (restée en `seasonal_blend_v1`, 6 288 documents). La Mission 015.1 transforme cette sélection en déploiement réel : V2 est publiée et servie par défaut, V1 reste présente et sélectionnable explicitement.

Principes appliqués :

- **Aucune écriture directe non transactionnelle** dans la collection active : staging isolé validé puis bascule atomique `renameCollection(dropTarget=true)` sur MongoDB standalone.
- **V1 jamais supprimée** avant validation ; sauvegarde pré-bascule conservée **hors dépôt**.
- **Provenance inchangée** : même `dataset_version="yellow_2025_v001"`, même `run_id="run_20261229T1842Z_m009_c"`, même origine `2025-10-31T23:00:00`, cibles `2025-11-01T00:00:00..23:00:00`, 262 zones × 24 horizons.
- **Redis ciblé uniquement** : `SCAN` + `DEL` sur `nyc-mob:<dataset_version>:<run_id>:forecast:*` ; jamais `FLUSHDB`, `FLUSHALL` ou `KEYS`.
- **Rollback défini avant la bascule**, testé dans un environnement isolé non destructif, jamais présenté comme testé sur les données actives.
- **Gouvernance** : aucun commit/push, aucune modification des preuves `mission014*` / `mission015`, aucune modification des résultats historiques ni des statuts de réserves.

## 2. Phase 0 — état initial, audit et préconditions

Rapport : `docs/reviews/mission015-1-initial-audit.md` ; preuve lecture seule : `reports/evidence/mission015-1/prepublication-state.json`.

- **Git** : branche `main`, HEAD `9b27039751ac8d503fb88a20d01a50b732009c0d` ; modifications/non-suivis Mission 015 présents et préservés localement.
- **MongoDB `nyc_mobility`** : 6 collections (`demand_hourly_zone` 1 430 167, `performance_hourly_zone` 1 430 167, `od_flows` 4 349 888, `forecast_hourly_zone` 6 288, `zones` 265, `pipeline_runs` 1) ; run actif unique `run_20261229T1842Z_m009_c` (`SUCCEEDED`) ; `forecast_hourly_zone` entièrement en `seasonal_blend_v1` / `seasonal_profile_blend`, 262 zones × 24 horizons, 3 index (`forecast_unique_logical_key` unique, `forecast_query_by_run_target`, `forecast_latest_model`), empreinte canonique V1 `d78cbb31dc66d942fa0569702af51f031607ca9cc892341784048bbe49ed7765`, `dbHash` initial `648613804afda36048787bb7b92b247b`.
- **Redis** : `DBSIZE=0`, cache volatile TTL 300 s ; audit confirmant que la clé inclut le `model_version` **résolu avant construction** (donc pas de collision V1/V2).
- **Code/contrats** : clé logique `(dataset_version, model_version, pickup_location_id, target_hour)` native ; le défaut API est résolu par tri `forecast_timestamp desc` puis `model_version desc` (V2 publiée avec un timestamp postérieur devient donc le défaut sans changement de contrat) ; API `GET /api/v1/analytics/forecast` avec `from`, `to`, `zone_id` optionnel, `model_version` optionnel ; dashboard Forecast appelle l'API sans `model_version` et affiche dynamiquement version/type/provenance ; absence ≠ zéro respecté.
- **8 préconditions** : toutes **PASS** (modèle V2 par défaut du code, V1 sélectionnable, paramètres 0,6/0,1/0,3 + alphas 1,0/1,0 conformes aux preuves Mission 015, sources/run identiques, périmètre dataset/run/origine/cibles/262 zones exact, 6 288 documents attendus, couverture 262×24, absence ≠ zéro). Le contrôle `model_params_conform_mission015` a été aligné sur les 8 champs attendus (`alpha_zone_hour`, `alpha_zone_hour_dow`, `weekly_lag_weight`, `lag_hours`, `profile_weight`, `lag24_weight`, `lag168_weight`, `fallback_policy`).
- **Risque principal identifié** : `publish_forecast` écrit par lots non transactionnels (MongoDB standalone sans transactions) ; une publication directe exposerait un état partiel actif. D'où la conception en opération de déploiement.

## 3. Lot A — architecture comparée et décision

Rapport : `docs/reviews/mission015-1-publication-architecture.md`.

| Option | Description | Évaluation |
|---|---|---|
| A | Publication directe de V2 dans la collection active via `publish_forecast` (upserts par lots), V1 conservée | **Rejetée** : `bulk_write` par lots non transactionnels ; un échec intermédiaire laisse V2 partielle visible et potentiellement résolue par défaut ; rollback non exact sans réécriture complète. |
| B | **Retenue** : sauvegarde pré-bascule, staging isolé `forecast_hourly_zone_staging_<dataset>_<model>_<uuid>` contenant **V1 + V2** et les 3 index identiques, validation complète, revalidation de l'état actif inchangé, bascule atomique `renameCollection(..., dropTarget=true)` | **Retenue** : aucun état partiel visible ; conservation native de V1 ; même schéma/contrat API ; rollback exact par sauvegarde + même bascule ; coût négligeable (12 576 docs temporaires). |

Le déploiement est implémenté dans `src/forecasting/deployment.py` et exposé par le CLI `scripts/forecast_deployment.py` (`candidate`, `publish`, `verify`, `rollback`, `invalidate-cache`). `publish_forecast` historique reste utilisé pour les tests et publications unitaires en base éphémère. Garde-fous : refus d'écraser une sauvegarde sans option explicite ; refus de basculer si la collection active ou le staging a changé depuis le staging ; nettoyage ciblé du staging en cas d'échec ; vérification post-bascule d'absence de collection temporaire.

## 4. Lot A — candidat, sauvegarde, publication et vérification (A3–A5)

### 4.1 Candidat V2 validé sans écriture (A3)

Preuve : `reports/evidence/mission015-1/v2-prepublication-validation.json` ; artefact hors dépôt : `/home/julius/backups/nyc-mobility-mission015-1/v2-candidate-documents.jsonl` (4 961 177 o, SHA-256 fichier/canonique `45b2e7d944045dba78c93938dce94fad2a348340329ecbc9e068cfa36d515009`, empreinte contenu cœur `8506486451e0894e6579c6b8c523f8686eeeaf79609a78fda51b6df53411600c`).

- **15/15 contrôles PASS**, `all_passed=true`, `no_publication_performed=true` (comptage et `dbHash` inchangés avant/après).
- 6 288 documents, 262 zones, 24 horizons par zone et 24 heures cibles, clés logiques uniques, champs requis présents, dates d'entraînement exactes (`2025-01-01T00:00:00` → `2025-08-31T23:00:00`), provenance === run actif, `model_version=seasonal_blend_v2`, `model_type=seasonal_two_lag_blend`, paramètres conformes, `forecast_timestamp` cohérent.
- Statistiques de prédiction : 6 288 cellules finies, **0 prédiction nulle ou négative**, min **1,0**, max **680,89**, somme **151 556,039** ; repli documenté : 1 227 cellules renormalisées, 1 482 cellules sur profil seul, 0 zéro implicite (lag24 manquant 1 946 cellules, lag168 manquant 2 245 cellules).

### 4.2 Publication réelle et bascule atomique (A4/A5)

Preuve : `reports/evidence/mission015-1/v2-publication-validation.json` (`all_passed=true`, **20/20 contrôles PASS**) ; vérification indépendante : `reports/evidence/mission015-1/v2-verify.json` (`all_passed=true`).

- **Sauvegarde pré-bascule** : `/home/julius/backups/nyc-mobility-mission015-1/pre_v2_forecast_hourly_zone.jsonl`, 6 288 documents V1, 4 332 350 o, 4 index complets, digest canonique `cb3b98ddc61f8662265534173da0aa58a70e8feda6318c2eceadf35704fdd904`, SHA-256 fichier `7322f355a50a61c6e8c632f5302c072cea771b68ae424845d22d95992532422d`.
- **Staging** `forecast_hourly_zone_staging_yellow_2025_v001_seasonal_blend_v2_c7a56f90ad` : V1 6 288 + V2 6 288 = **12 576 documents**, 3 index recréés (`forecast_unique_logical_key` unique, `forecast_query_by_run_target`, `forecast_latest_model`), vérification 9/9 (complétude par zone/horizon, pas de doublon, valeurs valides, champs requis, index unique), état cible digest `bc11d43ee211ab478a4c7eef7896c8109f415b1d8613bd15f4c02e01e34b8ac2`.
- **Bascule atomique** : `renameCollection` avec `dropTarget=true` ; la collection active avant bascule était inchangée par rapport au staging (`source_unchanged_before_switch=true`) ; état après bascule : 12 576 docs, V1 6 288 (digest V1 inchangé `cb3b98dd…`), V2 6 288 (digest V2 == candidat `45b2e7d9…`, empreinte cœur == candidat), échantillon identique au candidat, valeurs finies non négatives, dates/provenance cohérentes.
- **Défaut API résolu** : `seasonal_blend_v2` (timestamp V2 `2027-01-02T04:11:26Z` postérieur à V1 `2026-12-31T13:01:35Z`).
- **Idempotence** : réexécution du staging sur le même artefact → `action=noop`, `inserted=0`, `skipped=6288`, puis `NOOP_CONFIRMED` (aucune activation, état inchangé).
- **Post-publication** : aucune collection temporaire (`leftover_temporary_collections=[]`), 3 index présents, `explain` `IXSCAN` (`forecast_unique_logical_key` 24 docs/24 clés, `forecast_query_by_run_target` 6 288/6 288, `forecast_latest_model` `LIMIT` + `PROJECTION_COVERED` + `IXSCAN` 1 clé/0 doc).
- **État final actif** vérifié après la mission : `forecast_hourly_zone=12576` (`seasonal_blend_v1=6288`, `seasonal_blend_v2=6288`), 6 collections inchangées par ailleurs, 3 index + `_id_`, aucune collection `*_staging_*` / `*_restore_*`.

## 5. Lot B — cohérence Redis et invalidation ciblée

Preuves : `reports/evidence/mission015-1/redis-post-publication-invalidation.json`, `reports/evidence/mission015-1/redis-version-coherence.json` (`all_passed=true`). Code : `src/cache/maintenance.py` (`SCAN` + `DEL` ciblé).

- **Audit cache** : cache-aside, clé `prefix:dataset_version:run_id:endpoint:params_triés`, `model_version` résolu inclus dans la clé **avant** construction, risque de collision V1/V2 absent, TTL configuré et observé 300 s, aucune commande globale utilisée.
- **Invalidation post-publication** : motif `nyc-mob:yellow_2025_v001:run_20261229T1842Z_m009_c:forecast:*` ; `scanned=0`, `matched=0`, `deleted_keys=[]`, `remaining=0` (cache vide au moment de l'opération), Redis final `DBSIZE=0` après la campagne de validation.
- **7/7 scénarios PASS** sur serveur uvicorn réel + Redis réel + MongoDB `nyc_mobility` :
  1. `1_miss_v2_default` — miss sans `model_version`, défaut résolu V2, 24 lignes, `cached=false`, première prédiction `120.211` ;
  2. `2_mongodb_read_on_miss` — lecture MongoDB constatée au miss ;
  3. `3_hit_v2` — second appel `cached=true`, TTL observé 300 s ;
  4. `4_explicit_v1` — `model_version=seasonal_blend_v1` renvoie V1 (première prédiction `118.429`), distincte de V2 ;
  5. `5_targeted_invalidation` — suppression ciblée de la seule clé `forecast` V2 du run/dataset, autres clés (`demand`, `overview`, V1) préservées ;
  6. `6_reread_after_invalidation` — relecture après invalidation : miss puis recréation correcte de la clé ciblée ;
  7. `7_key_isolation_v1_v2` — clés et réponses V1/V2 isolées sans collision.
- Aucune clé hors préfixe `nyc-mob:<dataset_version>:<run_id>:forecast:*` n'a été supprimée ; aucun `FLUSHDB`/`FLUSHALL`/`KEYS`.

## 6. Lot C — validation API et contrat

Preuve : `reports/evidence/mission015-1/api-version-validation.json` (`all_passed=true`, **10/10 contrôles PASS**) sur trois serveurs uvicorn réels (nominal, MongoDB injoignable, Redis injoignable). Contrat d'enveloppe et de `ForecastRow` inchangé.

| Contrôle | Résultat |
|---|---|
| Sans `model_version` | **V2** résolue par défaut, 24 lignes, champs de ligne inchangés, `meta.dataset_version=yellow_2025_v001`, `meta.run_id=run_20261229T1842Z_m009_c` |
| V2 explicite | V2 servie, lignes métier identiques au défaut |
| V1 explicite | `seasonal_blend_v1` conservée et servie (`model_type=seasonal_profile_blend`, première prédiction `87.301` vs V2 `82.53`) |
| Filtres zone et dates | `zone_id=4` → 24 lignes ; période 2025-11-01→2025-11-02 → 6 288 lignes ; 262 zones |
| Réponse vide | `2025-11-02` → `200`, `data=[]` (absence ≠ zéro, aucune prédiction inventée) |
| Paramètres invalides/inconnus | date invalide, période invalide, `to` manquant, `model_version` invalide → `400 INVALID_PARAMETER` ; `zone_id=99999` hors borne 1..265 → `400 INVALID_PARAMETER` ; modèle inconnu → `404 FORECAST_NOT_FOUND` |
| MongoDB indisponible | `/health` et `/forecast` → `503 MONGODB_UNAVAILABLE` (jamais une réponse vide valide) |
| Redis indisponible | fallback MongoDB : `/health` `redis="unavailable"`, `/forecast` → 200 V2, 24 lignes, `cached=false` aux deux appels |
| Provenance / observations-prédictions | provenance et distinction contrat inchangées ; l'API `demand` omet toujours les heures non observées |
| Contrat API | aucun champ ajouté/supprimé, aucun changement de contrat |

## 7. Lot D — dashboard et E2E réel

Preuve : `reports/evidence/mission015-1/dashboard-e2e-validation.json` (`all_passed=true`), rapport source `reports/evidence/mission015-1/e2e-local/real-backend-verification.json`, 16 captures PNG et `trace.zip` (13 115 475 o) dans `reports/evidence/mission015-1/e2e-local/`.

- **Exécution** : `E2E_EXTRA_FORECAST_MODEL=1 EXPECTED_FORECAST_MODEL_VERSION=seasonal_blend_v2 scripts/run_e2e_local.sh --evidence-dir reports/evidence/mission015-1/e2e-local` sur **fixture E2E isolée** (base éphémère supprimée, préfixe Redis dédié nettoyé par `SCAN`+`DEL`, ports 18080/15173), Chromium headless Playwright, **32/32 contrôles PASS**, **11/11 contrôles requis agrégés PASS**, `console_errors=[]`, `page_errors=[]`.
- **Adaptations outillage uniquement** : `scripts/seed_e2e_fixture.py` (fixture `seasonal_two_lag_blend` + paramètres V2 complets, option `--extra-forecast-model`), `scripts/run_e2e_local.sh` (flag `E2E_EXTRA_FORECAST_MODEL=1` et `EXPECTED_FORECAST_MODEL_VERSION`), `frontend/scripts/verify-real-backend.mjs` (version/type attendus paramétrables, provenance, état loading, `trace.zip`). **Aucun fichier `frontend/src` modifié** (`frontend_source_files_modified=[]`).
- **UI validée** : V2 affichée par défaut, version `seasonal_blend_v2` et type `seasonal_two_lag_blend` visibles, provenance dataset/run/origine/timestamp affichée, observations distinctes des prédictions, « Aucune observation » sans assimilation à zéro, état vide pour journée sans publication, état d'erreur 503 + récupération après retry, état de chargement observé, mention obligatoire 2025≠2026 présente ; **aucun sélecteur V1/V2 ajouté** (la version active est affichée dynamiquement depuis l'API).
- **Limite explicite** : l'E2E a été exécuté sur fixture isolée avec V2 publiée par défaut (deux versions présentes), **pas** sur la base active `nyc_mobility` ; la cohérence de la base active est prouvée par `v2-publication-validation.json`, `redis-version-coherence.json` et `api-version-validation.json`.

## 8. Lot E — rollback et runbook

Runbook : `docs/runbooks/forecast-model-publication-and-rollback.md`. Procédure de rollback définie avant la bascule dans l'architecture (`mission015-1-publication-architecture.md` §4), puis formalisée et **testée en environnement isolé non destructif**.

- **Principe** : vérifier la sauvegarde pré-bascule (comptage, digest, SHA-256), restaurer dans `forecast_hourly_zone_restore_<uuid>` avec les 3 index, valider empreinte/comptage/index, basculer atomiquement `renameCollection(dropTarget=true)` vers `forecast_hourly_zone`, invalider Redis de façon ciblée, vérifier l'API (défaut V1, V1 explicite 200, V2 explicite `404 FORECAST_NOT_FOUND`).
- **Test exécuté** : `scripts/validate_rollback_mission0151.py` ; preuve `reports/evidence/mission015-1/rollback-validation.json` (`all_passed=true`, **6/6 contrôles PASS**), base éphémère `nyc_mobility_it_rollback_2726670c53` + préfixe Redis isolé `nyc-mob-it-rollback-b45bf525` :
  1. `setup_v1_only_exact` — V1 seule exacte (6 288 docs, 3 index) ;
  2. `v2_deployed_isolated` — déploiement staged/atomique V2 dans la base isolée (12 576 docs) ;
  3. `api_default_v2_before_rollback` — API par défaut V2 avant rollback, clés Redis V1/V2 présentes ;
  4. `rollback_restores_v1_exact` — restauration exacte de la sauvegarde V1 (6 288 docs, digest `cb3b98dd…`, index restaurés) ;
  5. `api_default_v1_after_rollback` — API par défaut V1, V1 explicite 200, V2 explicite 404, clé Redis recréée sous `model_version=seasonal_blend_v1`, invalidation ciblée `matched=1`, `remaining=0` ;
  6. `active_database_untouched` — `dbHash` de `nyc_mobility` identique avant/après (`e8cd30f8d90b3206d1d9990d259ba1da`).
- **Nettoyage** : base isolée supprimée (`isolated_database_dropped=true`), préfixe Redis isolé nettoyé (`remaining=0`).
- **Statut honnête** : `rollback_tested_on_active_data=false` — le rollback n'a **jamais** été exécuté sur la base active `nyc_mobility` ; il y est seulement documenté et prêt, avec sauvegarde hors dépôt. La base active reste saine avec V1 + V2 publiées.

## 9. Phase finale — tests, lint, build et vérifications réellement exécutés

Commandes exécutées lors de la clôture (toutes réussies) :

| Vérification | Commande | Résultat |
|---|---|---|
| Tests unitaires Python | `.venv/bin/python -m pytest tests/unit -q` | **171 passed**, 1 avertissement `StarletteDeprecationWarning` (R-032) |
| Intégrations MongoDB/API/forecast | `NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest tests/integration/test_mongodb_api_integration.py tests/integration/test_forecast_integration.py tests/integration/test_forecast_deployment.py -q` | **18 passed** |
| Intégrations Redis réelles | `NYC_RUN_REDIS_INTEGRATION=1 .venv/bin/python -m pytest tests/integration/test_redis_cache_integration.py -q` | **6 passed** |
| Frontend lint / tests / build | `npm run lint && npm run test && npm run build` (dans `frontend/`) | lint 0 problème ; **45 tests passed / 6 fichiers** ; build production OK |
| Liens documentaires | `.venv/bin/python .github/scripts/check_readme_links.py` | tous les liens locaux valides |
| Validation JSON des preuves | script Python `json.load` sur `reports/evidence/mission015-1/*.json` | **9 JSON valides** |
| Format / espaces | `git diff --check` | aucun problème (`exit=0`) |
| État final MongoDB/Redis | lecture `pymongo`/`redis` | 6 collections, `forecast_hourly_zone=12576` (V1 6 288 + V2 6 288), 3 index, Redis `DBSIZE=0`, aucune collection temporaire |
| État Git | `git rev-parse HEAD`, `git status --short` | HEAD inchangé `9b27039751ac8d503fb88a20d01a50b732009c0d`, modifications/non-suivis non commités |

Commandes de production/validation exécutées pendant les lots (reprises du runbook) :

```bash
.venv/bin/python scripts/forecast_deployment.py candidate \
  --model-version seasonal_blend_v2 \
  --artifact /home/julius/backups/nyc-mobility-mission015-1/v2-candidate-documents.jsonl \
  --evidence reports/evidence/mission015-1/v2-prepublication-validation.json

.venv/bin/python scripts/forecast_deployment.py publish \
  --artifact /home/julius/backups/nyc-mobility-mission015-1/v2-candidate-documents.jsonl \
  --backup /home/julius/backups/nyc-mobility-mission015-1/pre_v2_forecast_hourly_zone.jsonl \
  --evidence reports/evidence/mission015-1/v2-publication-validation.json

.venv/bin/python scripts/forecast_deployment.py invalidate-cache \
  --dataset-version yellow_2025_v001 --run-id run_20261229T1842Z_m009_c \
  --endpoint forecast --evidence reports/evidence/mission015-1/redis-post-publication-invalidation.json

.venv/bin/python scripts/forecast_deployment.py verify \
  --dataset-version yellow_2025_v001 --model-version seasonal_blend_v2 \
  --evidence reports/evidence/mission015-1/v2-verify.json

.venv/bin/python scripts/validate_runtime_mission0151.py
.venv/bin/python scripts/validate_rollback_mission0151.py

E2E_EXTRA_FORECAST_MODEL=1 EXPECTED_FORECAST_MODEL_VERSION=seasonal_blend_v2 \
  scripts/run_e2e_local.sh --evidence-dir reports/evidence/mission015-1/e2e-local
```

**Non exécutés (et pourquoi)** :

- Pas de commit/push (interdiction explicite) ; donc aucun run CI GitHub Actions déclenché pour ce lot. La validation CI interviendra après autorisation de commit.
- Pas de rollback sur la base active `nyc_mobility` (test isolé uniquement, conformément au lot E) ; pas de suppression de V1.
- Pas d'E2E sur la base active (fixture isolée uniquement) ; pas de tests HDFS Lab B (hors périmètre, infrastructure non touchée).
- Pas de nouvelles preuves pour les Missions 014/014.1/014.2/015 : fichiers historiques intacts.

## 10. Risques, limites, dette et gouvernance des réserves

- **Rollback non testé sur données actives** : procédure validée seulement sur base éphémère/préfixe Redis isolés (`rollback_tested_on_active_data=false`). Le rollback réel reste une action d'exploitation conditionnée à un incident avéré et à une décision explicite ; sauvegarde pré-bascule conservée hors dépôt.
- **Atomicité MongoDB** : MongoDB standalone sans transactions multi-documents ; `renameCollection` est atomique côté serveur mais non transactionnel. Les garde-fous (staging validé, revalidation de l'état actif, empreinte vérifiée, refus en cas de changement) couvrent cette limite ; en cas d'anomalie post-bascule, le rollback par sauvegarde est prêt.
- **Cohérence Redis** : TTL 300 s et clé incluant `model_version` résolu ; invalidation ciblée `SCAN`+`DEL` exécutée à la publication et au rollback. Le cache reste volatile par décision D-10 ; Redis indisponible → fallback MongoDB testé.
- **Limites du modèle V2 (héritées de la Mission 015)** : décembre encore sous la naïve t-24 sur certains sous-segments (semaine, heures 15–22, buckets 51+), légères régressions validation heures creuses/faibles demandes et mars/avril ; prévisions rétrospectives 2025 uniquement, mention 2025≠2026 obligatoire ; R-022 `ACCEPTED` (absence ≠ zéro, incertitude structurelle conservée).
- **Dashboard** : pas de sélecteur V1/V2 (non justifié pour l'utilisation courante) ; la version active provient de l'API. La cohérence E2E V2 est établie sur fixture isolée, pas sur `nyc_mobility`.
- **Dette/qualité** : avertissement `StarletteDeprecationWarning` déjà suivi (R-032 `ACCEPTED`) ; aucun nouveau problème bloquant identifié, donc **aucune nouvelle réserve créée** et **aucun statut modifié**. Registre inchangé : **22 CLOSED / 10 ACCEPTED / 5 DEFERRED / 0 OPEN**.
- **Gouvernance** : worktree non commité ; HEAD `9b27039751ac8d503fb88a20d01a50b732009c0d` ; aucun push. Toutes les preuves historiques `reports/evidence/mission014*` et `mission015/` sont préservées intactes.

## 11. Fichiers modifiés/créés, preuves et documentation

### Code et scripts (Mission 015.1)

- Créés : `src/forecasting/deployment.py`, `scripts/forecast_deployment.py`, `src/cache/maintenance.py`.
- Créés (validation) : `scripts/validate_runtime_mission0151.py`, `scripts/validate_rollback_mission0151.py`.
- Modifiés (outillage E2E uniquement) : `scripts/seed_e2e_fixture.py`, `scripts/run_e2e_local.sh`, `frontend/scripts/verify-real-backend.mjs`. Aucun fichier `frontend/src` modifié.
- Tests créés : `tests/unit/test_forecasting_deployment.py`, `tests/unit/test_cache_maintenance.py`, `tests/integration/test_forecast_deployment.py`.

### Documentation (Mission 015.1)

- Créés : `docs/reviews/mission015-1-initial-audit.md`, `docs/reviews/mission015-1-publication-architecture.md`, `docs/reviews/mission015-1-final-report.md`, `docs/runbooks/forecast-model-publication-and-rollback.md`.
- Mis à jour : `docs/README.md`, `docs/reviews/README.md`, `reports/README.md`, `docs/10-open-decisions-and-risks.md`, `docs/12-docker-environment.md` (état courant et renvois runbook ; statuts des réserves inchangés).

### Preuves versionnées (`reports/evidence/mission015-1/`)

| Fichier | Contenu |
|---|---|
| `prepublication-state.json` | état lecture seule avant publication (Git/MongoDB/Redis/collections/run actif/empreinte V1/dbHash) |
| `v2-prepublication-validation.json` | candidat V2 validé sans écriture (15/15, artefact, statistiques, provenance) |
| `v2-publication-validation.json` | sauvegarde, staging, activation atomique, idempotence, post-publication, `explain` (20/20) |
| `v2-verify.json` | vérification active indépendante (12 576 docs, 3 index, défaut V2) |
| `redis-post-publication-invalidation.json` | invalidation ciblée post-publication (motif, 0 clé, cache vide) |
| `redis-version-coherence.json` | audit cache + 7 scénarios Redis réels PASS |
| `api-version-validation.json` | 10 contrôles API réels PASS (nominal, MongoDB/Redis indisponibles) |
| `dashboard-e2e-validation.json` + `e2e-local/` | E2E Playwright V2 32/32, 11 contrôles requis, 16 captures PNG, `trace.zip`, `real-backend-verification.json`, logs |
| `rollback-validation.json` | test rollback isolé 6/6 PASS, nettoyage, base active intacte, `rollback_tested_on_active_data=false` |

### Artefacts hors dépôt (`/home/julius/backups/nyc-mobility-mission015-1/`)

- `v2-candidate-documents.jsonl` — 6 288 documents V2, 4 961 177 o, SHA-256 `45b2e7d944045dba78c93938dce94fad2a348340329ecbc9e068cfa36d515009`.
- `pre_v2_forecast_hourly_zone.jsonl` — sauvegarde V1 pré-bascule, 6 288 documents, 4 332 350 o, digest `cb3b98ddc61f8662265534173da0aa58a70e8feda6318c2eceadf35704fdd904`, SHA-256 `7322f355a50a61c6e8c632f5302c072cea771b68ae424845d22d95992532422d`.

## 12. Verdict final et suites

**Verdict : GO WITH RESERVATIONS.**

- **Critères remplis** : Phase 0 et 8 préconditions PASS ; architecture A/B justifiée et option B implémentée ; candidat V2 validé avant toute écriture ; publication réelle idempotente/atomique sans état partiel actif, V1 conservée, provenance traçable, preuve A3/A5 ; audit Redis et invalidation ciblée uniquement, 7/7 scénarios PASS ; API 10/10 contrôles PASS sans changement de contrat ; dashboard V2 par défaut, provenance/observation-prédiction/absence≠zéro/états validés en E2E réel 32/32 sur fixture isolée, sans sélecteur V1/V2 ni modification `frontend/src` ; rollback défini avant publication, testé en environnement isolé non destructif 6/6 PASS et documenté dans un runbook ; tests/lint/build/liens/JSON/`git diff --check` OK ; aucune preuve historique altérée, aucun statut de réserve modifié, aucun commit/push.
- **Réserves explicites** : rollback testé uniquement en isolation (`rollback_tested_on_active_data=false`) ; E2E exécuté sur fixture isolée et non sur `nyc_mobility` ; limites résiduelles du modèle V2 et de la sémantique des heures absentes héritées de la Mission 015 ; avertissement `StarletteDeprecationWarning` déjà suivi (R-032).
- **Suite** : attendre l'autorisation explicite de l'utilisateur avant tout commit/push (puis observer la CI) ; n'exécuter un rollback sur la base active qu'en cas d'incident avéré et de décision explicite, en suivant `docs/runbooks/forecast-model-publication-and-rollback.md` ; conserver la sauvegarde pré-bascule hors dépôt ; aucune autre action n'est requise pour le fonctionnement actuel (V2 servie par défaut, V1 disponible explicitement).
