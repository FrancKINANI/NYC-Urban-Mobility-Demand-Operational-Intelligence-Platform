# Tests — état actuel

**État au 2026-12-31 (Mission 014)** : **157 tests unitaires Python** passent (`.venv/bin/python -m pytest -q` → `157 passed, 25 skipped`, dont 28 nouveaux tests forecasting/API forecast en Mission 014), **20 tests d'intégration opt-in** passent sur bases éphémères isolées (`NYC_RUN_MONGO_INTEGRATION=1`, `NYC_RUN_REDIS_INTEGRATION=1` : 11 MongoDB/API, 6 Redis réel + MongoDB éphémère + API, 3 forecast), **45 tests frontend** (6 fichiers Vitest/Testing Library) et une vérification Playwright réelle opt-in 25/25, **37 tests JUnit Java** passent via Maven (`35` dans `jobs/analytics-mapreduce`, `2` dans `poc/wordcount`), et **5 tests d'intégration HDFS** restent exécutables contre le Lab B réel (opt-in via `NYC_RUN_INTEGRATION=1` ; non relancés en Mission 014). Les tests utilisent des fixtures déterministes (`tests/fixtures/build_fixtures.py`, 12 lignes variante C, 2 row groups 7+5, anomalies contrôlées), des fichiers Parquet temporaires, et des faux clients Redis / faux dépôts en mémoire (`tests/cache_fakes.py`) pour les tests unitaires sans service.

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

Exécution :

```bash
NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest -q \
  tests/integration/test_mongodb_api_integration.py -m integration
```

Dernier résultat observé : **11 passed**.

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
- tests d'intégration MongoDB/API couverts par 11 tests opt-in sur base éphémère (Mission 011, préfixe Redis unique depuis Mission 012) et Redis réel par 6 tests opt-in (Mission 012) ; la publication réelle reste couverte par les tests unitaires et les preuves Mission 009 ;
- pas de test d'orchestration `run_analytics.py` avec faux YARN/WebHDFS ;
- API FastAPI, cache Redis, dashboard (45 tests Vitest/Testing Library + vérification Playwright réelle 25/25) et prévision (28 tests unitaires forecasting/API forecast + 3 intégrations opt-in) couverts ; restent sans tests automatisés une charge concurrente et une suite E2E complète en CI ;
- pas de `tests/contract/` ni `tests/e2e/` complets ;
- les tests d'intégration HDFS sont opt-in et **non exécutés par le workflow CI GitHub** (pas de cluster dans la CI) ; ils sont reproductibles localement avec le Lab B.

## 5. CI (`.github/workflows/ci.yml`)

`compileall`, `pip check`, `pytest -q` (157 tests unitaires ; intégrations opt-in ignorées), `bash -n` des entrypoints, liens locaux du README, `docker compose config` dev + Lab B, et cycle Maven `verify` des trois modules Java (les 37 tests JUnit Java s'exécutent donc en CI). Le workflow **ne lance pas** les intégrations opt-in HDFS (5), MongoDB/API (11) ni Redis (6) — pas de services en CI — et **ne lance aucun scan CVE** (`pip-audit`/Trivy absents de la CI). Dernier run observé avant Mission 012 sur `main` : run `52948134883`, `success` (commit `fa755ac`, `108 passed, 16 skipped`, `mvn verify` OK). Les 21 nouveaux tests unitaires Mission 012 utilisent des faux clients Redis / faux dépôts et des URI injoignables : aucun service local n'est requis. Le prochain run CI après commit de Mission 014 devra confirmer `157 passed, 25 skipped` et les 45 tests frontend ; aucun run CI n'a été observé pour Mission 014 avant commit/push (non autorisé à ce stade).

## 6. Structure cible

- `tests/unit/` : transformations, règles qualité, validation analytique, publication, chemins HDFS ;
- `tests/integration/` : HDFS (fait), MongoDB, Redis (obligatoire en démonstration), API, Docker ;
- `tests/contract/` : contrats d'échange et de sortie ;
- `tests/e2e/` : parcours dashboard ;
- `tests/fixtures/` : jeux canoniques et cas limites.
