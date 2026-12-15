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

Ce dépôt contient une **base de cadrage, de conception et de spécification**. Le pipeline n'est pas encore implémenté.

- Faisabilité des données TLC : **vérifiée le 2026-12-15** (48/48 fichiers Yellow Taxi 2022–2025 disponibles, 167 858 646 lignes, 2,77 GB compressés — voir `docs/03-data-feasibility-report.md`).
- Spec Kit CLI `1.1.0` : **initialisé** dans ce dépôt avec l'intégration `opencode` (`.specify/`, `.opencode/commands/speckit.*`). Les documents de `specs/` ont été rédigés à partir des templates Spec Kit ; les commandes `/speckit.*` n'ont pas été exécutées de façon interactive.
- Hadoop, HDFS, `mongosh`, `redis-cli` : **non disponibles sur le PATH de la machine inspectée** au 2026-12-15. L'environnement d'exécution (cluster école ou Docker) reste à décider. Docker CLI/daemon répondait présent (`docker info` exit 0), sans déploiement effectué.
- Les seuils de qualité, le dimensionnement HDFS, l'orchestration exacte des mappers et le choix du modèle de prévision restent `TBD` / `Proposed`.

## Démarrage documentaire

1. `docs/README.md` — carte de la documentation.
2. `docs/01-project-charter.md` — contexte, périmètre, objectifs, limites.
3. `docs/02-problem-and-metrics.md` — questions analytiques, catalogue KPI, demande observée vs non satisfaite.
4. `docs/03-data-feasibility-report.md` — vérifications réelles sur les données TLC.
5. `docs/04-data-plan-and-contracts.md` — schéma canonique, qualité, couches HDFS.
6. `docs/05-architecture.md` et `docs/06-data-schemas-and-api.md` — architecture, schémas MongoDB/Redis, API.
7. `docs/07-implementation-plan.md` et `docs/08-roadmap.md` — plan d'implémentation et roadmap.
8. `docs/09-testing-and-validation-criteria.md` — stratégie de tests et critères de validation.
9. `docs/10-open-decisions-and-risks.md` — décisions ouvertes et risques.
10. `docs/adr/` — décisions d'architecture (statut `Proposed`).
11. `specs/001-core-analytics/` — spécification, plan, data model, contrats et `tasks.md`.

## Structure

```text
.
├── README.md
├── .gitignore
├── .specify/                 # Spec Kit CLI (templates, scripts, constitution)
├── .opencode/commands/       # commandes /speckit.* générées par specify init
├── docs/                     # cadrage, faisabilité, architecture, plan, roadmap
│   └── adr/                  # décisions d'architecture (Proposed)
├── specs/                    # spécifications Spec Kit
│   └── 001-core-analytics/
├── diagrams/                 # diagrammes Mermaid / PlantUML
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

Remote prévu : `https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform.git`

> Remarque : au 2026-12-15, l'API GitHub indiquait un dépôt vide. Aucun commit ni push n'a été effectué dans cette livraison.
