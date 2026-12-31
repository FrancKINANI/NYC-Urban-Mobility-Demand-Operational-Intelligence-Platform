# Analyse de cohérence — `001-core-analytics`

**Date :** 2026-12-15 (complété le 2026-12-22 : périmètre 2025, WordCount Java ; mis à jour le 2026-12-30, Mission 010 : statuts alignés sur l'état exécuté Mission 009, analyse initiale conservée comme historique daté)
**Méthode :** passe `speckit.analyze` initiale sur `spec.md`, `plan.md`, `tasks.md` et `.specify/memory/constitution.md` (après exécution de `.specify/scripts/bash/check-prerequisites.sh --json --require-spec --require-tasks --include-tasks`), puis **revue manuelle de cohérence** lors de la finalisation documentaire afin d'intégrer les décisions D-02 (Docker), D-03 (architecture des jobs non figée), la conversion Parquet → Streaming et les nouveaux documents. La commande `speckit.analyze` n'a pas été relancée comme session interactive séparée ; ne pas prétendre le contraire.

## Résumé

| Sévérité | Nombre | Remarque |
|---|---:|---|
| CRITICAL | 0 | — |
| HIGH | 0 | — |
| MEDIUM | 1 | couvert après remédiation (voir ci-dessous) |
| LOW | 2 | couverts |

Aucun conflit avec les principes de la constitution mise à jour (Docker, preuve avant hypothèse, Redis obligatoire en démonstration mais non critique pour la disponibilité des données).

## Couverture des exigences fonctionnelles

| Exigence | Tâches principales | Statut |
|---|---|---|
| FR-001 | T021, T022 | Couvert |
| FR-002 | T025 | Couvert |
| FR-003 | T011, T024 | Couvert (profilage complet 2025 fait le 2026-12-22 ; D-05/D-06/D-14 closes et implémentées Mission 009) |
| FR-004 | T026 | Couvert |
| FR-005 | T023 | Couvert |
| FR-006 | T031, T034 | Couvert |
| FR-007 | T032, T034 | Couvert |
| FR-008 | T033, T034 | Couvert |
| FR-009 | T034, T039 (D-03) | Couvert et exécuté (Job A/Job B, 12 maps / 2 reduces mesurés, Mission 009) ; D-03 close définitivement Mission 010 |
| FR-010 | T030, T035, T037 | Couvert |
| FR-011 | T041 | Couvert |
| FR-012 | T050, T051 | Couvert |
| FR-013 | T016, T052–T055 | Couvert (Redis obligatoire en démonstration via Docker, cache-aside + fallback) |
| FR-014 | T055 | Couvert |
| FR-015 | T060–T063 | Couvert |
| FR-016 | T064 | Couvert |
| FR-017 | T070–T074 | Couvert |
| FR-018 | T071, T075 | Couvert |
| FR-019 | T012, T050, T052, T062 | Couvert (décisions explicites) |
| FR-020 | T023, T028, T043, T087 | Couvert (traçabilité de bout en bout) |
| FR-021 | T013, T018, T019, T030, T036 | Couvert (D-13 : lecture directe Parquet, aucune conversion texte de production ; conversion = repli historique non retenu) |
| FR-022 | T025, T026, T029, T081 | Couvert (couches et conditions de réconciliation) |
| FR-023 | T019a (prérequis T016–T017) | Couvert (job pilote WordCount Java séparé, non analytique) |

## Couverture des critères de succès

| Critère | Tâches principales | Statut |
|---|---|---|
| SC-001 | T011, T024 | Couvert |
| SC-002 | T026, T037, T081 | Couvert (conditions de vérification documentées) |
| SC-003 | T026 | Couvert |
| SC-004 | T037 | Couvert |
| SC-005 | T043 | Couvert |
| SC-006 | T052–T055 | Couvert (Redis déployé dans Docker ; miss puis hit mesurés) |
| SC-007 | T063 | Couvert |
| SC-008 | T070–T076 | Couvert |
| SC-009 | T035, T036, T039 | Couvert (transformation/réduction, architecture décrite) |
| SC-010 | T008–T015, T085, T088 | Couvert |
| SC-011 | T019a (prérequis T016–T017) | Couvert (WordCount Java compilé/exécuté avec preuve) |

## Constats et remédiations

### MEDIUM-001 — Traçabilité de bout en bout FR-020
Initialement sans tâche dédiée. **Remédiation :** T087 en Phase 7, complétée par `schema_version` et `dataset_version`.

### LOW-001 — `tests/contract/` absent de l'arborescence du plan
**Remédiation :** ajouté dans `plan.md`.

### LOW-002 — Traçabilité explicite exigence → tâche
**Remédiation :** ce tableau.

### Constats de la finalisation documentaire (2026-12-15)
- **Architecture « 3 mappers + reducer »** remplacée par une conception issue de l'analyse (`docs/13-processing-and-parquet-analysis.md`, ADR-004), sans nombre de mappers/reducers/jobs imposé.
- **Parquet vs Streaming** clarifié : FR-021 et T030/T036 ajoutés ; l'ancienne hypothèse implicite de lignes JSON lues directement depuis Parquet est supprimée.
- **Docker (D-02)** répercuté : constitution (Environnement), plan (Technical Context), quickstart, tasks (T016/T017), `docs/12-docker-environment.md`, ADR-009 (Accepted pour le choix Docker).
- **Redis** acté comme **obligatoire pour la démonstration** (exigence du professeur), déployé via Docker, tout en restant non critique pour la disponibilité des données (FR-013, NFR-004, NFR-009, contrat Redis, ADR-007, T016, T052–T055).
- **Services et collection** : `performance_hourly_zone` reste le nom canonique unique ; vérifié dans docs, ADR, contrats, diagrammes et data-model.
- **D-01 à D-16** : aucun identifiant dupliqué ; registre structuré dans `docs/10-open-decisions-and-risks.md`.
- Aucun marqueur `[NEEDS CLARIFICATION]` dans la spec ; les inconnues sont des décisions nommées.
- Les tâches d'implémentation ne sont cochées que lorsqu'elles sont réellement exécutées et vérifiées (Mission 004 : T019a, T022, T023) ; les autres restent non cochées.
- **T019** restaurée dans la séquence T018 → T020 (décision D-13 après benchmark) ; le saut de numérotation est corrigé.

## Constats de la révision du 2026-12-22
- **D-01 tranchée** : périmètre **2025 uniquement** (12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C) ; 2022–2024 différé. Spec, plan, tasks, research, quickstart, data-model, docs et diagrammes répercutés.
- **Profilage complet 2025** exécuté le 2026-12-22 (`reports/data-profile-2026-12-22.md`) ; T011 et V-02 mis à jour.
- **Job pilote WordCount Java** ajouté (FR-023, SC-011, T019a, ADR-004, ADR-009, `docs/05`, `docs/13`, `docs/12`) : validation Java/YARN/HDFS uniquement, distinct des agrégats Streaming ; implémenté, compilé et exécuté le 2026-12-25 (Mission 004, `application_1798188482141_0008` `SUCCEEDED`).
- **Mission 004 (2026-12-25)** : ingestion HDFS des 12 fichiers 2025 + lookup et job pilote WordCount Java réalisés/vérifiés ; T022, T023 et T019a cochées, T021 partiel ; preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`.
- **Mission 005 (2026-12-28)** : socle B par lots sans règles de production (`src/quality/`, `pyproject.toml`, fixtures, 18 tests unitaires, échantillon HDFS borné 100 000 lignes, 5 répertoires HDFS dérivés créés et vides) ; T020, T021 et T025 cochées, T024/T029 partielles, T026/T027/T028/T030 bloquées ; **T008/T012/T013 remises non cochées** (cochées à tort dans `2296f0d`) ; quarantaine « Parquet/JSONL (D-13) » corrigée en Parquet recommandé indépendant de D-13 ; addendum de traçabilité Git sur les preuves Mission 004 ; preuves `reports/evidence/mission005_batch_quality_2026-12-28.txt` (+ 3 JSON), rapport `docs/reviews/mission005-batch-quality-report.md`.
- **Convention de nommage projet** `nyc-mobility-*` (images/conteneurs cibles, non construits/tagués) répercutée ; distinction maintenue entre bases locales inspectées et tags projet cibles.

## Constats de la Mission 010 (2026-12-30)
- **Décisions D-01 à D-16 closes définitivement**, **T008 close** techniquement ; aucune condition académique externe ne conditionne les décisions.
- **Mission 009 (2026-12-29)** : préparation B de production (48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés), Job A/Job B `SUCCEEDED` (1 430 167 clés heure×zone, 4 349 888 clés OD, réconciliation `sum=48 720 153`), publication MongoDB idempotente (265 zones, 8 `explain` IXSCAN) ; étape A antérieure (Mission 004).
- **Implémentés/testés en Missions 011–012** : API FastAPI lecture seule, cache Redis applicatif/fallback et benchmark réel, tests d'intégration MongoDB/API (11) et Redis (6, opt-in) ; **implémentés/testés en Missions 013–014 (2026-12-31)** : dashboard React/TypeScript/Recharts 5 vues (étape F) et prévision D-11 (`src/forecasting/`, `forecast_hourly_zone`, endpoint `/forecast`, vue Forecast) ; **restent** : tests E2E complets en CI, charge concurrente et orchestration ; les tests JUnit Java (37), d'intégration HDFS (5, opt-in) et forecast (3, opt-in) sont faits ; voir `docs/10-open-decisions-and-risks.md`, `docs/reviews/mission011-api-foundation-report.md` et `docs/reviews/mission012-redis-cache-report.md`.
