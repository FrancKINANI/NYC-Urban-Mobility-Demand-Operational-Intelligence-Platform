# Tasks: Core NYC Mobility Analytics (Demand-Performance)

**Input:** Design documents from `/specs/001-core-analytics/`

**Prerequisites:** `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`

**Organization:** Tâches groupées par phase et story. Les tâches de documentation déjà réalisées sont cochées ; tout le reste est à faire. Les chemins pointent vers le dépôt.

## Phase 0 — Cadrage, faisabilité et documentation (partiellement fait)

**Objectif :** valider périmètre, données, environnement et barème avant tout code pipeline.

- [x] **T001** Vérifier la disponibilité des 48 fichiers Yellow Taxi 2022–2025 et mesurer tailles/lignes via HTTP HEAD + footers Parquet (`docs/03-data-feasibility-report.md`, `reports/evidence/tlc_yellow_2022_2025_metadata.json`).
- [x] **T002** Identifier les variantes de schéma (A/B/C) et les champs à harmoniser (`docs/04-data-plan-and-contracts.md`, ADR-005).
- [x] **T003** Inspecter Taxi Zone Lookup (265 lignes, IDs 1..265, cas 1/264/265).
- [x] **T004** Inspecter la qualité de 3 fichiers complets (2022-01, 2024-01, 2025-01) (`reports/evidence/sample_quality_3_months.json`).
- [x] **T005** Inventorier l'environnement local (Python, Docker, absence Hadoop/HDFS/mongosh/redis-cli) et le consigner.
- [x] **T006** Initialiser Spec Kit CLI 1.1.0 dans le dépôt (`specify init --here --non-interactive --integration opencode`).
- [x] **T007** Rédiger README, docs 01–11, ADRs, spec/plan/research/data-model/quickstart/contracts, diagrammes.
- [ ] **T008** [P] Confirmer avec le professeur l'exigence exacte « 3 mappers + 1 reducer » (D-03) et le barème.
- [ ] **T009** [P] Valider la période finale 2022–2025 ou une sous-période (D-01) et l'extension 2026 hors scope (D-16).
- [ ] **T010** Choisir l'environnement d'exécution cluster école vs Docker (D-02) et inventorier CPU/RAM/disque/nœuds.
- [ ] **T011** Profiler les 48 fichiers (ou la période retenue) : nulls, bornes, distributions, doublons, zones 264/265 ; produire `reports/data-profile-<date>.md` (V-02).
- [ ] **T012** Figer les seuils qualité et la politique 264/265 (D-05) et la politique temporelle/DST (D-06).
- [ ] **T013** Décider block size / replication / nœuds HDFS après inventaire (D-04).

**Checkpoint Phase 0 :** décisions D-01, D-02, D-03, D-05, D-06 prises ; rapport de profilage complet disponible.

## Phase 1 — Ingestion, harmonisation et qualité

- [ ] **T020** Définir la configuration du projet et les dépendances Python (version fixée, pyarrow, drivers) dans `pyproject.toml`/`requirements` selon l'existant — aucun fichier de code pipeline encore créé.
- [ ] **T021** Créer la structure HDFS (`raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`) selon ADR-003.
- [ ] **T022** Implémenter l'ingestion des fichiers TLC et du lookup dans HDFS sans modification (`src/ingestion/`).
- [ ] **T023** Implémenter le manifest de run (`run_id`, `dataset_version`, fichiers, hash/config, timestamps) (`src/ingestion/`).
- [ ] **T024** Implémenter le profilage reproductible (nulls, bornes, distributions, doublons) et le rapport (`src/quality/`).
- [ ] **T025** Implémenter l'harmonisation A/B/C vers le schéma canonique (`airport_fee`, types, `cbd_congestion_fee`) (`src/quality/`).
- [ ] **T026** Implémenter les règles qualité, flags et quarantaine motivée (`src/quality/`).
- [ ] **T027** Implémenter les features temporelles et de trajet (`duration_minutes`, `estimated_speed_mph`, buckets) (`src/features/`).
- [ ] **T028** Décider et implémenter `trip_id` / déduplication (D-14) (`src/quality/`).
- [ ] **T029** Écrire les tests de données/schéma/qualité sur fixtures (`tests/unit/`, `tests/fixtures/`).
- [ ] **T030** Produire le format d'échange Streaming (JSONL ou TSV, D-13) et ses tests de contrat (`src/features/`, `tests/contract/`).

**Checkpoint Phase 1 :** `raw_rows = valid_rows + rejected_rows` ; quarantaine motivée ; données canoniques et échange prêts.

## Phase 2 — Hadoop MapReduce / Streaming (US1, US2, US3)

- [ ] **T031** Implémenter le mapper logique Demand (`src/hadoop/mappers/`) conforme à `contracts/mapper-reducer-contracts.md`.
- [ ] **T032** Implémenter le mapper logique Performance (`src/hadoop/mappers/`).
- [ ] **T033** Implémenter le mapper logique OD (`src/hadoop/mappers/`).
- [ ] **T034** Implémenter le(s) reducer(s) et l'orchestration retenue (D-03) (`src/hadoop/reducers/`).
- [ ] **T035** Écrire les tests unitaires des mappers/reducers sur fixtures (`tests/unit/`, `tests/fixtures/`).
- [ ] **T036** Exécuter un test d'intégration Hadoop Streaming sur un échantillon et journaliser le résultat réel.
- [ ] **T037** Réconcilier les agrégats Hadoop avec un calcul local de référence sur échantillon (comptages, sommes, moyennes).
- [ ] **T038** Implémenter la gestion de la médiane ou son omission explicite selon D-07 (`src/hadoop/`).

**Checkpoint Phase 2 :** agrégats déterministes et réconciliés ; sorties conformes aux contrats ; logs/manifest disponibles.

## Phase 3 — MongoDB (US1, US2, US3)

- [ ] **T040** Concevoir/valider collections et index (D-08) et créer les index (`src/mongodb/`).
- [ ] **T041** Implémenter la publication idempotente par upsert versionnée (`src/mongodb/`).
- [ ] **T042** Implémenter les requêtes/pipelines d'agrégation pour overview, demand, performance, OD (`src/mongodb/`).
- [ ] **T043** Écrire les tests d'idempotence, de filtrage et de cohérence des agrégats (`tests/integration/`).
- [ ] **T044** Documenter les `explain` des requêtes principales et ajuster les index si nécessaire.

**Checkpoint Phase 3 :** collections peuplées avec `run_id`/`dataset_version` ; re-run sans doublon ; requêtes dashboard servies.

## Phase 4 — API, Redis et cache (US3)

- [ ] **T050** Choisir le framework API (D-09) et implémenter la structure des endpoints (`src/api/`).
- [ ] **T051** Implémenter la validation/bornage des paramètres et l'enveloppe de réponse commune (`src/api/`).
- [ ] **T052** Implémenter le cache-aside Redis avec clés versionnées et TTL configurable (D-10) (`src/cache/`).
- [ ] **T053** Implémenter l'invalidation/contournement par `dataset_version` et le fallback MongoDB (`src/cache/`).
- [ ] **T054** Écrire les tests API/cache (miss, hit, TTL, clés distinctes, fallback, erreurs 400/404) (`tests/integration/`).
- [ ] **T055** Exécuter un benchmark répétable sans cache vs cache hit et consigner méthodologie + résultats réels.

**Checkpoint Phase 4 :** cache miss/hit et fallback vérifiés ; latences mesurées ; validation API testée.

## Phase 5 — Prévision (US4)

- [ ] **T060** Construire les séries horaires par zone depuis `demand_hourly_zone` (`src/forecasting/`).
- [ ] **T061** Implémenter la baseline naïve et le split chronologique strict (`src/forecasting/`).
- [ ] **T062** Sélectionner et entraîner un modèle candidat après baseline (D-11) (`src/forecasting/`).
- [ ] **T063** Évaluer MAE/RMSE globales et par zone, vérifier absence de leakage (`src/forecasting/`).
- [ ] **T064** Publier les prévisions dans MongoDB avec `model_version` (`src/forecasting/`, `src/mongodb/`).
- [ ] **T065** Écrire les tests de prévision (split, métriques, reproductibilité) (`tests/unit/`).

**Checkpoint Phase 5 :** baseline et modèle évalués sur le même holdout ; limites documentées ; prévisions publiées.

## Phase 6 — Dashboard (US1, US2, US3, US4)

- [ ] **T070** Choisir le framework dashboard (D-09) et mettre en place la structure UI (`src/dashboard/`).
- [ ] **T071** Implémenter la vue Overview (KPI, période, run, avertissements).
- [ ] **T072** Implémenter la vue Demand (filtres date/zone/borough, séries, top zones).
- [ ] **T073** Implémenter la vue Performance (durée, distance, vitesse, flags).
- [ ] **T074** Implémenter la vue Forecast (prévisions vs réel/baseline si disponible).
- [ ] **T075** Ajouter l'état des données, la date de calcul et la mention « demande observée ».
- [ ] **T076** Tester le parcours de démonstration complet et les états d'erreur (`tests/e2e/`).

**Checkpoint Phase 6 :** parcours utilisateur complet de la question métier à la décision.

## Phase 7 — Validation finale et livraison

- [ ] **T080** Exécuter les tests unitaires, intégration et E2E ; archiver les résultats observés.
- [ ] **T081** Vérifier la réconciliation globale et les critères V-01..V-12 (`docs/09-testing-and-validation-criteria.md`).
- [ ] **T082** Mesurer temps/ressources et documenter la méthodologie de benchmark.
- [ ] **T083** Compléter le README d'installation/exécution et le rapport technique.
- [ ] **T084** Préparer la démonstration/soutenance avec limites et travaux futurs.
- [ ] **T085** Mettre à jour les ADRs (Proposed → Accepted) et le registre des décisions ouvertes.
- [ ] **T086** Vérifier qu'aucun secret n'est versionné et que MongoDB/Redis ne sont pas exposés.
- [ ] **T087** Vérifier la traçabilité de bout en bout source → clean → agrégats → MongoDB (fichier source, ligne source, `run_id`, `dataset_version`) sur un échantillon documenté (FR-020).

**Checkpoint Phase 7 :** tous les critères de validation satisfaits ; documentation cohérente ; démo reproductible.

## Dépendances

- T031–T038 dépendent de T010, T011, T012, T020–T030.
- T040–T044 dépendent de T031–T037.
- T050–T055 dépendent de T040–T042.
- T060–T065 dépendent de T031–T037 et T040–T041.
- T070–T076 dépendent de T050–T055 et T060–T065.
- T008/T009/T010 bloquent respectivement D-03, D-01/D-16, D-02.
