# Runbook — Publication et rollback d'une version de modèle de prévision

**Périmètre :** collection MongoDB `forecast_hourly_zone`, cache Redis, API `/api/v1/analytics/forecast`, dashboard Forecast.  
**Cible actuelle :** publication de `seasonal_blend_v2` (`seasonal_two_lag_blend`) en conservant `seasonal_blend_v1` (`seasonal_profile_blend`), run actif `run_20261229T1842Z_m009_c`, dataset `yellow_2025_v001`.  
**Environnement :** MongoDB local **standalone** (pas de transactions multi-documents) → déploiement par **staging isolé + bascule atomique `renameCollection`**, jamais par écriture directe en collection active.  
**Preuves de référence :** `reports/evidence/mission015-1/` (`v2-prepublication-validation.json`, `v2-publication-validation.json`, `redis-version-coherence.json`, `api-version-validation.json`, `rollback-validation.json`, `dashboard-e2e-validation.json`).

---

## 1. Principes et interdits

- **Ne jamais** écrire V2 directement dans `forecast_hourly_zone` avec `publish_forecast` (écriture par lots non transactionnelle = risque d'état partiel actif).
- **Ne jamais** supprimer V1 avant que V2 soit validée et vérifiée ; V1 reste sélectionnable par `model_version=seasonal_blend_v1`.
- **Ne jamais** utiliser `FLUSHDB`, `FLUSHALL` ou `KEYS` sur Redis ; l'invalidation est **ciblée** : `SCAN` + `DEL` sur `nyc-mob:<dataset_version>:<run_id>:forecast:*`.
- **Ne jamais** modifier les preuves historiques `reports/evidence/mission014*` / `mission015/` ni les résultats d'évaluation.
- **Ne jamais** committer/pousser sans autorisation explicite ; HEAD de référence reste `9b27039751ac8d503fb88a20d01a50b732009c0d` tant qu'aucun commit n'est autorisé.
- Sauvegarde et artefact candidat sont stockés **hors dépôt** (`/home/julius/backups/nyc-mobility-mission015-1/`).

---

## 2. Identifier la version publiée

| Élément | V1 | V2 |
|---|---|---|
| `model_version` | `seasonal_blend_v1` | `seasonal_blend_v2` |
| `model_type` | `seasonal_profile_blend` | `seasonal_two_lag_blend` |
| `model_params` clés | `alpha_zone_hour`, `alpha_zone_hour_dow`, `weekly_lag_weight`, `lag_hours` | idem + `profile_weight=0.6`, `lag24_weight=0.1`, `lag168_weight=0.3`, `fallback_policy` |
| Défaut API | si `forecast_timestamp` max | oui après publication (timestamp postérieur à V1) |
| Provenance | `dataset_version=yellow_2025_v001`, `run_id=run_20261229T1842Z_m009_c`, `forecast_origin=2025-10-31T23:00:00`, cibles `2025-11-01T00:00:00..23:00:00` | identique |

Le défaut API est résolu par `ForecastRepository.find_latest_model_version` : tri `forecast_timestamp desc`, puis `model_version desc`. La version publiée avec le timestamp le plus récent devient le défaut **sans changement de contrat**.

---

## 3. Procédure de publication (staging + bascule atomique)

### 3.1 Préconditions

```bash
cd "/home/julius/Documents/Ecole-IA-ML/03-Projets/Big Data et Bases de Données NoSQL/NYC_Urban_Mobility_Intelligence"
docker compose ps                      # nyc-mobility-mongodb, nyc-mobility-redis healthy ; Lab B intact
curl -sf http://127.0.0.1:8000/health  # si API lancée
```
Vérifier : un seul run `SUCCEEDED` actif, `forecast_hourly_zone` V1 = 6 288 documents, 262 zones × 24 horizons, Redis répond `PING`.

### 3.2 Générer et valider le candidat (aucune écriture)

```bash
.venv/bin/python scripts/forecast_deployment.py candidate \
  --model-version seasonal_blend_v2 \
  --artifact /home/julius/backups/nyc-mobility-mission015-1/v2-candidate-documents.jsonl \
  --evidence reports/evidence/mission015-1/v2-prepublication-validation.json
```
Attendu : `all_passed=true`, 6 288 documents, 262 zones, 24 horizons, `model_version=seasonal_blend_v2`, `model_type=seasonal_two_lag_blend`, paramètres 0,6/0,1/0,3 + alphas 1,0/1,0, `no_publication_performed=true` (comptage et `dbHash` inchangés).

### 3.3 Sauvegarder, stager, basculer, vérifier

```bash
.venv/bin/python scripts/forecast_deployment.py publish \
  --artifact /home/julius/backups/nyc-mobility-mission015-1/v2-candidate-documents.jsonl \
  --backup /home/julius/backups/nyc-mobility-mission015-1/pre_v2_forecast_hourly_zone.jsonl \
  --evidence reports/evidence/mission015-1/v2-publication-validation.json
```
Le script :
1. refuse d'écraser une sauvegarde existante (sauf `--overwrite-backup` explicite) ;
2. exporte la collection active complète (JSON Lines BSON étendu, empreinte SHA-256, comptage, index) ;
3. construit `forecast_hourly_zone_staging_<dataset>_<model>_<uuid>` avec **V1 conservée + V2 candidate** (12 576 documents) et les 3 index identiques ;
4. valide le staging (`verify_publication`, comptage, empreinte) sans modifier la collection active ;
5. revalide que la collection active n'a pas changé depuis le staging ;
6. bascule atomiquement par `renameCollection` avec `dropTarget=true` ;
7. vérifie l'état actif après bascule et l'absence de collection temporaire ;
8. réexécute le staging à l'identique → `NOOP` + `NOOP_CONFIRMED` (idempotence, zéro écriture).

Attendu : `all_passed=true`, `seasonal_blend_v1=6288`, `seasonal_blend_v2=6288`, total `12576`, empreinte V1 inchangée, empreinte V2 == candidat, échantillon identique, défaut résolu = `seasonal_blend_v2`, 3 index présents.

### 3.4 Invalidation Redis ciblée

```bash
.venv/bin/python scripts/forecast_deployment.py invalidate-cache \
  --dataset-version yellow_2025_v001 \
  --run-id run_20261229T1842Z_m009_c \
  --endpoint forecast \
  --evidence reports/evidence/mission015-1/redis-post-publication-invalidation.json
```
Motif exact : `nyc-mob:yellow_2025_v001:run_20261229T1842Z_m009_c:forecast:*`. Aucune autre clé (autres endpoints, autres runs, autres préfixes) n'est supprimée.

### 3.5 Vérification post-publication

```bash
.venv/bin/python scripts/forecast_deployment.py verify \
  --dataset-version yellow_2025_v001 --model-version seasonal_blend_v2 \
  --evidence reports/evidence/mission015-1/v2-verify.json
.venv/bin/python scripts/validate_runtime_mission0151.py   # Redis 7 scénarios + API 10 contrôles
```
Vérifier dans l'API :
- `GET /api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01` → défaut `seasonal_blend_v2` ;
- `...&model_version=seasonal_blend_v1` → V1 servie ;
- `...&model_version=seasonal_blend_v2` → V2 servie ;
- `...&from=2025-11-02&to=2025-11-02` → `data: []` (absence ≠ zéro).

### 3.6 Dashboard

- Démarrer API + frontend, ou lancer l'E2E isolé :
  ```bash
  E2E_EXTRA_FORECAST_MODEL=1 EXPECTED_FORECAST_MODEL_VERSION=seasonal_blend_v2 \
    scripts/run_e2e_local.sh --evidence-dir reports/evidence/mission015-1/e2e-local
  ```
- Vérifier que la vue Forecast affiche `seasonal_blend_v2` (version active), `seasonal_two_lag_blend`, provenance (dataset/run/origine/timestamp) et « Aucune observation » sans zéro implicite.

---

## 4. Procédure de rollback

### 4.1 Quand déclencher

Anomalie bloquante après bascule : défaut API incorrect, erreur d'intégrité, corruption de collection active, régression fonctionnelle avérée. En cas de doute, l'état actif reste fonctionnel (V1 + V2 présentes) ; le rollback ne doit être déclenché qu'après décision explicite.

### 4.2 Identification et préparation

1. Identifier V2 : `model_version="seasonal_blend_v2"` dans `forecast_hourly_zone` ; comptage attendu 6 288 ; vérifier l'empreinte publiée dans `v2-publication-validation.json` (`post_publication.v2_stored.canonical_sha256`).
2. Vérifier la sauvegarde pré-bascule : `/home/julius/backups/nyc-mobility-mission015-1/pre_v2_forecast_hourly_zone.jsonl`, comptage 6 288, digest `cb3b98ddc61f8662265534173da0aa58a70e8feda6318c2eceadf35704fdd904`, `sha256` de fichier `7322f355a50a61c6e8c632f5302c072cea771b68ae424845d22d95992532422d`.
3. Ne pas supprimer V1 ni l'artefact candidat ; ne pas toucher aux autres collections (`demand_hourly_zone`, `pipeline_runs`, `zones`, etc.).

### 4.3 Restaurer l'état pré-bascule (atomique)

```bash
.venv/bin/python scripts/forecast_deployment.py rollback \
  --backup /home/julius/backups/nyc-mobility-mission015-1/pre_v2_forecast_hourly_zone.jsonl \
  --evidence reports/evidence/mission015-1/rollback-real.json
```
Le script :
1. charge la sauvegarde et vérifie son empreinte/comptage attendus ;
2. reconstruit une collection temporaire `forecast_hourly_zone_restore_<uuid>` + 3 index, vérifie empreinte/comptage ;
3. bascule atomiquement `renameCollection(dropTarget=true)` vers `forecast_hourly_zone` ;
4. vérifie que l'état actif est exactement la sauvegarde V1 seule.

### 4.4 Invalider Redis de façon ciblée

```bash
.venv/bin/python scripts/forecast_deployment.py invalidate-cache \
  --dataset-version yellow_2025_v001 \
  --run-id run_20261229T1842Z_m009_c \
  --endpoint forecast \
  --evidence reports/evidence/mission015-1/redis-post-rollback-invalidation.json
```

### 4.5 Vérifier l'API après rollback

- `GET /api/v1/analytics/forecast?from=2025-11-01&to=2025-11-01&zone_id=161` → `filters.model_version="seasonal_blend_v1"`, lignes `seasonal_blend_v1`, `model_type=seasonal_profile_blend`.
- `...&model_version=seasonal_blend_v1` → 200.
- `...&model_version=seasonal_blend_v2` → 404 `FORECAST_NOT_FOUND`.
- `verify --model-version seasonal_blend_v1` → `all_passed=true`.
- Dashboard : la vue Forecast affiche `seasonal_blend_v1`.

### 4.6 Re-publication ultérieure

Après correction, reprendre la procédure §3 avec un nouvel artefact candidat (nouveau `forecast_timestamp`), une nouvelle sauvegarde (nom horodaté, sans écraser la sauvegarde d'origine) et le même mécanisme staging + bascule. Le rollback reste rejouable tant que la sauvegarde est conservée.

---

## 5. Reprise après échec partiel

| Situation | État de la collection active | Action |
|---|---|---|
| Échec pendant `candidate` | Inchangée (lecture seule) | Corriger et relancer ; aucun staging créé. |
| Échec pendant le remplissage/validation du staging | Inchangée ; staging nettoyé par le script | Relancer `publish` avec un nouveau nom de staging ; vérifier absence de collection `forecast_hourly_zone_staging_*` résiduelle (le cas échéant, la supprimer uniquement après inspection). |
| Échec avant `renameCollection` (garde-fou : active ou staging modifié) | Inchangée | Ne pas forcer ; relancer un nouveau staging complet après remise à l'état de référence. |
| `renameCollection` échoué | Inchangée (opération atomique) | Vérifier les logs MongoDB ; le staging reste disponible pour inspection ou nettoyage ciblé. |
| Anomalie détectée après bascule | V1 + V2 (état complet cohérent) | Déclencher le rollback §4 vers la sauvegarde pré-bascule, puis invalider Redis ciblé et vérifier l'API. |

---

## 6. Validation du rollback en environnement isolé (Lot E)

Le rollback a été testé de bout en bout **sans toucher à la base active**, sur une base éphémère `nyc_mobility_it_rollback_<uuid>` et un préfixe Redis isolé `nyc-mob-it-rollback-<uuid>` :

```bash
.venv/bin/python scripts/validate_rollback_mission0151.py
```

Scénario vérifié (`reports/evidence/mission015-1/rollback-validation.json`) :
1. installation de la sauvegarde V1 exacte (6 288 docs, 3 index) ;
2. déploiement staged/atomique V2 (12 576 docs, défaut API V2, clés Redis isolées V1/V2) ;
3. invalidation Redis ciblée ;
4. rollback atomique vers la sauvegarde V1 (6 288 docs, empreinte identique, index restaurés) ;
5. API par défaut → V1, V1 explicite → 200, V2 explicite → 404 `FORECAST_NOT_FOUND`, clé Redis recréée avec `model_version=seasonal_blend_v1` ;
6. `dbHash` de la base active `nyc_mobility` identique avant/après le test.

**Statut :** rollback testé en environnement isolé uniquement ; aucun rollback destructif n'a été exécuté sur les données actives `nyc_mobility`.
