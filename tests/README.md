# Tests — état actuel

**État au 2026-12-31 (Mission 014.1)** : **159 tests unitaires Python** passent (`.venv/bin/python -m pytest -q` → `159 passed, 27 skipped, 1 warning`, dont 28 tests forecasting/API forecast + 2 tests rolling-origin), **22 tests d'intégration opt-in** passent sur bases éphémères isolées (`NYC_RUN_MONGO_INTEGRATION=1`, `NYC_RUN_REDIS_INTEGRATION=1` : 12 MongoDB/API dont isolation d'un autre `dataset_version`, 6 Redis réel + MongoDB éphémère + API, 4 forecast dont isolation de deux `model_version`), **45 tests frontend** (6 fichiers Vitest/Testing Library) et une vérification Playwright **30/30** sur fixture E2E déterministe isolée (`reports/evidence/mission014-1/e2e-local/`), **37 tests JUnit Java** passent via Maven (`35` dans `jobs/analytics-mapreduce`, `2` dans `poc/wordcount`), et **5 tests d'intégration HDFS** restent exécutables contre le Lab B réel (opt-in via `NYC_RUN_INTEGRATION=1` ; non relancés en Mission 014.1). Les tests utilisent des fixtures déterministes (`tests/fixtures/build_fixtures.py`, 12 lignes variante C, 2 row groups 7+5, anomalies contrôlées), des fichiers Parquet temporaires, et des faux clients Redis / faux dépôts en mémoire (`tests/cache_fakes.py`) pour les tests unitaires sans service.

## 1. Tests unitaires Python (`tests/unit/`)

| Fichier | Nb | Couverture |
|---|---:|---|
| `tests/unit/test_hdfs_utils.py` | 43 | validation des composants et chemins (S-09) : `validate_run_id`, `validate_dataset_version`, `validate_hdfs_path` ; parsing robuste de `hdfs dfs -df` (format réel Hadoop 3.5.0 sans colonne « Mounted on », chiffres dans le filesystem/point de montage, sorties malformées) |
| `tests/unit/test_quality_batches.py` | 6 | bornes/offsets des lots, `batch_size` invalide, writer borné, mauvais schéma refusé, nettoyage du téléchargement HDFS (faux client, succès et erreur) |
| `tests/unit/test_quality_canonical.py` | 3 | schéma staging 25 colonnes (20 canoniques + 5 provenance), harmonisation sans perte/anomalies préservées, schéma non variante C refusé |
| `tests/unit/test_quality_cli_and_layout.py` | 5 | CLI échantillon borné avec sortie Parquet/JSON, CLI répertoire fixtures, `--max-rows` obligatoire en HDFS, layout HDFS idempotent, refus d'un chemin non répertoire |
| `tests/unit/test_quality_partition.py` | 3 | réconciliation 12 = 10 + 2 avec masques **synthétiques** `TEST_ONLY_*`, motifs multiples, flags comptés sur lignes valides, partition unique, erreur de réconciliation, masques invalides refusés |
| `tests/unit/test_quality_profile.py` | 1 | profilage lot par lot (2 lots) identique au profilage en un lot ; nulls, bornes, zones 264/265 |
| `tests/unit/test_quality_production_policy.py` | 8 | règles D-05/D-06/D-14 (`src/quality/policy.py`), hash doublon, features, schéma clean, et régressions Mission 010 : refus d'écrasement `--local-output` sans `--overwrite-local-output`, rejet mois inconnu/doublon, échec précoce non masqué (`output_root` non lié) |
| `tests/unit/test_analytics_validation.py` | 10 | validation/réconciliation des sorties Job A/Job B, échantillon indépendant, régressions Mission 010 (distance/durée non finie, comptage OD non partitionné), **et détection des clés dupliquées entre partitions Job A/OD par fusion k-way (tout en acceptant des partitions disjointes aux plages recouvrantes)** |
| `tests/unit/test_publish_mongodb.py` | 8 | publication MongoDB idempotente/versionnée, index, rédaction URI dans les manifestes, échec structuré sur manifeste invalide |
| `tests/unit/test_api_validation.py` | 6 | Mission 011 : dates ISO strictes, `from <= to`, plage max 31 jours, bornes zone/granularité/limit/page, normalisation borough, période précédente de même durée, règles D-12 (référence nulle, < 20, variation positive/négative) |
| `tests/unit/test_api_services.py` | 9 | Mission 011 : run actif et 404 `NO_ACTIVE_RUN`, appels analytiques limités au couple `dataset_version`+`run_id`, filtre borough/zone, recalcul des moyennes depuis sommes/counts (jamais moyenne de moyennes), `median_duration_min=null`, overview et comparaison D-12, pagination OD, sérialisation d'enveloppe/avertissement |
| `tests/unit/test_api_app_errors.py` | 6 | Mission 011 : erreurs JSON 400 sans trace/URI (URI MongoDB injoignable pour garantir l'absence de dépendance locale), borough invalide via référence injectée, 404/405, inventaire des seules routes GET lecture seule (y compris `forecast` depuis Mission 014), MongoDB indisponible → 503 structuré, CORS limité aux origines locales configurées |
| `tests/unit/test_redis_cache.py` | 8 | Mission 012 (sans Redis réel, faux client `FakeRedisClient`) : clés déterministes triées/normalisées/isolées dataset+run+endpoint, valeurs par défaut, IDs sans zéros superflus, sérialisation JSON + TTL configurable, hit/miss, expiration TTL simulée, entrée corrompue/métadonnées divergentes/schéma invalide supprimée et comptée, erreurs GET/SET/DELETE/PING non bloquantes et métriques exactes, cache désactivé (`redis_url=""`), `close()` |
| `tests/unit/test_cache_service.py` | 9 | Mission 012 (sans service) : miss puis hit avec un seul appel analytique MongoDB, `meta.cached` dynamique (`false` stocké, `true` renvoyé sur hit), défauts appliqués avant clé et URLs équivalentes, isolation paramètres/run/dataset, Redis indisponible → fallback MongoDB sans tentative `SET` ni double timeout, échec `SET` non bloquant, entrée corrompue ou schéma invalide récupérée et remplacée, 4xx/erreurs jamais mises en cache, cache désactivé |
| `tests/unit/test_api_cache.py` | 4 | Mission 012 (API via `TestClient`, faux dépôts/cache, MongoDB/Redis injoignables par défaut) : payloads métier identiques entre miss/hit/fallback/sans cache avec `meta.cached` conforme, `/meta/runs` et `/zones` non cachés, `/health` `redis: "ok"|"unavailable"`, erreurs de validation sans accès cache |
| `tests/unit/test_forecasting_series.py` | 5 | Mission 014 : grille horaire murale `America/New_York`, transitions DST (spring-forward/fall-back fusionnés), heure/cellule absente = `NaN` jamais zéro, inspection de couverture |
| `tests/unit/test_forecasting_evaluation.py` | 10 | Mission 014 : splits chronologiques disjoints, lags t-24 h/t-168 h strictement antérieurs, masque commun, MAE/RMSE, profil saisonnier et blend, sélection sur validation, 9 contrôles anti-leakage, reproductibilité |
| `tests/unit/test_forecasting_publish.py` | 7 | Mission 014 : schéma document `forecast_hourly_zone`, clé logique unique, validation d'intégrité, planification insert/noop/conflit, versionnement, index, `explain` |
| `tests/unit/test_api_forecast.py` | 6 | Mission 014 : validation `from`/`to`/`zone_id`/`model_version`, résolution de la dernière version publiée, 404 `FORECAST_NOT_FOUND`, avertissements 2025≠2026 + demande observée, cache Redis |
| `tests/unit/test_forecasting_rolling.py` | 2 | Mission 014.1 : planification des origines rolling-origin, fenêtres expansives et cibles strictement postérieures, paramètres figés, absence de fuite, masque commun, métriques par fenêtre |

## 2. Tests JUnit Java

Les tests utilisent JUnit 5 et Mockito pour exercer réellement les mappers, combiners, clés `WritableComparable`, sérialisation `Writable` et constructeurs JSON (les méthodes `reduce` ne sont pas simulées : la logique testée est celle appelée par les jobs).

| Module | Classe de test | Nb | Couverture |
|---|---|---:|---|
| `jobs/analytics-mapreduce` | `AdditiveStatsTest` | 3 | accumulation additive des 6 champs (jamais de moyenne), aller-retour `Writable`, état initial nul |
| `jobs/analytics-mapreduce` | `JobAComponentsTest` | 11 | `StatsMapper` sur lignes Parquet `SimpleGroup` réelles (arrondi heure, compteurs, vitesse absente/valide, ligne invalide, zone hors 1..265, pickup NULL, durée négative/NaN), `StatsCombiner`, JSON `demand`/`performance` exact, `median_duration_min=null`, `mean_speed_mph=null` sans vitesse valide |
| `jobs/analytics-mapreduce` | `JobBComponentsTest` | 6 | `OdMapper` (clé jour/origine/destination, compteurs, ligne invalide, dropoff NULL, bornes zones), `OdCombiner`, JSON OD exact |
| `jobs/analytics-mapreduce` | `JsonUtilTest` | 7 | ISO naïf (y compris pré-1970 et troncature micro), arrondi horaire/journalier avec valeurs négatives, `fixed6` indépendant de la locale, échappement JSON/contrôles |
| `jobs/analytics-mapreduce` | `WritableKeysTest` | 8 | aller-retour binaire, ordre `compareTo`, égalité/hash/`toString` de `HourZoneKey` et `DayOdKey` |
| `poc/wordcount` | `WordCountTest` | 2 | tokenisation réelle du mapper, somme du reducer au-delà de `Integer.MAX_VALUE` (accumulation en `long`) |

Commande (JDK 17 + Maven 3.9 ; dans cet environnement via `mise exec java@temurin-17 maven@3.9 -- mvn -B verify`) :

```bash
for d in jobs/analytics-mapreduce poc/parquet-hadoop poc/wordcount; do
  (cd "$d" && mvn -B verify)
done
```

## 3. Tests d'intégration HDFS (`tests/integration/`, opt-in)

`tests/integration/test_hdfs_lab_integration.py` exerce le **vrai HDFS du Lab B** (WebHDFS + CLI dans `nyc-mobility-lab-master`) dans un répertoire isolé `/tmp/nyc-mobility-it-<uuid>` supprimé systématiquement ; aucune donnée du pipeline n'est touchée. Le module est ignoré par défaut (`skip`) tant que `NYC_RUN_INTEGRATION != 1`.

| Test | Vérification réelle |
|---|---|
| `test_layout_is_created_idempotently_in_isolated_root` | création des 5 répertoires dérivés par `ensure_layout`, statuts WebHDFS, second appel idempotent, listing récursif |
| `test_upload_download_roundtrip_preserves_bytes_and_metadata` | `docker cp` + `hdfs dfs -put`, taille/type WebHDFS, téléchargement `-get` + `docker cp`, SHA-256 identique, `read_text` |
| `test_upload_refuses_overwrite_existing_file` | deuxième `hdfs dfs -put` refusé (`HdfsError`), contenu initial préservé |
| `test_missing_path_status_and_delete_are_consistent` | `exists`/`status`/`list_recursive` sur chemin absent, puis suppression `rm -r` vérifiée |
| `test_hdfs_df_bytes_reports_coherent_cluster_capacity` | parsing du `hdfs dfs -df` réel (Hadoop 3.5.0) et cohérence `used + available <= size` |

Exécution (Lab B healthy requis ; ~4 min à cause des démarrages JVM CLI HDFS) :

```bash
NYC_RUN_INTEGRATION=1 \
NYC_HDFS_CONTAINER=nyc-mobility-lab-master \
NYC_WEBHDFS_URL=http://127.0.0.1:19870/webhdfs/v1 \
.venv/bin/python -m pytest tests/integration -q -m integration
```

Dernier résultat observé : **5 passed** (dont une première exécution ayant réellement détecté un écart de format du `hdfs dfs -df` du Lab B, corrigé dans `parse_hdfs_df_output`).

### Tests d'intégration MongoDB/API (`tests/integration/test_mongodb_api_integration.py`, opt-in)

Exercice réel de `src/api/` contre le MongoDB local (`127.0.0.1:27017`) sur une base **éphémère isolée** `nyc_mobility_it_<uuid>` créée puis supprimée en fin de module ; la base analytique `nyc_mobility` n'est ni lue ni modifiée. Ignoré par défaut tant que `NYC_RUN_MONGO_INTEGRATION != 1`.

| Test | Vérification réelle |
|---|---|
| `test_health_connection_and_redis_status` | `GET /health` → `200`, MongoDB OK, Redis `"ok"` ou `"unavailable"` (jamais `not_implemented`) ; fixture avec préfixe Redis unique nettoyé par `SCAN`+`DEL` ciblé |
| `test_meta_runs_projection_excludes_internal_stage_metrics` | `meta/runs` trié, `limit`, projection sans `stage_metrics`/`_id` |
| `test_zones_reference_is_sorted_and_complete` | référentiel trié et complet |
| `test_overview_uses_latest_succeeded_run_for_dataset_and_previous_period` | run actif `SUCCEEDED` le plus récent, KPI recalculés, période précédente, D-12 |
| `test_overview_borough_filter_and_no_mixing_with_other_runs` | filtre borough normalisé, isolation `run_id`/`dataset_version` |
| `test_demand_hourly_day_zone_borough_and_run_isolation` | demand `hour`/`day`/zone/borough, aucune fuite d'un autre run |
| `test_performance_hourly_and_daily_recompute_means_without_averaging_means` | sommes/counts, dénominateurs `trip_count`/`speed_valid_count`, vitesse `null` si 0 valide, médiane `null` |
| `test_missing_data_is_returned_without_fabrication` | période sans données → listes vides / totaux 0 / moyennes `null`, aucune invention |
| `test_od_flows_filter_pagination_deterministic_sort_and_no_full_scan` | filtres origine/destination, pagination, tri déterministe |
| `test_zone_not_found_missing_run_and_invalid_params_through_http` | 404 `ZONE_NOT_FOUND`/`NO_ACTIVE_RUN`, 400 `INVALID_PARAMETER` via HTTP |
| `test_representative_queries_use_existing_indexes` | `explain` des requêtes demand/OD sur index existants (`IXSCAN`, docs examinés bornés) |
| `test_other_dataset_version_resolves_own_active_run_without_mixing` | Mission 014.1 (R-034) : un autre `dataset_version` (`other_v001`) résout son propre run actif (`run_other`), lectures isolées, aucune fuite des données actives |

Exécution :

```bash
NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest -q \
  tests/integration/test_mongodb_api_integration.py -m integration
```

Dernier résultat observé : **12 passed**.

### Tests d'intégration forecast (`tests/integration/test_forecast_integration.py`, opt-in)

Base éphémère `nyc_mobility_it_<uuid>` ; publie des documents de prévision et exerce l'API réelle. Dernier résultat observé : **4 passed** (publication idempotente/versionnement/remplacement explicite, API 24 h/provenance/avertissements/404, **isolation de deux `model_version` avec résolution de la dernière version** — Mission 014.1 R-019, `explain` IXSCAN).

### Tests d'intégration Redis réel + MongoDB + API (`tests/integration/test_redis_cache_integration.py`, opt-in)

Exercice réel de la couche `src/cache/` et de l'API contre le **Redis local réel** (`NYC_REDIS_URL`, défaut `redis://127.0.0.1:6379/0`) et une base MongoDB **éphémère** `nyc_mobility_it_redis_<uuid>` créée/peuplée/supprimée en fin de module ; la base `nyc_mobility` n'est ni lue ni modifiée. Chaque test utilise un préfixe Redis unique `nyc-mob-it-redis-<uuid>` et supprime uniquement ses clés via `SCAN`+`DEL` (jamais `FLUSHDB`/`FLUSHALL`). Ignoré par défaut tant que `NYC_RUN_REDIS_INTEGRATION != 1`.

| Test | Vérification réelle |
|---|---|
| `test_all_cached_endpoints_miss_then_hit_with_real_redis_and_mongo` | `/health` `redis=ok` ; les 4 endpoints cachés `overview`/`demand`/`performance`/`od-flows` : miss `cached=false` puis hit `cached=true`, payloads métier identiques, 4 clés préfixées `dataset_version`+`run_active`, TTL réel `0 < ttl <= 300`, payload stocké avec `meta.cached=false`, compteurs miss/hit/écriture/erreur |
| `test_different_parameters_and_other_dataset_are_misses` | paramètre différent (`zone_id`) → miss et valeur différente ; autre `dataset_version`/`run_id` → espace de clés distinct, miss puis hit, aucune fuite inter-dataset |
| `test_new_active_run_creates_new_keys_and_misses` | insertion d'un nouveau run `SUCCEEDED` + données → nouvel espace de clés (`run_new`), miss puis hit avec les nouvelles valeurs, ancienne clé `run_active` conservée séparément |
| `test_ttl_expiration_on_real_redis` | TTL configuré à 2 s : miss, hit, attente 2,3 s, expiration → miss `cached=false`, recalcul puis hit |
| `test_corrupted_entry_is_recovered_and_replaced` | valeur Redis corrompue `{not-json` → réponse MongoDB correcte `cached=false`, clé remplacée par un JSON valide avec TTL, hit suivant, compteurs erreur/miss/hit |
| `test_redis_unavailable_falls_back_then_recovers` | Redis injoignable (`127.0.0.1:1`, timeout 100 ms) : `/health` `redis=unavailable`, réponse 200 `cached=false` identique au calcul MongoDB, `cache_error`/`cache_fallback`, aucune écriture ; puis Redis réel rétabli : `/health` `ok`, miss puis hit avec payload identique |

Exécution :

```bash
NYC_RUN_REDIS_INTEGRATION=1 .venv/bin/python -m pytest -q \
  tests/integration/test_redis_cache_integration.py -m integration
```

Dernier résultat observé : **6 passed**. Benchmark réel associé : `scripts/benchmark_redis_cache.py` → `reports/evidence/mission012-redis-benchmark.json` (rapport `docs/reviews/mission012-redis-cache-report.md`).

## 4. Limites (état réel, non masquées)

- les codes `TEST_ONLY_*` des tests de partition ne sont pas des règles D-05 ;
- tests d'intégration MongoDB/API couverts par 12 tests opt-in sur base éphémère (Mission 011, préfixe Redis unique depuis Mission 012, isolation `dataset_version` Mission 014.1), Redis réel par 6 tests opt-in (Mission 012, incluant panne/reprise) et forecast par 4 tests opt-in (Mission 014, isolation de deux `model_version` Mission 014.1) ; la publication réelle reste couverte par les tests unitaires et les preuves Mission 009/014 ;
- pas de test d'orchestration `run_analytics.py` avec faux YARN/WebHDFS (R-031 `DEFERRED`) ;
- API FastAPI, cache Redis, dashboard (45 tests Vitest/Testing Library + E2E Playwright 30/30 local sur fixture déterministe) et prévision (30 tests unitaires forecasting/API forecast/rolling-origin + 4 intégrations opt-in) couverts ; charge concurrente mesurée par `scripts/benchmark_concurrent.py` (rapport JSON, pas un test CI) ; scénarios de fiabilité exécutés par `scripts/verify_reliability.py` ;
- pas de `tests/contract/` complets ni de `tests/e2e/` dans l'arborescence Python ; l'E2E Playwright vit dans `frontend/scripts/verify-real-backend.mjs` ;
- les tests d'intégration HDFS (5) sont opt-in et **non exécutés par le workflow CI GitHub** (pas de cluster dans la CI) ; ils sont reproductibles localement avec le Lab B (R-012 `DEFERRED`) ;
- un avertissement `StarletteDeprecationWarning` (`TestClient`/`httpx`) subsiste dans la suite (R-032 `ACCEPTED`, plan de migration documenté).

## 5. CI (`.github/workflows/ci.yml`)

- Job `checks` : `compileall`, `pip check`, `pytest -q` (**159 tests unitaires** ; 27 tests opt-in ignorés), `bash -n` des entrypoints, liens locaux du README, `docker compose config` dev + Lab B, **`pip-audit`** des dépendances Python (preuve locale `reports/evidence/mission014-1/security-pip-audit.txt` : 0 vulnérabilité connue).
- Job `frontend` : `npm ci`, `npm run lint`, `npm test` (**45 passed**), `npm run build`, **`node scripts/analyze-bundle.mjs`** (6/6 budgets PASS attendus).
- Job `java` : cycle Maven `verify` des trois modules Java (**37 tests JUnit Java**).
- Job `e2e` (ajouté Mission 014.1) : services `mongo:8`/`redis:8` éphémères, fixture déterministe `nyc_mobility_e2e_ci`, **22 intégrations opt-in** (MongoDB/API, Redis réel, forecast), build frontend, **E2E Playwright 30 contrôles**, upload des artefacts en cas d'échec.
- **Limites CI** : les 5 tests HDFS restent opt-in hors CI (R-012) ; Trivy n'est pas exécuté en CI standard (stratégie documentée `docs/12` §3.6.1) ; **aucun run GitHub Actions n'a encore été observé pour la Mission 014.1** (commit/push effectué le 2027-01-01) — le job `e2e` et le nouvel audit doivent être observés sur ce run (R-001 `DEFERRED`). Dernier run CI connu (Mission 013) : run `52961861352`, `success`, commit `ad6eae5`.

## 6. Structure cible

- `tests/unit/` : transformations, règles qualité, validation analytique, publication, chemins HDFS ;
- `tests/integration/` : HDFS (fait), MongoDB, Redis (obligatoire en démonstration), API, Docker ;
- `tests/contract/` : contrats d'échange et de sortie ;
- `tests/e2e/` : parcours dashboard ;
- `tests/fixtures/` : jeux canoniques et cas limites.
