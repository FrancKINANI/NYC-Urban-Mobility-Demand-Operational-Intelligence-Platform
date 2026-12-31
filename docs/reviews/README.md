# Rapports de mission et audits — index

Chaque rapport est un **livrable daté** : il décrit l'état vérifié à la date indiquée, avec ses preuves dans `reports/evidence/`. Les rapports antérieurs à la Mission 010 portent une bannière historique ; l'état courant fait foi dans [`../README.md`](../README.md) et [`../10-open-decisions-and-risks.md`](../10-open-decisions-and-risks.md).

| Mission | Date | Rapport | Contenu principal |
|---|---|---|---|
| 001 | 2026-12-25 | [`audit-infrastructure-docker-2026-12-25.md`](audit-infrastructure-docker-2026-12-25.md) | Audit Docker, cause racine arrêt Hadoop 255, stabilisation, 10 tests réels |
| 002 | 2026-12-25 | [`parquet-hadoop-ingestion-study.md`](parquet-hadoop-ingestion-study.md) | Étude comparative lecture Parquet native vs conversion préalable, PoC YARN |
| 003 | 2026-12-25 | `../14-analytical-pipeline-architecture.md` (document d'architecture) | Conception du pipeline analytique A–F |
| 004 | 2026-12-25 | [`mission004-hdfs-ingestion-report.md`](mission004-hdfs-ingestion-report.md) | Ingestion HDFS des 12 Parquet 2025 + lookup, WordCount Java T019a |
| 005 | 2026-12-28 | [`mission005-batch-quality-report.md`](mission005-batch-quality-report.md) | Socle B par lots sans règles de production, fixtures, 18 tests |
| 005 (volet infra) | 2026-12-28 | [`mission005-multinode-hadoop-study.md`](mission005-multinode-hadoop-study.md) | Audit en lecture seule du cluster multi-nœuds existant |
| 006 | 2026-12-28 | [`mission006-alab-milestone-report.md`](mission006-alab-milestone-report.md) | Jalon cluster labo B (étape A) |
| 006-A | 2026-12-28 | [`mission006a-environment-provenance-audit.md`](mission006a-environment-provenance-audit.md) | Audit de provenance de l'environnement |
| 006-B | 2026-12-28 | [`mission006b-preflight-and-stabilization.md`](mission006b-preflight-and-stabilization.md) | Préflight mémoire et stabilisation |
| 006-C | 2026-12-28 | [`mission006c-worker-healthcheck-report.md`](mission006c-worker-healthcheck-report.md) | Healthcheck workers |
| 007-B | 2026-12-29 | [`mission007-b-readiness-report.md`](mission007-b-readiness-report.md) | Préparation exécution B sur Lab B |
| 008 | 2026-12-28 | [`mission008-cluster-b-report.md`](mission008-cluster-b-report.md) | Cluster labo B multi-nœuds, validation, limites |
| 008-A | 2026-12-29 | [`mission008a-architecture-decision-closure-report.md`](mission008a-architecture-decision-closure-report.md) | Enregistrement des décisions D-01 à D-16 (alors avec condition D-03 résiduelle, depuis close techniquement) |
| 008-B | 2026-12-29 | [`mission008b-lab-b-permanent-dual-profile-report.md`](mission008b-lab-b-permanent-dual-profile-report.md) | Lab B permanent, double profil HDFS 128 MiB / 1 MiB, persistance |
| 009 | 2026-12-29 | [`mission009-production-pipeline-report.md`](mission009-production-pipeline-report.md) | Préparation B de production, Job A/Job B Java Parquet, validation, publication MongoDB idempotente |
| 010 | 2026-12-30 | [`mission010-global-audit-report.md`](mission010-global-audit-report.md) | Audit global A–G consolidé (état final unique) : clôture technique D-03/D-13/T008, corrections code/docs, 87 tests Python, 37 tests JUnit, 5 tests d'intégration HDFS, scans CVE, diagrammes 6/6, PDF v1.8 ; annexe historique séparée ; CI `success` sur `539687a` / run `52776410451` |
| 010-C | 2026-12-30 | [`mission010c-final-closure-report.md`](mission010c-final-closure-report.md) | Clôture documentaire finale (A–I) : anomalies NULL/zéro corrigées, statuts CI exacts (HDFS opt-in et CVE hors CI), risque runtime Hadoop `snappy-java 1.1.10.4` tracé, décision Taxi Zone Lookup versionné, vérifications finales, verdict Mission 011 |
| 011 | 2026-12-30 | [`mission011-api-foundation-report.md`](mission011-api-foundation-report.md) | API FastAPI lecture seule (7 endpoints GET, erreurs structurées, D-12, pagination bornée, sans Redis/écriture), 21 tests unitaires API + 11 tests d'intégration MongoDB/API isolés, `explain("executionStats")` sur 9 requêtes API réelles, verdict Mission 012 |
| 012 | 2026-12-31 | [`mission012-redis-cache-report.md`](mission012-redis-cache-report.md) | Cache-aside Redis D-10 (TTL 300 s, clés normalisées `dataset_version`+`run_id`, fallback MongoDB, entrée corrompue récupérée, métriques/logs, `/health` `redis: ok|unavailable`), 21 tests unitaires + 6 tests d'intégration Redis réel isolés, benchmark réel 5 catégories × 4 modes (`mission012-redis-benchmark.json`), verdict Mission 013 (dashboard) |
| 013 | 2026-12-31 | [`mission013-dashboard-foundation-report.md`](mission013-dashboard-foundation-report.md) | Dashboard React/TypeScript/Recharts (Vite, React Router, TanStack Query) : 4 vues Overview / Demand / Performance / OD Flows consommant l'API réelle, client API centralisé, états loading/empty/error/retry, D-12, dénominateurs performance, pagination OD bornée, responsive ; 36 tests frontend, lint 0 problème, build production OK, vérification navigateur réelle 17/17 et 9 captures (`mission013/`), verdict Mission 014 |
| 014 | 2026-12-31 | [`mission014-forecasting-report.md`](mission014-forecasting-report.md) | Prévision horaire 24 h par zone D-11 : séries DST `NaN` jamais zéro, baselines t-24 h / t-168 h, modèle `seasonal_blend_v1` sélectionné sur validation (VAL MAE 7,926 vs B 9,837 ; TEST 11,022 vs 12,987), évaluation par zone et zones faible volume, 9 contrôles anti-leakage, publication `forecast_hourly_zone` 6 288 docs (rétrospective 2025, aucune prévision 2026, 3 index, `noop`), endpoint `/api/v1/analytics/forecast` + cache Redis, 5e vue Forecast avec mention obligatoire 2025≠2026 ; 157 tests backend, 45 frontend, vérification réelle 25/25 (manuelle/opt-in ; T076 reste à terminer, pas de suite E2E en CI), commit `0b340623` poussé sur `main`, verdict **GO WITH RESERVATIONS — Phase 5 terminée** |
| Correctif runtime | 2026-12-30 | [`runtime-snappy-java-remediation-2026-12-30.md`](runtime-snappy-java-remediation-2026-12-30.md) | Remplacement de `snappy-java 1.1.10.4` par `1.1.10.9` dans les images Hadoop dev/Lab B (jar + WAR YARN), reconstruction, scan Trivy images (0 vuln `snappy-java`), non-régression Snappy/Parquet/Lab B, vulnérabilités résiduelles de l'image de base tracées |
| Doc (historique) | 2026-12-15 | [`documentation-finalization-2026-12-15.md`](../../archive/docs-historiques/documentation-finalization-2026-12-15.md) | Revue et finalisation documentaire initiale |
| Doc (historique) | 2026-12-15 | [`documentation-consistency-pass-2026-12-15.md`](../../archive/docs-historiques/documentation-consistency-pass-2026-12-15.md) | Passe de cohérence ciblée |
| Doc (historique) | 2026-12-15 | [`documentation-fixes-2026-12-15.md`](../../archive/docs-historiques/documentation-fixes-2026-12-15.md) | Corrections ciblées et régénération PDF |

## Preuves associées

- Profilages : `reports/data-profile-2026-12-22.md` (référence 2025), `archive/profils-historiques/data-profile-2026-12-20.md` (étendu différé), `reports/evidence/data_profile_*.json`.
- Missions : `reports/evidence/mission001_*` à `mission012_*`, `reports/evidence/mission013/` et `reports/evidence/mission014/` (voir [`../../reports/README.md`](../../reports/README.md)).
- Index académique des sources : [`../README.md`](../README.md) section 2.
