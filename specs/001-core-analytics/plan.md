# Implementation Plan: Core NYC Mobility Analytics

**Branch:** `001-core-analytics` | **Date:** 2026-12-15 (révisé le 2026-12-22 ; révisé le 2026-12-25 : stack Docker de développement validée, étude/PoC de lecture Parquet Mission 002 et architecture complète du pipeline Mission 003 ; révisé le 2026-12-28 : ingestion HDFS/WordCount Mission 004 et socle B par lots Mission 005) | **Spec:** `spec.md`

**Note:** Ce plan suit le template Spec Kit installé (`specify 1.1.0`). Les scripts Spec Kit du dépôt ont été exécutés le 2026-12-15 : `create-new-feature.sh` (enregistrement de `001-core-analytics`), `setup-plan.sh` et `setup-tasks.sh` (résolution des chemins de feature). Le workflow autonome `specify workflow run speckit` n'a pas été lancé (son étape `implement` produirait du code hors périmètre). La cohérence spec/plan/tasks a été revue selon `speckit.analyze` puis mise à jour lors de la finalisation documentaire du 2026-12-15 (`analysis.md`, `docs/reviews/documentation-finalization-2026-12-15.md`).

## Summary

Construire un pipeline batch Demand-Performance pour NYC TLC Yellow Taxi : ingestion HDFS, harmonisation/qualité, agrégats distribués via Hadoop MapReduce (Hadoop Streaming Python après conversion, ou Java MapReduce natif lisant Parquet selon D-03/D-13 ; l'étude Mission 002 du 2026-12-25 a validé un PoC de lecture Parquet Java sur YARN et mesuré la conversion sur échantillon, sans trancher la décision), publication MongoDB, API+dashboard avec cache Redis, et prévision des pickups horaires par zone comparée à une baseline. Le périmètre de travail est **2025 uniquement** (D-01 tranchée : 12 fichiers, 48 722 602 lignes) ; la faisabilité a été vérifiée le 2026-12-15 et le profilage complet 2025 exécuté le 2026-12-22. Un job pilote **WordCount Java** valide Java/YARN/HDFS. Plusieurs choix restent ouverts et bloquent les phases concernées.

## Technical Context

- **Language/Version:** Python `>=3.12,<3.13` fixé dans `pyproject.toml` (`.python-version` = 3.12 ; `.venv` Python 3.12.14, Mission 005 ; Python 3.14.10 présent sur la machine d'inspection)
- **Primary Dependencies:** `pyarrow==17.0.0` (lecture/écriture Parquet), `pymongo==4.10.1`, `redis==5.2.1`, dev `pytest==8.3.4` (épinglés dans `pyproject.toml`, Mission 005), framework API `TBD` (D-09), bibliothèques de prévision `TBD` (D-11)
- **Storage:** HDFS (raw/staging/clean/features/aggregates/quarantine), MongoDB (agrégats analytiques), Redis (cache)
- **Processing:** Hadoop MapReduce — deux stratégies de lecture évaluées par la Mission 002 (`docs/reviews/parquet-hadoop-ingestion-study.md`) : **Option A** Java MapReduce natif `ParquetInputFormat`/`parquet-hadoop 1.15.2` (PoC validé sur Hadoop 3.5.0/YARN, aucun échange texte, types exacts, projection) si les jobs passent en Java ; **Option B** Hadoop Streaming après **conversion explicite Parquet → format d'échange texte** (mesurée sur 100 000 lignes ; TSV recommandé si Streaming retenu). Choix D-03/D-13 ouvert, à valider humainement ; architecture des jobs, nombre de mappers/reducers/tâches `TBD` : dérivée de l'analyse (`docs/13-processing-and-parquet-analysis.md`) et de l'architecture complète Mission 003 (`docs/14-analytical-pipeline-architecture.md`, étapes A–F, recommandations RD-01 à RD-09 soumises à validation), aucun nombre présupposé. Job pilote séparé **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, `hadoop jar`) pour valider Java/YARN/HDFS, non analytique
- **Testing:** pytest (proposé) + tests d'intégration Hadoop/MongoDB/Redis/API/Docker
- **Target Platform:** Docker retenu (D-02) — stack de développement construite le 2026-12-23, auditée, stabilisée et validée par 10 tests réels le 2026-12-25 : `nyc-mobility-hadoop:3.5.0` (Hadoop 3.5.0 pseudo-distribué), `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` (`redis:8.8`, cache volatile obligatoire en démonstration) ; `nyc-mobility-api:dev` future ; persistance HDFS/MongoDB vérifiée (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`) ; Mission 004 (2026-12-25) : 12 fichiers 2025 + lookup chargés et vérifiés dans HDFS et job pilote WordCount Java exécuté sur YARN/HDFS (`reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; Mission 005 (2026-12-28) : socle B par lots sans règles de production (`src/quality/`, 18 tests unitaires, échantillon HDFS borné 100 000 lignes, 5 répertoires HDFS dérivés créés vides, `reports/evidence/mission005_batch_quality_2026-12-28.txt`)
- **Project Type:** pipeline batch + service API + dashboard web
- **Performance Goals:** temps de traitement mesurés sur l'environnement retenu ; latence API/cache mesurée ; aucun objectif chiffré inventé avant benchmark
- **Constraints:** périmètre 2025 mesuré : **12 fichiers, 48 722 602 lignes, 829 973 299 octets compressés (0,83 GB), 1 292 228 587 octets non compressés, variante C unique (20 colonnes)** ; 2022–2024 (36 fichiers) différé ; stack Docker de développement (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` avec `redis:8.8` volatile) stabilisée et validée par 10 tests réels le 2026-12-25 (`reports/evidence/mission001_docker_2026-12-25.txt`), Mission 004 : 12 fichiers 2025 + lookup ingérés dans HDFS (48 722 602 lignes, manifeste vérifié indépendamment) et job pilote WordCount Java exécuté (`SUCCEEDED`, `reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; **profilage complet 2025 exécuté le 2026-12-22** (DuckDB, hors pipeline, `reports/data-profile-2026-12-22.md`) ; profilage étendu 2022–2025 du 2026-12-20 conservé comme référence ; seuils D-05/D-06/D-14 non encore tranchés
- **Scale/Scope:** NYC Yellow Taxi uniquement ; **2025 uniquement (D-01 tranchée)**, 2022–2024 différé

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principe | Statut | Preuve / action |
|---|---|---|
| I. Evidence Before Assumptions | PASS (données et exécution partielle) | Métadonnées, 3 échantillons et **profilage complet 2025 du 2026-12-22** mesurés (V-02) ; Docker/HDFS/YARN validés (Mission 001), PoC Parquet (Mission 002), ingestion HDFS 2025 et WordCount Java exécutés (Mission 004), socle B par lots testé sur fixtures et échantillon HDFS borné 100 000 lignes (Mission 005, sans règles de production) ; jobs analytiques et B de production non exécutés |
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
├── quality/                # socle B implémenté Mission 005 (harmonisation variante C, profilage, partition/réconciliation, layout HDFS) ; règles qualité de production à implémenter après D-05/D-06/D-14
├── features/               # features temporelles/trajet, conversion Parquet → échange Streaming
├── hadoop/                 # transformations logiques, job(s), reducer(s) selon D-03 (structure non figée) + job pilote WordCount Java (org.nycmobility.WordCount, nyc-mobility-wordcount.jar)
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

- Faisabilité des données : **réalisée** (`docs/03-data-feasibility-report.md`) ; **profilage complet 2025 réalisé le 2026-12-22** (`reports/data-profile-2026-12-22.md`).
- Recherche technique et alternatives : `research.md`.
- Décisions bloquantes à trancher : D-03 (architecture jobs/mappers/reducers après analyse et clarification — notamment Streaming Python vs Java MapReduce), D-05/D-06/D-14 (qualité/temps/doublons à partir du profilage 2025), D-13 (format d'échange ou lecture native sans échange). D-01 est tranchée (2025 uniquement, 2022–2024 différé) ; D-02 (Docker) est retenue et la stack de développement est stabilisée et validée le 2026-12-25 (10 tests réels, `reports/evidence/mission001_docker_2026-12-25.txt`) ; la Mission 002 du 2026-12-25 a validé le PoC Java natif Parquet et mesuré la conversion sur 100 000 lignes (`docs/reviews/parquet-hadoop-ingestion-study.md`) sans trancher D-03/D-13 ; le dimensionnement D-04 et la configuration de démonstration restent à faire ; l'ingestion HDFS 2025 (A) et le job pilote WordCount Java sont réalisés et vérifiés le 2026-12-25 (Mission 004, `reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; le socle B par lots est réalisé et testé le 2026-12-28 (Mission 005, `reports/evidence/mission005_batch_quality_2026-12-28.txt`) sans règles de production ; les étapes B de production à F restent à implémenter.

## Phase 1 — Design & Contracts

- Modèle de données canonique et agrégats : `data-model.md`, `docs/04-data-plan-and-contracts.md`.
- Contrats mapper/reducer, MongoDB, Redis, API : `contracts/`.
- Quickstart futur : `quickstart.md` (non exécutable tant que le pipeline n'est pas implémenté).
- Diagrammes Archify (validés le 2026-12-15, voir `diagrams/README.md`) : `diagrams/architecture.svg`, `diagrams/dataflow.svg`, `diagrams/mongodb-collections.svg`, `diagrams/cache-aside-sequence.svg` ; sources JSON versionnées dans `diagrams/sources/`, HTML interactifs et reçus locaux dans `.archify/` (ignoré).

## Phase 2 — Tasks

Voir `tasks.md`. Les phases d'implémentation sont détaillées dans `docs/07-implementation-plan.md` et `docs/08-roadmap.md`.

## Decisions Pending

- D-01 : **tranchée** — 2025 uniquement, 2022–2024 différé.
- D-03 architecture des jobs/mappers/reducers (aucun nombre figé a priori ; analyse faite ; Mission 002 : PoC Java natif Parquet validé et Option B mesurée ; Mission 003 : architecture A–F et recommandations soumises à validation, décision ouverte après validation humaine).
- D-04 block size / replication / nœuds (après inventaire des ressources Docker).
- D-05 seuils qualité et zones 264/265.
- D-06 fuseau/DST.
- D-07 grain performance, médiane exacte, grain OD.
- D-08 index/requêtes MongoDB.
- D-09 framework API/dashboard (ne pas verrouiller le frontend prématurément).
- D-10 TTL/invalidation/tag d'image/benchmark Redis (rôle et déploiement Docker actés : obligatoire en démonstration).
- D-11 modèle de prévision, horizon, zones.
- D-12 période de référence/seuil minimal.
- D-13 format d'échange Parquet → Streaming (ou lecture native Java sans échange) ; benchmark Mission 002 partiel (100k lignes, conversion locale), validation humaine et test de parsing Streaming requis.
- D-14 `trip_id`/déduplication.
- D-15 auth/accès.
- D-16 extension 2026/autres taxis (hors scope).
- **D-02 Docker : tranchée** ; configuration de déploiement, dimensionnement et validation d'exécution à vérifier (`docs/12-docker-environment.md`).

## Complexity Tracking

Aucune complexité ajoutée sans justification : chaque composant (HDFS, Hadoop Streaming, MongoDB, Redis) répond à une exigence du cours et à un besoin documenté. Les choix susceptibles d'être coûteux ou irréversibles (dimensionnement HDFS, orchestration, modèle, framework) sont laissés ouverts jusqu'à validation.
