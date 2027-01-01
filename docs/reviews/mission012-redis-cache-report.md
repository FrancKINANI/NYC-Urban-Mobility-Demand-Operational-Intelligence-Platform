# Mission 012 — Rapport final : cache-aside Redis et benchmark réel

**Date :** 2026-12-31
**Périmètre :** intégration d'un cache-aside Redis (D-10) dans l'API FastAPI existante, sans dashboard, prévision, authentification ni écriture analytique.
**Décisions appliquées :** D-08 (MongoDB source de vérité), D-09 (FastAPI), D-10 (cache-aside Redis, TTL initial 300 s configurable, clés versionnées `dataset_version`+`run_id`+endpoint+paramètres normalisés, fallback MongoDB), D-15 (loopback, Redis non exposé, aucun endpoint d'administration, secrets hors Git). Aucune décision D-01..D-16 n'a été modifiée.

## 1. État initial (Phase A, audit lecture seule)

- Dépôt : branche `main`, `HEAD=3cef1f6` (`Record successful Mission 011 CI verification`), arbre propre avant modifications ; API FastAPI lecture seule de Mission 011 opérationnelle (7 endpoints GET, 108 tests unitaires, 11 tests d'intégration MongoDB/API).
- Code existant : `src/api/`, `src/core/`, `src/repositories/`, `src/services/`, `src/schemas/` ; **aucun module `src/cache/`**, `redis==5.2.1` déjà déclaré dans `pyproject.toml` mais non utilisé par l'API ; `meta.cached` toujours `false`, `/health` renvoyait `redis="not_implemented"`.
- Contrats lus : `specs/001-core-analytics/contracts/redis-cache.md`, `contracts/api.md`, `docs/06-data-schemas-and-api.md` §2, `docs/14-analytical-pipeline-architecture.md` §4.E–4.F, `docs/10-open-decisions-and-risks.md` (D-10/D-15), `src/api/README.md`, tests existants.
- Redis réel : conteneur `nyc-mobility-redis` (`redis:8.8`, volatil, `127.0.0.1:6379->6379/tcp`) démarré et vérifié (`PING=True`) ; MongoDB réel `nyc-mobility-mongodb` healthy (`127.0.0.1:27017`, base `nyc_mobility`), run actif unique `run_20261229T1842Z_m009_c` (`yellow_2025_v001`, `SUCCEEDED`).
- Diagnostic Phase A annoncé avant implémentation : couche `src/cache/` dédiée injectée dans `AnalyticsService` via le `lifespan` ; changement signalé de `/health` (`redis: "ok"|"unavailable"` remplace `not_implemented`) ; métriques en mémoire + logs structurés sans nouvel endpoint (D-15) ; 4 variables `NYC_REDIS_*` (`URL`, TTL 300 s, timeout 500 ms, préfixe `nyc-mob`) ; `NYC_REDIS_URL=""` = cache désactivé ; URL injoignable = fallback MongoDB.
- Politique retenue : cacher `overview`, `demand`, `performance`, `od-flows` ; ne pas cacher `/health`, `/api/v1/meta/runs`, `/api/v1/zones` (265 docs, `COLLSCAN` 0 ms mesuré en Mission 011, bénéfice non démontré).
- Aucun changement Hadoop/MapReduce, aucune donnée MongoDB modifiée, aucun test d'intégration MongoDB existant supprimé ou affaibli.

## 2. Architecture implémentée

| Module | Rôle |
|---|---|
| `src/cache/keys.py` | `normalize_cache_value`, `build_cache_key` : préfixe + `dataset_version` + `run_id` + endpoint + paramètres triés alphabétiquement ; défauts appliqués avant clé ; chaînes minuscules/encodées sans espace ; IDs numériques sans zéros superflus ; `None` exclus |
| `src/cache/redis_cache.py` | `RedisCache` : client `redis.Redis.from_url` (timeouts configurables, `decode_responses=True`), `enabled`, `ping`, `get(defer_hit)`, `set` (JSON trié + TTL), `delete`, `close`, `snapshot` ; `CacheReadResult(payload, status)` avec statuts `hit`/`miss`/`fallback`/`invalid` ; `CacheMetrics` verrouillé (`cache_hit`, `cache_miss`, `cache_error`, `cache_fallback`, latences moyennes Redis lecture/écriture et MongoDB) ; aucune exception Redis propagée |
| `src/services/analytics_service.py` | Orchestration cache-aside `_cache_or_compute` pour les 4 endpoints analytiques ; lit le run actif et le référentiel zones (métadonnées) puis tente le cache ; validation Pydantic complète du payload avant de compter le hit ; invalidation ciblée d'une entrée corrompue/invalide ; écriture uniquement après un miss valide ; `meta.cached` stocké à `false` puis forcé à `true` sur hit ; comptage MongoDB par requête/agrégat |
| `src/api/app.py`, `src/api/routes.py` | `lifespan` crée `RedisCache`, l'injecte dans `AnalyticsService`, ferme le client à l'arrêt ; `/health` interroge `cache.ping()` → `"ok"`/`"unavailable"` ; aucune logique Redis dans les routes |
| `src/core/config.py`, `.env.example` | `NYC_REDIS_URL` (défaut `redis://127.0.0.1:6379/0`, vide = cache désactivé), `NYC_REDIS_CACHE_TTL_SECONDS` (300), `NYC_REDIS_TIMEOUT_MS` (500), `NYC_REDIS_KEY_PREFIX` (`nyc-mob`) |
| `scripts/benchmark_redis_cache.py` | Benchmark reproductible : 4 modes, API Uvicorn enfant par mode, 5 catégories, pré-chauffage + warm-up séparés, 30 répétitions, médiane/p95 nearest-rank, hash SHA-256 métier, snapshot métriques au shutdown |
| `tests/cache_fakes.py` | Faux client Redis et faux dépôts en mémoire pour tests unitaires sans service |

Principes : repositories MongoDB inchangés et indépendants de Redis ; séparation stricte des couches ; clé construite uniquement à partir de paramètres validés/normalisés ; cohérence par couple `(dataset_version, run_id)` — un nouveau run ou dataset crée un nouvel espace de clés sans invalidation complexe (expiration naturelle par TTL) ; Redis reste dérivé, volatil et non critique.

## 3. Contrats et comportement vérifié

| Situation | Comportement implémenté |
|---|---|
| Clé absente (miss) | `GET` → MongoDB → validation/enveloppe Pydantic → `SET` JSON `{cached_at, dataset_version, run_id, payload}` avec TTL → réponse `meta.cached=false` |
| Clé présente valide (hit) | Désérialisation → validation Pydantic complète → `meta.cached=true` → aucune requête analytique MongoDB (seules les lectures de métadonnées run actif et référentiel zones subsistent avant le cache) |
| Payload stocké | Toujours `meta.cached=false` ; jamais un `cached=false` figé servi sur hit, ni un `cached=true` stocké |
| Redis indisponible (GET) | Statut `fallback` ; `cache_error`+`cache_fallback` ; pas de `SET` dans la même requête (`skip_write`) ; réponse MongoDB `meta.cached=false` ; aucune erreur Redis exposée ; log `error_type` uniquement |
| Redis indisponible (SET) | `cache_error`, réponse MongoDB déjà calculée servie `cached=false`, aucune exception |
| Entrée corrompue / métadonnées divergentes / schéma Pydantic invalide | `cache_error`+`cache_miss`, suppression ciblée (`DEL`), recalcul MongoDB, remplacement avec TTL, réponse `cached=false` ; hit valide au coup suivant |
| Erreur MongoDB | `503 MONGODB_UNAVAILABLE` existant conservé ; jamais de mise en cache des 4xx/5xx |
| Paramètres/URL | Défauts appliqués avant clé (`granularity=hour`, `limit=100`, `page=1`), tri alphabétique, normalisation minuscules/IDs ; deux URLs équivalentes produisent la même clé ; paramètres/dataset/run différents produisent des clés distinctes |
| Nouveau run actif | Clés distinctes par `run_id` ; anciennes clés conservées séparément et expirant par TTL |
| Cache désactivé (`NYC_REDIS_URL=""` ou URL invalide) | Aucun `GET`/`SET`, aucun compteur hit/miss/erreur, `meta.cached=false`, `/health` `redis="unavailable"` |
| Endpoints non cachés | `/health`, `/api/v1/meta/runs`, `/api/v1/zones` ne touchent pas au cache |
| Validation 400 | Aucun accès cache (validation avant service) |

**Changement de contrat signalé et appliqué :** `/health` renvoie `redis: "ok"|"unavailable"` (fin de `not_implemented`) ; `meta.cached` reflète désormais réellement l'origine Redis (`true`) ou MongoDB (`false`). Aucun autre contrat API modifié.

## 4. Tests réels exécutés

| Suite | Commande | Résultat réel |
|---|---|---|
| Unitaires cache/API (sans Redis ni MongoDB) | `.venv/bin/python -m pytest -q tests/unit/test_redis_cache.py tests/unit/test_cache_service.py tests/unit/test_api_cache.py` | **21 passed** (8 + 9 + 4) |
| Suite unitaire complète | `.venv/bin/python -m pytest -q` | **129 passed, 22 skipped, 1 warning** (108 existants + 21 nouveaux ; 22 = 5 HDFS + 11 MongoDB/API + 6 Redis opt-in) |
| Intégration Redis réel + MongoDB éphémère + API | `NYC_RUN_REDIS_INTEGRATION=1 .venv/bin/python -m pytest -q tests/integration/test_redis_cache_integration.py -m integration` | **6 passed** (3,84 s) |
| Intégration MongoDB/API réelle isolée (existante, adaptée) | `NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest -q tests/integration/test_mongodb_api_integration.py -m integration` | **11 passed** (1,45 s) |
| Benchmark réel API + MongoDB + Redis | `.venv/bin/python scripts/benchmark_redis_cache.py` | Preuve versionnée `reports/evidence/mission012-redis-benchmark.json` ; 5 catégories × 4 modes, 30 mesures/catégorie/mode, toutes vérifications `true` |
| JUnit Java / intégration HDFS | non relancés | aucun code Java/HDFS modifié ; 37 JUnit et 5 HDFS déjà validés (Mission 010) |

Couverture des 6 tests d'intégration Redis réels : les 4 endpoints cachés miss puis hit avec TTL Redis réel (`0 < ttl <= 300`), payload stocké `cached=false`, compteurs ; paramètres différents et autre dataset/run → clés distinctes sans fuite ; nouveau run actif → nouvel espace de clés ; expiration TTL réelle (TTL configuré 2 s, attente 2,3 s, miss puis hit) ; entrée corrompue `{not-json` supprimée/remplacée puis hit ; Redis injoignable (`127.0.0.1:1`) → `/health` `unavailable`, fallback `cached=false` sans écriture, puis Redis réel rétabli → `ok`, miss puis hit. Chaque test utilise une base éphémère `nyc_mobility_it_redis_<uuid>` supprimée en fin de module et un préfixe Redis unique `nyc-mob-it-redis-<uuid>` nettoyé par `SCAN`+`DEL` du seul préfixe (jamais `FLUSHDB`/`FLUSHALL`). La base `nyc_mobility` n'est ni lue ni modifiée par les tests d'intégration.

Les 21 tests unitaires utilisent `tests/cache_fakes.py` (faux client Redis, faux dépôts) ou des URI injoignables : aucun service local requis, donc compatibles avec la CI (intégrations opt-in ignorées). Les tests d'intégration MongoDB/API existants ont été adaptés sans masquer de régression : préfixe Redis unique par fixture et assertion `/health` `redis in {"ok","unavailable"}` (test renommé `test_health_connection_and_redis_status`).

## 5. Benchmark réel (preuve `reports/evidence/mission012-redis-benchmark.json`)

**Méthodologie** (généré `2026-12-31T11:11:09Z`, exécution ~35 s) : API Uvicorn réelle lancée comme processus enfant par mode, requêtes HTTP réelles via `httpx` en connexion persistante, MongoDB réel `nyc_mobility` en lecture seule (run `run_20261229T1842Z_m009_c`, `yellow_2025_v001`), Redis réel local (`nyc-mob-bench-53725618eff1`, TTL 300 s, cleanup `SCAN`+`DEL` limité au préfixe). Modes : `no_cache` (`NYC_REDIS_URL=""`), `miss` (clé supprimée avant chaque requête mesurée), `hits` (clé préchauffée), `fallback` (Redis `redis://127.0.0.1:1`, connexion refusée). Pré-chauffage global 2 passes × 5 catégories, warm-up 2 requêtes/catégorie hors mesure, 30 répétitions mesurées/catégorie, p95 nearest-rank, latence = temps client autour du `GET` + lecture complète. Identité métier vérifiée par SHA-256 de `{meta sans cached/generated_at, filters, data}`. Vérifications : `all_http_200`, `all_business_payloads_identical_across_modes`, `cached_flags_match_modes`, `single_run_id_per_category`, `redis_cleanup_limited_to_prefix`, `no_flush_commands_used`, `mongo_read_only` — **toutes `true`**. Redis `dbsize=0` après benchmark, aucune clé `nyc-mob-bench-*` ni `nyc-mob-it-*` résiduelle.

**Latences client (ms, médiane / p95) :**

| Catégorie | `no_cache` méd. (p95) | `miss` méd. (p95) | `hits` méd. (p95) | `fallback` méd. (p95) | Gain médian hits vs no_cache |
|---|---:|---:|---:|---:|---:|
| `overview` semaine 2025-01-01→07 | 85,43 (125,60) | 79,63 (99,73) | **4,19 (5,83)** | 80,42 (107,99) | **×20,41 (−95,1 %)** |
| `demand` zone 161 semaine, heure | 10,36 (11,54) | 13,56 (17,16) | **8,01 (9,85)** | 10,98 (12,73) | ×1,294 (−22,7 %) |
| `demand` toutes zones, 2025-01-02 | 30,48 (59,66) | 40,08 (86,42) | **15,80 (19,48)** | 30,63 (63,52) | ×1,93 (−48,2 %) |
| `performance` zone 161 semaine, heure | 11,89 (16,61) | 14,18 (22,08) | **9,35 (11,18)** | 13,34 (17,46) | ×1,272 (−21,4 %) |
| `od-flows` semaine, `limit=100&page=1` | 91,71 (106,48) | 92,88 (105,62) | **7,78 (11,80)** | 81,81 (126,45) | **×11,79 (−91,5 %)** |

**Métriques internes par processus (snapshots incluant pré-chauffage et warm-up, 170 requêtes/mode) :**

| Mode | `cache_hit` | `cache_miss` | `cache_error` | `cache_fallback` | `redis_write_count` | Latence Redis lecture moy. | Latence Redis écriture moy. | `mongo_count` | Latence MongoDB moy./op. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `no_cache` | 0 | 0 | 0 | 0 | 0 | — | — | 442 | 16,87 ms |
| `miss` | 10 | 160 | 0 | 0 | 160 | 0,373 ms | 0,518 ms | 432 | 16,12 ms |
| `hits` | 160 | 10 | 0 | 0 | 10 | 0,444 ms | 0,414 ms | 282 | 2,93 ms |
| `fallback` | 0 | 0 | 170 | 170 | 0 | 0,198 ms | — | 442 | 16,74 ms |

**Lecture honnête des résultats :**

- Gains nets et importants sur les réponses volumineuses/lentes (`overview` −95 %, `od-flows` −91,5 %, `demand` toutes zones −48,2 %) ; gains modestes sur les requêtes courtes `demand`/`performance` d'une zone (−22,7 % / −21,4 %), où le coût fixe résiduel domine.
- **Coût résiduel identifié** : sur un hit, `AnalyticsService` lit encore MongoDB pour résoudre le run actif (`pipeline_runs`) et le référentiel `zones` avant de consulter Redis (métadonnées, aucune requête analytique : `mongo_count` passe de 442 à 282 et la latence MongoDB moyenne par opération de 16,87 à 2,93 ms). C'est ce coût qui borne le gain sur les endpoints courts (~8–9 ms de hit contre ~10–12 ms sans cache). Aucune optimisation n'a été ajoutée hors périmètre ; piste future si le dashboard intensifie ces requêtes.
- `miss` est légèrement plus lent que `no_cache` sur les requêtes courtes (surcoût `GET`+`SET` Redis, ~0,4–0,5 ms mesuré côté client Redis, + variance) ; `fallback` reste proche de `no_cache` (une tentative `GET` refusée, aucune écriture).
- Les snapshots incluent le pré-chauffage/warm-up : `miss` compte 10 hits (2 passes × 5 catégories), `hits` compte 10 misses (warm-up initial), 160 écritures en `miss`, 10 en `hits`. Les latences et hashs ne portent que sur les 30 répétitions mesurées.
- Limites : pas de test de charge concurrente (mesures séquentielles mono-client), hôte unique et services locaux, pas de profiling p50/p99 serveur, pas de test de payload géant ; les résultats sont conservés tels quels, aucun gain simulé.

## 6. Sécurité (D-15)

- Redis reste sur loopback (`127.0.0.1:6379`), non exposé publiquement ; API liée par défaut à `127.0.0.1:8000` ; aucun nouvel endpoint (pas de route d'administration/cache/métriques) — inventaire OpenAPI toujours strictement GET.
- Secrets/URI uniquement en variables d'environnement ; `.env.example` complété sans secret ; aucun mot de passe Redis requis en local ; logs `cache_*` limités à `endpoint`, `source`, `operation`, `error_type` — jamais d'URI, de credentials, de clé complète ni de payload analytique.
- Erreurs Redis absorbées : aucune trace ni message Redis dans les réponses HTTP ; erreur MongoDB inchangée en `503 MONGODB_UNAVAILABLE` ; aucune mise en cache des erreurs 4xx/5xx.
- Tests/benchmark : préfixes Redis uniques, suppression ciblée par `SCAN`+`DEL` du seul préfixe, jamais `FLUSHDB`/`FLUSHALL` ; aucune opération Docker destructive ; MongoDB analytique non modifiée (benchmark et intégrations en lecture seule ou base éphémère dédiée).
- Limites résiduelles : pas d'authentification/rate limiting (MVP local D-15), `/docs` OpenAPI exposé en local, sécurité dépendant du bind loopback ; si un Redis partagé était introduit, revoir credentials/TLS/ACL et D-15.

## 7. Documentation et fichiers

Créés : `src/cache/__init__.py`, `src/cache/keys.py`, `src/cache/redis_cache.py`, `tests/cache_fakes.py`, `tests/unit/test_redis_cache.py`, `tests/unit/test_cache_service.py`, `tests/unit/test_api_cache.py`, `tests/integration/test_redis_cache_integration.py`, `scripts/benchmark_redis_cache.py`, `reports/evidence/mission012-redis-benchmark.json`, `docs/reviews/mission012-redis-cache-report.md`.

Modifiés : `.env.example`, `src/core/config.py`, `src/api/app.py`, `src/api/routes.py`, `src/services/analytics_service.py`, `tests/integration/test_mongodb_api_integration.py`, `src/api/README.md`, `src/README.md`, `README.md`, `docs/README.md`, `docs/01-project-charter.md`, `docs/03-data-feasibility-report.md`, `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, `docs/07-implementation-plan.md`, `docs/08-roadmap.md`, `docs/09-testing-and-validation-criteria.md`, `docs/10-open-decisions-and-risks.md`, `docs/11-glossary.md`, `docs/12-docker-environment.md`, `docs/14-analytical-pipeline-architecture.md`, `docs/15-lab-b-reference-and-experimentation.md`, `docs/reviews/README.md`, `docs/adr/ADR-007-redis-cache.md`, `docs/adr/ADR-009-execution-environment-and-orchestration.md`, `docs/adr/README.md`, `reports/README.md`, `tests/README.md`, `specs/001-core-analytics/analysis.md`, `specs/001-core-analytics/plan.md`, `specs/001-core-analytics/quickstart.md`, `specs/001-core-analytics/research.md`, `specs/001-core-analytics/spec.md`, `specs/001-core-analytics/contracts/redis-cache.md`, `specs/001-core-analytics/contracts/api.md`, `specs/001-core-analytics/contracts/README.md`, `specs/001-core-analytics/tasks.md`. Le cahier des charges `docs/cahier-des-charges.md` reste volontairement à sa version datée v1.8 du 2026-12-30 (PDF régénéré depuis cette version, hors périmètre de la Mission 012).

Aucun fichier Java/Hadoop/Compose/image/Docker/volume modifié ; aucune donnée MongoDB/HDFS modifiée ; aucun rapport historique réécrit ; aucun `pyproject.toml` modifié (`redis==5.2.1` déjà présent).

## 8. Problèmes restants et limites

- **Coût résiduel sur hit** : lectures MongoDB `pipeline_runs`/`zones` avant cache (métadonnées) ; gain limité sur les endpoints courts (~21–23 %). Une mise en cache des métadonnées ou une résolution plus légère serait une optimisation ultérieure à justifier par mesure, pas un prérequis.
- **Pas de test de charge concurrente** : benchmark séquentiel mono-client ; le comportement sous concurrence (pool Redis, contention, taux d'erreur) n'est pas mesuré.
- **Observabilité en mémoire uniquement** : `CacheMetrics` par processus, pas d'export Prometheus ni d'endpoint dédié (conforme D-15) ; les snapshots benchmark sont obtenus à l'arrêt propre du processus API.
- **Intégrations opt-in hors CI** : les 6 tests Redis réels et 11 tests MongoDB/API nécessitent les services locaux et les variables `NYC_RUN_REDIS_INTEGRATION=1` / `NYC_RUN_MONGO_INTEGRATION=1` ; la CI n'exécute que les 129 tests unitaires. Avertissement non bloquant `StarletteDeprecationWarning` (`httpx`/`TestClient`) inchangé.
- **`forecast` non implémenté** : route absente → 404 `NOT_FOUND`, collection `forecast_hourly_zone` absente ; baselines D-11 à évaluer.
- **Dashboard React/TypeScript/Recharts non commencé** ; D-12 devra y être affichée (masquage du pourcentage, valeurs absolues conservées) et la page Forecast devra gérer l'absence de prévision.
- **Limites de sécurité MVP local** : pas d'auth/rate limiting, bind loopback à respecter ; revue D-15 avant toute exposition publique.

## 9. État Git et CI

Modifications Mission 012 **non commitées** à la clôture de la rédaction (commit/push soumis à autorisation explicite de l'utilisateur). Dernier commit `main` : `3cef1f6` ; dernier run CI observé : `52948134883` (`success`, `108 passed, 16 skipped`, `mvn verify` OK) sur `fa755ac`. Aucun run CI n'a encore été observé pour Mission 012 ; après commit, le run attendu est `129 passed, 22 skipped` (les 6 intégrations Redis restant ignorées sans service). Vérifications locales finales : `pytest -q` (129 passed, 22 skipped), intégrations MongoDB/API (11 passed), intégrations Redis réelles (6 passed), `check_readme_links.py`, `compileall`, `git diff --check`, Redis `dbsize=0` après benchmark/tests.

## 10. Verdict pour Mission 013 (Dashboard React/TypeScript)

**GO WITH RESERVATIONS** pour passer au dashboard :

- **Go** : cache-aside Redis D-10 opérationnel, testé (21 unitaires + 6 intégrations Redis réelles isolées), clés déterministes/isolées par `dataset_version`+`run_id`, TTL 300 s vérifié, fallback MongoDB sans erreur exposée, entrée corrompue récupérée, métriques/logs minimaux sans secrets ; API stable (contrats inchangés hors `/health` et `meta.cached` désormais dynamique) ; réponses métier identiques dans les 4 modes (SHA-256) ; benchmark réel versionné avec gains démontrés et limites honnêtes ; aucune régression des 108 tests existants ni des intégrations MongoDB/API.
- **Réservations pour Mission 013** : (1) le dashboard doit consommer exclusivement l'API (`127.0.0.1:8000`, origines CORS locales configurables) et gérer explicitement `meta.cached` et l'état `/health` `redis: ok|unavailable` sans supposer Redis disponible ; (2) implémenter l'affichage D-12 (pourcentage masqué si référence < 20 pickups, valeurs absolues conservées) et l'avertissement « demande observée » ; (3) la page Forecast doit rester absente/désactivée tant que D-11 n'est pas implémentée (`404 NOT_FOUND`), ne pas inventer de prévisions ; (4) surveiller le coût résiduel des lectures de métadonnées MongoDB sur les requêtes courtes (`demand`/`performance` d'une zone) si le dashboard les multiplie, et envisager une mesure sous charge/concurrence ; (5) ne pas ajouter d'endpoint d'administration/métriques ni exposer Redis/MongoDB ; (6) conserver le bind loopback et réévaluer D-15 avant toute exposition non locale. La prévision D-11/collection `forecast_hourly_zone` reste entièrement à faire.

---

## Addendum daté — 2026-12-31 (Mission 014.1, Lot 1 — gouvernance documentaire)

Le §9 ci-dessus est **conservé tel quel** : « non commitées » décrit l'état à la rédaction du rapport (HEAD `3cef1f6`), pas l'état courant. Mise à jour factuelle vérifiée sur l'historique Git : les livrables Mission 012 ont été commités et poussés dans `0fa688a` (`feat: add Redis cache-aside and real benchmark (Mission 012)`), puis inclus dans les commits ultérieurs `ad6eae5` (Mission 013), `0b34062` (Mission 014) et `3a5de90` (documentation). Le run CI `52961861352` observé sur `ad6eae5` est `success` (jobs Python/Java/frontend). Les limites de ce rapport restent valables ; elles sont traitées ou reclassées dans le registre `docs/reviews/technical-debt-and-reservations-register.md` et le rapport `docs/reviews/mission014-1-final-report.md`.
