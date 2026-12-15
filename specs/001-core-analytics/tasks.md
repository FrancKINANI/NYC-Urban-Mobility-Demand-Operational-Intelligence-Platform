# Tasks: Core NYC Mobility Analytics (Demand-Performance)

**Input:** Design documents from `/specs/001-core-analytics/`

**Prerequisites:** `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`

**Organization:** Tâches groupées par phase et story. Les tâches de documentation déjà réalisées sont cochées ; toute tâche d'implémentation reste **non cochée** tant qu'elle n'a pas été exécutée et vérifiée. Les chemins pointent vers le dépôt.

## Phase 0 — Cadrage, faisabilité et décisions (partiellement fait)

**Objectif :** valider périmètre, données, environnement et barème avant tout code pipeline.

- [x] **T001** Vérifier la disponibilité des 48 fichiers Yellow Taxi 2022–2025 et mesurer tailles/lignes via HTTP HEAD + footers Parquet (`docs/03-data-feasibility-report.md`, `reports/evidence/tlc_yellow_2022_2025_metadata.json`).
- [x] **T002** Identifier les variantes de schéma (A/B/C) et les champs à harmoniser (`docs/04-data-plan-and-contracts.md`, ADR-005).
- [x] **T003** Inspecter Taxi Zone Lookup (265 lignes, IDs 1..265, cas 1/264/265).
- [x] **T004** Inspecter la qualité de 3 fichiers complets (2022-01, 2024-01, 2025-01) (`reports/evidence/sample_quality_3_months.json`).
- [x] **T005** Inventorier l'environnement local (Python, Docker, absence Hadoop/HDFS/mongosh/redis-cli) et le consigner.
- [x] **T006** Initialiser Spec Kit CLI 1.1.0 dans le dépôt (`specify init --here --non-interactive --integration opencode`).
- [x] **T007** Rédiger README, docs 01–11, ADR, spec/plan/research/data-model/quickstart/contracts, diagrammes (version initiale).
- [ ] **T008** [P] Confirmer avec le professeur la contrainte exacte éventuelle sur les jobs/mappers/reducers (D-03) et le barème, **sans inventer d'exigence**.
- [ ] **T009** [P] Valider la période finale 2022–2025 ou une sous-période (D-01) et l'extension 2026 hors scope (D-16).
- [ ] **T010** Inventorier les ressources (CPU/RAM/disque/nœuds) de la machine Docker et compléter D-04 (block size/réplication) après mesure des couches dérivées.
- [ ] **T011** Profiler les 48 fichiers (ou la période retenue) : nulls par colonne, bornes, distributions, doublons, zones 264/265 ; produire `reports/data-profile-<date>.md` (V-02). Ne pas généraliser les 3 échantillons.
- [ ] **T012** Figer les seuils qualité et la politique 264/265 (D-05) et la politique temporelle/DST (D-06) à partir du profilage.
- [ ] **T013** Trancher le format d'échange Parquet → Streaming (D-13) après benchmark sur échantillon (analyse réalisée en T018).
- [x] **T014** Inventorier réellement les images Docker locales (tags, composants, configuration pseudo-distribuée, ports, chemins de données ; absence d'image Redis) et le consigner dans `docs/12-docker-environment.md`.
- [x] **T015** Réaliser l'analyse Parquet vs Hadoop Streaming et l'évaluation des architectures Hadoop candidates (jobs, clés, combiner, skew) dans `docs/13-processing-and-parquet-analysis.md` et ADR-004, sans nombre de mappers/reducers présupposé.

**Checkpoint Phase 0 :** décisions D-01, D-03, D-05, D-06 et D-13 prises (ou contrainte professeur documentée) ; D-02 Docker retenue ; rapport de profilage complet disponible.

## Phase 1 — Docker, ingestion, harmonisation, qualité et conversion

- [ ] **T016** Écrire la configuration Docker de développement (`tp-hadoop:3.5.0`, `mongo:8.0`, réseau dédié, volumes NameNode/DataNode/MongoDB, healthchecks, ports loopback, Redis seulement si D-10 le confirme) ; séparer la configuration de démonstration.
- [ ] **T017** **Exécuter et vérifier** la stack Docker : démarrage HDFS/YARN, `hdfs dfs -ls /`, MongoDB ping/écriture, healthchecks, redémarrage des conteneurs avec volumes conservés (non-reformatage du NameNode) ; archiver les sorties réelles (V-13).
- [ ] **T018** Benchmarker le format d'échange (JSONL, TSV, hybride `clé\tvaleur_json`) sur un échantillon : taille, temps de conversion/parsing, déterminisme ; documenter les résultats (D-13).
- [ ] **T020** Définir la configuration du projet et les dépendances Python (version fixée, pyarrow, drivers) dans `pyproject.toml`/`requirements` selon l'existant — aucun fichier de code pipeline encore créé.
- [ ] **T021** Créer la structure HDFS (`raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`) selon ADR-003 et vérifier la persistance des volumes.
- [ ] **T022** Implémenter l'ingestion des fichiers TLC et du lookup dans HDFS sans modification (`src/ingestion/`).
- [ ] **T023** Implémenter le manifest de run (`run_id`, `dataset_version`, `schema_version`, fichiers, hash/config, timestamps, comptages) (`src/ingestion/`).
- [ ] **T024** Implémenter le profilage reproductible (nulls, bornes, distributions, doublons, zones 264/265) et le rapport (`src/quality/`).
- [ ] **T025** Implémenter l'harmonisation A/B/C vers le schéma canonique (`airport_fee`, types, `cbd_congestion_fee`, champs techniques, provenance) (`src/quality/`).
- [ ] **T026** Implémenter les règles qualité, flags non bloquants et quarantaine motivée ; distinguer harmonisé / valide / rejeté / feature et vérifier `raw_rows = valid_rows + rejected_rows` selon les conditions documentées (`src/quality/`).
- [ ] **T027** Implémenter les features temporelles et de trajet (`duration_minutes`, `estimated_speed_mph`, buckets) (`src/features/`).
- [ ] **T028** Décider et implémenter `trip_id` / déduplication (D-14) (`src/quality/`).
- [ ] **T029** Écrire les tests de données/schéma/qualité/couches sur fixtures (`tests/unit/`, `tests/fixtures/`).
- [ ] **T030** Implémenter la **conversion explicite Parquet → format d'échange texte** (D-13) avec comptage `exchange_rows`, absence de lignes invalides et tests de contrat (`src/features/`, `tests/contract/`) ; les mappers ne lisent pas les Parquet.

**Checkpoint Phase 1 :** stack Docker opérationnelle avec preuves ; `raw_rows = valid_rows + rejected_rows` vérifié ; quarantaine motivée ; flux d'échange texte produit depuis Parquet et compté.

## Phase 2 — Hadoop MapReduce / Streaming (US1, US2, US3)

- [ ] **T031** Implémenter la transformation logique **Demande observée** (`src/hadoop/`) conforme à `contracts/mapper-reducer-contracts.md`.
- [ ] **T032** Implémenter la transformation logique **Performance** (`src/hadoop/`), statistiques additives et dérivation des moyennes.
- [ ] **T033** Implémenter la transformation logique **OD** (`src/hadoop/`).
- [ ] **T034** Implémenter le/les job(s), reducer(s), combiner éventuel et l'orchestration retenue selon la décision D-03 (`src/hadoop/`) ; le nombre de tâches reducer est un paramètre d'exécution.
- [ ] **T035** Écrire les tests unitaires des transformations et de la réduction sur fixtures (`tests/unit/`, `tests/fixtures/`).
- [ ] **T036** Exécuter un test d'intégration Hadoop Streaming sur échantillon avec le jar Streaming de l'image et journaliser le résultat réel (commande + sortie).
- [ ] **T037** Réconcilier les agrégats Hadoop avec un calcul local de référence sur échantillon (comptages, sommes, moyennes, tolérance numérique documentée).
- [ ] **T038** Implémenter la médiane exacte ou son omission explicite (`null`) selon D-07 ; ne jamais publier d'approximation non déclarée (`src/hadoop/`).
- [ ] **T039** Vérifier le partitionnement/skew et le comportement des tâches mapper/reducer sur le volume mesuré ; documenter le nombre réellement utilisé.

**Checkpoint Phase 2 :** agrégats déterministes et réconciliés ; sorties conformes aux contrats ; architecture réellement exécutée décrite ; logs/manifest disponibles.

## Phase 3 — MongoDB (US1, US2, US3)

- [ ] **T040** Concevoir/valider collections et index (D-08) et créer les index (`src/mongodb/`).
- [ ] **T041** Implémenter la publication idempotente par upsert versionnée (`run_id`, `dataset_version`) (`src/mongodb/`).
- [ ] **T042** Implémenter les requêtes/pipelines d'agrégation pour overview, demand, performance, OD (rollups par sommes/counts) (`src/mongodb/`).
- [ ] **T043** Écrire les tests d'idempotence, de filtrage et de cohérence des agrégats (`tests/integration/`).
- [ ] **T044** Documenter les `explain` des requêtes principales et ajuster les index si nécessaire.

**Checkpoint Phase 3 :** collections peuplées avec `run_id`/`dataset_version` ; re-run sans doublon ; requêtes dashboard servies.

## Phase 4 — API, Redis (optionnel) et cache (US3)

- [ ] **T050** Choisir le framework API (D-09) et implémenter la structure des endpoints (`src/api/`).
- [ ] **T051** Implémenter la validation/bornage des paramètres, la pagination et l'enveloppe de réponse commune (provenance, avertissements) (`src/api/`).
- [ ] **T052** Confirmer la disponibilité de Redis et décider du cache ciblé (D-10) ; implémenter le cache-aside Redis avec clés versionnées et TTL configurable si retenu (`src/cache/`).
- [ ] **T053** Implémenter l'invalidation/contournement par `dataset_version` et le fallback MongoDB ; vérifier que l'API fonctionne sans Redis (`src/cache/`).
- [ ] **T054** Écrire les tests API/cache (miss, hit, TTL, clés distinctes, fallback, erreurs 400/404) (`tests/integration/`).
- [ ] **T055** Exécuter un benchmark répétable sans cache vs cache hit et consigner méthodologie + résultats réels (ou absence de bénéfice/indisponibilité Redis).

**Checkpoint Phase 4 :** validation API testée ; cache miss/hit et fallback vérifiés si Redis retenu ; latences mesurées ; fonctionnement sans Redis démontré.

## Phase 5 — Prévision (US4)

- [ ] **T060** Construire les séries horaires par zone depuis `demand_hourly_zone` et les examiner (`src/forecasting/`).
- [ ] **T061** Implémenter la baseline naïve et le split chronologique strict (`src/forecasting/`).
- [ ] **T062** Sélectionner et entraîner un modèle candidat **après** examen des séries et évaluation de la baseline (D-11) (`src/forecasting/`).
- [ ] **T063** Évaluer MAE/RMSE globales et par zone, vérifier absence de leakage et traiter les zones à faible volume (`src/forecasting/`).
- [ ] **T064** Publier les prévisions dans MongoDB avec `model_version` (`src/forecasting/`, `src/mongodb/`).
- [ ] **T065** Écrire les tests de prévision (split, métriques, reproductibilité) (`tests/unit/`).

**Checkpoint Phase 5 :** baseline et modèle évalués sur le même holdout ; limites documentées ; prévisions publiées.

## Phase 6 — Dashboard (US1, US2, US3, US4)

- [ ] **T070** Choisir le framework dashboard (D-09, choisir en tenant compte de l'objectif d'apprentissage frontend) et mettre en place la structure UI (`src/dashboard/`).
- [ ] **T071** Implémenter la vue Overview (KPI, période, run, avertissements).
- [ ] **T072** Implémenter la vue Demand (filtres date/zone/borough, séries, top zones).
- [ ] **T073** Implémenter la vue Performance (durée, distance, vitesse, flags).
- [ ] **T074** Implémenter la vue Forecast (prévisions vs réel/baseline si disponible).
- [ ] **T075** Ajouter l'état des données, la date de calcul et la mention « demande observée ».
- [ ] **T076** Tester le parcours de démonstration complet et les états d'erreur (`tests/e2e/`).

**Checkpoint Phase 6 :** parcours utilisateur complet de la question métier à la décision.

## Phase 7 — Validation finale et livraison

- [ ] **T080** Exécuter les tests unitaires, intégration, contrat et E2E ; archiver les résultats observés.
- [ ] **T081** Vérifier la réconciliation globale et les critères V-01..V-13 (`docs/09-testing-and-validation-criteria.md`).
- [ ] **T082** Mesurer temps/ressources et documenter la méthodologie de benchmark.
- [ ] **T083** Compléter le README d'installation/exécution et le rapport technique.
- [ ] **T084** Préparer la démonstration/soutenance avec limites et travaux futurs.
- [ ] **T085** Mettre à jour les ADRs (Proposed → Accepted après validation explicite) et le registre des décisions.
- [ ] **T086** Vérifier qu'aucun secret n'est versionné et que MongoDB/Redis ne sont pas exposés.
- [ ] **T087** Vérifier la traçabilité de bout en bout source → clean → agrégats → MongoDB (fichier source, ligne source, `run_id`, `dataset_version`, `schema_version`) sur un échantillon documenté (FR-020).
- [ ] **T088** Vérifier la cohérence finale README / ADR / specs / contrats / diagrammes / rapport avec l'architecture réellement exécutée, sans affirmation non vérifiée.

**Checkpoint Phase 7 :** tous les critères de validation satisfaits ; documentation cohérente ; démo reproductible.

## Dépendances

- T008/T009/T011/T012/T013 bloquent respectivement D-03, D-01/D-16, D-05/D-06/D-14, D-13.
- T016–T018 et T021–T030 dépendent de T010 pour le dimensionnement et de T011/T012 pour les règles et le profilage.
- T031–T039 dépendent de T016–T018, T020–T030 et de la décision D-03 (T008).
- T040–T044 dépendent de T031–T037.
- T050–T055 dépendent de T040–T042 ; T052–T055 dépendent de D-10 (disponibilité Redis).
- T060–T065 dépendent de T031–T037 et T040–T041.
- T070–T076 dépendent de T050–T055 et T060–T065.
- T080–T088 dépendent de toutes les phases précédentes.
