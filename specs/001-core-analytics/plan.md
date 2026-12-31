# Implementation Plan: Core NYC Mobility Analytics

**Branch:** `001-core-analytics` | **Date:** 2026-12-15 (révisé le 2026-12-22 ; révisé le 2026-12-25 : stack Docker de développement validée, étude/PoC de lecture Parquet Mission 002 et architecture complète du pipeline Mission 003 ; révisé le 2026-12-28 : ingestion HDFS/WordCount Mission 004 et socle B par lots Mission 005 ; révisé le 2026-12-29 : décisions D-01 à D-16 closes, Mission 008-A, puis pipeline de production exécuté Mission 009 ; révisé le 2026-12-30 : audit global et clôture technique définitive Mission 010 ; révisé le 2026-12-31 : Missions 011–014 — API, cache Redis, dashboard 5 vues, prévision D-11) | **Spec:** `spec.md`

**Note:** Ce plan suit le template Spec Kit installé (`specify 1.1.0`). Les scripts Spec Kit du dépôt ont été exécutés le 2026-12-15 : `create-new-feature.sh` (enregistrement de `001-core-analytics`), `setup-plan.sh` et `setup-tasks.sh` (résolution des chemins de feature). Le workflow autonome `specify workflow run speckit` n'a pas été lancé (son étape `implement` produirait du code hors périmètre). La cohérence spec/plan/tasks a été revue selon `speckit.analyze` puis mise à jour lors de la finalisation documentaire du 2026-12-15 (`analysis.md`, `archive/docs-historiques/documentation-finalization-2026-12-15.md`).

## Summary

Construire un pipeline batch Demand-Performance pour NYC TLC Yellow Taxi : ingestion HDFS, harmonisation/qualité, agrégats distribués via **Java MapReduce natif lisant directement Parquet** (D-03/D-13, Option A retenue et exécutée : Job A Demande+Performance clé `(hour_start, pickup_location_id)`, Job B OD clé `(period_grain, period_start, origin, destination)` ; 12 maps / 2 reduces par job en Mission 009), publication MongoDB (six collections D-08), API **FastAPI** + dashboard **React/TypeScript + Recharts** (D-09, Streamlit exclu) avec cache Redis cache-aside TTL initial 300 s/clé `run_id` actif/fallback MongoDB (D-10), et prévision horaire par zone à 24 h comparée aux baselines naïve t-24 h et saisonnière t-168 h (D-11). Le périmètre de travail est **Yellow Taxi 2025 uniquement** (D-01/D-16 : 12 fichiers, 48 722 602 lignes) ; faisabilité vérifiée le 2026-12-15, profilage complet 2025 exécuté le 2026-12-22. Un job pilote **WordCount Java** valide Java/YARN/HDFS. **Décisions D-01 à D-16 closes définitivement (Mission 010, 2026-12-30)**, sans condition académique externe. **Implémenté et exécuté en Mission 009** : étapes A (ingestion HDFS), B de production (`src/quality/`), C (Job A/Job B Java MapReduce natif Parquet), D (validation/publication MongoDB). **Missions 011–012 (2026-12-30/31)** : API FastAPI lecture seule (`src/api/`, 7 endpoints GET, D-12, erreurs, `explain` revalidé sur 9 requêtes API réelles) et cache-aside Redis D-10 (`src/cache/`, TTL 300 s, fallback MongoDB, 21 tests unitaires + 6 intégrations Redis réelles isolées, benchmark réel `reports/evidence/mission012-redis-benchmark.json`). **Implémentés/testés en Missions 013–014 (2026-12-31)** : dashboard React/TypeScript/Recharts 5 vues (`frontend/`), prévision D-11 (`src/forecasting/`, publication `forecast_hourly_zone` 6 288 docs, endpoint `forecast`, vue Forecast) ; 157 tests unitaires Python, 45 tests frontend, 20 intégrations opt-in. **Restent** : tests E2E complets en CI, charge concurrente et orchestration YARN/WebHDFS. Migration Kiri (URL publique de démo) à venir (`docs/17`).

## Technical Context

- **Language/Version:** Python `>=3.12,<3.13` fixé dans `pyproject.toml` (`.python-version` = 3.12 ; `.venv` Python 3.12.14, Mission 005 ; Python 3.14.10 présent sur la machine d'inspection)
- **Primary Dependencies:** `pyarrow==23.0.1` (lecture/écriture Parquet), `pymongo==4.18.3`, `redis==5.2.1`, dev `pytest==9.0.3` (épinglés dans `pyproject.toml`, mis à jour après scans CVE le 2026-12-30) ; **D-09 : FastAPI** (backend) et **React/TypeScript + Recharts** (dashboard, Streamlit exclu) ; bibliothèques de prévision `TBD` à choisir après examen des séries (D-11)
- **Storage:** HDFS (raw/staging/clean/features/aggregates/quarantine), MongoDB (agrégats analytiques), Redis (cache)
- **Processing:** **D-03/D-13 (2026-12-29) : Option A Java MapReduce natif `ParquetInputFormat`/`parquet-hadoop 1.15.2`** (PoC validé sur Hadoop 3.5.0/YARN, aucun échange texte de production, types exacts, projection) ; Job A Demande+Performance, Job B OD ; nombre de mappers/reducers/tâches non figé (dimensionné par mesures ; block size ≠ splits ≠ reducers) ; sorties structurées/documentées compatibles Python (JSONL possible pour agrégats intermédiaires). **Option B** (conversion TSV puis Hadoop Streaming) = étude historique de repli, non retenue et non requise. Détails : `docs/13-processing-and-parquet-analysis.md`, `docs/14-analytical-pipeline-architecture.md` (étapes A–F, décisions D-01 à D-16 reprises). Job pilote séparé **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, `hadoop jar`) pour valider Java/YARN/HDFS, non analytique
- **Testing:** pytest (87 tests unitaires) + JUnit 5 Java (37 tests via Maven `verify`) + tests d'intégration HDFS opt-in (5 tests, `tests/integration/`) + tests d'intégration MongoDB/Redis/API/Docker restants
- **Target Platform:** Docker retenu (D-02) — stack de développement construite le 2026-12-23, auditée, stabilisée et validée par 10 tests réels le 2026-12-25 : `nyc-mobility-hadoop:3.5.0` (Hadoop 3.5.0 pseudo-distribué), `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` (`redis:8.8`, cache volatile obligatoire en démonstration) ; `nyc-mobility-api:dev` future ; persistance HDFS/MongoDB vérifiée (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`) ; Mission 004 (2026-12-25) : 12 fichiers 2025 + lookup chargés et vérifiés dans HDFS et job pilote WordCount Java exécuté sur YARN/HDFS (`reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; Mission 005 (2026-12-28) : socle B par lots (`src/quality/`, échantillon HDFS borné 100 000 lignes, répertoires HDFS dérivés) ; **Mission 009 (2026-12-29)** : préparation B de production (`run_20261229T181713Z_m009_b` : 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés, 813,1 s), Job A/Job B `SUCCEEDED` (1 430 167 clés heure×zone, 4 349 888 clés OD, réconciliation `sum=48 720 153`), publication MongoDB idempotente (265 zones, 8 `explain` IXSCAN), preuves `reports/evidence/mission009_*` ; **35 tests unitaires Python** après ajout Mission 010
- **Project Type:** pipeline batch + service API + dashboard web
- **Performance Goals:** temps de traitement mesurés sur l'environnement retenu ; latence API/cache mesurée ; aucun objectif chiffré inventé avant benchmark
- **Constraints:** périmètre 2025 mesuré : **12 fichiers, 48 722 602 lignes, 829 973 299 octets compressés (0,83 GB), 1 292 228 587 octets non compressés, variante C unique (20 colonnes)** ; 2022–2024 (36 fichiers) différé ; stack Docker de développement (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` avec `redis:8.8` volatile) stabilisée et validée par 10 tests réels le 2026-12-25 (`reports/evidence/mission001_docker_2026-12-25.txt`), Mission 004 : 12 fichiers 2025 + lookup ingérés dans HDFS (48 722 602 lignes, manifeste vérifié indépendamment) et job pilote WordCount Java exécuté (`SUCCEEDED`, `reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; **profilage complet 2025 exécuté le 2026-12-22** (DuckDB, hors pipeline, `reports/data-profile-2026-12-22.md`) ; profilage étendu 2022–2025 du 2026-12-20 conservé comme référence ; **D-05/D-06/D-14 décidées le 2026-12-29 et implémentées/exécutées en Mission 009** (seuils par défaut : 360 min, 100 mi, 100 mph, zones 1..265, `America/New_York`) ; **D-04** : configuration métier/dev 128 MiB + RF selon environnement, distincte du labo B 1 MiB/RF=2
- **Scale/Scope:** NYC Yellow Taxi uniquement ; **Yellow Taxi 2025 uniquement (D-01/D-16)** ; 2022–2024, 2026 et autres types de taxi hors MVP

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principe | Statut | Preuve / action |
|---|---|---|
| I. Evidence Before Assumptions | PASS (données et exécution partielle) | Métadonnées, 3 échantillons et **profilage complet 2025 du 2026-12-22** mesurés (V-02) ; Docker/HDFS/YARN validés (Mission 001), PoC Parquet (Mission 002), ingestion HDFS 2025 et WordCount Java exécutés (Mission 004), socle B par lots (Mission 005), puis **B de production, jobs analytiques Java et publication MongoDB exécutés en Mission 009** (48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés ; Job A/Job B `SUCCEEDED` ; 1 430 167 demand/performance, 4 349 888 od_flows, 265 zones) |
| II. Traceability and Data Contracts | PASS (implémenté A–D) | Contrats dans `docs/04-data-plan-and-contracts.md`, `docs/06-data-schemas-and-api.md`, `contracts/` ; sorties Job A/B et publication MongoDB validées en Mission 009 (`src/analytics/validate_outputs.py`) ; contrats API/dashboard à tester à l'implémentation |
| III. Reproducibility | PASS (A–F, API, cache, prévision, dashboard) | `run_id`, `dataset_version`, manifestes implémentés et exécutés (préparation, analytics, publication MongoDB idempotente vérifiée en Mission 009, `forecast_hourly_zone` en Mission 014) ; API FastAPI (Mission 011), cache Redis avec benchmark reproductible (Mission 012), prévision et dashboard 5 vues (Missions 013–014) |
| IV. Honest Interpretation | PASS | ADR-002 + avertissements API/UI prévus |
| V. Technology Justification | PASS (conception, décisions closes) | Responsabilités HDFS/MapReduce Java natif/MongoDB/Redis documentées ; Docker Compose retenu ; D-01 à D-16 closes définitivement (Mission 010) ; Redis obligatoire en démonstration via Docker, dérivé/volatil/non critique |
| VI. Testability and Verification | PASS (conception) | Stratégie de tests et critères V-01..V-13 |
| VII. Incremental Delivery | PASS | Phases ordonnées ; extensions hors scope |
| VIII. Security | PASS (conception) | Secrets hors Git, ports non exposés, filtres bornés |

Aucune violation majeure. Les conditions résiduelles d'implémentation/mesure ne sont pas des dérogations ; aucune condition académique externe ne conditionne les décisions.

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
├── quality/                # B implémenté : socle Mission 005 + règles de production D-05/D-06/D-14 Mission 009 (harmonisation variante C, profilage, partition/réconciliation, layout HDFS, quarantaine Parquet)
├── features/               # features temporelles/trajet (D-06, implémentées dans src/quality/policy.py) ; aucune conversion texte de production (D-13)
├── hadoop/                 # orchestration Python des jobs (src/analytics/run_analytics.py) ; jobs Java dans jobs/analytics-mapreduce/ (Job A Demande+Performance, Job B OD, 12 maps / 2 reduces mesurés) + job pilote WordCount Java (poc/wordcount/)
├── mongodb/                # publication Python idempotente (src/analytics/publish_mongodb.py), requêtes
├── cache/                  # cache-aside Redis D-10 (TTL initial 300 s, clé run_id actif, fallback MongoDB)
├── api/                    # API FastAPI D-09/D-12/D-15 (endpoints, validation, variation)
├── forecasting/            # séries, baselines t-24 h/t-168 h, modèle candidat justifié, évaluation (D-11)
└── dashboard/              # UI React/TypeScript + Recharts D-09 (Streamlit exclu)
tests/
├── unit/
├── integration/            # dont tests environnement Docker
├── contract/               # tests des contrats logiques et sorties analytiques (Java natif Parquet)
├── e2e/
└── fixtures/
```

## Phase 0 — Research & Decisions

- Faisabilité des données : **réalisée** (`docs/03-data-feasibility-report.md`) ; **profilage complet 2025 réalisé le 2026-12-22** (`reports/data-profile-2026-12-22.md`).
- Recherche technique et alternatives : `research.md`.
- **Décisions D-01 à D-16 closes définitivement le 2026-12-30 (Mission 010)** : D-03/D-13 Option A Java native Parquet (Job A/B, pas de conversion texte), D-04 deux configurations, D-05/D-06/D-14 rejet minimal/flags, `America/New_York` avec fall-back fusionné, provenance/hash candidat, D-07 grains et médiane nulle, D-08 six collections/index/`explain`, D-09 FastAPI/React/Recharts, D-10 Redis TTL 300 s/clé `run_id` actif/fallback, D-11 prévision 24 h/baselines t-24 h/t-168 h, D-12 variation, D-15 sécurité locale. Aucune condition académique externe. Réalisés : stack Docker (Mission 001), PoC Parquet (Mission 002), ingestion HDFS 2025 + WordCount Java (Mission 004), socle B par lots (Mission 005), Lab B permanent (Mission 008-B), **pipeline A–D de production exécuté (Mission 009 : préparation 48 722 602 lus, Job A/B `SUCCEEDED`, publication MongoDB idempotente, 8 `explain` IXSCAN)** ; **API FastAPI (Mission 011), cache Redis (Mission 012), prévision D-11 et dashboard 5 vues (Missions 013–014) implémentés/testés**. Restent : tests E2E complets en CI, charge concurrente et orchestration YARN/WebHDFS (JUnit, intégrations HDFS, MongoDB/API, Redis et forecast faits).

## Phase 1 — Design & Contracts

- Modèle de données canonique et agrégats : `data-model.md`, `docs/04-data-plan-and-contracts.md`.
- Contrats mapper/reducer, MongoDB, Redis, API : `contracts/`.
- Quickstart : `quickstart.md` (étapes A–F exécutées et vérifiées, Missions 004–014).
- Diagrammes Archify (validés le 2026-12-15, voir `diagrams/README.md`) : `diagrams/architecture.svg`, `diagrams/dataflow.svg`, `diagrams/mongodb-collections.svg`, `diagrams/cache-aside-sequence.svg` ; sources JSON versionnées dans `diagrams/sources/`, HTML interactifs et reçus locaux dans `.archify/` (ignoré).

## Phase 2 — Tasks

Voir `tasks.md`. Les phases d'implémentation sont détaillées dans `docs/07-implementation-plan.md` et `docs/08-roadmap.md` ; l'état réel après Mission 010 est dans `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-*.md`.

## Conditions résiduelles (décisions closes définitivement, Mission 010)

- **D-01/D-16** : Yellow Taxi 2025 uniquement, non rouvert sans justification explicite.
- **D-02** : Docker Compose retenu.
- **D-03/D-13** : Option A Java MapReduce natif Parquet retenue, implémentée et exécutée (Job A Demande+Performance, Job B OD, 12 maps / 2 reduces mesurés, pas de conversion texte de production) ; **close définitivement (Mission 010, T008 close)**, aucune validation externe requise.
- **D-04** : métier/dev blocksize 128 MiB + RF selon environnement (politique documentée dans `docs/15`) ; profil B expérimental du Lab B 1 MiB par surcharge/RF=2 petit corpus synthétique ; block size ≠ splits ≠ reducers ; pas de tolérance aux pannes physiques sur un seul hôte. Politique RF documentée et couches dérivées mesurées en Mission 009 (staging 1,06 GB, clean 1,51 GB, quarantine 2,17 MB, agrégats JSONL 1,86 GB).
- **D-05/D-06/D-14** : rejet minimal + flags + sous-ensembles valides + seuils configurables (360 min, 100 mi, 100 mph, zones 1..265, `America/New_York`) ; timestamps naïfs, fall-back fusionné dans le bucket mural ; provenance `source_file + source_row_number`, hash candidat doublon, pas de suppression automatique ; idempotence. **Implémenté/testé/exécuté (T026–T028, Mission 009)**.
- **D-07/D-08** : grains heure×zone pickup / jour×OD, sommes/comptages, `median_duration_min=null` ; six collections, clés/index alignés contrats sans champ inventé, index créés et validés par 8 `explain("executionStats")` en `IXSCAN` (collection `forecast_hourly_zone` différée avec la prévision ; revalidation sur 9 requêtes API réelles faite en Mission 011).
- **D-09/D-10/D-12/D-15** : FastAPI + React/TypeScript + Recharts (Streamlit exclu) ; Redis cache-aside TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB ; variation période précédente, référence nulle → `null`, < 20 pickups → pourcentage masqué ; MVP local sans auth sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de jobs/admin. **API FastAPI et cache Redis/benchmark implémentés/testés (Missions 011–012) ; restent prévision D-11 et dashboard React/TypeScript/Recharts.**
- **D-11** : prévision horaire par zone à 24 h, baselines naïve t-24 h et saisonnière t-168 h, évaluation chronologique sans fuite, modèle complexe seulement si justifié. **À implémenter**.

## Complexity Tracking

Aucune complexité ajoutée sans justification : chaque composant (HDFS, Hadoop MapReduce Java natif, MongoDB, Redis, FastAPI, React/Recharts) répond à une exigence du cours et à un besoin documenté. Les décisions structurantes sont prises (D-01 à D-16) et leurs conditions résiduelles sont explicitées ; aucune fonctionnalité n'est déclarée implémentée sans preuve.
