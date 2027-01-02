# Mission 015.1 — Architecture de publication et de rollback de `seasonal_blend_v2`

**Date :** 2027-01-02  
**Objet :** choisir et documenter l'opération de déploiement de `seasonal_blend_v2` dans `forecast_hourly_zone` (MongoDB standalone), préserver `seasonal_blend_v1`, garantir la cohérence MongoDB → Redis → API → dashboard et définir le rollback avant toute bascule.  
**Références :** `docs/reviews/mission015-1-initial-audit.md`, `docs/reviews/mission015-forecast-model-selection.md`, `reports/evidence/mission015-1/prepublication-state.json`, ADR-008 (prévisions), D-10 (Redis), D-12 (API).

---

## 1. État de départ et contraintes

| Contrainte | Conséquence de conception |
|---|---|
| MongoDB local **standalone** (`setName=None`) | Pas de transactions multi-documents ; l'atomicité doit reposer sur une opération de métadonnées (`renameCollection`) ou un protocole de bascule réversible. |
| `forecast_hourly_zone` contient déjà 6 288 documents V1 (`seasonal_blend_v1`, run `run_20261229T1842Z_m009_c`, dataset `yellow_2025_v001`) | V1 doit être conservée intégralement pendant et après la publication V2 ; le rollback ne doit jamais dépendre d'une suppression de V1. |
| Clé logique unique `(dataset_version, model_version, pickup_location_id, target_hour)` | V1 et V2 coexistent nativement ; aucune migration de schéma n'est nécessaire. |
| Défaut API = `find_latest_model_version` trié par `forecast_timestamp` desc puis `model_version` desc | La version publiée avec le `forecast_timestamp` le plus récent devient le défaut **sans changement de contrat**. |
| Contrat API/UI inchangé (`ForecastRow`, `filters.model_version`, `metadata.modelVersion`) | Aucune modification de code API/UI n'est requise pour servir V2 par défaut. |
| Redis cache-aside, clés incluant `model_version` résolu, TTL 300 s | Pas de collision V1/V2 dans les clés, mais les entrées de l'ancien défaut peuvent subsister : invalidation **ciblée** obligatoire après bascule (et rollback), jamais `FLUSHDB`/`FLUSHALL`. |
| Aucun `mongodump`/`mongorestore` installé | Sauvegarde via export BSON étendu JSON Lines (`json_util`) et restauration via `insert_many` + index, hors collection active. |

---

## 2. Options comparées

### Option A — Publication directe simultanée V1 + V2 (réutiliser `publish_forecast`)

Écrire les 6 288 documents V2 dans la collection active avec `ReplaceOne`/upsert par lots, en conservant V1.

| Critère | Évaluation |
|---|---|
| Atomicité | **Faible** : `bulk_write` par lots de 1 000 non transactionnels. Un échec au lot 3 laisse ~2 000 documents V2 visibles via `model_version=seasonal_blend_v2` et, si le `forecast_timestamp` est déjà le plus récent, V2 partielle devient le défaut API. |
| Simplicité | Élevée (code existant `publish_forecast`). |
| Doublons | Clé `_id` déterministe + index unique : pas de doublons logiques, mais possibilité d'état partiel incomplet. |
| Compatibilité API | Bonne (même schéma), mais API peut servir un état partiel pendant l'écriture. |
| Coût | Faible (6 288 upserts). |
| Rollback | Nécessite une sauvegarde externe et une réécriture complète (retour à V1 seul) ou la suppression ciblée des docs V2 ; en cas d'échec partiel, l'état actif n'est pas connu sans contrôle complet. |
| Redis | Invalidation ciblée nécessaire ; pendant l'écriture, un hit/miss peut mettre en cache une réponse V2 partielle (TTL 300 s). |

### Option B — Staging isolé + bascule atomique `renameCollection` (retenue)

1. Générer et valider un artefact candidat V2 complet (6 288 documents) **sans écriture** dans `forecast_hourly_zone`.
2. Sauvegarder la collection active complète (JSON Lines BSON étendu, empreinte SHA-256, comptage, index) hors dépôt.
3. Construire une collection **staging** `forecast_hourly_zone_staging_<dataset>_<model>_<uuid>` contenant **l'état cible complet** : documents V1 existants conservés + documents V2 candidats, index identiques (`forecast_unique_logical_key` unique, `forecast_query_by_run_target`, `forecast_latest_model`).
4. Valider intégralement le staging : `validate_forecast_documents`, `verify_publication` (6 288 V2, 262 zones × 24 horizons, unicité, champs, valeurs), comptage total 12 576, empreinte canonique == empreinte cible calculée, index identiques.
5. Revalider que la collection active n'a pas changé depuis le staging (empreinte + comptage) et que le staging correspond toujours à l'état validé.
6. **Bascule atomique** : `db.admin.command("renameCollection", "<db>.<staging>", to="<db>.forecast_hourly_zone", dropTarget=True)`. MongoDB exécute le remplacement de collection comme une opération de métadonnées : aucun état intermédiaire avec V2 partielle n'est visible par les lecteurs ; la collection active devient exactement l'état cible validé.
7. Vérifier l'état actif post-bascule (empreinte, comptage, `verify_publication`, index, résolution du défaut = V2, absence de collection temporaire résiduelle).
8. Réexécuter le staging sur le même artefact : `plan_publication` renvoie `noop`, aucune écriture n'est effectuée, l'état actif est confirmé inchangé (`NOOP_CONFIRMED`) — preuve d'idempotence.
9. Invalider **ciblée** les clés Redis `prefix:dataset_version:run_id:forecast:*` via `SCAN` + `DEL`.

| Critère | Évaluation |
|---|---|
| Atomicité | **Forte** : la collection active n'est jamais modifiée avant la bascule ; la bascule est une seule opération de métadonnées atomique. |
| Simplicité | Moyenne : module `src/forecasting/deployment.py` + CLI `scripts/forecast_deployment.py` ; opérations explicites et testées. |
| Doublons | Index unique identique recréé sur le staging + validation d'unicité avant bascule ; aucun doublon possible. |
| Compatibilité API | **Excellente** : schéma et contrat inchangés ; l'API voit soit l'état V1 seul avant bascule, soit l'état V1+V2 complet après. |
| Coût | Stockage temporaire ~2× la collection (~12 576 docs), insertion de 12 576 docs en staging + build de 3 index : quelques secondes ; négligeable à cette échelle. |
| Rollback | **Exact et réversible** : sauvegarde pré-bascule restaurée dans une collection temporaire `forecast_hourly_zone_restore_<uuid>` (validation empreinte/comptage/index), puis même bascule atomique `renameCollection(dropTarget=true)`. Aucune suppression de V1 n'est jamais nécessaire. |
| Redis | Invalidation ciblée après bascule et après rollback ; les clés incluent `model_version`, donc V1 explicite et V2 explicite sont isolées. |

### Décision

**Option B retenue** pour la publication réelle et pour le rollback : c'est la seule option qui garantit l'absence d'état partiellement actif sur MongoDB standalone, tout en conservant V1 et le contrat API/UI. `publish_forecast` reste utilisé pour les tests historiques et les publications unitaires en base éphémère ; l'opération de déploiement Mission 015.1 passe par `stage_publication` + `activate_staged_publication`.

---

## 3. Séquence de déploiement (Lot A)

| Étape | Commande / fonction | Garde-fou |
|---|---|---|
| A3 candidat | `scripts/forecast_deployment.py candidate --artifact <hors dépôt> --evidence reports/evidence/mission015-1/v2-prepublication-validation.json` | `generate_candidate_documents` en lecture seule ; preuve `no_publication_performed` (comptage + `dbHash` identiques avant/après). |
| A4 sauvegarde | incluse dans `publish` : `export_collection_backup` | Refus d'écraser une sauvegarde existante sans option explicite. |
| A4 staging | `stage_publication` | Validation documentaire + intégrité + empreinte ; nettoyage ciblé du staging en cas d'échec. |
| A4 bascule | `activate_staged_publication` | Refuse si la collection active ou le staging a changé ; `renameCollection` atomique ; vérification post-bascule. |
| A4 idempotence | second `stage_publication` + `activate_staged_publication` | `NOOP` + `NOOP_CONFIRMED`, zéro écriture. |
| A5 preuve | `reports/evidence/mission015-1/v2-publication-validation.json` | Comptages V1/V2, empreintes, index, dates, valeurs, échantillon comparé, `explain`, défaut = V2. |
| B cache | `scripts/forecast_deployment.py invalidate-cache` | `SCAN`/`DEL` limité à `prefix:dv:run:forecast:*` ; jamais `FLUSHDB`/`FLUSHALL`. |

### Identification de la version publiée

- `model_version="seasonal_blend_v2"`, `model_type="seasonal_two_lag_blend"`, `model_params` 0,6/0,1/0,3 + alphas 1,0/1,0 + politique de repli.
- Même provenance source : `dataset_version="yellow_2025_v001"`, `run_id="run_20261229T1842Z_m009_c"`, `forecast_origin="2025-10-31T23:00:00"`, cibles `2025-11-01T00:00:00..23:00:00`, entraînement `2025-01-01` → `2025-08-31`, `timezone="America/New_York"`.
- `forecast_timestamp` / `generated_at` postérieurs à V1 (`2026-12-31T13:01:35Z`) : V2 devient le défaut API par tri `forecast_timestamp desc`.

---

## 4. Rollback (Lot E)

Procédure définie avant publication, documentée dans `docs/runbooks/forecast-model-publication-and-rollback.md` :

1. **Identifier V2** : filtre `model_version="seasonal_blend_v2"` ; vérifier comptage et empreinte dans la preuve de publication (et `verify`).
2. **Sauvegarde pré-bascule** : `pre_v2_forecast_hourly_zone.jsonl` (hors dépôt, ex. `/home/julius/backups/nyc-mobility-mission015-1/`), avec digest SHA-256 et comptage.
3. **Restaurer V1 comme état actif sans supprimer la sauvegarde** : `scripts/forecast_deployment.py rollback --backup ... --evidence ...` → restauration dans `forecast_hourly_zone_restore_<uuid>`, vérification empreinte/comptage/index, bascule atomique `renameCollection(dropTarget=true)`. L'état actif redevient exactement V1 seul (même empreinte que pré-publication).
4. **Invalider Redis de façon ciblée** : `scripts/forecast_deployment.py invalidate-cache --run-id run_20261229T1842Z_m009_c` (préfixe `nyc-mob`, endpoint `forecast`).
5. **Vérifier l'API** : requête sans `model_version` → V1 ; `model_version=seasonal_blend_v1` → V1 ; `model_version=seasonal_blend_v2` → 404 `FORECAST_NOT_FOUND`.
6. **Test isolé obligatoire** : le rollback est rejoué sur une base éphémère `nyc_mobility_it_rollback_<uuid>` (V1 publiée via `publish_forecast`, sauvegarde, déploiement V2, vérification défaut V2, rollback, vérification défaut V1 + API) — preuve `reports/evidence/mission015-1/rollback-validation.json`. Aucun rollback destructif n'est exécuté sur la base active `nyc_mobility` après publication contrôlée.

---

## 5. Traitement du cache Redis

- Audit : clé = `prefix:dataset_version:run_id:forecast:from=...:model_version=<résolu>:to=...[zone_id=...]`, TTL 300 s ; `model_version` est résolu (défaut ou explicite) **avant** construction de la clé → pas de collision V1/V2.
- Risque résiduel : une entrée mise en cache avant bascule pour une requête « défaut » est stockée sous `model_version=seasonal_blend_v1` ; après bascule, une requête par défaut résout V2 et utilise une clé `model_version=seasonal_blend_v2` distincte. L'invalidation ciblée des clés `forecast` du dataset/run est néanmoins exécutée à la publication et au rollback pour éviter toute provenance périmée et satisfaire le critère de cohérence.
- Aucune commande globale (`FLUSHDB`, `FLUSHALL`, `KEYS`) n'est utilisée ; seules `SCAN` + `DEL` restreints au motif du run/dataset/endpoint le sont.

---

## 6. Risques résiduels

- `renameCollection` est atomique côté serveur MongoDB mais n'est pas couvert par une transaction (standalone) ; les lectures concurrentes voient l'ancienne ou la nouvelle collection, jamais un mélange. Après `renameCollection`, une vérification complète est exécutée et l'état actif reste la collection cible ; en cas d'anomalie, le rollback par sauvegarde est prêt.
- Une écriture concurrente par l'ancien pipeline `publish_forecast` entre le staging et la bascule est détectée (refus si empreinte active changée).
- La fenêtre de cache TTL 300 s est maîtrisée par l'invalidation ciblée ; une panne Redis déclenche le fallback MongoDB déjà testé.
