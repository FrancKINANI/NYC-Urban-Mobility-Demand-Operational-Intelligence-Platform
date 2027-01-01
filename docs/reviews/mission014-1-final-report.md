# Rapport final — Mission 014.1 : clôture des réserves techniques

**Date :** 2026-12-31 (addendum durcissement des images et clôture CI : 2027-01-01)
**Périmètre :** exécution des lots 1 à 8 de [`mission014-1-execution-plan.md`](mission014-1-execution-plan.md), puis durcissement OS/jars des images Hadoop dev et Lab B (addendum daté).  
**Base de départ :** Mission 014 commitée (`0b340623`), Phase 0 Mission 014.1 commitée (`c8e739d`).  
**Preuves :** `reports/evidence/mission014-1/` (JSON, captures PNG, sorties texte).  
**Verdict final : GO WITH RESERVATIONS** (justification en section 10).

---

## 1. Résumé exécutif et garde-fous respectés

La Mission 014.1 clôt 22 des 36 réserves du registre (`CLOSED`), en accepte explicitement 9 et en diffère 5 avec condition de reprise ; aucune réserve ne disparaît (`docs/reviews/technical-debt-and-reservations-register.md`). Les lots exécutés couvrent : gouvernance documentaire, validation temporelle rolling-origin, fiabilité/restauration, benchmark concurrent, E2E déterministe + job CI, bundle/perf frontend, sécurité CI et reclassement du registre. Un addendum daté **2027-01-01** documente le durcissement OS/jars des images Hadoop dev et Lab B exécuté après les lots 1 à 8, qui reclasse **R-013 en `ACCEPTED`** (résiduels upstream documentés). Un second addendum daté **2027-01-01** documente le run GitHub Actions **`53087975299` vert** (4 jobs dont `e2e` : 22 intégrations opt-in + E2E 30/30), la clôture de **R-001** et de **T076**.

**Garde-fous respectés :**

- `seasonal_blend_v1` et ses résultats métier sont **inchangés** (aucune nouvelle sélection de paramètres ; rolling-origin à paramètres figés issus de la validation Mission 014) ;
- aucun test supprimé, aucune assertion affaiblie, aucune erreur avalée ; deux tests d'intégration ajoutés (isolation `dataset_version`, isolation `model_version`) ;
- aucune opération destructive : `nyc_mobility` jamais modifiée (`dbHash` `648613804afda36048787bb7b92b247b` identique avant/après) ; bases éphémères `*_it_*`, `*_e2e_*`, `*_restore_test_*` uniquement, supprimées ; aucun conteneur partagé arrêté/redémarré ; Redis nettoyé par `SCAN`+`DEL` ciblé ;
- hôte 4 vCPU, ~2,8 GiB disponibles : charge bornée, pas de démarrage Hadoop inutile ;
- preuves Mission 014 intactes (`reports/evidence/mission014/` non modifié) ;
- durcissement des images Hadoop (2027-01-01) sans suppression de volumes : images dev et Lab B reconstruites, Lab B recréé sans perte (identité NameNode et données HDFS conservées), aucun changement des résultats métier ; livrables commités et poussés sur `main` après validation, run GitHub Actions `53087975299` vert le 2027-01-01 (R-001 `CLOSED`, T076 cochée).

## 2. Lot 1 — Gouvernance documentaire

- Addenda **datés 2026-12-31** ajoutés à [`mission012-redis-cache-report.md`](mission012-redis-cache-report.md), [`mission013-dashboard-foundation-report.md`](mission013-dashboard-foundation-report.md) et [`mission014-forecasting-report.md`](mission014-forecasting-report.md), sans réécrire leurs résultats ni verdicts initiaux.
- `specs/001-core-analytics/tasks.md` aligné sur les preuves réelles : T029, T035, T043, T076, T081, T082, T083, T085, T086 cochées ; **T080, T087 partielles assumées non cochées** ; T084/T088 partielles documentées (pas de support de soutenance dédié, cahier des charges PDF v1.9 daté Mission 014, diagrammes non régénérés pour 014.1).
- `docs/09-testing-and-validation-criteria.md` : compteurs (159 unitaires Python, 22 intégrations opt-in, 45 frontend, 37 JUnit, 5 HDFS opt-in) et table V-01..V-13 actualisée (V-07/V-09/V-10/V-11/V-12/V-13 avec limites tracées).
- `docs/10-open-decisions-and-risks.md` : journal Mission 014.1, risques mis à jour (CI sécurité/intégration, prévisions faible volume), prochaines actions.
- `docs/12-docker-environment.md` §3.6.1 : politique de sauvegarde/restauration (R-015/R-016), politique de tags/digests (R-014), services API/frontend hors Compose (R-036).
- `docs/16-frontend-dashboard.md`, `frontend/README.md`, `README.md`, `docs/README.md`, `docs/reviews/README.md`, `reports/README.md`, `tests/README.md` : états, compteurs, budgets bundle, E2E 30/30, job CI `e2e`, preuves `mission014-1/`.
- Liens vérifiés (`.github/scripts/check_readme_links.py`) et `git diff --check` sans erreur.

## 3. Lot 2 — Validation temporelle rolling-origin (R-020 à R-023)

**Protocole** (`src/forecasting/rolling_origin.py`, `scripts/evaluate_forecast_rolling_origin.py`, `tests/unit/test_forecasting_rolling.py` 2 passed) : 32 origines du `2025-02-05T23:00` au `2025-12-12T23:00` (pas de 10 jours), fenêtres expansives `[2025-01-01, origine]`, cibles 24 h strictement postérieures, paramètres **figés** (`alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`, `lag_hours=168`), masque commun = cible observée + lags t-24 h et t-168 h observés. `leakage_checks.all_passed=true` sur 32 fenêtres.

**Agrégat masque commun (n = 97 252, `reports/evidence/mission014-1/forecast-rolling-origin.json`) :**

| Modèle | MAE | RMSE |
|---|---:|---:|
| Baseline naïve t-24 h (A) | 13,413493 | 34,398429 |
| Baseline saisonnière t-168 h (B) | 9,799223 | 22,749146 |
| Profil seul (`profile_only`) | 8,481681 | 19,595501 |
| **`seasonal_blend_v1` (blend)** | **8,121385** | **18,544398** |

Toutes cibles observées (`all_observed`), blend : MAE 6,370048 / RMSE 16,182817 (n=128 114). Le blend bat A sur **30/32** fenêtres, B sur **26/32**, le profil seul sur 21/32 ; 6 fenêtres perdues contre B : 2025-05-06, 05-16, 07-25, 08-14, 08-24, 12-12.

**Segments (MAE blend, masque commun) :**

- Mois : 02 8,107 ; 03 7,049 ; 04 8,714 (profil 8,552 meilleur) ; 05 9,053 ; 06 7,815 ; 07 9,040 ; 08 7,120 ; 09 8,835 (profil 8,604 meilleur) ; 10 6,732 ; 11 6,812 ; **12 10,757** (bat A 13,262 et B 12,246) ;
- Type de jour : semaine 7,625 vs week-end 9,124 ;
- Période : pointe semaine 8,460, hors pointe semaine 7,207, week-end 9,124 ;
- Paliers de volume (total cibles par zone) : faible `<1 000` (113 zones, n=8 723) blend 0,899 (profil 0,878 meilleur ; B 1,064 ; A 1,103) ; moyen `<10 000` (93 zones, n=46 641) blend 2,450 ; élevé `>=10 000` (56 zones, n=41 888) blend 15,940.

**Faible volume (`diagnostics_low_volume`)** : la source `demand_hourly_zone` ne contient **aucune cellule observée à 0 pickup** (minimum 1 ; 328 204 docs ≤1 ; 776 774 ≤5). Sur les 201 216 cellules cibles (`32 × 24 × 262`), 73 102 (36,33 %) ne sont pas observées ; le blend produit une prédiction finie sur 100 % des cellules, la couverture observée des baselines A/B est 63,52 % / 63,11 %. Sur les cellules observées à 1 pickup : n=29 029, prédiction moyenne 1,868, biais +0,868. Sur toutes cibles observées : biais blend −1,397 (MAE 6,370). Hors pointe semaine zones faible volume : n=3 386, biais −0,145, MAE 0,833 (profil 0,817 meilleur) ; 42 262 prédictions concernées, moyenne blend 1,366, p95 2,0.

**Décision** : conserver `seasonal_blend_v1` inchangé ; documenter les limites (profil seul meilleur en avril/septembre et zones faible volume, 6 fenêtres perdues vs B, biais sur cellules ≤1) ; précaution d'usage dans `docs/10` : traiter les prévisions des zones à faible volume et heures creuses comme une tendance haute, jamais comme une garantie ; aucune cellule manquante assimilée à zéro. R-020 à R-023 `CLOSED`.

## 4. Lot 3 — Fiabilité, cache et sauvegarde/restauration (R-017 à R-019, R-015, R-016)

Script reproductible `scripts/verify_reliability.py` → `reports/evidence/mission014-1/reliability-scenarios.json` (`passed=true`, 6 scénarios PASS) ; procédure complète dans `docs/12` §3.6.1 :

| Scénario | Attendu / observé | Verdict |
|---|---|---|
| R-018-a/b/c | API enfants avec Redis injoignable puis Redis réel : `/health` `redis=unavailable` puis `ok`, endpoints 200 `cached=false` puis `true`, payloads métier identiques, aucun secret dans les logs, conteneur partagé ni arrêté ni redémarré | PASS |
| R-017 | MongoDB injoignable : `/health`, overview, demand, performance, od-flows, forecast → **503 `MONGODB_UNAVAILABLE` structuré**, jamais `data: []` valide | PASS |
| R-019 / R-018-d | Deux `model_version` (`seasonal_blend_v1` / `v2`) : clés et réponses distinctes, TTL 2 s observé (expiration réelle), entrée corrompue remplacée, dernière version résolue `seasonal_blend_v2` | PASS |
| R-015/R-016 | `mongodump` 125,9 Mo en 23,8 s, `mongorestore` 133,1 s vers `nyc_mobility_restore_test_*` : comptages, `dbHash` et index identiques, source `nyc_mobility` inchangée, temporaires supprimés | PASS |

Test d'intégration réel ajouté : `tests/integration/test_forecast_integration.py::test_two_model_versions_are_isolated_and_latest_resolves` (4 tests forecast opt-in, total 22 intégrations PASS). Politique de sauvegarde minimale (contenus, fréquence, rétention, test trimestriel sur cible temporaire) documentée et testée une fois. Restauration de volumes HDFS **non exécutée** (limite tracée, cible temporaire et validation préalable requises). R-015 à R-019 `CLOSED`.

## 5. Lot 4 — Benchmark concurrent backend (R-006 à R-008)

`scripts/benchmark_concurrent.py` → `reports/evidence/mission014-1/backend-concurrency-benchmark.json` (`passed=true`). Configuration : API Uvicorn enfants loopback, MongoDB `nyc_mobility` lecture seule, Redis local, 7 catégories (`overview_week`, `demand_zone_week`, `demand_all_zones_day`, `performance_zone`, `od_flows_week`, `forecast_day`, `od_flows_31days`), 4 modes (`no_cache`, `cold_miss`, `hits`, `fallback`), concurrence 1/2/4/8, 5 vagues, **525 requêtes mesurées par mode (2 100 au total)**. Vérifications toutes vraies : status 200, 0 erreur, `cached` cohérent, hash métier unique par catégorie, nettoyage Redis limité au préfixe, aucune écriture MongoDB.

Exemples p50 @ concurrence 1 → 8 :

| Catégorie | `no_cache` | `hits` | `fallback` |
|---|---|---|---|
| `overview_week` | 58,2 → 230,2 ms (30,0 rps) | 4,1 → 16,1 ms (**399,5 rps @8**) | 66,6 → 238,6 ms |
| `od_flows_31days` | 325,6 → 1 243,7 ms (6,0 rps) | 6,5 → 32,8 ms (**202,5 rps @8**) | légèrement > no_cache |

**R-008 — requête OD 31 jours** : 262 577 documents ; `count_documents` médiane **328,65 ms** (max 342,39 ms) ; `explain("executionStats")` = `COUNT`/`FETCH`/`IXSCAN` sur l'index `dataset_version_1_period_grain_1_period_start_1_pickup_location_id_1_dropoff_location_id_1`, 262 577 clés et documents examinés, 426 ms. Décision : conserver la borne de plage 31 jours (contrat API inchangé) et documenter le coût plancher de `count_documents` ; pas d'optimisation supplémentaire sans besoin métier.

**R-007** : les hits restent à quelques millisecondes (4–6 ms) malgré les lectures résiduelles `pipeline_runs`/`zones` ; sous 8 clients concurrents les hits tiennent ~200–400 rps. Décision : conserver ces lectures (invalidation/metadata cache non justifié par le gain mesuré). **R-006** : baseline concurrente établie ; limite documentée (hôte 4 vCPU, peu de RAM, clients httpx, latences locales). R-006 à R-008 `CLOSED`.

## 6. Lot 5 — E2E déterministe et CI (R-001, R-002, R-003, R-010, R-033)

- `scripts/seed_e2e_fixture.py` crée une base éphémère `nyc_mobility_e2e_<uuid>`, un run dédié et un préfixe Redis unique ; `scripts/api_process.py` lance l'API enfant ; `scripts/run_e2e_local.sh` orchestre fixture + build/preview + E2E + nettoyage ; aucune lecture/écriture de `nyc_mobility`.
- `frontend/scripts/verify-real-backend.mjs` paramétrable (`FRONTEND_URL`, `VITE_API_BASE_URL`, `MONGODB_DB`, `EVIDENCE_DIR`, Chromium), 30 contrôles dont états vides, erreur 503 + retry, valeurs `null`, absence d'observation Forecast, pagination OD, responsive ; rapport + logs + captures produits même en échec (R-033).
- Résultat local : **30/30 PASS**, `reports/evidence/mission014-1/e2e-local/real-backend-verification.json`, 15 captures PNG, `console_errors=[]`, `page_errors=[]` (R-002, R-003, R-033).
- Intégrations opt-in : **22/22 PASS** localement (12 MongoDB/API dont nouveau test d'isolation d'un autre `dataset_version`, 6 Redis réel, 4 forecast dont isolation de deux `model_version`).
- CI (`.github/workflows/ci.yml`) : job `e2e` ajouté avec services `mongo:8`/`redis:8` éphémères, fixture `nyc_mobility_e2e_ci`, exécution des intégrations opt-in puis Playwright Chromium, upload des artefacts en échec ; YAML revalidé localement (`yaml` parse, jobs `checks`, `frontend`, `java`, `e2e`).
- **Exécution CI et clôture** : après le push du 2027-01-01, le premier run a échoué sur `e2e` (Playwright 1.66 installe Chromium sous `chrome-linux64/` et non `chrome-linux/headless_shell`) ; correctif `be90d89`. Le second run a échoué sur `no-console-errors` (404 favicon) ; correctifs `ee34254` (`frontend/public/favicon.svg`, lien dans `index.html`, URLs d'erreurs console dans le rapport). Le run **`53087975299`** sur `main` (commit `ee34254`) est **`success`** : 4 jobs verts, job `e2e` avec 22 intégrations opt-in et E2E 30/30 ; preuve `reports/evidence/mission014-1/ci-run-53087975299.txt`. R-002/R-003/R-033/R-010/R-001 sont `CLOSED` et T076 est cochée.

## 7. Lot 6 — Bundle et performance frontend (R-004, R-005)

Scripts versionnés : `frontend/scripts/analyze-bundle.mjs` (budgets CI) et `frontend/scripts/measure-frontend-perf.mjs` (mesure de chargement).

**Avant/après `manualChunks` Vite** (unités 1000 octets ; aucune fonctionnalité retirée, lint 0 problème, 45 tests frontend PASS, build OK) :

| Mesure | Baseline | Après |
|---|---:|---:|
| Fichiers JS | 12 | 13 |
| Total JS | 871,78 kB (266,70 kB gzip) | **866,66 kB (258,36 kB gzip)** |
| Entrée | 302,93 kB (95,64 kB gzip) | **15,00 kB (5,55 kB gzip)** |
| Chunk graphique | 412,06 kB (118,33 kB gzip) | **437,99 kB (116,61 kB gzip)** |
| Autres chunks | — | `react` 222,26 (69,04 gzip), `vendor` 70,44, `router` 38,73, `query` 33,68, pages 6,40–9,50 kB |
| Budgets | échec (entrée > 60 kB) | **6/6 PASS** |

Budgets : entrée ≤ 60 kB ; chunk graphique ≤ 460 kB et ≤ 125 kB gzip ; page ≤ 20 kB ; total ≤ 900 kB et ≤ 275 kB gzip. Preuves : `frontend-bundle-baseline.json` (`passed=false`), `frontend-bundle-after.json` (`passed=true`). Étape CI « Check frontend bundle budgets » ajoutée dans le job `frontend` après le build.

**Mesure de chargement (`frontend-load-measure.json`)** : `vite preview` du build production, 5 routes × 5 itérations, contexte navigateur neuf 1440×1000, fixture éphémère :

| Route | `ready_ms` médian | FCP médian | JS décodé |
|---|---:|---:|---:|
| `/overview` | 682,7 ms | 184 ms | ~834 kB |
| `/demand` | 680,4 ms | 172 ms | ~834 kB |
| `/performance` | 676,9 ms | 196 ms | ~835 kB |
| `/od-flows` | 959,9 ms | 148 ms | ~324 kB |
| `/forecast` | 976,8 ms | 176 ms | ~836 kB |

DCL médian 64–76 ms ; TTFB 2,5–4,1 ms. Limite : mesure locale (pas de réseau réel, pas de throttling CPU). R-004 et R-005 `CLOSED`.

## 8. Lot 7 — Sécurité CI et reclassement du registre (R-009, R-011 à R-014, R-027, R-029, R-031, R-032, R-034, R-036)

- **R-011** : `pip-audit==2.10.1` ajouté au job `checks` (installation de l'outil puis audit des dépendances extraites de `pyproject.toml`) ; preuve locale `reports/evidence/mission014-1/security-pip-audit.txt` : « No known vulnerabilities found », `EXIT=0`. **Trivy** : stratégie documentée (`docs/12` §3.6.1, `docs/10` §3) — pas de téléchargement d'images lourdes en CI standard ; scans ponctuels locaux poms/jars/images locales lors des modifications d'images ; limites explicites. R-011 `CLOSED`.
- **R-013** : images Hadoop dev et Lab B durcies le 2027-01-01 (`apt-get -y upgrade`, 63 jars remplacés depuis Maven Central avec SHA-256 vérifié, WAR YARN reconstruit, composants optionnels non utilisés retirés) ; scans Trivy avant/après : OS 13 HIGH / 1 036 MEDIUM / 78 LOW → 0 HIGH / 145 MEDIUM / 15 LOW (0 fix disponible), jars 12 CRITICAL / 211 HIGH / 179 MEDIUM / 6 LOW → 0 CRITICAL / 8 HIGH / 9 MEDIUM / 0 LOW, Python 9 findings → 0 ; résiduels upstream documentés (`hadoop-shaded-guava`, jetty 9.4.58, `commons-lang` 2.6, `jsonschema2pojo-core` 1.0.2), condition avant exposition publique/Kiri ; preuve `reports/evidence/mission014-1/security-trivy-hardening.txt`. `ACCEPTED` (addendum 2027-01-01).
- **R-014** : politique de tags documentée (`docs/12` §3.6.1) ; digests non épinglés explicitement assumés pour la démo locale, épinglage requis avant exposition publique/Kiri. `ACCEPTED`.
- **R-009** : `CacheMetrics` en mémoire par processus, pas d'export Prometheus ni d'endpoint d'admin (D-15) ; limite acceptée avec justification (observabilité via logs structurés et `/health`, pas de nouvel endpoint public). `ACCEPTED`.
- **R-012** : 5 tests d'intégration HDFS restent opt-in (Lab B multi-conteneurs hors CI), procédure reproductible documentée, aucun faux PASS. `DEFERRED`.
- **R-027** : override systemd `TimeoutStopSec>=60s` hors dépôt, décision humaine/sudo non prise. `DEFERRED`.
- **R-029** : revue visuelle perceptuelle des 4 SVG Archify non réalisée (`visualReview: not-requested`) ; limite documentée. `DEFERRED`.
- **R-031** : tests de contrat C complets et tests d'orchestration `run_analytics.py` avec faux YARN/WebHDFS toujours absents ; réserve explicitement différée avec condition (ajout de tests ciblés ou runner dédié). `DEFERRED`.
- **R-032** : avertissement `StarletteDeprecationWarning` (`TestClient`/`httpx`) observé dans la suite ; **plan documenté** : migrer vers `httpx2`/API compatible lors de la prochaine mise à jour de la pile de tests (FastAPI/Starlette), sans changement de comportement fonctionnel ; accepté temporairement (P3). `ACCEPTED`.
- **R-034** : test d'intégration réel ajouté (`test_other_dataset_version_resolves_own_active_run_without_mixing`) : un autre `dataset_version` (`other_v001`) résout son propre run actif (`run_other`), lectures isolées, aucune fuite des données actives ; tests existants de sélection du dernier run `SUCCEEDED` et d'isolation `run_id` conservés. `CLOSED`.
- **R-036** : absence d'API/frontend dans `docker-compose.dev.yml` documentée (`docs/12` §3.6.1, README, guides) ; compose de démonstration hors périmètre, condition de reprise : migration Kiri ou demande explicite. `DEFERRED`.
- **R-030** : dérive documentaire corrigée (addenda datés, `tasks.md`, index, README, guides, critères de validation, journal des risques) ; liens et `git diff --check` OK. `CLOSED`.

## 9. Lot 8 — Validation finale et résultats observés

Validations relancées après l'ensemble des modifications (2026-12-31 ; preuves et sorties archivées dans `reports/evidence/mission014-1/`) :

- `pytest -q` : **159 passed, 27 skipped** (1 warning `StarletteDeprecationWarning`, R-032 ; 27 = 22 intégrations opt-in + 5 HDFS) ;
- intégrations opt-in `NYC_RUN_MONGO_INTEGRATION=1 NYC_RUN_REDIS_INTEGRATION=1` : **22 passed** ;
- frontend : `npm run lint` 0 problème, `npm test` **45 passed**, `npm run build` OK, `node scripts/analyze-bundle.mjs` **6/6 PASS** ;
- E2E local (`scripts/run_e2e_local.sh`) : **30/30 PASS** (15 captures, 0 erreur console/page) ;
- scénarios fiabilité : **6/6 PASS** ; benchmark concurrent : **PASS** (2 100 requêtes mesurées) ;
- `pip-audit` : 0 vulnérabilité connue ;
- `git diff --check` OK ; `check_readme_links.py` OK ; YAML CI revalidé ;
- intégrité : MongoDB `nyc_mobility` `dbHash` `648613804afda36048787bb7b92b247b` inchangé, comptages inchangés (265 zones, 1 run, 6 288 forecast, 1 430 167 demand/performance, 4 349 888 od), Redis local sans clé résiduelle, bases éphémères supprimées, ports 8000/5173/18080/15173 libres, services partagés intacts.

**Échecs/ignorés assumés** : 27 tests opt-in ignorés par défaut (22 intégrations + 5 HDFS non relancés) ; restauration de volumes HDFS non testée ; tests de contrat C et orchestration absents ; revue visuelle des diagrammes non réalisée ; avertissement `StarletteDeprecationWarning` conservé avec plan.

## 10. Limites restantes et verdict

**Réserves restantes (14 sur 36) :**

- `DEFERRED` (5) : R-012 (tests HDFS hors CI standard, Lab B requis), R-027 (override systemd, décision humaine), R-029 (revue visuelle Archify), R-031 (tests contrat C / orchestration faux YARN/WebHDFS), R-036 (compose de démonstration API/frontend).
- `ACCEPTED` (9) : R-009 (métriques en mémoire), R-013 (résiduels upstream des images Hadoop durcies, loopback uniquement, condition avant exposition publique/Kiri), R-014 (digests non épinglés, politique locale), R-024 (rétrospectif 2025 uniquement), R-025 (médiane `null` D-07), R-026 (hôte unique, pas de HA), R-028 (pas d'auth, loopback D-15), R-032 (avertissement Starlette avec plan de migration), R-035 (Redis volatile sans persistance).

**Limites techniques documentées** : paramètres du modèle figés (`seasonal_blend_v1`), profil seul meilleur sur avril/septembre et zones faible volume, 6 fenêtres rolling-origin perdues contre la baseline B, biais +0,868 sur cellules observées à 1 pickup, aucune cellule source à 0 pickup mais 36,33 % de cellules cibles non observées ; OD 31 jours coûteux sans cache (~330 ms `count_documents`, 1 243 ms p50 no_cache @8) ; `count_documents` incompressible avec le contrat actuel ; restauration HDFS non testée ; images Hadoop durcies mais non exemptes de vulnérabilités upstream (R-013 `ACCEPTED`) ; hôte 4 vCPU / ~2,8 GiB (mesures non extrapolables).

**Verdict : GO WITH RESERVATIONS.** Tous les lots du plan ont été exécutés avec preuves reproductibles, les garde-fous ont été respectés, 22 réserves sont closes et les 14 restantes sont explicitement statuées avec justification, impact et condition de reprise ; le durcissement des images Hadoop (addendum 2027-01-01) réduit fortement la surface OS/jars et documente les résiduels upstream acceptés en loopback, et le run CI GitHub `53087975299` est vert (job `e2e` inclus, R-001 `CLOSED`, T076 cochée). Le verdict n'est pas `GO` en raison des réserves différées/acceptées documentées (HDFS hors CI, résiduels upstream de l'image Hadoop durcie, orchestration/contrat C, restauration HDFS). Il n'est pas `NO-GO` car aucune régression n'est détectée et chaque réserve restante possède une condition de reprise vérifiable.

## Addendum — Durcissement des images Hadoop et incident ABI (2027-01-01)

**Contexte** : les images `nyc-mobility-hadoop:3.5.0` (dev) et `nyc-mobility-hadoop-lab:3.5.0` (Lab B) reposaient sur `apache/hadoop:3.5.0` (Ubuntu 24.04.4, OpenJDK 17.0.18) avec des vulnérabilités OS/jars résiduelles (R-013). Le durcissement a été exécuté sans supprimer aucun volume (`lab_*`, `hadoop_*`) et sans modifier `seasonal_blend_v1` ni les résultats métier.

**Modifications** :
- `docker/hadoop/Dockerfile` et `docker/hadoop-multinode/Dockerfile` : `apt-get -y upgrade` ajouté au build, puis appel du script partagé `harden-jars.sh` (copie identique dans les deux dossiers).
- `harden-jars.sh` : **63 jars** remplacés depuis Maven Central avec SHA-256 vérifié dans `common/lib`, `hdfs/lib`, `yarn/lib`, `tools/lib` et `yarn/timelineservice/lib` ; WAR `hadoop-yarn-applications-catalog-webapp-3.5.0.war` reconstruit ; suppression de `hadoop-client-runtime`, `hadoop-client-minicluster`, `hadoop-tos`, `hadoop-gcp`, `hbase-shaded-client` et de l'outillage pipx/robotframework ; contrôles post-remplacement (absence des anciennes versions, présence des nouvelles).
- **Incident ABI et correctif** : un premier rebuild avec `commons-configuration2 2.15.0` (alors que l'image conservait `commons-io 2.16.1`) a fait échouer le démarrage du NameNode (`java.lang.NoSuchMethodError: org.apache.commons.configuration2.io.HomeDirectoryLocationStrategy$Builder.getUnchecked()`, master Lab B `Exited`, healthcheck KO). Les scripts ont été corrigés vers `commons-configuration2 2.15.1`, `commons-io 2.22.0`, `commons-lang3 3.20.0` et `commons-text 1.15.0` (mappings `2.10.1→2.15.1`, `2.16.1→2.22.0`, `3.18.0→3.20.0`, `1.14.0→1.15.0`), avec contrôles étendus au WAR et aux répertoires Hadoop ; les deux images ont été reconstruites et validées.

**Images finales** :
- dev : `nyc-mobility-hadoop:3.5.0` — `sha256:64cb6a339a294bc8a1e8cc12f364d86e683c3c3c23e5d48cff59c38fae398fc4` ; conteneur `nyc-mobility-hadoop` recréé `--no-start` sur cette image.
- Lab B : `nyc-mobility-hadoop-lab:3.5.0` — `sha256:afe1e5f64f15cefc9f85886a04377c49c1b13e5c28c450855a16b6d052b5726f` ; Lab B recréé `--force-recreate --no-build` sur volumes existants.

**Scans Trivy 0.77.0 (base locale, `--scanners vuln`)** — preuves `reports/evidence/mission014-1/security-trivy-hardening.txt`, `security-trivy-dev-final.json`, `security-trivy-lab-final.json` :
- avant (image dev 2026-12-31, `46057d0a…`) : OS 13 HIGH / 1 036 MEDIUM / 78 LOW ; jars 12 CRITICAL / 211 HIGH / 179 MEDIUM / 6 LOW ; Python 9 findings (dev) / 4 MEDIUM (scan dev avant) ;
- après (images finales, résultats identiques dev et Lab B) : OS **0 HIGH / 145 MEDIUM / 15 LOW** (aucun `FixedVersion`), jars **0 CRITICAL / 8 HIGH / 9 MEDIUM / 0 LOW**, Python **0 finding** ;
- résiduels upstream assumés et documentés (R-013 `ACCEPTED`, loopback uniquement, condition avant exposition publique/Kiri) : `hadoop-shaded-guava-1.5.0.jar` (guava 33.4.8-jre, CVE-2026-102554 HIGH, 3 copies ; rebuild testé dans `/tmp/opencode/shaded-guava-build` **non intégré**), jetty 9.4.58 (`jetty-http` CVE-2026-2332 HIGH / CVE-2024-6763 MEDIUM, `jetty-security` CVE-2026-10050 HIGH, `jetty-server` CVE-2026-6790 MEDIUM ; 9.4.60/9.4.63 absents de Maven Central, branche 9.4 EOL), `commons-lang` 2.6 (CVE-2025-48924 MEDIUM sans fix, 2 copies), `jsonschema2pojo-core` 1.0.2 (CVE-2025-3588 MEDIUM sans fix). La stack n'est **pas** déclarée exempte de vulnérabilités.

**Non-régression validée** :
- Lab B : master/worker1/worker2 `healthy` ; identité NameNode inchangée (`namespaceID=1497113036`, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`) ; HDFS `/data/nyc_mobility` **79 fichiers / 65 répertoires / 5 282 862 461 octets** ; 2 DataNodes LIVE, 0 bloc manquant/corrompu/sous-répliqué ; 2 NodeManagers RUNNING ;
- smoke dev : `hadoop version` 3.5.0 ; `Snappy.compress` aller-retour OK (`snappy=1.1.10`) ; lecture Parquet SNAPPY **5 lignes** (`parquet_snappy_rows=5 snappy=1.1.10.9`) ; jars `commons-configuration2-2.15.1`, `commons-io-2.22.0`, `commons-lang3-3.20.0`, `commons-text-1.15.0` et `snappy-java-1.1.10.9` présents dans `common/lib`, `hdfs/lib` et le WAR YARN ;
- tests : **37 tests JUnit PASS** (35 `jobs/analytics-mapreduce` + 2 `poc/wordcount`, 0 échec) ; **5 tests d'intégration HDFS opt-in PASS** (`tests/integration/test_hdfs_lab_integration.py`) ; MongoDB `nyc_mobility` et Redis intacts (`healthy`), aucun volume supprimé.

**Registre** : R-013 reclassée `ACCEPTED` (résiduels upstream, condition de reprise avant exposition publique/Kiri) ; compteurs finaux après clôture CI **22 CLOSED / 9 ACCEPTED / 5 DEFERRED / 0 OPEN**. Verdict inchangé : **GO WITH RESERVATIONS** (run GitHub `53087975299` vert, R-001 `CLOSED`, T076 cochée).

## Addendum — Clôture CI, R-001 et T076 (2027-01-01)

**Run final** : GitHub Actions **`53087975299`** (`push` sur `main`, commit `ee34254bfd51448b9c7c38111e8604eaaeac3bed`, `completed/success`, 4 jobs verts) : `Repository checks` (`pip-audit`, 159 tests Python, liens README, Compose), `Frontend lint, tests and build` (45 tests, budgets bundle 6/6), `Build Java jobs and PoCs` (37 JUnit), `Deterministic E2E and service integrations` (MongoDB 8/Redis 8 éphémères, 22 intégrations opt-in, E2E Playwright 30/30). Preuve : `reports/evidence/mission014-1/ci-run-53087975299.txt`.

**Échecs corrigés avant le run vert** :
- run `53072174642` (commit `68dba6b`) : job `e2e` en échec car Playwright 1.66 installe Chrome sous `chromium-1260/chrome-linux64/chrome` et `chrome-headless-shell-linux64/` alors que `verify-real-backend.mjs` cherchait `chrome-linux/headless_shell` ; correctif `be90d89` (utilisation de `chromium.executablePath()` et recherche des deux layouts) ;
- run `53072433316` (commit `be90d89`) : 29/30 contrôles E2E passaient, seul `no-console-errors` échouait sur un 404 de favicon ; correctif `ee34254` (`frontend/public/favicon.svg` + `<link rel="icon">`, ajout de l'URL des erreurs console dans le rapport).

**Conséquence registre** : R-001 passe `CLOSED`, T076 est cochée dans `specs/001-core-analytics/tasks.md` (T080 reste non cochée car les tests de contrat C complets restent différés R-031) ;

## Addendum — Réconciliation Mission 014.2 (2027-01-01)

La Mission 014.2 réconcilie quatre points sans modifier les résultats métier ni le modèle : **(1)** R-015 est décomposée en **R-015a MongoDB `CLOSED`** (preuves existantes conservées) et **R-015b HDFS `OPEN`** (restauration de volumes HDFS jamais exécutée ; limite désormais visible) ; **(2)** **R-021 est remise `OPEN`** : la reproduction exacte du split TEST de décembre (mois complet, 744 h, masque commun n=97 160) confirme blend MAE 12,498587 vs naïve t-24 12,185056 ; les fenêtres rolling-origin de décembre utilisées en 014.1 ne couvraient que 2 jours (3 et 13 décembre) et n'étaient pas comparables ; **(3)** **R-022 reclassée `ACCEPTED`** : sémantique des heures absentes auditée et rendue explicite (absence ≠ zéro, prédictions séparées, couverture affichée, `connectNulls=false`), incertitude structurelle conservée (0 cellule source à 0 pickup, 36,33 % non observées) ; **(4)** documentation Docker réconciliée (dashboard/prévision implémentés, API image non fournie vs application lancée hors Docker, 6 collections avec `forecast_hourly_zone`). **Compteurs courants après 014.2 : 20 `CLOSED` / 10 `ACCEPTED` / 5 `DEFERRED` / 2 `OPEN` sur 37 réserves courantes.** Preuves : `reports/evidence/mission014-2/december-reproduction.json`, `scripts/reproduce_forecast_december.py`, `docs/reviews/mission014-2-final-report.md` et rapports de lots. compteurs finaux **22 CLOSED / 9 ACCEPTED / 5 DEFERRED / 0 OPEN**.
