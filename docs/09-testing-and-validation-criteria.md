# Testing & Validation Criteria

## 1. Principes

- Aucun résultat n'est déclaré sans preuve d'exécution (commande + sortie observée).
- Les tests de données, conversion Parquet, mappers/reducers, MongoDB, Redis, API, prévision et environnement Docker sont séparés.
- Les seuils de qualité sont configurables et versionnés avec le run.
- Les benchmarks documentent matériel, dataset, paramètres, répétitions et méthodologie.

## 2. Tests de données

- Schéma canonique : colonnes requises, types, casse harmonisée (`airport_fee`), gestion de `cbd_congestion_fee`.
- Bornes temporelles : nulls interdits sur pickup/dropoff, dropoff >= pickup, timestamps hors période détectés.
- Contraintes durée/distance : valeurs négatives, nulles, extrêmes flaggées/quarantinées selon règles.
- Intégrité référentielle : LocationID dans 1..265 ; zones 264/265 classées explicitement.
- Détection des doublons (méthode documentée) et `trip_id` technique.
- Distinction explicite des couches : brut, harmonisé, valide, rejeté/quarantaine, feature calculée ; une ligne brute est classée exactement une fois.
- Conversion Parquet → format d'échange (Option B, si Streaming retenu) : types, champs requis, échappement des séparateurs, déterminisme, comptage `exchange_rows`, absence de lignes invalides dans le flux d'échange (seuls les trajets `is_valid=true` sont envoyés aux mappers). Si Option A Java native : lecture directe Parquet, types/NULL/timestamps/doubles préservés (PoC Mission 002 : 410 puis 400 000 doubles vérifiés bit à bit), projection de colonnes, absence de lignes invalides.
- Réconciliation des comptages entre étapes : `raw_rows = valid_rows + rejected_rows` et agrégats vs échantillon de référence.

### Conditions de vérification de `raw_rows = valid_rows + rejected_rows`

L'égalité n'est testable que si : même périmètre de fichiers/dataset_version ; chaque ligne brute produit exactement une ligne harmonisée classée valide **ou** rejetée avec motif ; les lignes hors période suivent une politique explicite (rejet motivé ou compteur séparé, jamais ignorées) ; les comptages sont réalisés après tout filtrage/déduplication et journalisés par fichier et par run ; une erreur de lecture échoue explicitement ou est comptée. `flagged_rows` est inclus dans `valid_rows` et ne s'y ajoute pas.

## 3. Tests des transformations logiques, mappers et reducers

Les responsabilités logiques (Demande, Performance, OD) sont testées indépendamment du nombre de classes mapper ou de jobs retenu (D-03).

Pour chaque fonction logique de mapping :
- entrée minimale valide ;
- champs null/manquants ;
- valeurs limites (durée nulle, distance nulle, vitesse extrême, zone 264/265) ;
- plusieurs lignes partageant la même clé ;
- sortie strictement conforme au contrat (`specs/001-core-analytics/contracts/mapper-reducer-contracts.md`).

Reducer :
- somme de compteurs ;
- agrégation des sommes/counts (moyenne dérivée correctement) ;
- entrées triées par clé comme attendu ;
- résultat stable (formatage des nombres, ordre) et tolérance documentée pour les sommes de flottants (non strictement associatives) ;
- comportement sur groupe vide ou invalide (pas de division par zéro ; `mean_speed_mph=null` si `speed_valid_count=0`) ;
- clés préfixées si le mode composite est retenu (D-03) ;
- vérification que le nombre de tâches reducer est un paramètre d'exécution et ne change pas les agrégats au-delà de la tolérance documentée.

## 3bis. Tests de l'environnement Docker

**État au 2026-12-28 :** les tests d'infrastructure ci-dessous ont été exécutés avec succès dans la Mission 001 (10 tests réels, `reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`) ; la Mission 002 a en outre exécuté avec succès sur YARN un job Java map-only de lecture Parquet (fixture 120 lignes + échantillon réel limité 100 000 lignes, `reports/evidence/mission002_parquet_poc_2026-12-25.txt`, rapport `docs/reviews/parquet-hadoop-ingestion-study.md`). La Mission 004 a en outre ingéré les 12 fichiers 2025 + lookup dans HDFS (manifeste vérifié indépendamment, idempotence, refus d'écrasement ; `reports/evidence/mission004_hdfs_ingestion_2025.txt`, `docs/reviews/mission004-hdfs-ingestion-report.md`) et exécuté avec succès le job pilote WordCount Java (T019a, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme). Restent non exécutés un job Hadoop Streaming, tout job analytique et les tests applicatifs Redis (cache-aside/fallback avec l'API).

- Démarrage de la stack (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` image officielle `redis:8.8` locale en cache volatile, `nyc-mobility-api:dev` future) avec logs observés : **fait le 2026-12-25** (3 services `healthy`, aucun formatage NameNode) ; les images/tags projet `nyc-mobility-*` sont construits/tagués.
- HDFS : NameNode hors safe mode, DataNode enregistré, `hdfs dfs -ls /` et écriture/lecture d'un fichier.
- Persistance : recréation des conteneurs sans suppression des volumes → données HDFS et MongoDB conservées ; vérifier le non-reformatage du NameNode. **Fait le 2026-12-25** (`VERSION` SHA-256 identique, HDFS/MongoDB relus ; Redis volatile attendu, clé absente).
- Healthchecks et ordre de démarrage ; MongoDB/Redis non exposés publiquement (loopback uniquement). **Fait le 2026-12-25** (healthchecks JMX/REST YARN, `mongosh ping`, `redis-cli ping` ; ports sur `127.0.0.1`).
- Test minimal de soumission d'un job Hadoop Streaming (si la Phase 2 n'est pas commencée, au moins `hadoop version` et accès au jar Streaming) : **non exécuté à ce jour** ; un job d'exemple Hadoop fourni (`wordcount`) et le PoC Java map-only de lecture Parquet (Mission 002, 2026-12-25) ont réussi comme tests d'infrastructure/lecture.
- **Job pilote WordCount Java** : compiler `nyc-mobility-wordcount.jar` (classe `org.nycmobility.WordCount`, API MapReduce Java), charger un corpus texte de test dans HDFS, soumettre via `hadoop jar ... org.nycmobility.WordCount <input> <output>`, vérifier le comptage attendu (mots et occurrences) et journaliser commande + sortie YARN/HDFS réelles. Ce test valide Java/YARN/HDFS ; il ne remplace pas les tests des agrégats Streaming. **Fait le 2026-12-25 (Mission 004)** : jar `nyc-mobility-wordcount.jar` compilé (JDK 17/Maven), corpus contrôlé dans HDFS, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme (`hadoop 4`, `hdfs 2`, `java 1`, `mapreduce 2`, `mobility 1`, `nyc 1`, `wordcount 1`, `yarn 2`), preuves dans `reports/evidence/mission004_hdfs_ingestion_2025.txt` §7.
- Les tests d'infrastructure Docker et le job pilote WordCount Java sont réellement exécutés le 2026-12-25 ; la Mission 005 (2026-12-28) a exécuté 18 tests unitaires du socle B ; **après la Mission 014.1 (2026-12-31), 159 tests unitaires Python passent** (socle B, règles D-05/D-06/D-14, validation analytique, publication MongoDB, HDFS, API, cache Redis, **28 tests forecasting/API forecast** + **2 tests rolling-origin** — grille DST, `NaN` jamais zéro, splits, lags, masque commun, MAE/RMSE, sélection validation, anti-leakage, publication, API forecast, évaluation frozen-params — et frontend **45 tests** / 6 fichiers), **22 tests d'intégration opt-in** passent sur bases éphémères isolées (`NYC_RUN_MONGO_INTEGRATION=1`, `NYC_RUN_REDIS_INTEGRATION=1` : 12 MongoDB/API, 6 Redis réel, 4 forecast dont isolation inter-versions), **37 tests JUnit Java passent** (35 analytics + 2 WordCount), **5 tests d'intégration HDFS** (`tests/integration/test_hdfs_lab_integration.py`, opt-in) ont été exécutés avec succès contre le Lab B réel (non relancés), et les **scénarios réels de fiabilité** (6 scénarios PASS, `reports/evidence/mission014-1/reliability-scenarios.json`) + **E2E déterministe 30/30** (`reports/evidence/mission014-1/e2e-local/`) + **benchmark concurrent** (`backend-concurrency-benchmark.json`) ont été exécutés en Mission 014.1. Détails et limites : `tests/README.md`. Le job CI `e2e` a été exécuté vert sur GitHub Actions (run `53087975299`, 2027-01-01 : 22 intégrations opt-in + E2E 30/30) ; les tests restants (orchestration YARN/WebHDFS, tests de contrat C complets) sont des réserves tracées dans le registre (`R-031`, `R-012`).

## 4. Tests MongoDB

- Documents conformes au schéma (`docs/06-data-schemas-and-api.md`).
- Index alignés sur les filtres fréquents ; `explain` documenté.
- Agrégats comparés aux résultats de référence.
- Upsert/re-run idempotent : aucun doublon après deux publications du même run.
- Filtres de période/zone/borough et pagination bornée.

## 5. Tests Redis (obligatoires)

Redis étant exigé par le professeur pour la démonstration, ces tests doivent être exécutés avec le service Redis déployé dans Docker ; ils ne sont pas conditionnels.

- Service Docker démarré et `redis-cli ping` vérifié : **fait le 2026-12-25** (infrastructure Redis volatile : `PONG`, `SET`/`GET`, expiration, indisponibilité infra sans impact Hadoop/MongoDB) ; **points applicatifs exécutés en Mission 012 (2026-12-31)** avec l'API réelle et Redis local (`nyc-mobility-redis`) :
- [x] Cache miss puis cache hit (`overview`/`demand`/`performance`/`od-flows`, Redis réel ; `meta.cached` `false` puis `true`).
- [x] TTL respecté (TTL Redis réel `0 < ttl <= 300` ; expiration réelle avec TTL configuré à 2 s → miss puis recalcul).
- [x] Invalidation après nouvelle publication ou contournement par nouvelle version de clé (nouveau `run_id` actif → nouvelles clés ; autre `dataset_version` → espace distinct).
- [x] Clé distincte pour paramètres distincts (tri/normalisation, défauts appliqués, URLs équivalentes).
- [x] Fallback MongoDB si Redis indisponible (GET/SET/DELETE ; `cached=false`, aucune erreur exposée ; rétablissement → miss puis hit ; `NYC_REDIS_URL=""` → cache désactivé).
- [x] Entrée corrompue/invalide supprimée puis remplacée depuis MongoDB.
- [x] Métriques hit/miss/erreur/fallback et latences Redis/MongoDB collectées (`CacheMetrics`, logs structurés sans secrets ; snapshots benchmark).

## 6. Tests Forecast

- Split chronologique strict : aucune fuite du futur.
- Baseline naïve comparée au modèle candidat sur le même holdout.
- MAE/RMSE globales et par zone.
- Gestion des zones à faible volume ou volume nul.
- Reproductibilité de l'entraînement (graine, version des données, paramètres).

## 7. Tests API / Dashboard

- **API — fait en Mission 011 (2026-12-30)** : validation des paramètres (dates ISO strictes, `from <= to`, plage max 31 jours inclus, granularité, IDs de zone 1..265, `limit`/`page` bornés, borough normalisé) ; réponses d'erreur structurées (400/404/405/503/500 sans trace/credentials) ; enveloppe commune et provenance (`dataset_version`, `run_id`, `cached=false`, `warnings`, `data_period`, `pagination`) ; run actif `SUCCEEDED` le plus récent et absence de run → 404 `NO_ACTIVE_RUN` ; règle D-12 (référence nulle, < 20 pickups, cas positifs/négatifs) ; recalcul des moyennes sommes/counts et `median_duration_min=null` ; pagination/tri OD déterministes ; isolation inter-runs/datasets ; données manquantes sans invention ; MongoDB indisponible → 503 ; CORS limité aux origines locales ; routes strictement GET lecture seule ; **forecast implémenté en Mission 014** (validation `from`/`to`/`zone_id`/`model_version`, résolution dernière version, 404 `FORECAST_NOT_FOUND`, avertissements 2025≠2026 + demande observée, cache Redis, fallback MongoDB) avec 28 tests forecasting/API forecast. **21 tests unitaires API initiaux** (`test_api_validation.py`, `test_api_services.py`, `test_api_app_errors.py`) et **11 tests d'intégration MongoDB/API** (`tests/integration/test_mongodb_api_integration.py`, base éphémère) + **3 tests d'intégration forecast** (`tests/integration/test_forecast_integration.py`).
- **Dashboard — fait en Missions 013–014, complété Mission 014.1 (2026-12-31)** : 5 vues (Overview, Demand, Performance, OD Flows, Forecast) ; période des données, version du run, mention « demande observée », variation masquée D-12, `null` → indisponible, pagination OD bornée, sélection zone/journée Forecast, série 24 h prédit vs observé, provenance, mention obligatoire 2025≠2026 ; **45 tests frontend** (6 fichiers Vitest/Testing Library) + vérification Playwright **30/30** sur fixture déterministe isolée (`reports/evidence/mission014-1/e2e-local/real-backend-verification.json`, 15 captures) incluant états vides, erreur 503 + retry, valeurs nulles et absence d'observation ; **job CI `e2e` ajouté** (MongoDB 8/Redis 8 éphémères, 22 intégrations opt-in, Chromium, artefacts en échec) — exécuté vert sur GitHub Actions (run `53087975299`, 2027-01-01 : 22 intégrations opt-in + E2E 30/30) ; R-001 `CLOSED`, T076 cochée.
- **Prévision — fait en Mission 014, complété Mission 014.1 (2026-12-31, T060–T065)** : `tests/unit/test_forecasting_series.py`, `test_forecasting_evaluation.py`, `test_forecasting_publish.py`, `test_api_forecast.py` (**28 tests**) + `tests/unit/test_forecasting_rolling.py` (**2 tests** rolling-origin) : grille DST, `NaN` jamais zéro, splits chronologiques, lags, masque commun, MAE/RMSE, sélection validation, anti-leakage, documents, planification insert/noop/conflit, index, API validation/404/avertissements/cache, évaluation temporelle à paramètres figés ; `tests/integration/test_forecast_integration.py` (**4 tests** opt-in : publication idempotente/versionnement/remplacement explicite, API 24 h/provenance/avertissements/404, isolation de deux `model_version`, `explain` IXSCAN) ; suite globale `pytest -q` **159 passed, 27 skipped** (après ajout rolling-origin ; les 27 ignorés sont les 22 intégrations opt-in + 5 tests HDFS).
- **Cache Redis — fait en Mission 012 (2026-12-31, T052–T055)** : miss/hit, TTL 300 s vérifié, clés versionnées `dataset_version`+`run_id` normalisées, contournement par nouveau run/dataset, fallback MongoDB `cached=false`, entrée corrompue récupérée, métriques/logs, **21 tests unitaires cache/API + 6 tests d'intégration Redis réel isolés**, benchmark réel 5 catégories × 4 modes (`reports/evidence/mission012-redis-benchmark.json`, rapport `docs/reviews/mission012-redis-cache-report.md`). Limite : pas de test de charge concurrente.

## 8. Expériences de performance

Comparer :
- temps de traitement local de référence vs Hadoop Streaming (même données, même matériel/cluster documenté) ;
- exécution du job pilote WordCount Java (temps, nombre de tâches map/reduce, sortie) documentée comme preuve technique séparée, pas comme benchmark analytique ;
- temps de requête MongoDB sans cache vs Redis hit (mesuré Mission 012 : 5 catégories × 4 modes, 30 répétitions, médiane/p95, réponses identiques SHA-256, `reports/evidence/mission012-redis-benchmark.json`) ;
- nombre de lignes, configuration, ressources, répétitions suffisantes.

**Interdit :** annoncer un speedup ou un gain sans benchmark reproductible et sans documenter les limites (pseudo-cluster, échantillon, etc.).

## 9. Critères de validation du projet

| ID | Critère | Preuve attendue | Statut (actualisé 2026-12-31, Mission 014.1) |
|---|---|---|---|
| V-01 | Faisabilité des données documentée avec mesures réelles | `03-data-feasibility-report.md` + preuves JSON | **Fait** (2026-12-15) |
| V-02 | Profilage complet de la période retenue | Rapport par fichier, nulls, distributions, doublons, zones | **Fait pour 2025** (2026-12-22, 12 fichiers, 48 722 602 lignes) — `reports/data-profile-2026-12-22.md` ; profilage étendu 2022–2025 du 2026-12-20 conservé (différé) |
| V-03 | Schéma canonique et harmonisation validés | Tests de schéma sur la variante C (2025 ; mapping A/B prêt pour l'extension différée) | **Partiel (Mission 005, 2026-12-28)** : harmonisation variante C → `canonical_v1` (20 champs + 5 provenance = 25 colonnes, `source_row_number` base 0) testée sur fixtures (`tests/unit/test_quality_canonical.py`) et échantillon HDFS borné 100 000 lignes ; mapping A/B non implémenté (extension 2022–2024 différée) ; **réalisé en Mission 009 (2026-12-29)** : staging HDFS 12 fichiers, 48 722 602 lignes harmonisées, 25 colonnes + provenance, validation blob `staging`/`clean`/`quarantine` |
| V-04 | Qualité : rejets motivés, aucune perte silencieuse | `raw_rows = valid_rows + rejected_rows` par run | **Partiel (Mission 005, 2026-12-28)** : mécanique de partition/réconciliation pilotée par masques explicites testée sur fixtures avec codes synthétiques `TEST_ONLY_*` (`raw_rows = valid_rows + rejected_rows`, motifs, flags) et égalité `raw_rows_read == staged_rows_written` vérifiée sur fixtures et échantillon HDFS borné ; **V-04 satisfait par la Mission 009 (2026-12-29)** : règles D-05/D-06/D-14 codées (`src/quality/policy.py`), run réel 12 fichiers — `raw=48 722 602 = valid 48 720 153 + rejected 2 449`, 13 710 295 flaggés, quarantaine motivée, réconciliation complète (`reports/evidence/mission009_preparation_manifest.json`) |
| V-05 | Agrégats Hadoop déterministes et réconciliés | Tests fixtures + comparaison échantillon de référence | **Fait en Mission 009 (2026-12-29)** : Job A/Job B `SUCCEEDED`, réconciliation complète `sum=48 720 153` (demand/performance/od, flagged=13 710 295), contrôle indépendant Python/PyArrow 2025-01 (96 989 clés, 3 475 080 lignes ; 28 385 clés OD, 349 112 lignes), tolérances flottantes documentées ; validation fixture 10 lignes |
| V-06 | Traitements Hadoop retenus documentés et testés (sans nombre figé a priori) | Analyse D-03 + contrats + tests unitaires + architecture réellement exécutée décrite | **Décidé (D-03/D-13/D-07, 2026-12-29)** : Option A Java MapReduce natif Parquet, Job A Demande+Performance, Job B OD, `median_duration_min=null` ; **D-03/D-13 closes définitivement (Mission 010)** ; **implémenté et exécuté en Mission 009 (2026-12-29)** : `jobs/analytics-mapreduce/` + `src/analytics/`, 12 maps et 2 reduces par job, 1 430 167 clés heure×zone, 4 349 888 clés OD, `median_duration_min=null` ; **87 tests unitaires Python + 37 tests JUnit Java + 5 tests d'intégration HDFS** après compléments post-audit (2026-12-30) |
| V-07 | Publication MongoDB idempotente et requêtes validées | Tests upsert + `explain` + requêtes dashboard | **Satisfait (Missions 009, 011, 014, 014.1)** : publication validée dans `nyc_mobility` (1 430 167 demand, 1 430 167 performance, 4 349 888 od_flows, 265 zones, 6 288 `forecast_hourly_zone` (Mission 014), `pipeline_runs` SUCCEEDED, index D-08 + 3 index forecast, upserts idempotents, réexécution sans doublon/noop vérifiée) ; `explain("executionStats")` sur 8 requêtes représentatives (Mission 009), **9 requêtes API réelles (Mission 011)**, 3 requêtes forecast (Mission 014) et requête OD 31 jours (Mission 014.1 : 262 577 docs, `IXSCAN` 262 577 clés/docs, 426 ms) ; requêtes dashboard exercées par l'E2E réel (`reports/evidence/mission014-1/e2e-local/`) |
| V-08 | Cache Redis démontré avec mesures (obligatoire) | Service Docker, hit/miss, TTL, invalidation, fallback, latences | **Satisfait en Mission 012 (2026-12-31)** : Redis Docker réel (`redis:8.8` volatile, `PONG`, tests infra 2026-12-25) + cache-aside D-10 implémenté/testé (`src/cache/`, 21 tests unitaires, 6 tests d'intégration Redis réel isolés) : miss/hit, TTL 300 s vérifié, clés `dataset_version`+`run_id` normalisées, nouveau run actif → nouvelles clés, fallback MongoDB `cached=false` sans erreur exposée puis rétablissement, entrée corrompue supprimée/remplacée ; benchmark réel `reports/evidence/mission012-redis-benchmark.json` (5 catégories × 4 modes, 30 répétitions, p95, SHA-256 métier identique, latences Redis/MongoDB séparées ; gains médians hits vs no_cache −21,4 % à −95,1 %, coût résiduel métadonnées MongoDB sur hit documenté) ; rapport `docs/reviews/mission012-redis-cache-report.md` ; limite : pas de charge concurrente |
| V-09 | Prévision évaluée vs baseline sur split temporel | MAE/RMSE globaux et par zone, absence de leakage | **Satisfait (Mission 014 + Mission 014.1)** : split chronologique VAL/TEST sans fuite (9 contrôles) et **rolling-origin 32 origines** à paramètres figés (`alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`, `lag_hours=168`), masque commun n=97 252, `leakage_checks.all_passed=true` ; agrégat blend MAE/RMSE **8,121385/18,544398** vs A 13,413493/34,398429, B 9,799223/22,749146, profil 8,481681/19,595501 ; blend meilleur que B 26/32 fenêtres et A 30/32 ; segments mois/pointe/creux/semaine/week-end/paliers de volume complets ; **décembre — deux mesures distinctes à ne pas confondre** : (1) split TEST, mois complet 744 h, masque commun n=97 160 : blend MAE **12,498587** vs naïve t-24 **12,185056** (+0,313531/+2,573 %), RMSE 30,286072 vs 30,173132, Mean Error −1,578208 vs −0,035179, reproduction exacte de la référence 014 (`reports/evidence/mission014-2/december-reproduction.json`, `reproduction_check.all_metrics_match_original=true`) — dégradation concentrée semaine/heures 15–22/demandes et zones élevées, 179 zones meilleures vs naïve sur 236 ; **R-021 `OPEN`** ; (2) rolling-origin décembre : 2 fenêtres seulement (cibles 3 et 13 décembre, n=3 080 et 3 188), blend 9,762 et 11,719, non comparables au mois complet. Limites : profil meilleur en avril/septembre, biais faible volume documenté ; **aucune modification du modèle** |
| V-10 | Dashboard complet et honnête | 4 pages, filtres, métadonnées, avertissements | **Satisfait (Missions 013–014 + Mission 014.1)** : 5 vues (Overview, Demand, Performance, OD Flows, Forecast), métadonnées/avertissements, D-12, `null` ≠ zéro ; E2E déterministe **30/30** (`reports/evidence/mission014-1/e2e-local/real-backend-verification.json`, 15 captures), 45 tests frontend, bundle 6/6 budgets PASS (`frontend-bundle-after.json`), chargement mesuré (`frontend-load-measure.json`) ; job CI `frontend` + budget bundle + job `e2e` ajoutés (run GitHub `53087975299` vert le 2027-01-01 : 30/30) |
| V-11 | Documentation et ADRs cohérents | Liens, statuts, décisions mises à jour | **Satisfait avec limites tracées (Missions 014.1 et 014.2, 2027-01-01)** : addenda datés aux rapports 012/013/014, `tasks.md` aligné sur preuves (T029/T035/T043/T076/T081–T083/T085/T086 cochées ; T080/T087 partielles assumées), registre R-001..R-036 avec R-015 décomposée (R-015a `CLOSED`, R-015b `OPEN`), R-021 `OPEN`, R-022 `ACCEPTED` — compteurs 20 `CLOSED` / 10 `ACCEPTED` / 5 `DEFERRED` / 2 `OPEN` sur 37 réserves courantes ; documentation Docker réconciliée (dashboard/prévision implémentés, API image non fournie vs application lancée hors Docker, 6 collections avec `forecast_hourly_zone`), README/index synchronisés, rapport final 014.2 11 sections ; liens vérifiés ; limites : cahier des charges PDF v1.9 daté Mission 014, diagrammes non régénérés Mission 014.1 |
| V-12 | Sécurité de base | Secrets hors Git, ports non exposés, filtres bornés | **Satisfait avec limites tracées (Missions 011–014.1)** : ports publiés sur loopback uniquement, `.env.example` sans secrets, CORS local, routes GET seules sans admin/métriques/écriture, logs sans URI/credentials, erreurs sans trace, Redis/MongoDB non exposés ; **`pip-audit` en CI et local** (« No known vulnerabilities found », `reports/evidence/mission014-1/security-pip-audit.txt`) ; **images Hadoop dev/Lab B durcies le 2027-01-01** (`apt-get -y upgrade`, 63 jars remplacés avec SHA-256 vérifié, WAR YARN reconstruit, composants optionnels non utilisés retirés) ; scans Trivy 0.77.0 avant/après (`reports/evidence/mission014-1/security-trivy-hardening.txt`) : OS 13 HIGH / 1 036 MEDIUM / 78 LOW → 0 HIGH / 145 MEDIUM / 15 LOW (aucun `FixedVersion`), jars 12 CRITICAL / 211 HIGH / 179 MEDIUM / 6 LOW → 0 CRITICAL / 8 HIGH / 9 MEDIUM / 0 LOW, Python 9 findings → 0 ; politique Trivy/tags documentée (`docs/12` §3.6.1, `docs/10` §3) ; limites : résiduels upstream de l'image Hadoop durcie (`hadoop-shaded-guava`, jetty 9.4.58, `commons-lang` 2.6, `jsonschema2pojo-core` 1.0.2) documentés et acceptés en loopback (R-013 `ACCEPTED`, condition avant exposition publique/Kiri), digests non épinglés (R-014 `ACCEPTED`), pas d'authentification (D-15, R-028 `ACCEPTED`) ; revue D-15 requise avant exposition publique/Kiri ; la stack n'est pas déclarée exempte de vulnérabilités |
| V-13 | Environnement Docker opérationnel et persistant | Démarrage réel, logs, HDFS/MongoDB testés, redémarrage avec volumes conservés, job pilote WordCount Java exécuté via `hadoop jar` | **Satisfait avec limites tracées (Missions 001–014.1)** : stack dev validée (10 tests réels), HDFS/MongoDB persistants, PoC Parquet, ingestion 2025, WordCount `SUCCEEDED`, pipeline A–D exécuté (Mission 009), JUnit/intégrations HDFS, API/cache/dashboard/prévision implémentés/testés ; **Mission 014.1** : 6 scénarios de fiabilité PASS (Redis/MongoDB indisponibles, cache corrompu/TTL, isolation versions, sauvegarde/restauration MongoDB vérifiée dans `nyc_mobility_restore_test_*` avec `dbHash`/comptages/index identiques, source intacte), politique de sauvegarde documentée (`docs/12` §3.6.1) ; **Mission 014.2** : R-015 décomposée en R-015a MongoDB `CLOSED` et R-015b HDFS `OPEN` (restauration de volumes HDFS toujours non testée ; aucune opération de volume ni démarrage Lab B) ; pas d'API/frontend dans Compose (R-036 `DEFERRED`) |

## 10. Definition of Done d'une fonctionnalité

1. Contrat/spécification mis à jour.
2. Tests unitaires et d'intégration exécutés avec résultat observé.
3. Réconciliation des comptages effectuée.
4. Documentation et ADRs mis à jour si décision change.
5. Limites et risques connus consignés.
