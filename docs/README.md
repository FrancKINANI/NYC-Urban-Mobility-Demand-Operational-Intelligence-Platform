# Documentation — carte du projet et index académique

**Dernière mise à jour :** 2026-12-31 (Mission 012 — cache-aside Redis D-10, fallback MongoDB, tests Redis réels, benchmark réel, documentation et index)

Ce document est le **point d'entrée unique** de la documentation. Il distingue :

- les **documents de référence actifs** (spécifications, architecture, contrats, ADR, registre des décisions) ;
- les **rapports et preuves datés** (missions, audits, profilages) ;
- les **documents historiques** conservés comme trace, dont les statuts ne reflètent plus l'état courant.

## 1. Documents actifs (état au 2026-12-31)

| Document | Rôle | Statut |
|---|---|---|
| [`../README.md`](../README.md) | Point d'entrée projet, état vérifié, démarrage rapide | À jour Mission 012 2026-12-31 (API FastAPI + cache Redis cache-aside avec fallback, 129 tests unitaires Python, 11 tests d'intégration MongoDB/API + 6 tests Redis réels opt-in, 37 tests JUnit, 5 tests d'intégration HDFS opt-in, benchmark réel `mission012-redis-benchmark.json`, CI `success` Mission 011 sur `fa755ac` / run `52948134883`, pipeline A–D exécuté, D-01 à D-16 closes) |
| [`cahier-des-charges.md`](cahier-des-charges.md) · [`cahier-des-charges.pdf`](cahier-des-charges.pdf) | Synthèse consolidée du cadrage, exigences, architecture et critères de validation | **Markdown v1.8 et PDF régénéré le 2026-12-30** depuis cette version (Chromium headless ; PDF A4 28 pages, ~1,18 Mo, vérifié par `pdfinfo`/`pdftotext` après clôture 010-C) |
| [`01-project-charter.md`](01-project-charter.md) | Contexte, périmètre, objectifs, limites, risques | Mis à jour Missions 011–012 ; API FastAPI et cache Redis implémentés/testés ; dashboard/prévision restent à implémenter |
| [`02-problem-and-metrics.md`](02-problem-and-metrics.md) | Questions analytiques, KPI, demande observée vs non satisfaite | Référence conceptuelle (ADR-002 reste `Proposed`) |
| [`03-data-feasibility-report.md`](03-data-feasibility-report.md) | Vérifications réelles des données TLC, profilage 2025, ingestion HDFS | Aligné Mission 010 ; chiffres 2025 inchangés (12 fichiers, 48 722 602 lignes) |
| [`04-data-plan-and-contracts.md`](04-data-plan-and-contracts.md) | Plan de données, schéma canonique, couches, qualité, traçabilité, lecture directe Parquet | D-05/D-06/D-13/D-14 closes et implémentées/exécutées (Mission 009) |
| [`05-architecture.md`](05-architecture.md) | Architecture logique, responsabilités, flux | D-01 à D-16 closes définitivement ; B/C/E exécutés (Mission 009) ; API FastAPI (Mission 011) et cache Redis avec fallback (Mission 012) implémentés/testés ; dashboard/prévision restants |
| [`06-data-schemas-and-api.md`](06-data-schemas-and-api.md) | Schémas MongoDB, clés Redis, contrat API | Collections/index créés et publiés (Mission 009) ; **API FastAPI lecture seule implémentée (Mission 011, `TBD` résolus, 7 endpoints GET, erreurs/D-12/pagination, `explain` revalidé)** ; **cache-aside Redis D-10 implémenté et benchmarké (Mission 012)** ; `forecast` non implémenté ; prévision à implémenter |
| [`07-implementation-plan.md`](07-implementation-plan.md) | Phases d'implémentation et critères de sortie | Phases 1–3 jusqu'à la publication MongoDB ; API FastAPI (Mission 011) et cache Redis/benchmark (Mission 012) faits ; dashboard et prévision restants |
| [`08-roadmap.md`](08-roadmap.md) | Roadmap par sprints et priorisation | Indicative ; décisions closes, conditions résiduelles d'implémentation |
| [`09-testing-and-validation-criteria.md`](09-testing-and-validation-criteria.md) | Tests, réconciliation, benchmarks, critères d'acceptation | Mis à jour Mission 012 : 129 tests unitaires (dont 21 cache/API), 11 tests d'intégration MongoDB/API + 6 tests Redis réels, 37 tests JUnit, 5 tests d'intégration HDFS ; V-08 satisfait (cache démontré/benchmarké) ; restent dashboard/prévision/charge |
| [`10-open-decisions-and-risks.md`](10-open-decisions-and-risks.md) | **Registre central des décisions**, risques, journal des vérifications | **Référence** : D-01 à D-16 closes définitivement (Mission 010), T008 close, journal Missions 011 (API, tests, `explain`) et 012 (cache Redis, fallback, benchmark) ajouté ; aucune décision en attente externe |
| [`11-glossary.md`](11-glossary.md) | Définitions partagées | Référence |
| [`12-docker-environment.md`](12-docker-environment.md) | Convention de nommage, inventaire Docker, exploitation, diagnostic, sauvegarde/restauration, Lab B | Stack dev validée (Mission 001) ; Lab B permanent double profil (Mission 008-B, 2026-12-29) et utilisé par les tests d'intégration HDFS et Mission 009 |
| [`13-processing-and-parquet-analysis.md`](13-processing-and-parquet-analysis.md) | Étude Parquet vs Streaming, options Hadoop | **Analyse historique datée** : conclusions D-03/D-13 retenues (Option A Java natif Parquet), aucune condition académique |
| [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) | Architecture complète du pipeline analytique A–F | Architecture décidée et étapes A–E exécutées (Missions 004/009) ; API FastAPI (Mission 011) et cache Redis/fallback/benchmark (Mission 012) faits ; prévision et dashboard restants |
| [`../src/api/README.md`](../src/api/README.md) | **Guide de démarrage et contrat opérationnel de l'API** | À jour Mission 012 : lancement loopback, `.env.example`, endpoints/paramètres/bornes, D-12, erreurs, cache Redis (clés/TTL/fallback/métriques/benchmark), architecture backend, tests, limites (`forecast`/dashboard non implémentés) |
| [`15-lab-b-reference-and-experimentation.md`](15-lab-b-reference-and-experimentation.md) | Référence opérationnelle du Lab B permanent | Validé et opérationnel (Mission 008-B) ; 1 master + 2 workers, RF=2 logique, hôte unique |
| [`adr/README.md`](adr/README.md) | Index des ADR-001 à ADR-009 | ADR-001/003/004/005/006/007/008/009 `Accepted` ; ADR-002 `Proposed` (cadrage conceptuel hors D-01..D-16) |
| [`reviews/README.md`](reviews/README.md) | **Index des rapports de mission et audits** | Chaque rapport est daté ; les rapports antérieurs à Mission 010 portent une bannière historique ; le rapport Mission 010 est consolidé (état final unique + annexe historique), la clôture est dans `reviews/mission010c-final-closure-report.md`, le rapport **Mission 011** est `reviews/mission011-api-foundation-report.md` et le rapport **Mission 012** est `reviews/mission012-redis-cache-report.md` |
| [`../specs/001-core-analytics/spec.md`](../specs/001-core-analytics/spec.md) | Spécification, plan, data model, contrats, tâches | Aligné Mission 010 + compléments 2026-12-30 ; 87 tests Python, 37 JUnit, 5 intégration HDFS ; T008 close techniquement |
| [`../specs/001-core-analytics/contracts/README.md`](../specs/001-core-analytics/contracts/README.md) | Contrats de sortie MapReduce, MongoDB, Redis, API | Alignés Mission 010 ; sorties Job A/B et MongoDB implémentées/exécutées |
| [`../diagrams/README.md`](../diagrams/README.md) | Diagrammes (SVG + sources) | **6/6 à jour au 2026-12-30** : 4 SVG Archify régénérés/validés (validate/deliver/check/browser-check PASS), 2 SVG directs réécrits (pipeline Java natif Parquet, Lab B) |

### Points d'entrée par besoin

| Besoin | Point d'entrée principal | Compléments |
|---|---|---|
| 1. Vision, objectifs, fonctionnalités, stack, démarrage | [`../README.md`](../README.md) | [`01-project-charter.md`](01-project-charter.md), [`cahier-des-charges.md`](cahier-des-charges.md) |
| 2. Architecture | [`05-architecture.md`](05-architecture.md) | [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md), [`02-problem-and-metrics.md`](02-problem-and-metrics.md) |
| 3. ADR et justifications | [`adr/README.md`](adr/README.md) | [`10-open-decisions-and-risks.md`](10-open-decisions-and-risks.md) |
| 4. Data contracts | [`04-data-plan-and-contracts.md`](04-data-plan-and-contracts.md), [`06-data-schemas-and-api.md`](06-data-schemas-and-api.md) | [`../specs/001-core-analytics/contracts/README.md`](../specs/001-core-analytics/contracts/README.md) |
| 5. Pipeline et exécution | [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) | `../src/*/README.md`, [`../specs/001-core-analytics/quickstart.md`](../specs/001-core-analytics/quickstart.md) |
| 6. Infrastructure | [`12-docker-environment.md`](12-docker-environment.md) | [`15-lab-b-reference-and-experimentation.md`](15-lab-b-reference-and-experimentation.md), compose Docker |
| 7. Testing | [`09-testing-and-validation-criteria.md`](09-testing-and-validation-criteria.md) | [`../tests/README.md`](../tests/README.md), `../reports/evidence/` |
| 8. Operations | [`../README.md`](../README.md) (démarrage/commandes), [`12-docker-environment.md`](12-docker-environment.md) §3.5–3.6, [`15-lab-b-reference-and-experimentation.md`](15-lab-b-reference-and-experimentation.md) | `../src/*/README.md`, `reviews/mission009-production-pipeline-report.md` |
| 9. Reports | [`reviews/README.md`](reviews/README.md), [`../reports/README.md`](../reports/README.md) | `../reports/evidence/*`, `../reports/data-profile-*.md` |

## 2. Index pour le futur rapport académique

Le rapport final n'est pas rédigé par la Mission 010 ; cet index indique où trouver les éléments vérifiés, par chapitre.

| Volet du rapport | Source documentaire principale | Preuves / données |
|---|---|---|
| Contexte, périmètre, problème | `docs/01`, `docs/02`, `docs/cahier-des-charges.md`, ADR-001 | `reports/data-profile-2026-12-22.md` |
| Faisabilité et profilage 2025 | `docs/03-data-feasibility-report.md` | `reports/evidence/data_profile_2026-12-22.json`, `tlc_yellow_2022_2025_metadata.json` |
| Plan de données et qualité | `docs/04`, `specs/001-core-analytics/data-model.md`, ADR-005 | `reports/evidence/mission009_preparation_manifest.json`, `mission009_prep_lab_b.txt` |
| Architecture et décisions | `docs/05`, `docs/10`, `docs/adr/`, `docs/14` | Journal des décisions dans `docs/10` |
| Infrastructure Docker / Hadoop | `docs/12`, `docs/15` | `reports/evidence/mission001_docker_2026-12-25.txt`, `mission008b-lab-b-validation.txt` |
| Ingestion HDFS | `docs/14`, `specs/001-core-analytics/contracts/` | `reports/evidence/mission004_hdfs_ingestion_2025.txt`, `mission009_ingestion_manifest_lab_b.json` |
| Traitements MapReduce Java | `docs/13`, `docs/14`, ADR-004, `contracts/mapper-reducer-contracts.md` | `reports/evidence/mission009_job_a.txt`, `mission009_job_b.txt`, `mission009_analytics_manifest.json` |
| Stockage analytique MongoDB | `docs/06`, ADR-006, `contracts/mongodb-collections.md` | `reports/evidence/mission009_mongodb_publication*.json`, `mission009_mongodb_explain.json` |
| API, cache Redis, prévision, dashboard | `docs/05`, `docs/06`, `docs/07`, `docs/08`, `src/api/README.md`, ADR-007/008/009 | **API FastAPI lecture seule implémentée (Mission 011)** : rapport `docs/reviews/mission011-api-foundation-report.md`, `reports/evidence/mission011_mongodb_explain.json` ; **cache-aside Redis D-10 implémenté, testé et benchmarké (Mission 012)** : rapport `docs/reviews/mission012-redis-cache-report.md`, `reports/evidence/mission012-redis-benchmark.json` ; prévision et dashboard non encore implémentés |
| Validation et non-régression | `docs/09`, `tests/README.md`, `docs/reviews/mission010-global-audit-report.md`, `docs/reviews/mission010c-final-closure-report.md` | `tests/unit/`, `tests/integration/`, tests JUnit Java, sorties `pytest`/Maven, rapports Mission 010 / 010-C (scans CVE et sorties d'outils non versionnés), configs Compose/CI |
| Audit global et dette technique | `docs/reviews/mission010-global-audit-report.md`, `docs/reviews/mission010c-final-closure-report.md`, registre de vulnérabilités | Diff Git, rapports Mission 010 / 010-C, sorties d'outils non versionnées |
| Limites et risques | `docs/10`, sections G des rapports de mission | Registre des risques |

## 3. Règles de lecture

- **Fait vérifié** : daté et sourcé par un rapport, une preuve `reports/evidence/` ou une exécution reproductible.
- **Hypothèse** : explicitement marquée comme telle.
- **`TBD` / `Proposed`** : non décidé ou non mesuré ; après Mission 012, les bornes de pagination/plage API et le benchmark Redis sont résolus et documentés (`docs/06` §3.3, `reports/evidence/mission012-redis-benchmark.json`) ; seules les mesures d'implémentation restantes (baselines/prévision, dashboard, charge concurrente) sont encore à produire.
- **Documents historiques** : les rapports de `docs/reviews/` sont datés ; leurs statuts décrivent l'état à la date de la mission. Seul `docs/10-open-decisions-and-risks.md` et le présent index font foi pour l'état courant.
- **Demande observée** : nombre de courses enregistrées, pas la demande réelle non satisfaite.
- **Périmètre actif** : Yellow Taxi 2025 uniquement (12 fichiers, 48 722 602 lignes) ; 2022–2024 différé.

## 4. Journal synthétique des révisions

- **2026-12-15 → 2026-12-25** : faisabilité, profilages, stack Docker, PoC Parquet, architecture A–F, ingestion HDFS 2025 + WordCount (Missions 001–005).
- **2026-12-28 → 2026-12-29** : Lab B permanent double profil (Mission 008-B), clôture documentaire D-01 à D-16 (Mission 008-A), pipeline de production complet A–D exécuté : préparation B, Job A/Job B Java MapReduce natif Parquet, validation/réconciliation, publication MongoDB idempotente (Mission 009, 48 722 602 lignes lues, 48 720 153 valides, 1 430 167 clés heure×zone, 4 349 888 clés OD, 265 zones, 8 `explain` IXSCAN).
- **2026-12-30 (Mission 010)** : audit global (architecture, code, sécurité, dépendances, CI/infra, documentation) ; clôture technique définitive D-03/D-13/T008 ; corrections code avec tests de régression (41 tests, portés à 87 après compléments) ; nettoyage documentaire ; index académique ; rapport final `docs/reviews/mission010-*.md`.
- **2026-12-30 (compléments post-audit)** : correction des deux limites code (doublons inter-partitions Job A/OD, parsing `hdfs dfs -df` réel) ; 87 tests unitaires Python, 37 tests JUnit Java via Maven, 5 tests d'intégration HDFS exécutés contre le Lab B ; scans CVE (`pip-audit` 0, Trivy poms/jars 0 après upgrades pyarrow 23.0.1/pymongo 4.18.3/pytest 9.0.3, snappy-java 1.1.10.9 et aircompressor 2.0.3 ; secrets 0 ; misconfig LOW ; snappy-java 1.1.10.4 runtime tracé dans le registre des risques) ; diagrammes 6/6 à jour ; cahier des charges Markdown v1.8 + PDF régénéré. Aucune API, aucun dashboard, aucune prévision commencés.
- **2026-12-30 (Mission 010-C — clôture documentaire finale)** : réconciliation terminologie qualité (zéro ≠ `NULL`), rapport Mission 010 consolidé, statuts CI exacts (`539687a`, run `52776410451`, HDFS opt-in et scans CVE hors CI), risque runtime Hadoop précis (images/digests, jars `snappy-java 1.1.10.4`), décision de versionnement du snapshot Taxi Zone Lookup (SHA-256, licence non déclarée), vérification finale et `docs/reviews/mission010c-final-closure-report.md`. Aucun commit/push.
- **2026-12-30 (correctif runtime `snappy-java`)** : images Hadoop dev et Lab B reconstruites avec `snappy-java 1.1.10.9` (remplacement de 1.1.10.4 dans `common/lib`, `hdfs/lib` et le WAR YARN, SHA-256 vérifié), `build.network: host` pour Lab B ; Lab B recréé `healthy` sans toucher aux volumes ni à l'identité NameNode (données HDFS identiques), conteneur dev recréé arrêté sur la nouvelle image ; scans Trivy des images finales 0 vulnérabilité `snappy-java`, vulnérabilités résiduelles de l'image de base tracées dans `docs/10` §3 ; 87 tests Python, 5 tests d'intégration HDFS et smoke tests Snappy/Parquet OK ; rapport `docs/reviews/runtime-snappy-java-remediation-2026-12-30.md`. Travail commité et poussé sur `origin/main` le 2026-12-30.
- **2026-12-30 (Mission 011 — API FastAPI lecture seule)** : `src/api/`, `src/core/`, `src/repositories/`, `src/services/`, `src/schemas/` ; 7 endpoints GET (`/health`, `meta/runs`, `zones`, `overview`, `demand`, `performance`, `od-flows`), `forecast` non implémenté → 404, Redis non utilisé (`meta.cached=false`) ; validation/bornage, D-12, erreurs structurées 400/404/405/503, CORS restreint, aucune écriture/admin/Hadoop ; `TBD` résolus (plage inclusive max 31 jours, runs `limit` 1..100 défaut 20, OD `limit` 1..500 défaut 100, `page` 1..100 défaut 1) ; **108 tests unitaires Python**, **11 tests d'intégration MongoDB/API** sur base éphémère isolée, `explain("executionStats")` revalidé sur 9 requêtes API réelles (`reports/evidence/mission011_mongodb_explain.json`) ; guide `src/api/README.md`, `.env.example`, rapport `docs/reviews/mission011-api-foundation-report.md` ; commité/poussé (`d947a02`, `fa755ac`, `3cef1f6`).
- **2026-12-31 (Mission 012 — cache-aside Redis D-10 et benchmark réel)** : `src/cache/` (`keys.py`, `redis_cache.py`), orchestration `AnalyticsService._cache_or_compute`, `lifespan` FastAPI, `/health` `redis: ok|unavailable`, 4 variables `NYC_REDIS_*` (`.env.example`) ; endpoints cachés `overview`/`demand`/`performance`/`od-flows`, `health`/`meta/runs`/`zones` non cachés ; clés déterministes `dataset_version`+`run_id`+endpoint+paramètres normalisés, TTL 300 s, `meta.cached` dynamique, fallback MongoDB, entrée corrompue supprimée/remplacée, cache désactivable (`NYC_REDIS_URL=""`), métriques `CacheMetrics` + logs sans secrets ; **21 nouveaux tests unitaires** (total **129 passed, 22 skipped**), **6 tests d'intégration Redis réel** isolés (préfixes uniques, `SCAN`+`DEL` ciblé), **11 tests MongoDB/API** conservés ; benchmark réel `reports/evidence/mission012-redis-benchmark.json` (5 catégories × 4 modes, 30 répétitions, p95, SHA-256 identique, gains médians −21,4 % à −95,1 % selon endpoint, coût résiduel métadonnées MongoDB documenté) ; rapport `docs/reviews/mission012-redis-cache-report.md` ; aucun commit/push.
