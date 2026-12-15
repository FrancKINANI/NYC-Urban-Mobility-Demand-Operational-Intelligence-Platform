# Implementation Plan: Core NYC Mobility Analytics

**Branch:** `001-core-analytics` | **Date:** 2026-12-15 | **Spec:** `spec.md`

**Note:** Ce plan suit le template Spec Kit installé (`specify 1.1.0`). Les scripts Spec Kit du dépôt ont été exécutés le 2026-12-15 : `create-new-feature.sh` (enregistrement de `001-core-analytics`), `setup-plan.sh` et `setup-tasks.sh` (résolution des chemins de feature). Le workflow autonome `specify workflow run speckit` n'a pas été lancé (son étape `implement` produirait du code hors périmètre). La cohérence spec/plan/tasks a été revue selon `speckit.analyze` et consignée dans `analysis.md`.

## Summary

Construire un pipeline batch Demand-Performance pour NYC TLC Yellow Taxi : ingestion HDFS, harmonisation/qualité, agrégats distribués via Hadoop Streaming (Demand, Performance, OD), publication MongoDB, API+dashboard avec cache Redis, et prévision des pickups horaires par zone comparée à une baseline. La faisabilité des données a été vérifiée le 2026-12-15 ; plusieurs choix restent ouverts et bloquent les phases concernées.

## Technical Context

- **Language/Version:** Python (version d'exécution à fixer ; Python 3.14.10 présent sur la machine d'inspection ; pyarrow testé via Python 3.12)
- **Primary Dependencies:** pyarrow (lecture/écriture Parquet), drivers MongoDB/Redis, framework API `TBD` (D-09), bibliothèques de prévision `TBD` (D-11)
- **Storage:** HDFS (raw/staging/clean/features/aggregates/quarantine), MongoDB (agrégats analytiques), Redis (cache)
- **Processing:** Hadoop MapReduce via Hadoop Streaming ; orchestration des 3 mappers + reducer `TBD` (D-03)
- **Testing:** pytest (proposé) + tests d'intégration Hadoop/MongoDB/Redis/API
- **Target Platform:** cluster école ou Docker Compose, `TBD` (D-02)
- **Project Type:** pipeline batch + service API + dashboard web
- **Performance Goals:** temps de traitement mesurés sur l'environnement retenu ; latence API/cache mesurée ; aucun objectif chiffré inventé avant benchmark
- **Constraints:** données 2022–2025 mesurées : 48 fichiers, 167 858 646 lignes, 2,77 GB compressés ; 3 variantes de schéma ; Hadoop/HDFS absents du PATH local ; Redis/MongoDB non vérifiés
- **Scale/Scope:** NYC Yellow Taxi uniquement ; période finale `TBD` (D-01)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principe | Statut | Preuve / action |
|---|---|---|
| I. Evidence Before Assumptions | PASS (faisabilité) / partiel | Métadonnées et 3 échantillons mesurés ; profilage complet encore requis (V-02) |
| II. Traceability and Data Contracts | PASS (conception) | Contrats dans `docs/04-data-plan-and-contracts.md`, `docs/06-data-schemas-and-api.md`, `contracts/` ; à tester à l'implémentation |
| III. Reproducibility | PASS (conception) | `run_id`, `dataset_version`, manifest ; à implémenter |
| IV. Honest Interpretation | PASS | ADR-002 + avertissements API/UI prévus |
| V. Technology Justification | PASS (conception) | Responsabilités HDFS/MapReduce/MongoDB/Redis documentées ; D-03/D-10 à valider |
| VI. Testability and Verification | PASS (conception) | Stratégie de tests et critères V-01..V-12 |
| VII. Incremental Delivery | PASS | Phases ordonnées ; extensions hors scope |
| VIII. Security | PASS (conception) | Secrets hors Git, ports non exposés, filtres bornés |

Aucune violation majeure. Les points ouverts sont des décisions à trancher, pas des dérogations.

## Project Structure

### Documentation (this feature)

```text
specs/001-core-analytics/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── tasks.md
├── checklists/
│   └── requirements.md
└── contracts/
    ├── README.md
    ├── mapper-reducer-contracts.md
    ├── mongodb-collections.md
    ├── redis-cache.md
    └── api.md
```

### Repository layout (future code)

```text
docs/                       # cadrage, faisabilité, architecture, ADRs
diagrams/                   # exports SVG + index des diagrammes Archify
.archify/                   # sources JSON, HTML interactifs et reçus de validation Archify
reports/evidence/           # preuves des vérifications de faisabilité
data/                       # données locales non versionnées
scripts/                    # scripts utilitaires / orchestration futurs
src/
├── ingestion/              # chargement HDFS, manifest
├── quality/                # harmonisation, règles, quarantaine
├── features/               # features temporelles/trajet, échange Streaming
├── hadoop/
│   ├── mappers/            # demand, performance, od
│   └── reducers/           # réduction/agrégation
├── mongodb/                # publication idempotente, requêtes
├── cache/                  # cache-aside Redis
├── api/                    # endpoints, validation
├── forecasting/            # séries, baseline, modèle, évaluation
└── dashboard/              # UI (framework TBD)
tests/
├── unit/
├── integration/
├── contract/               # tests des contrats d'échange (ex. format Streaming)
├── e2e/
└── fixtures/
```

## Phase 0 — Research & Decisions

- Faisabilité des données : **réalisée** (`docs/03-data-feasibility-report.md`).
- Recherche technique et alternatives : `research.md`.
- Décisions bloquantes à trancher : D-01 (période), D-02 (environnement), D-03 (orchestration 3 mappers/reducer), D-05/D-06 (qualité/temps).

## Phase 1 — Design & Contracts

- Modèle de données canonique et agrégats : `data-model.md`, `docs/04-data-plan-and-contracts.md`.
- Contrats mapper/reducer, MongoDB, Redis, API : `contracts/`.
- Quickstart futur : `quickstart.md` (non exécutable tant que le pipeline n'est pas implémenté).
- Diagrammes Archify (validés le 2026-12-15, voir `diagrams/README.md`) : `diagrams/architecture.svg`, `diagrams/dataflow.svg`, `diagrams/mongodb-collections.svg`, `diagrams/cache-aside-sequence.svg` ; sources et HTML interactifs dans `.archify/`.

## Phase 2 — Tasks

Voir `tasks.md`. Les phases d'implémentation sont détaillées dans `docs/07-implementation-plan.md` et `docs/08-roadmap.md`.

## Decisions Pending

- D-01 période finale.
- D-02 cluster école vs Docker.
- D-03 orchestration exacte des 3 mappers + reducer.
- D-04 block size / replication / nœuds.
- D-05 seuils qualité et zones 264/265.
- D-06 fuseau/DST.
- D-07 grain performance, médiane exacte, grain OD.
- D-08 index/requêtes MongoDB.
- D-09 framework API/dashboard.
- D-10 TTL/invalidation Redis.
- D-11 modèle de prévision, horizon, zones.
- D-13 format d'échange Streaming.
- D-14 `trip_id`/déduplication.
- D-15 auth/accès.
- D-16 extension 2026/autres taxis (hors scope).

## Complexity Tracking

Aucune complexité ajoutée sans justification : chaque composant (HDFS, Hadoop Streaming, MongoDB, Redis) répond à une exigence du cours et à un besoin documenté. Les choix susceptibles d'être coûteux ou irréversibles (dimensionnement HDFS, orchestration, modèle, framework) sont laissés ouverts jusqu'à validation.
