# NYC Urban Mobility Demand & Operational Intelligence Platform

Projet **Big Data et Bases de Données NoSQL** — cadrage, conception et spécifications.

## Vision

Construire une plateforme analytique batch qui exploite les historiques **NYC TLC Yellow Taxi** pour :

1. caractériser la **demande observée** (courses enregistrées) par zone et par période ;
2. mesurer les caractéristiques et performances des trajets enregistrés ;
3. prévoir le volume horaire de départs par zone ;
4. exposer des agrégats analytiques via **MongoDB** et **Redis** dans un dashboard.

> **Limite structurante :** la plateforme mesure les trajets observés/enregistrés. Elle ne mesure pas la demande réelle non satisfaite (personnes n'ayant pas trouvé de taxi) et ne dispose pas de la position des taxis disponibles ou inoccupés. Elle fournit une aide à la décision, pas une optimisation automatique de flotte.

## État actuel

Ce dépôt contient une **base de cadrage, de conception et de spécification**. Le pipeline n'est pas encore implémenté (aucun code de pipeline écrit).

- Faisabilité des données TLC : **vérifiée le 2026-12-15** (48/48 fichiers Yellow Taxi 2022–2025 disponibles, 167 858 646 lignes, 2,77 GB compressés — voir `docs/03-data-feasibility-report.md`).
- **Spec Kit CLI `1.1.0`** : initialisé dans ce dépôt avec l'intégration `opencode` (`.specify/`, `.opencode/commands/speckit.*`). Les scripts `create-new-feature.sh`, `setup-plan.sh`, `setup-tasks.sh`, `check-prerequisites.sh` ont été exécutés sur `001-core-analytics` ; l'analyse croisée `speckit.analyze` est consignée dans `specs/001-core-analytics/analysis.md`. Le workflow complet `specify workflow run speckit` n'a pas été lancé (son étape `implement` écrirait du code pipeline, hors périmètre actuel).
- **Archify `3.3.5`** : les diagrammes et schémas sont générés, finalisés (`finalize` + `browser-check` Chromium) et exportés en SVG. Voir [`diagrams/README.md`](diagrams/README.md) et les artefacts `.archify/`.
- Hadoop, HDFS, `mongosh`, `redis-cli` : **non disponibles sur le PATH de la machine inspectée** au 2026-12-15. L'environnement d'exécution (cluster école ou Docker) reste à décider (D-02). Docker CLI/daemon répondait présent (`docker info` exit 0), sans déploiement effectué.
- Les seuils de qualité, le dimensionnement HDFS, l'orchestration exacte des mappers et le choix du modèle de prévision restent `TBD` / `Proposed` (voir `docs/10-open-decisions-and-risks.md`).

## Décisions d'architecture (ADR)

Les ADR sont dans le dossier [`docs/adr/`](docs/adr/README.md) (statut **Proposed**). Accès direct :

| ADR | Sujet | Fichier |
|---|---|---|
| ADR-001 | Source, périmètre et période | [`docs/adr/ADR-001-data-source-and-scope.md`](docs/adr/ADR-001-data-source-and-scope.md) |
| ADR-002 | Demande observée vs demande non satisfaite | [`docs/adr/ADR-002-observed-demand-vs-unmet-demand.md`](docs/adr/ADR-002-observed-demand-vs-unmet-demand.md) |
| ADR-003 | Organisation HDFS et réplication | [`docs/adr/ADR-003-hdfs-layout-and-replication.md`](docs/adr/ADR-003-hdfs-layout-and-replication.md) |
| ADR-004 | Hadoop Streaming (3 mappers + reducer) | [`docs/adr/ADR-004-mapreduce-job-design.md`](docs/adr/ADR-004-mapreduce-job-design.md) |
| ADR-005 | Schéma canonique et évolution | [`docs/adr/ADR-005-canonical-schema-and-schema-evolution.md`](docs/adr/ADR-005-canonical-schema-and-schema-evolution.md) |
| ADR-006 | MongoDB pour les agrégats analytiques | [`docs/adr/ADR-006-mongodb-analytical-store.md`](docs/adr/ADR-006-mongodb-analytical-store.md) |
| ADR-007 | Redis comme cache de lecture | [`docs/adr/ADR-007-redis-cache.md`](docs/adr/ADR-007-redis-cache.md) |
| ADR-008 | Prévision de la demande observée | [`docs/adr/ADR-008-forecasting-scope.md`](docs/adr/ADR-008-forecasting-scope.md) |
| ADR-009 | Environnement d'exécution et orchestration | [`docs/adr/ADR-009-execution-environment-and-orchestration.md`](docs/adr/ADR-009-execution-environment-and-orchestration.md) |

> Sur GitHub, les fichiers Markdown d'un sous-dossier ne s'affichent pas sur la page d'accueil : ils sont accessibles via les liens ci-dessus ou via [`docs/adr/README.md`](docs/adr/README.md).

## Diagrammes et schémas (Archify)

| Diagramme | Aperçu SVG | HTML interactif | Source Archify |
|---|---|---|---|
| Architecture logique cible | [`architecture.svg`](diagrams/architecture.svg) | [`.archify/architecture-system-20261215-185313/architecture.html`](.archify/architecture-system-20261215-185313/architecture.html) | [`candidate.json`](.archify/architecture-system-20261215-185313/candidate.json) |
| Flux de données | [`dataflow.svg`](diagrams/dataflow.svg) | [`.archify/dataflow-pipeline-20261215-185313/dataflow.html`](.archify/dataflow-pipeline-20261215-185313/dataflow.html) | [`candidate.json`](.archify/dataflow-pipeline-20261215-185313/candidate.json) |
| Modèle MongoDB | [`mongodb-collections.svg`](diagrams/mongodb-collections.svg) | [`.archify/erd-mongodb-collections-20261215-185313/mongodb-collections.html`](.archify/erd-mongodb-collections-20261215-185313/mongodb-collections.html) | [`candidate.json`](.archify/erd-mongodb-collections-20261215-185313/candidate.json) |
| Séquence cache-aside Redis | [`cache-aside-sequence.svg`](diagrams/cache-aside-sequence.svg) | [`.archify/sequence-cache-aside-20261215-185313/cache-sequence.html`](.archify/sequence-cache-aside-20261215-185313/cache-sequence.html) | [`candidate.json`](.archify/sequence-cache-aside-20261215-185313/candidate.json) |

Détails, reçus de validation et limites : [`diagrams/README.md`](diagrams/README.md).

## Démarrage documentaire

1. [`docs/README.md`](docs/README.md) — carte de la documentation.
2. [`docs/01-project-charter.md`](docs/01-project-charter.md) — contexte, périmètre, objectifs, limites.
3. [`docs/02-problem-and-metrics.md`](docs/02-problem-and-metrics.md) — questions analytiques, catalogue KPI, demande observée vs non satisfaite.
4. [`docs/03-data-feasibility-report.md`](docs/03-data-feasibility-report.md) — vérifications réelles sur les données TLC.
5. [`docs/04-data-plan-and-contracts.md`](docs/04-data-plan-and-contracts.md) — schéma canonique, qualité, couches HDFS.
6. [`docs/05-architecture.md`](docs/05-architecture.md) et [`docs/06-data-schemas-and-api.md`](docs/06-data-schemas-and-api.md) — architecture, schémas MongoDB/Redis, API.
7. [`docs/07-implementation-plan.md`](docs/07-implementation-plan.md) et [`docs/08-roadmap.md`](docs/08-roadmap.md) — plan d'implémentation et roadmap.
8. [`docs/09-testing-and-validation-criteria.md`](docs/09-testing-and-validation-criteria.md) — stratégie de tests et critères de validation.
9. [`docs/10-open-decisions-and-risks.md`](docs/10-open-decisions-and-risks.md) — décisions ouvertes et risques.
10. [`docs/adr/README.md`](docs/adr/README.md) — décisions d'architecture (statut `Proposed`).
11. [`specs/001-core-analytics/`](specs/001-core-analytics/spec.md) — spécification, plan, data model, contrats, tâches et analyse de cohérence.
12. [`diagrams/README.md`](diagrams/README.md) — diagrammes Archify et exports SVG.

## Structure

```text
.
├── README.md
├── .gitignore
├── .specify/                 # Spec Kit CLI (templates, scripts, constitution)
├── .opencode/commands/       # commandes /speckit.* générées par specify init
├── .archify/                 # artefacts Archify validés (JSON source, HTML, reçus)
├── docs/                     # cadrage, faisabilité, architecture, plan, roadmap
│   └── adr/                  # ADR-001 à ADR-009 (Proposed)
├── specs/                    # spécifications Spec Kit
│   └── 001-core-analytics/
├── diagrams/                 # exports SVG + index des diagrammes Archify
├── reports/                  # preuves de vérification (métadonnées, échantillons)
├── data/                     # emplacement local des données (non versionnées)
├── src/                      # code à implémenter (placeholder)
├── tests/                    # tests à implémenter (placeholder)
└── scripts/                  # scripts utilitaires à ajouter (placeholder)
```

## Technologies cibles (proposition, non figée)

- **HDFS** : stockage distribué des couches brutes, nettoyées, features et agrégats.
- **Hadoop Streaming** : scripts mapper/reducer Python (trois responsabilités logiques de mapping + réduction ; orchestration à confirmer).
- **MongoDB** : persistance documentaire des agrégats analytiques.
- **Redis** : cache-aside de lectures répétées, jamais source de vérité.
- **Python** : ingestion, profilage, qualité, features, prévision.
- **Dashboard web** : framework à choisir (`TBD`).
- **Exécution** : cluster fourni par l'école ou Docker Compose (`TBD`).

## Règle de conception

Chaque technologie doit répondre à un besoin démontré. Ne pas ajouter une base, un cache ou un job distribué uniquement pour cocher une case. Ne pas présenter comme exécuté un outil qui ne l'a pas réellement été.

## Dépôt distant

Dépôt GitHub : [`FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform`](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform)

- Branche `main`, remote `origin` configuré.
- Les documents de cadrage, les ADR (`docs/adr/`), les spécifications et les diagrammes Archify sont poussés sur `origin/main` (voir `git log origin/main`).
- Accès direct aux ADR sur GitHub : [`docs/adr/`](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform/tree/main/docs/adr)
