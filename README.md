# NYC Urban Mobility Demand & Operational Intelligence Platform

Projet **Big Data et Bases de Données NoSQL** — cadrage, conception et spécifications.

## Vision

Construire une plateforme analytique batch qui exploite les historiques **NYC TLC Yellow Taxi** pour :

1. caractériser la **demande observée** (courses enregistrées) par zone et par période ;
2. mesurer les caractéristiques et performances des trajets enregistrés ;
3. prévoir le volume horaire de départs par zone ;
4. exposer des agrégats analytiques via **MongoDB** et un cache **Redis** (obligatoire en démonstration, déployé via Docker) dans un dashboard.

> **Limite structurante :** la plateforme mesure les trajets observés/enregistrés. Elle ne mesure pas la demande réelle non satisfaite (personnes n'ayant pas trouvé de taxi) et ne dispose pas de la position des taxis disponibles ou inoccupés. Elle fournit une aide à la décision, pas une optimisation automatique de flotte.

## État actuel

Ce dépôt contient une **base de cadrage, de conception et de spécification finalisée le 2026-12-15**, révisée le **2026-12-22** (périmètre **2025 uniquement**, convention `nyc-mobility-*`, job pilote **WordCount Java**) ; la **stack Docker de développement a été construite, démarrée et vérifiée le 2026-12-23**, puis **auditée, stabilisée et validée par 10 tests réels le 2026-12-25** (Mission 001, rapport [`docs/reviews/audit-infrastructure-docker-2026-12-25.md`](docs/reviews/audit-infrastructure-docker-2026-12-25.md)). Le pipeline n'est pas encore implémenté (aucun code de pipeline écrit) et les données 2025 ne sont pas encore chargées dans HDFS.

- **Données TLC — périmètre 2025 uniquement (D-01 tranchée) :** 12 fichiers mensuels `yellow_tripdata_2025-01` → `2025-12`, **48 722 602 lignes**, **829 973 299 octets compressés (0,83 GB)**, **1 292 228 587 octets non compressés (1,29 GB)**, une seule variante de schéma (**C**, 20 colonnes, avec `cbd_congestion_fee`). Faisabilité vérifiée le 2026-12-15 ; **profilage complet 2025 exécuté le 2026-12-22** (`reports/data-profile-2026-12-22.md`, preuves `reports/evidence/data_profile_2026-12-22.json`, script `scripts/profile_data.py`), sans échantillonnage. Les décisions D-05/D-06/D-14 restent à arbitrer (voir `docs/03-data-feasibility-report.md`). **2022–2024 (36 fichiers) est différé** ; le profilage étendu 2022–2025 du 2026-12-20 est conservé comme référence (`reports/data-profile-2026-12-20.md`), hors périmètre de travail actif.
- **Environnement — D-02 tranchée : Docker ; stack de développement construite le 2026-12-23, auditée, stabilisée et validée le 2026-12-25 (Mission 001).** Compose `docker-compose.dev.yml`, Dockerfile `docker/hadoop/Dockerfile` et entrypoint stabilisé ; images `nyc-mobility-hadoop:3.5.0` (construite), `nyc-mobility-mongodb:8.0` (tag de `mongo:8.0`), `redis:8.8` (image officielle locale), `nyc-mobility-api:dev` (future) ; conteneurs `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` tous `healthy`. HDFS/YARN (1 DataNode, 1 nœud YARN `RUNNING`, RF=1, block 128 MiB, `hadoop-streaming-3.5.0.jar` ; job d'exemple Hadoop `wordcount` `SUCCEEDED` comme test d'infrastructure), MongoDB (`ping` + écriture/lecture) et Redis (cache **volatile** `--save "" --appendonly no`, `PONG`, `SET`/`GET`/expiration) vérifiés ; persistance HDFS/MongoDB confirmée après `down`/`up --force-recreate` sans `-v` (aucun reformatage du NameNode), Redis volatile attendu. Limite : mono-nœud, pas de tolérance aux pannes multi-nœuds ; repli applicatif Redis non testable (API absente). Preuves : `reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt` ; rapport : `docs/reviews/audit-infrastructure-docker-2026-12-25.md` ; détails : `docs/12-docker-environment.md`.
- **Conception MapReduce — D-03 ouverte.** Aucun nombre fixe de mappers, de reducers ou de jobs n'est imposé. L'analyse des transformations, clés et dépendances (Parquet → conversion → agrégats Demande/Performance/OD) est dans `docs/13-processing-and-parquet-analysis.md` et ADR-004. Les sources étant Parquet, une **conversion explicite vers un format d'échange texte** est nécessaire avant Hadoop Streaming (D-13 ouvert). Un **job pilote WordCount Java** (`nyc-mobility-wordcount.jar`, classe `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) est prévu séparément pour valider Java/YARN/HDFS ; il ne produit pas les agrégats analytiques et n'est **ni implémenté, ni compilé, ni exécuté** à ce jour.
- **Qualité, fuseau/DST, dimensionnement HDFS, format d'échange, modèles, index, API/dashboard, paramètres Redis (TTL/invalidation/benchmark)** : décisions ouvertes ou `Proposed` dans le registre central `docs/10-open-decisions-and-risks.md`. Le rôle de Redis et son déploiement Docker sont tranchés : Redis est obligatoire en démonstration, mais non critique pour la disponibilité des données.
- **Spec Kit CLI `1.1.0`** : initialisé dans ce dépôt avec l'intégration `opencode` (`.specify/`, `.opencode/commands/speckit.*`, ignorés par Git). Les scripts `create-new-feature.sh`, `setup-plan.sh`, `setup-tasks.sh`, `check-prerequisites.sh` ont été exécutés sur `001-core-analytics` ; l'analyse croisée est dans `specs/001-core-analytics/analysis.md`. Le workflow complet `specify workflow run speckit` n'a pas été lancé (son étape `implement` écrirait du code pipeline).
- **Archify `3.3.5`** : quatre diagrammes initialement générés/validés le 2026-12-15 et exportés en SVG ; leurs **sources JSON éditables sont versionnées dans `diagrams/sources/`** (les HTML interactifs et reçus restent locaux dans `.archify/`, ignoré par Git) ; deux diagrammes complémentaires (Hadoop, Docker) sont des SVG éditables directs. Voir [`diagrams/README.md`](diagrams/README.md).
- **Rapports de revue** : [`docs/reviews/documentation-finalization-2026-12-15.md`](docs/reviews/documentation-finalization-2026-12-15.md), [`docs/reviews/documentation-consistency-pass-2026-12-15.md`](docs/reviews/documentation-consistency-pass-2026-12-15.md) et [`docs/reviews/documentation-fixes-2026-12-15.md`](docs/reviews/documentation-fixes-2026-12-15.md).

## Décisions d'architecture (ADR)

Les ADR sont dans [`docs/adr/`](docs/adr/README.md). **ADR-001 est Accepted** (D-01 : périmètre 2025 uniquement, 2022–2024 différés), **ADR-009 est Accepted pour le choix Docker** (stack de développement stabilisée et validée le 2026-12-25 ; dimensionnement D-04 ouvert) et **ADR-007 est Accepted pour le principe Redis obligatoire en démonstration via Docker** (Redis volatile sans persistance ; TTL/invalidation/benchmark ouverts) ; les autres restent `Proposed`.

| ADR | Sujet | Fichier |
|---|---|---|
| ADR-001 | Source, périmètre et période | [`docs/adr/ADR-001-data-source-and-scope.md`](docs/adr/ADR-001-data-source-and-scope.md) |
| ADR-002 | Demande observée vs demande non satisfaite | [`docs/adr/ADR-002-observed-demand-vs-unmet-demand.md`](docs/adr/ADR-002-observed-demand-vs-unmet-demand.md) |
| ADR-003 | Organisation HDFS, persistance Docker et réplication | [`docs/adr/ADR-003-hdfs-layout-and-replication.md`](docs/adr/ADR-003-hdfs-layout-and-replication.md) |
| ADR-004 | Conception des traitements Hadoop MapReduce / Streaming (+ job pilote WordCount Java) | [`docs/adr/ADR-004-mapreduce-job-design.md`](docs/adr/ADR-004-mapreduce-job-design.md) |
| ADR-005 | Schéma canonique, évolution et traçabilité | [`docs/adr/ADR-005-canonical-schema-and-schema-evolution.md`](docs/adr/ADR-005-canonical-schema-and-schema-evolution.md) |
| ADR-006 | MongoDB pour les agrégats analytiques | [`docs/adr/ADR-006-mongodb-analytical-store.md`](docs/adr/ADR-006-mongodb-analytical-store.md) |
| ADR-007 | Redis comme cache de lecture obligatoire en démonstration | [`docs/adr/ADR-007-redis-cache.md`](docs/adr/ADR-007-redis-cache.md) |
| ADR-008 | Prévision de la demande observée | [`docs/adr/ADR-008-forecasting-scope.md`](docs/adr/ADR-008-forecasting-scope.md) |
| ADR-009 | Environnement d'exécution Docker et orchestration | [`docs/adr/ADR-009-execution-environment-and-orchestration.md`](docs/adr/ADR-009-execution-environment-and-orchestration.md) |

## Diagrammes et schémas

| Diagramme | SVG | Source / notes |
|---|---|---|
| Architecture logique cible | [`architecture.svg`](diagrams/architecture.svg) | Source JSON versionnée `diagrams/sources/architecture.candidate.json` |
| Flux de données | [`dataflow.svg`](diagrams/dataflow.svg) | Source JSON versionnée `diagrams/sources/dataflow.candidate.json` |
| Traitement Hadoop (architecture candidate) | [`hadoop-processing.svg`](diagrams/hadoop-processing.svg) | SVG éditable direct |
| Modèle MongoDB | [`mongodb-collections.svg`](diagrams/mongodb-collections.svg) | Source JSON versionnée `diagrams/sources/mongodb-collections.candidate.json` |
| Séquence cache-aside Redis | [`cache-aside-sequence.svg`](diagrams/cache-aside-sequence.svg) | Source JSON versionnée `diagrams/sources/cache-aside-sequence.candidate.json` |
| Déploiement Docker (dev, validé 2026-12-25) | [`docker-deployment.svg`](diagrams/docker-deployment.svg) | SVG éditable direct |

Détails, reçus de validation et limites : [`diagrams/README.md`](diagrams/README.md).

## Démarrage documentaire

0. **Livrable de présentation** : [`docs/cahier-des-charges.md`](docs/cahier-des-charges.md) et [`docs/cahier-des-charges.pdf`](docs/cahier-des-charges.pdf) — cahier des charges consolidé à livrer au professeur.
1. [`docs/README.md`](docs/README.md) — carte de la documentation.
2. [`docs/01-project-charter.md`](docs/01-project-charter.md) — contexte, périmètre, objectifs, limites.
3. [`docs/02-problem-and-metrics.md`](docs/02-problem-and-metrics.md) — questions analytiques, catalogue KPI, demande observée vs non satisfaite.
4. [`docs/03-data-feasibility-report.md`](docs/03-data-feasibility-report.md) — vérifications réelles sur les données TLC et limites.
5. [`docs/04-data-plan-and-contracts.md`](docs/04-data-plan-and-contracts.md) — schéma canonique, couches, qualité, traçabilité, échange.
6. [`docs/05-architecture.md`](docs/05-architecture.md) et [`docs/06-data-schemas-and-api.md`](docs/06-data-schemas-and-api.md) — architecture, schémas MongoDB/Redis, API.
7. [`docs/12-docker-environment.md`](docs/12-docker-environment.md) et [`docs/13-processing-and-parquet-analysis.md`](docs/13-processing-and-parquet-analysis.md) — Docker et conception Parquet/jobs Hadoop.
8. [`docs/07-implementation-plan.md`](docs/07-implementation-plan.md) et [`docs/08-roadmap.md`](docs/08-roadmap.md) — plan d'implémentation et roadmap.
9. [`docs/09-testing-and-validation-criteria.md`](docs/09-testing-and-validation-criteria.md) — stratégie de tests et critères de validation.
10. [`docs/10-open-decisions-and-risks.md`](docs/10-open-decisions-and-risks.md) — registre central des décisions, risques et journal.
11. [`docs/adr/README.md`](docs/adr/README.md) — décisions d'architecture.
12. [`specs/001-core-analytics/`](specs/001-core-analytics/spec.md) — spécification, plan, data model, contrats, tâches et analyse de cohérence.
13. [`diagrams/README.md`](diagrams/README.md) — diagrammes et exports SVG.
14. [`docs/reviews/documentation-finalization-2026-12-15.md`](docs/reviews/documentation-finalization-2026-12-15.md) et [`docs/reviews/documentation-consistency-pass-2026-12-15.md`](docs/reviews/documentation-consistency-pass-2026-12-15.md) — rapports de revue documentaire.

## Structure

```text
.
├── README.md
├── .gitignore
├── .specify/                 # Spec Kit CLI local (ignoré par Git)
├── .opencode/                # commandes /speckit.* locales (ignoré par Git)
├── .archify/                 # HTML/reçus Archify locaux (ignoré par Git)
├── docs/                     # cadrage, faisabilité, architecture, plan, roadmap
│   ├── adr/                  # ADR-001 à ADR-009
│   └── reviews/              # rapports de revue documentaire
├── specs/                    # spécifications Spec Kit
│   └── 001-core-analytics/
├── diagrams/                 # exports SVG + sources JSON versionnées (sources/) + index
├── reports/                  # preuves de vérification (métadonnées, échantillons, profilages 2026-12-20 et 2026-12-22)
├── data/                     # données locales non versionnées (raw/, reference/)
├── src/                      # code à implémenter (placeholder)
├── tests/                    # tests à implémenter (placeholder)
└── scripts/                  # scripts utilitaires (profile_data.py exécuté)
```

## Technologies cibles (proposition, non figée pour partie)

- **Exécution** : Docker (D-02 tranché) — stack de développement stabilisée et validée le 2026-12-25 : `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` (image officielle `redis:8.8`, cache volatile obligatoire en démonstration) ; `nyc-mobility-api:dev` future.
- **HDFS** : stockage distribué des couches brutes, nettoyées, features et agrégats ; persistance par volumes Docker.
- **Hadoop MapReduce / Streaming** : traitement des agrégats ; architecture des jobs issue de l'analyse (D-03 ouverte), pas de nombre de mappers/reducers fixé. **Job pilote WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) pour valider Java/YARN/HDFS.
- **MongoDB** : persistance documentaire des agrégats analytiques.
- **Redis** : cache-aside obligatoire en démonstration (exigence du professeur), déployé via Docker ; jamais source de vérité, non requis pour la disponibilité des données ; image locale non trouvée au 2026-12-15.
- **Python** : ingestion, profilage, qualité, conversion Parquet→échange, features, prévision.
- **Dashboard web** : framework à choisir (`TBD`), l'apprentissage du frontend étant un objectif de l'utilisateur.

## Règle de conception

Chaque technologie doit répondre à un besoin démontré. Ne pas ajouter une base, un cache ou un job distribué uniquement pour cocher une case. Ne pas présenter comme exécuté ou opérationnel un outil qui ne l'a pas réellement été. Exception assumée : Redis est imposé par le professeur pour la démonstration ; il est donc déployé et mesuré, sans être présenté comme une dépendance de disponibilité du cœur applicatif.

## Dépôt distant

Dépôt GitHub : [`FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform`](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform)

- Branche `main`, remote `origin` configuré.
- Les documents de cadrage, les ADR (`docs/adr/`), les spécifications et les diagrammes sont poussés sur `origin/main`.
- Accès direct aux ADR sur GitHub : [`docs/adr/`](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform/tree/main/docs/adr)
