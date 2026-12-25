# NYC Urban Mobility Intelligence

**Plateforme Big Data de mesure, d'analyse et de prévision de la demande observée de taxis à New York**

[![Statut](https://img.shields.io/badge/status-en%20développement-orange)](#etat-du-projet)
[![Périmètre](https://img.shields.io/badge/data-2025-blue)](#perimetre-des-donnees)
[![Stack Docker](https://img.shields.io/badge/docker-validé-success)](#demarrage-rapide)
[![Hadoop](https://img.shields.io/badge/Hadoop-3.5.0-yellow)](docs/12-docker-environment.md)

---

## Présentation

**NYC Urban Mobility Intelligence** transforme les données publiques Yellow Taxi de la NYC Taxi & Limousine Commission en indicateurs opérationnels exploitables par zone et par période.

Le projet couvre :

- l'ingestion et le profilage des courses Yellow Taxi ;
- l'analyse de la demande enregistrée, des performances de trajet et des flux origine-destination ;
- le stockage des données distribuées dans HDFS ;
- les traitements Hadoop MapReduce / Hadoop Streaming ;
- la publication d'agrégats dans MongoDB ;
- l'accélération des lectures via Redis ;
- la préparation de modèles de prévision horaires par zone ;
- l'exposition future des indicateurs à une API et à un dashboard.

> **Point essentiel :** le projet mesure la **demande observée**, c'est-à-dire les courses enregistrées. Il ne mesure pas la demande non satisfaite ni la position des taxis disponibles. Les résultats doivent donc être interprétés comme une aide à la décision, et non comme une optimisation automatique de flotte.

---

## Objectifs

| Objectif | Indicateur |
|---|---|
| Mesurer la demande | Courses enregistrées par zone, heure et jour |
| Caractériser les trajets | Distance, durée, vitesse, montant et pourboire |
| Analyser les déplacements | Flux origine-destination |
| Prévoir la demande | Volume horaire futur pour chaque zone |
| Accélérer l'exploitation | Cache Redis devant des agrégats MongoDB |
| Garantir la traçabilité | Couches brut, harmonisé, valide, rejeté, feature et agrégat |

---

## Architecture cible

```mermaid
flowchart LR
    TLC["NYC TLC\nFichiers Yellow Taxi"] --> RAW["Stockage brut\nHDFS"]
    RAW --> QUALITY["Contrôle qualité\n& harmonisation"]
    QUALITY --> VALID["Données valides\n& rejets"]
    VALID --> MR["Hadoop\nMapReduce / Streaming"]
    MR --> AGG["Agrégats analytiques"]
    AGG --> MONGO[(MongoDB)]
    MONGO --> API["API analytique"]
    REDIS[(Redis Cache)] --> API
    API --> DASH["Dashboard\n& indicateurs"]

    MR -. "Benchmarks & tests" .-> REPORTS["Rapports & preuves"]
```

| Composant | Rôle | Statut |
|---|---|---|
| HDFS / YARN | Stockage distribué et exécution Hadoop | Stack Docker opérationnelle |
| Hadoop Streaming / MapReduce | Ingestion de données, agrégats et réconciliation | Conception en cours ; PoC de lecture Parquet Java validé sur YARN (Mission 002) |
| MongoDB | Source analytique documentaire des agrégats | Conteneur validé |
| Redis | Cache-aside obligatoire de démonstration | Conteneur validé, cache volatile |
| Python / DuckDB | Profilage, qualité, conversion et préparation | Profilage reproductible disponible |
| API | Lecture des agrégats et filtres métier | À implémenter |
| Dashboard | Visualisation des indicateurs | À implémenter |
| Prévision | Modèles horaire par zone | À implémenter |

Une vue détaillée est disponible dans [docs/05-architecture.md](docs/05-architecture.md) et les diagrammes SVG dans [diagrams/](diagrams/README.md).

---

## Périmètre des données

Le périmètre actif est limité aux **12 fichiers Yellow Taxi de l'année 2025**.

| Mesure | Valeur |
|---|---|
| Année active | 2025 |
| Fichiers mensuels | 12 |
| Lignes | 48 722 602 |
| Taille compressée | 829 973 299 octets (~829 Mo) |
| Taille non compressée | 1 292 228 587 octets (~1,29 Go) |
| Schéma | Variante C, 20 colonnes |
| Colonne spécifique | `cbd_congestion_fee` |

Les données 2022 à 2024 sont différées. Les mesures historiques de ces années restent disponibles comme référence, mais elles ne font pas partie du périmètre actif.

Les sources sont les données officielles [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

---

## État du projet

### Livrables vérifiés

- Profilage complet des données 2025, sans échantillonnage ;
- Stack Docker de développement démarrée, auditée et validée ;
- Étude comparative et PoC de lecture Parquet sur YARN/Hadoop 3.5.0 (fixture 120 lignes + échantillon réel limité 100 000 lignes ; conversion Option B mesurée localement) ;
- HDFS, YARN, MongoDB et Redis fonctionnels ;
- Healthchecks et persistance HDFS/MongoDB vérifiés ;
- Architecture documentaire, spécifications, contrats et ADR ;
- Diagrammes d'architecture, de flux, MongoDB, Redis et Docker ;
- Cahier des charges Markdown et PDF ;
- Rapports de faisabilité et preuves datées.

### Statut de l'implémentation

| Composant | Statut |
|---|---|
| Profilage 2025 | Implémenté |
| Stack Docker | Implémenté |
| Chargement HDFS des données 2025 | À réaliser |
| PoC lecture Parquet Java (Mission 002) | Validé sur YARN/Hadoop 3.5.0 (fixture 120 lignes + échantillon réel 100 000 lignes ; non analytique) |
| Job pilote WordCount Java | Conçu, non compilé ni exécuté |
| Jobs de qualité et d'agrégation | À implémenter |
| MongoDB | Infrastructure disponible, publication des agrégats à implémenter |
| Redis | Infrastructure disponible, TTL et benchmark à définir |
| API | À implémenter |
| Dashboard | À implémenter |
| Prévision | À implémenter |

> Ce README décrit uniquement les capacités vérifiées et les travaux explicitement planifiés. Les commandes ou composants non implémentés ne sont pas présentés comme opérationnels.

---

## Démarrage rapide

### Prérequis

- Docker avec Docker Compose
- Git
- Python 3.12 recommandé pour les scripts de profilage
- `uv` recommandé pour installer les dépendances DuckDB / PyArrow à la demande
- JDK 17 pour les futurs travaux Java/Hadoop

### 1. Cloner le dépôt

```bash
git clone https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform.git
cd NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform
```

### 2. Démarrer l'infrastructure de développement

```bash
docker compose -f docker-compose.dev.yml up -d --build
docker compose -f docker-compose.dev.yml ps
```

Les services sont actuellement configurés sur les interfaces locales :

| Service | Accès |
|---|---|
| HDFS NameNode | http://127.0.0.1:9870 |
| YARN ResourceManager | http://127.0.0.1:8088 |
| MongoDB | `127.0.0.1:27017` |
| Redis | `127.0.0.1:6379` |

La stack est mono-nœud : elle convient au développement et à une démonstration locale, pas à une production distribuée tolérante aux pannes.

### 3. Vérifier les services

```bash
docker exec nyc-mobility-hadoop hdfs dfsadmin -report
docker exec nyc-mobility-hadoop hdfs dfs -ls /
docker exec nyc-mobility-mongodb mongosh --quiet --eval "db.adminCommand('ping')"
docker exec nyc-mobility-redis redis-cli ping
```

### 4. Profiler les données locales

Les Parquet actifs sont attendus dans `data/raw/yellow_taxi/`.

```bash
uv run --with duckdb --with pyarrow --python 3.12 \
  python scripts/profile_data.py \
  --data-dir data/raw/yellow_taxi \
  --out-dir reports
```

Le script lit tous les fichiers du répertoire, sans échantillonnage. Il produit :

- `reports/evidence/data_profile_YYYY-MM-DD.json`
- `reports/data-profile-YYYY-MM-DD.md`

L'exécution 2025 de référence est documentée dans [reports/data-profile-2026-12-22.md](reports/data-profile-2026-12-22.md).

---

## Structure du dépôt

```text
.
├── README.md
├── docker-compose.dev.yml
├── docker/                     # Image Hadoop, configuration HDFS/YARN
├── data/
│   ├── raw/yellow_taxi/        # Parquet locaux, non versionnés selon .gitignore
│   └── reference/              # Référentiel des zones TLC
├── scripts/                    # Profilage et outils reproductibles
├── src/                        # Code applicatif à implémenter
├── tests/                      # Tests à implémenter
├── docs/
│   ├── adr/                    # Décisions d'architecture
│   └── reviews/                # Audits et revues documentaires
├── specs/001-core-analytics/   # Spécification fonctionnelle et tâches
├── diagrams/                   # Architecture et vues SVG
└── reports/                    # Rapports et preuves d'exécution
```

---

## Technologies

| Domaine | Technologies |
|---|---|
| Stockage distribué | Apache Hadoop HDFS |
| Calcul distribué | Hadoop MapReduce, Hadoop Streaming |
| Base analytique | MongoDB 8.0 |
| Cache | Redis 8.8, cache volatile |
| Analyse locale | Python, DuckDB, PyArrow |
| Conteneurisation | Docker Compose |
| Gouvernance | ADR, Spec Kit |
| Documentation | Markdown, Mermaid, SVG |

---

## Validation et qualité

Les règles de validation sont documentées dans [docs/09-testing-and-validation-criteria.md](docs/09-testing-and-validation-criteria.md).

Les contrôles prévus couvrent notamment :

- l'intégrité des clés et du schéma ;
- les valeurs nulles, négatives ou hors plages ;
- la réconciliation `lignes brut = lignes valide + rejets` ;
- l'idempotence des publications MongoDB ;
- les latences miss/hit Redis ;
- les comparaisons chronologiques pour les modèles de prévision ;
- les résultats des jobs Hadoop et leurs comptages ;
- la reproductibilité des rapports et preuves.

Les résultats déjà vérifiés sont centralisés dans [reports/](reports/README.md).

---

## Documentation

Le point d'entrée documentaire est [docs/README.md](docs/README.md).

### Documents clés

- [Cahier des charges](docs/cahier-des-charges.md)
- [Charte du projet](docs/01-project-charter.md)
- [Faisabilité des données](docs/03-data-feasibility-report.md)
- [Plan de données](docs/04-data-plan-and-contracts.md)
- [Architecture](docs/05-architecture.md)
- [Schémas et API](docs/06-data-schemas-and-api.md)
- [Environnement Docker](docs/12-docker-environment.md)
- [Analyse Hadoop / Parquet](docs/13-processing-and-parquet-analysis.md)
- [Étude et PoC de lecture Parquet avec Hadoop (Mission 002)](docs/reviews/parquet-hadoop-ingestion-study.md)
- [Rapport d'audit et de stabilisation Docker (Mission 001)](docs/reviews/audit-infrastructure-docker-2026-12-25.md)
- [Décisions et risques ouverts](docs/10-open-decisions-and-risks.md)
- [Index des ADR](docs/adr/README.md)
- [Spécification Core Analytics](specs/001-core-analytics/spec.md)

---

## Décisions d'architecture

Les ADR permettent de distinguer les décisions retenues des propositions encore ouvertes.

| Décision | Sujet | Statut |
|---|---|---|
| [ADR-001](docs/adr/ADR-001-data-source-and-scope.md) | Périmètre 2025 uniquement | Acceptée |
| [ADR-002](docs/adr/ADR-002-observed-demand-vs-unmet-demand.md) | Demande observée vs demande non satisfaite | Proposed |
| [ADR-003](docs/adr/ADR-003-hdfs-layout-and-replication.md) | Organisation HDFS et persistance | Proposed |
| [ADR-004](docs/adr/ADR-004-mapreduce-job-design.md) | Conception des traitements Hadoop | Proposed |
| [ADR-005](docs/adr/ADR-005-canonical-schema-and-schema-evolution.md) | Schéma canonique | Proposed |
| [ADR-006](docs/adr/ADR-006-mongodb-analytical-store.md) | MongoDB comme magasin analytique | Proposed |
| [ADR-007](docs/adr/ADR-007-redis-cache.md) | Redis obligatoire en démonstration | Acceptée sur le principe |
| [ADR-008](docs/adr/ADR-008-forecasting-scope.md) | Périmètre de la prévision | Proposed |
| [ADR-009](docs/adr/ADR-009-execution-environment-and-orchestration.md) | Docker comme environnement de développement | Acceptée |

Les sujets encore ouverts incluent les seuils de qualité, la politique temporelle, l'architecture Hadoop (Streaming Python + conversion vs Java MapReduce natif Parquet) et le format d'échange Parquet, le dimensionnement HDFS, le modèle de prévision et les paramètres Redis.

---

## Limites connues

- Le périmètre actif est limité à 2025 ;
- les données 2025 ne sont pas encore chargées dans HDFS ;
- Hadoop Streaming ne lit pas directement Parquet : si Streaming est retenu, une conversion préalable est nécessaire (D-13 ouverte ; TSV recommandé parmi les formats mesurés) ; l'Option A Java MapReduce native lisant directement Parquet est validée par PoC sur YARN (Mission 002) mais non adoptée (D-03 ouverte) ;
- les 12 fichiers 2025 n'ont pas été lus intégralement : le PoC de lecture Parquet porte sur une fixture synthétique (120 lignes) et un échantillon réel limité (100 000 lignes, 0,205 %) ;
- aucun modèle de prévision ni API n'est encore disponible ;
- l'environnement Docker est mono-nœud ;
- Redis est un cache volatile : ses données sont perdues au redémarrage ;
- les indicateurs décrivent des trajets enregistrés, pas une demande totale ;
- les décisions métier encore ouvertes doivent être documentées avant les seuils de production.

---

## Contributions

Avant toute évolution :

1. consulter les ADR et les décisions ouvertes ;
2. distinguer les faits vérifiés des propositions ;
3. versionner les scripts reproductibles et leurs résultats ;
4. ajouter les tests associés à toute nouvelle fonctionnalité ;
5. mettre à jour les rapports et la documentation concernée ;
6. ne pas présenter une capacité comme opérationnelle avant validation.

---

## Dépôt

- GitHub : [FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform)
- Branche principale : `main`
