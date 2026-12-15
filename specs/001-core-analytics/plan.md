# Implementation Plan: Core NYC Mobility Analytics

**Branch:** `001-core-analytics` | **Date:** 2026-12-15 | **Spec:** `spec.md`

**Note:** Ce plan suit le template Spec Kit installé (`specify 1.1.0`). Les scripts Spec Kit du dépôt ont été exécutés le 2026-12-15 : `create-new-feature.sh` (enregistrement de `001-core-analytics`), `setup-plan.sh` et `setup-tasks.sh` (résolution des chemins de feature). Le workflow autonome `specify workflow run speckit` n'a pas été lancé (son étape `implement` produirait du code hors périmètre). La cohérence spec/plan/tasks a été revue selon `speckit.analyze` puis mise à jour lors de la finalisation documentaire du 2026-12-15 (`analysis.md`, `docs/reviews/documentation-finalization-2026-12-15.md`).

## Summary

Construire un pipeline batch Demand-Performance pour NYC TLC Yellow Taxi : ingestion HDFS, harmonisation/qualité, agrégats distribués via Hadoop Streaming (Demand, Performance, OD), publication MongoDB, API+dashboard avec cache Redis, et prévision des pickups horaires par zone comparée à une baseline. La faisabilité des données a été vérifiée le 2026-12-15 ; plusieurs choix restent ouverts et bloquent les phases concernées.

## Technical Context

- **Language/Version:** Python (version d'exécution à fixer ; Python 3.14.10 présent sur la machine d'inspection ; pyarrow testé via Python 3.12)
- **Primary Dependencies:** pyarrow (lecture/écriture Parquet), drivers MongoDB/Redis, framework API `TBD` (D-09), bibliothèques de prévision `TBD` (D-11)
- **Storage:** HDFS (raw/staging/clean/features/aggregates/quarantine), MongoDB (agrégats analytiques), Redis (cache)
- **Processing:** Hadoop MapReduce via Hadoop Streaming après **conversion explicite Parquet → format d'échange texte** ; architecture des jobs, nombre de mappers/reducers/tâches `TBD` : dérivée de l'analyse (`docs/13-processing-and-parquet-analysis.md`, D-03), aucun nombre présupposé
- **Testing:** pytest (proposé) + tests d'intégration Hadoop/MongoDB/Redis/API/Docker
- **Target Platform:** Docker retenu (D-02) — `tp-hadoop:3.5.0` (Hadoop 3.5.0 pseudo-distribué), `mongo:8.0`/`tp04-mongodb:8.0`, Redis (image officielle à tirer, obligatoire en démonstration) ; stack non encore démarrée/vérifiée
- **Project Type:** pipeline batch + service API + dashboard web
- **Performance Goals:** temps de traitement mesurés sur l'environnement retenu ; latence API/cache mesurée ; aucun objectif chiffré inventé avant benchmark
- **Constraints:** données 2022–2025 mesurées : 48 fichiers, 167 858 646 lignes, 2,77 GB compressés ; 3 variantes de schéma ; Docker CLI/daemon présents, images Hadoop/MongoDB inspectées, aucun conteneur projet testé ; aucune image Redis locale (image officielle à tirer) ; qualité mesurée sur 3 fichiers seulement (profilage complet à faire)
- **Scale/Scope:** NYC Yellow Taxi uniquement ; période finale `TBD` (D-01)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principe | Statut | Preuve / action |
|---|---|---|
| I. Evidence Before Assumptions | PASS (faisabilité) / partiel | Métadonnées et 3 échantillons mesurés ; profilage complet encore requis (V-02) |
| II. Traceability and Data Contracts | PASS (conception) | Contrats dans `docs/04-data-plan-and-contracts.md`, `docs/06-data-schemas-and-api.md`, `contracts/` ; à tester à l'implémentation |
| III. Reproducibility | PASS (conception) | `run_id`, `dataset_version`, manifest ; à implémenter |
| IV. Honest Interpretation | PASS | ADR-002 + avertissements API/UI prévus |
| V. Technology Justification | PASS (conception) | Responsabilités HDFS/MapReduce/MongoDB/Redis documentées ; Docker retenu ; D-03 et paramètres D-10 à valider ; Redis obligatoire en démonstration via Docker, non critique pour la disponibilité |
| VI. Testability and Verification | PASS (conception) | Stratégie de tests et critères V-01..V-13 |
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
├── analysis.md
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
docs/                       # cadrage, faisabilité, architecture, ADRs, registre, Docker, analyse Hadoop
diagrams/                   # exports SVG + index des diagrammes
diagrams/sources/           # sources JSON Archify versionnées (copies de référence)
.archify/                   # HTML interactifs, reçus de validation et sorties Archify (local, ignoré)
reports/evidence/           # preuves des vérifications de faisabilité
data/                       # données locales non versionnées
scripts/                    # scripts utilitaires / orchestration futurs
src/
├── ingestion/              # chargement HDFS, manifest
├── quality/                # harmonisation, règles, quarantaine
├── features/               # features temporelles/trajet, conversion Parquet → échange Streaming
├── hadoop/                 # transformations logiques, job(s), reducer(s) selon D-03 (structure non figée)
├── mongodb/                # publication idempotente, requêtes
├── cache/                  # cache-aside Redis (obligatoire en démonstration)
├── api/                    # endpoints, validation
├── forecasting/            # séries, baseline, modèle candidat, évaluation
└── dashboard/              # UI (framework ouvert, D-09)
tests/
├── unit/
├── integration/            # dont tests environnement Docker
├── contract/               # tests des contrats d'échange (ex. format Streaming)
├── e2e/
└── fixtures/
```

## Phase 0 — Research & Decisions

- Faisabilité des données : **réalisée** (`docs/03-data-feasibility-report.md`).
- Recherche technique et alternatives : `research.md`.
- Décisions bloquantes à trancher : D-01 (période), D-03 (architecture jobs/mappers/reducers après analyse et clarification), D-05/D-06 (qualité/temps), D-13 (format d'échange). D-02 (Docker) est retenue ; ses détails de déploiement restent à vérifier.

## Phase 1 — Design & Contracts

- Modèle de données canonique et agrégats : `data-model.md`, `docs/04-data-plan-and-contracts.md`.
- Contrats mapper/reducer, MongoDB, Redis, API : `contracts/`.
- Quickstart futur : `quickstart.md` (non exécutable tant que le pipeline n'est pas implémenté).
- Diagrammes Archify (validés le 2026-12-15, voir `diagrams/README.md`) : `diagrams/architecture.svg`, `diagrams/dataflow.svg`, `diagrams/mongodb-collections.svg`, `diagrams/cache-aside-sequence.svg` ; sources JSON versionnées dans `diagrams/sources/`, HTML interactifs et reçus locaux dans `.archify/` (ignoré).

## Phase 2 — Tasks

Voir `tasks.md`. Les phases d'implémentation sont détaillées dans `docs/07-implementation-plan.md` et `docs/08-roadmap.md`.

## Decisions Pending

- D-01 période finale.
- D-03 architecture des jobs/mappers/reducers (aucun nombre figé a priori ; analyse faite, décision ouverte).
- D-04 block size / replication / nœuds (après inventaire des ressources Docker).
- D-05 seuils qualité et zones 264/265.
- D-06 fuseau/DST.
- D-07 grain performance, médiane exacte, grain OD.
- D-08 index/requêtes MongoDB.
- D-09 framework API/dashboard (ne pas verrouiller le frontend prématurément).
- D-10 TTL/invalidation/tag d'image/benchmark Redis (rôle et déploiement Docker actés : obligatoire en démonstration).
- D-11 modèle de prévision, horizon, zones.
- D-12 période de référence/seuil minimal.
- D-13 format d'échange Parquet → Streaming.
- D-14 `trip_id`/déduplication.
- D-15 auth/accès.
- D-16 extension 2026/autres taxis (hors scope).
- **D-02 Docker : tranchée** ; configuration de déploiement, dimensionnement et validation d'exécution à vérifier (`docs/12-docker-environment.md`).

## Complexity Tracking

Aucune complexité ajoutée sans justification : chaque composant (HDFS, Hadoop Streaming, MongoDB, Redis) répond à une exigence du cours et à un besoin documenté. Les choix susceptibles d'être coûteux ou irréversibles (dimensionnement HDFS, orchestration, modèle, framework) sont laissés ouverts jusqu'à validation.
