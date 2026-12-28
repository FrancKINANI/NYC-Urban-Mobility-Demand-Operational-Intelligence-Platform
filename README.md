# NYC Urban Mobility Intelligence

**Plateforme Big Data de mesure, d'analyse et de prévision de la demande observée de taxis à New York**

[![Statut](https://img.shields.io/badge/status-en%20développement-orange)](#etat-du-projet)
[![Périmètre](https://img.shields.io/badge/data-2025-blue)](#perimetre-des-donnees)
[![Stack Docker](https://img.shields.io/badge/docker-validé-success)](#demarrage-rapide)
[![CI](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform/actions/workflows/ci.yml)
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
| HDFS / YARN | Stockage distribué et exécution Hadoop | Stack Docker opérationnelle ; **12 fichiers 2025 + lookup ingérés et vérifiés dans HDFS (Mission 004)** |
| Hadoop Streaming / MapReduce | Ingestion de données, agrégats et réconciliation | Ingestion HDFS réalisée ; PoC lecture Parquet Java et job pilote WordCount validés sur YARN ; agrégats à concevoir (D-03/D-13 ouvertes) |
| MongoDB | Source analytique documentaire des agrégats | Conteneur validé |
| Redis | Cache-aside obligatoire de démonstration | Conteneur validé, cache volatile |
| Python / DuckDB | Profilage, qualité, conversion et préparation | Profilage DuckDB reproductible ; **socle B par lots (`src/quality/`) implémenté et testé (Mission 005, sans règles de production)** : harmonisation variante C 25 colonnes, profilage, réconciliation mécanique, 18 tests unitaires, échantillon HDFS borné |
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
- **Ingestion HDFS 2025 validée (Mission 004)** : 12 fichiers Parquet + Taxi Zone Lookup, 48 722 602 lignes, 829 973 299 octets, SHA-256 source = HDFS, manifeste d'ingestion, idempotence et refus d'écrasement vérifiés ;
- **Job pilote WordCount Java (T019a)** compilé et exécuté sur YARN/HDFS (`SUCCEEDED`, sortie conforme) ;
- **Socle de préparation/qualité par lots B (Mission 005)** : harmonisation variante C → `canonical_v1` (20 champs + 5 de provenance = 25 colonnes), profilage par lots, lecture/écriture bornée, mécanique de partition/réconciliation, CLI d'échantillon borné, 5 répertoires HDFS dérivés créés et vides, fixtures et **18 tests unitaires** (`18 passed`), échantillon HDFS borné 100 000 lignes (2 lots, `raw == staged`, pic RSS 144,07 MiB) — **aucune règle qualité de production, aucune écriture HDFS dérivée** ;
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
| Chargement HDFS des données 2025 | **Implémenté et vérifié (Mission 004, 2026-12-25)** : 12 fichiers + lookup, 48 722 602 lignes, 829 973 299 octets, manifeste `SUCCEEDED`, vérification indépendante 31/31 ; code `src/ingestion/`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md` |
| PoC lecture Parquet Java (Mission 002) | Validé sur YARN/Hadoop 3.5.0 (fixture 120 lignes + échantillon réel 100 000 lignes ; non analytique) |
| Architecture pipeline analytique (Mission 003) | Conçue et documentée (`docs/14`) ; **étape A ingestion réalisée (Mission 004)** ; **socle B par lots réalisé (Mission 005, sans règles de production)** ; B de production à F non implémentées, recommandations soumises à validation |
| Job pilote WordCount Java | **Implémenté, compilé et exécuté sur YARN/HDFS (T019a, 2026-12-25)** : `application_1798188482141_0008` `SUCCEEDED`, sortie conforme, code `poc/wordcount/` |
| Socle B préparation/qualité par lots | **Implémenté et testé (Mission 005, 2026-12-28)** : `src/quality/` (harmonisation variante C 25 colonnes, profilage par lots, lecture/écriture bornée, partition/réconciliation sur masques explicites, CLI borné, layout HDFS dérivé), 18 tests unitaires, échantillon HDFS borné 100 000 lignes ; **aucune règle D-05/D-06/D-14, aucune écriture HDFS dérivée** ; rapport `docs/reviews/mission005-batch-quality-report.md` |
| Règles qualité de production, features, agrégation C, conversion D-13 | À implémenter (bloquées par D-05/D-06/D-14 et D-03/D-13) |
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
- Python 3.12 (`pyproject.toml`, `.python-version`) pour le pipeline Python et le profilage
- `uv` recommandé pour créer `.venv` et installer les dépendances épinglées (`uv pip install --python .venv/bin/python -e ".[dev]"`)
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

### 5. Charger et vérifier l'ingestion HDFS 2025

Préflight sans écriture HDFS, puis ingestion réelle (12 Parquet + lookup) et vérification indépendante :

```bash
uv run --with pyarrow==17.0.0 --python 3.12 \
  python -m src.ingestion.ingest_hdfs --preflight-only

uv run --with pyarrow==17.0.0 --python 3.12 \
  python -m src.ingestion.ingest_hdfs \
  --data-dir data/raw/yellow_taxi \
  --lookup data/reference/taxi_zone_lookup.csv

uv run --with pyarrow==17.0.0 --python 3.12 \
  python -m src.ingestion.verify_hdfs
```

L'ingestion est idempotente (seconde exécution = `ALREADY_INGESTED`, aucun écrasement) et refuse tout fichier final divergent. Elle écrit sous `/data/nyc_mobility/` (ADR-003) : `raw/yellow_taxi/year=2025/month=MM/`, `reference/taxi_zone_lookup/` et `runs/{run_id}/ingestion_manifest.json`. Détails et limites : [src/ingestion/README.md](src/ingestion/README.md) et [rapport Mission 004](docs/reviews/mission004-hdfs-ingestion-report.md).

### 6. Job pilote WordCount Java (T019a)

Compilation hors conteneur (JDK 17 + Maven), puis soumission sur YARN avec un corpus texte contrôlé :

```bash
cd poc/wordcount && mvn -q package && cd ../..
docker cp poc/wordcount/target/nyc-mobility-wordcount.jar nyc-mobility-hadoop:/tmp/nyc-mobility-wordcount.jar
docker cp poc/wordcount/corpus.txt nyc-mobility-hadoop:/tmp/nyc-mobility-wordcount-corpus.txt
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'hdfs dfs -mkdir -p /data/nyc_mobility/validation/wordcount/input && \
   hdfs dfs -put /tmp/nyc-mobility-wordcount-corpus.txt /data/nyc_mobility/validation/wordcount/input/corpus.txt && \
   hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount \
     /data/nyc_mobility/validation/wordcount/input /data/nyc_mobility/validation/wordcount/output && \
   hdfs dfs -cat /data/nyc_mobility/validation/wordcount/output/part-r-*'
```

Sortie attendue : `hadoop 4`, `hdfs 2`, `java 1`, `mapreduce 2`, `mobility 1`, `nyc 1`, `wordcount 1`, `yarn 2`. Voir [poc/wordcount/README.md](poc/wordcount/README.md).

### 7. Socle B — tests et échantillons bornés (Mission 005)

Configuration Python 3.12 et dépendances épinglées (`pyarrow==17.0.0`, `pymongo==4.10.1`, `redis==5.2.1`, dev `pytest==8.3.4`) :

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q
```

Échantillon borné depuis HDFS (téléchargement d'un fichier Parquet, lecture plafonnée par `--max-rows` obligatoire, sortie locale optionnelle, aucune écriture HDFS) :

```bash
.venv/bin/python -m src.quality.prepare_batches \
  --hdfs-path /data/nyc_mobility/raw/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.parquet \
  --batch-size 50000 --max-rows 100000
```

Ce socle **n'applique aucune règle qualité de production** (D-05/D-06/D-14 ouvertes) et n'écrit pas dans `staging/`, `clean/` ou `quarantine/` HDFS. Détails : [src/quality/README.md](src/quality/README.md), [rapport Mission 005](docs/reviews/mission005-batch-quality-report.md).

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
├── poc/                        # PoC et jobs pilotes (parquet-hadoop/, wordcount/)
├── scripts/                    # Profilage et outils reproductibles
├── src/                        # Code applicatif (src/ingestion/ Mission 004, src/quality/ Mission 005)
├── tests/                      # Fixtures et 18 tests unitaires du socle B (Mission 005)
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

À chaque pull request et à chaque mise à jour de `main`, GitHub Actions vérifie la syntaxe des scripts Python et Bash, la présence des liens locaux du README et la validité de la configuration Docker Compose. Ces contrôles ne téléchargent pas les fichiers TLC et ne démarrent pas la stack. Depuis la Mission 005, **18 tests unitaires** (`pytest`) couvrent le socle B sur fixtures (harmonisation, lots bornés, profilage, partition/réconciliation, CLI/layout) ; les tests de règles qualité de production, d'intégration HDFS et de contrat C seront ajoutés avec le pipeline.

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
- [Architecture complète du pipeline analytique (Mission 003)](docs/14-analytical-pipeline-architecture.md)
- [Rapport d'ingestion HDFS 2025 (Mission 004)](docs/reviews/mission004-hdfs-ingestion-report.md)
- [Rapport du socle B par lots (Mission 005)](docs/reviews/mission005-batch-quality-report.md)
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
- les données 2025 et le lookup sont chargés et vérifiés dans HDFS (Mission 004, 2026-12-25) et les 5 répertoires HDFS dérivés existent vides (Mission 005, 2026-12-28) ; le socle B par lots est testé sur fixtures et un échantillon HDFS borné de 100 000 lignes, sans règles qualité de production ni écriture HDFS dérivée ; aucune analyse métier ni agrégation n'a encore été exécutée ;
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
