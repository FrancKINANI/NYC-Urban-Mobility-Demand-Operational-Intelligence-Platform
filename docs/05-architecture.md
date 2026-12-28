# Architecture cible

**Statut :** conception proposée ; périmètre **2025 uniquement** (D-01 tranchée), environnement **Docker retenu** (D-02), architecture des jobs **ouverte** (D-03). Sont implémentés et exécutés : l'infrastructure Docker de développement (Mission 001, 10 tests réels le 2026-12-25), le **PoC de lecture Parquet map-only** (Mission 002, 2026-12-25 : Option A Java native validée sur YARN/Hadoop 3.5.0 ; Option B mesurée sur 100 000 lignes), **l'ingestion HDFS des 12 fichiers 2025 + lookup** et le **job pilote WordCount Java** (Mission 004, 2026-12-25 : manifeste vérifié, idempotence, T019a `SUCCEEDED`), ainsi que le **socle B de préparation/qualité par lots sans règles de production** (Mission 005, 2026-12-28 : `src/quality/`, harmonisation variante C 25 colonnes, profilage, réconciliation mécanique, 18 tests unitaires, échantillon HDFS borné 100 000 lignes, 5 répertoires HDFS dérivés créés et vides). Ne sont pas implémentés ni exécutés : règles qualité de production et écriture HDFS dérivée, features/`trip_id`/manifeste de préparation, agrégats analytiques C, publication MongoDB, API/dashboard, cache applicatif Redis et prévision. Recommandation Mission 002 soumise à validation humaine (`docs/reviews/parquet-hadoop-ingestion-study.md`). **Mission 003 (2026-12-25)** : architecture complète du pipeline analytique A–F formalisée dans [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) (étude/conception ; étape A réalisée par la Mission 004, B–F non implémentées ; recommandations soumises à validation humaine, D-03 à D-15 inchangées).

## 1. Principes

- Pipeline batch reproductible et versionné.
- Données brutes immuables dans HDFS.
- Contrats de données explicites entre étapes.
- Traitements idempotents autant que possible.
- Agrégats pré-calculés pour les lectures dashboard.
- **MongoDB** est la persistance analytique de service ; **HDFS** reste le stockage distribué du pipeline.
- **Redis** est **obligatoire pour la démonstration** (exigence du professeur) et déployé via Docker ; c'est un cache dérivable, jamais la source de vérité, et il n'est pas requis pour la disponibilité des données ni pour toutes les requêtes.
- Chaque technologie a une responsabilité démontrée ; les mesures de performance sont comparées sur le même workload.
- Une seule architecture de référence entre README, ADR, specs, contrats, diagrammes et roadmap.

## 2. Vue logique

> **Architecture détaillée (Mission 003) :** le découpage complet du pipeline en étapes A (ingestion HDFS), B (préparation/qualité par lots Python/PyArrow), C (jobs Hadoop MapReduce/Streaming), D (rôle Python : orchestration, HDFS, validation, prévision), E (publication HDFS → MongoDB) et F (flux API/Redis/dashboard), avec comparaison des options Java/YARN vs Python/PyArrow, dimensionnement, gestion des erreurs et recommandations, est dans [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md). Cette vue reste la synthèse de référence ; la Mission 003 n'a implémenté aucun composant et n'a tranché aucune décision ouverte.

1. Ingestion des fichiers TLC Parquet + Taxi Zone Lookup dans HDFS `raw/` / `reference/` (étape A ; contrôles d'intégrité et manifeste, originaux immuables).
2. Profilage, harmonisation des schémas et validation qualité par lots (Python/PyArrow recommandé dans `docs/14` §4.B, sans décision actée) → `staging/`, `clean/`, `quarantine/` ; seules les lignes valides alimentent les agrégats.
3. Lecture Parquet pour Hadoop — **deux options évaluées par l'étude Mission 002 (2026-12-25)** : **Option A** Java MapReduce natif (`ParquetInputFormat`/`parquet-hadoop 1.15.2`, validée par PoC sur YARN/Hadoop 3.5.0, sans échange texte) si les jobs passent en Java ; **Option B** conversion explicite **Parquet → format d'échange texte** (`features/exchange/`) pour Hadoop Streaming, car Streaming ne lit pas Parquet directement. D-03/D-13 ouvertes, validation humaine requise.
4. Job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) sur un corpus texte HDFS : valide la chaîne Java/YARN/HDFS ; sans rôle analytique.
5. Traitements **Hadoop MapReduce / Streaming** : conception issue de l'analyse des transformations, clés et dépendances (D-03 ouvert). Architecture candidate : agrégats Demande + Performance sur clé commune `(heure, zone de départ)`, et flux OD sur clé `(période, origine, destination)` ; variante en job composite à clés préfixées si une contrainte pédagogique l'exige. Aucun nombre de mappers/reducers/jobs n'est figé a priori. Détails, dimensionnement mesuré/à mesurer et candidats de jobs : `docs/14` §4.C.
6. Publication des agrégats vers MongoDB (upsert idempotent, versionné) par Python après validation des sorties HDFS ; un run non `SUCCEEDED` n'est pas activé (`docs/14` §4.E et §9).
7. API backend : validation des paramètres, agrégations légères, lecture MongoDB et cache Redis (cache-aside obligatoire en démonstration).
8. Dashboard web : consommation exclusive de l'API ; framework **ouvert** (D-09), l'utilisateur souhaitant apprendre le frontend.
9. Prévision : fonctionnalité secondaire après validation du pipeline ; construction des séries, baseline naïve, split chronologique, modèle candidat éventuel (D-11), publication dans MongoDB.

Diagrammes :

- Architecture logique : [SVG](../diagrams/architecture.svg)
- Flux de données : [SVG](../diagrams/dataflow.svg)
- Traitement Hadoop (candidat) : [SVG](../diagrams/hadoop-processing.svg)
- Déploiement Docker (envisagé) : [SVG](../diagrams/docker-deployment.svg)
- Modèle MongoDB : [SVG](../diagrams/mongodb-collections.svg)
- Séquence cache-aside Redis : [SVG](../diagrams/cache-aside-sequence.svg)
- Pipeline analytique détaillé (étapes A–F) : [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) §5 (diagramme Mermaid ; non exporté en SVG à ce stade)

Voir [`diagrams/README.md`](../diagrams/README.md) pour les sources, reçus et limites.

## 3. Responsabilités des composants

### 3.1 Environnement Docker (D-02)

- **Décision retenue : Docker** pour le développement et l'exécution ; détails dans [`12-docker-environment.md`](12-docker-environment.md) et ADR-009.
- Convention projet : images `nyc-mobility-hadoop:3.5.0` (construite), `nyc-mobility-mongodb:8.0` (tag de `mongo:8.0`), `redis:8.8` (image officielle), `nyc-mobility-api:dev` (future) ; conteneurs `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` (vérifiés les 2026-12-23 et 2026-12-25) et `nyc-mobility-api` (future).
- Stack de développement réalisée et stabilisée (`docker-compose.dev.yml`, `docker/hadoop/Dockerfile`, entrypoint) : réseau `nyc-mob-net`, volumes nommés `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log`, `mongo_data` montés et `redis_data` conservé non monté (Redis cache volatile), healthchecks en place (HDFS+YARN via JMX/REST, `mongosh ping`, `redis-cli ping`), `restart: unless-stopped`, limites mémoire 8g/2g/512m ; Hadoop pseudo-distribué mono-nœud (`hdfs://localhost:9000`, RF=1, block 128 MiB, YARN local, `hadoop-streaming-3.5.0.jar`), MongoDB 8.0.38, Redis 8.8 sans persistance AOF/RDB ; ports publiés sur loopback uniquement.
- **Vérifié le 2026-12-23 et validé par 10 tests réels le 2026-12-25** (Mission 001) : services `healthy`, HDFS/YARN opérationnels (job d'exemple Hadoop `wordcount` `SUCCEEDED`, test d'infrastructure), écriture/lecture MongoDB et Redis + expiration, communication inter-conteneurs, persistance HDFS/MongoDB après `down`/`up --force-recreate` sans `-v` (NameNode non reformaté), Redis volatile attendu, Redis arrêté sans impact infrastructure (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`).
- **Limite :** mono-nœud Docker = pas de tolérance aux pannes multi-nœuds ; données 2025 + lookup chargés et vérifiés dans HDFS le 2026-12-25 (Mission 004), étapes B–F non implémentées ; configurations démonstration/API à venir.
- Composants Hadoop réellement nécessaires : HDFS (NameNode/DataNode), YARN, MapReduce/Streaming ; pas de Hive/Spark/HBase.
- **Job pilote WordCount Java** : `nyc-mobility-wordcount.jar` (classe `org.nycmobility.WordCount`, API `org.apache.hadoop.mapreduce`, JDK 17) compilé depuis `poc/wordcount/` et soumis via `hadoop jar ... org.nycmobility.WordCount <input> <output>` sur un corpus texte HDFS ; **exécuté le 2026-12-25 (Mission 004, T019a)** : `application_1798188482141_0008` `SUCCEEDED`, sortie conforme. Preuve de fonctionnement Java/YARN/HDFS ; ne produit pas les agrégats analytiques.

### 3.2 HDFS

- Stocke les couches `raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`.
- Persistance Docker par volumes ; sauvegarde/reconstruction : `raw/` rejouable depuis TLC, couches dérivées reconstruisibles, volumes NameNode/DataNode à sauvegarder.
- Block size, réplication et nombre de nœuds **non figés** (D-04) avant inventaire des ressources et mesures. La configuration de l'image (`RF=1`, 128 MiB) est un point de départ de développement.

### 3.3 Hadoop MapReduce / Hadoop Streaming

- Si Hadoop Streaming est retenu, les entrées sont des lignes texte issues de la conversion Parquet ; le format d'échange est ouvert (D-13 ; Mission 002 : TSV recommandé parmi les formats mesurés). Si les jobs passent en Java MapReduce, l'Option A (lecture native Parquet validée par PoC Mission 002) supprime l'échange texte ; décision non tranchée.
- **Responsabilités analytiques retenues** (chacune testable indépendamment) :
  1. **Demande observée** : compteurs de pickups par `(hour_start, pickup_location_id)`.
  2. **Performance** : statistiques additives par `(hour_start, pickup_location_id)` (count, sommes durée/distance, compteurs vitesse valide et flags) ; moyennes dérivées après réduction ; vitesse calculée par trajet puis agrégée ; médiane non additive (D-07).
  3. **Flux OD** : compteurs par `(period_grain, period_start, origine, destination)`.
- **Orchestration non figée (D-03)** : l'analyse de `docs/13-processing-and-parquet-analysis.md` compare jobs indépendants, jobs chaînés, clés préfixées, map-only, combiner et skew. Distinguer fonction logique de mapping, classe mapper, tâche mapper, job, reducer logique et tâche reducer.
- Un job Hadoop Streaming classique a **un** mapper et **un** reducer configurés, mais peut lancer plusieurs tâches mapper et reducer ; le nombre de jobs/scripts ne découle pas d'un nombre imposé de « mappers logiques ».
- **WordCount Java** est un job pilote séparé (validation technique Java/YARN/HDFS), sans clé analytique ni sortie publiée dans MongoDB ; il ne tranche pas D-03.
- Réduction déterministe : sommes/comptages, pas de moyenne de moyennes, gestion division par zéro (`mean_speed_mph=null` si `speed_valid_count=0`), format numérique fixé ; attention à la non-associativité des flottants.

### 3.4 MongoDB

- Persistance analytique de service ; collections proposées : `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`.
- Index candidats validés par `explain` sur requêtes réelles (D-08).
- Publication idempotente par upsert et versionnée par `run_id`/`dataset_version` ; un nouveau versionnement n'écrase pas silencieusement une version publiée.
- Schémas et requêtes détaillés dans `06-data-schemas-and-api.md` et les contrats.

### 3.5 Redis (obligatoire en démonstration, via Docker)

- **Rôle :** Redis est exigé par le professeur pour la démonstration ; il doit être déployé dans la stack Docker et démontré (cache-aside, hit/miss, TTL, invalidation, fallback, benchmark).
- Pattern **cache-aside** sur les endpoints analytiques répétés et coûteux ; jamais source de vérité ; non requis pour la disponibilité des données ni pour toutes les requêtes.
- Clés versionnées par `dataset_version` et paramètres normalisés ; TTL configurable et politique d'invalidation à définir (D-10).
- Fallback MongoDB si Redis indisponible ; Redis ne doit pas faire échouer la requête.
- Mesure obligatoire : hit/miss, latence cache vs MongoDB, taux d'erreur sur workload répétable ; résultats réels rapportés même s'ils sont modestes.
- **Image :** aucune image Redis locale au 2026-12-15 ; tirer l'image officielle dans le cadre du compose Docker puis exécuter les tests réels (V-08).

### 3.6 API / Dashboard

- L'API valide et borne les filtres, réalise les agrégations légères (à partir des sommes/comptages) et lit Redis puis MongoDB.
- Le dashboard consomme l'API et n'accède pas directement aux bases.
- Pages cibles : Overview, Demand Intelligence, Operational Performance, Forecast & Decision Support.
- **Framework API et dashboard : ouvert (D-09).** Ne pas imposer de framework de dashboard : l'utilisateur souhaite apprendre le développement frontend.
- Les réponses portent les métadonnées de provenance (`dataset_version`, `run_id`, `timezone`, `data_period`, `cached`, `warnings`), la pagination et une gestion d'erreur structurée.

## 4. Flux de données

```text
TLC Parquet + Zone Lookup (locaux, non versionnés)
        │  ingestion
        ▼
   HDFS raw/ + reference/ (immuables, volumes Docker ; 12 fichiers 2025)
        │  profilage / harmonisation / qualité
        ├──────────────► HDFS quarantine/ (rejets + motifs + provenance)
        ▼
   HDFS staging/ (harmonisé) → clean/ (valide + flags + features)
        │
        ├─ Option B (Streaming, D-13) : conversion explicite Parquet → échange texte
        │                               → HDFS features/exchange/
        │                               → Hadoop Streaming Python (D-03)
        │
        ├─ Option A (Java, D-03) : lecture directe Parquet (PoC validé 2026-12-25)
        │                          → Hadoop MapReduce Java
        │
        │  (les deux options : clé (heure, zone) demande+performance ; clé OD séparée ;
        │   en parallèle job pilote WordCount Java sur corpus texte HDFS,
        │   validation Java/YARN/HDFS uniquement)
        ▼
   HDFS aggregates/ + runs/{run_id}/manifest
        │
        ├──────────────► MongoDB collections analytiques (upsert versionné)
        │                       │
        │                       ▼
        │                   API backend ◄──► Redis (cache-aside, démo Docker)
        │                       │
        │                       ▼
        │                   Dashboard web
        │
        └──────────────► Séries horaires → baseline → modèle candidat → MongoDB forecast
```

**Frontière orchestration/exécution (Mission 003) :** Python orchestre, soumet et surveille les jobs, lit/valide HDFS et publie ; YARN/Hadoop exécute les agrégats ; le dashboard ne consomme que l'API et ne déclenche jamais MapReduce. Détails : `docs/14` §4.D–4.F.

## 5. Observabilité et reproductibilité

Chaque exécution enregistre dans `runs/{run_id}/manifest.json` et/ou `pipeline_runs` :
- `run_id`, `dataset_version`, `schema_version`, version du code / commit ;
- fichiers source et période ;
- paramètres de qualité et hash de configuration ;
- lignes lues / harmonisées / valides / flaggées / rejetées par fichier et total, lignes d'échange ;
- temps par étape et ressources si disponibles ;
- sorties produites (chemins HDFS, comptages, collections MongoDB) ;
- statut et erreurs.

## 6. Sécurité

- Projet pédagogique local : pas de données personnelles directes attendues dans le périmètre analytique, mais respecter les conditions de réutilisation de la source.
- Ne pas exposer MongoDB/Redis publiquement ; ports UI Hadoop liés à loopback en développement ; utiliser variables d'environnement et secrets hors Git (`.env` ignoré).
- Valider et borner tous les filtres API (dates, zones, pagination).
- Les logs ne doivent pas contenir de secrets ni de données sensibles.

## 7. Alternatives et décisions non figées

| Sujet | Candidats | Décision / statut |
|---|---|---|
| Environnement | Docker (retenu) ; cluster école ; local natif | **D-02 : Docker** — stack de développement stabilisée et validée le 2026-12-25 ; dimensionnement D-04 et démonstration à venir |
| Architecture Hadoop | jobs indépendants, chaînés, composite à clés préfixées, map-only ; Java MapReduce natif (Option A) vs Streaming Python + conversion (Option B) | D-03 ouvert ; Mission 002 : PoC Option A validé sur YARN, Option B mesurée sur 100 000 lignes ; Mission 003 : architecture complète `docs/14`, recommandation Option A si Java accepté sinon Option B/TSV, validation humaine requise |
| Préparation/qualité | Java MapReduce HDFS vs Python/PyArrow par lots (fichier/row group/lot) | D-03 non tranchée ; recommandation `docs/14` : Python/PyArrow par lots pour B (séparé de C) ; **socle B Python/PyArrow implémenté (Mission 005, 2026-12-28) sans règles de production ni écriture HDFS dérivée** |
| Format d'échange Streaming (si Option B) | JSON Lines, TSV, hybride ; ou aucun échange si Option A | D-13 ouvert ; benchmark Mission 002 partiel (TSV recommandé si Streaming) |
| Block size / replication | 64/128/256 MiB, RF 1 (dev)/2/3 | D-04 ouvert après inventaire |
| Persistance analytique | MongoDB agrégats vs lignes brutes | ADR-006 proposé (agrégats) |
| Cache | Redis cache-aside ciblé (déployé via Docker, cache volatile) | **Décidé** : Redis obligatoire en démonstration (ADR-007 Accepted pour le principe) ; fallback applicatif, TTL/invalidation/benchmark ouverts (D-10) |
| API / UI | FastAPI/Flask, React/Vue/Svelte/Streamlit/etc. | D-09 ouvert (apprentissage frontend) |
| Prévision | baseline puis modèle candidat | ADR-008 proposé, D-11 ouvert |

Sont réalisés et validés : le déploiement Docker de développement et ses tests d'infrastructure (Mission 001, 2026-12-25), le PoC de lecture Parquet map-only (Mission 002, 2026-12-25, non analytique), l'ingestion HDFS des 12 fichiers 2025 + lookup et le job pilote WordCount Java (Mission 004, 2026-12-25), le socle B de préparation/qualité par lots sans règles de production (Mission 005, 2026-12-28 : 18 tests unitaires, échantillon HDFS borné 100 000 lignes, répertoires HDFS dérivés créés et vides) ; la Mission 003 est une étude/conception (`docs/14`) sans implémentation. Les règles qualité de production, l'écriture HDFS dérivée, les features/`trip_id`/manifeste de préparation, les agrégats C, l'API/dashboard, le repli applicatif Redis, la publication MongoDB et le dimensionnement D-04 ne sont pas encore implémentés ou validés. Les autres options restent ouvertes.
