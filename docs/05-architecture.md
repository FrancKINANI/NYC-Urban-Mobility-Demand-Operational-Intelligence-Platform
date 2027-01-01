# Architecture cible

**Statut :** architecture cible **décidée D-01 à D-16 et clôturée techniquement (Mission 010, 2026-12-30)** ; périmètre **Yellow Taxi 2025 uniquement** (D-01/D-16), environnement **Docker Compose** pour le développement/exécution locale (D-02), jobs **Java MapReduce natif avec lecture directe Parquet** (D-03/D-13 : Job A Demande+Performance, Job B OD ; nombre de mappers/reducers non figé). Sont implémentés et exécutés : l'infrastructure Docker de développement (Mission 001, 10 tests réels le 2026-12-25), le **PoC de lecture Parquet map-only** (Mission 002, 2026-12-25 : Option A Java native validée sur YARN/Hadoop 3.5.0), **l'ingestion HDFS des 12 fichiers 2025 + lookup** et le **job pilote WordCount Java** (Mission 004, 2026-12-25), le **socle B de préparation/qualité par lots sans règles de production** (Mission 005, 2026-12-28 : `src/quality/`, harmonisation variante C 25 colonnes, profilage, réconciliation mécanique, 18 tests unitaires, 5 répertoires HDFS dérivés créés et vides) et le **Lab B permanent en double profil HDFS** (Mission 008, validé le 2026-12-28 ; rendu permanent en Mission 008-B le 2026-12-29 : profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB/RF=2 par surcharge explicite par fichier ; référence `docs/15-lab-b-reference-and-experimentation.md`). **Mission 009 (2026-12-29) : implémentés et exécutés sur les 48 722 602 lignes 2025** — préparation B de production (staging/clean/quarantine, règles D-05/D-06/D-14, manifeste), jobs C Job A/Job B Java MapReduce natif Parquet (réconciliation `sum=48 720 153`) et publication MongoDB validée/idempotente (`nyc_mobility`). **Mission 011 (2026-12-30)** : **API FastAPI lecture seule implémentée et testée** (`src/api/`, `src/core/`, `src/repositories/`, `src/services/`, `src/schemas/` ; 7 endpoints GET, validation/bornage, D-12, erreurs structurées 400/404/405/503, CORS restreint ; `forecast` non implémenté → 404) et **`explain("executionStats")` revalidé sur 9 requêtes API réelles** (`reports/evidence/mission011_mongodb_explain.json`). **Mission 012 (2026-12-31)** : **cache-aside Redis D-10 implémenté et testé** (`src/cache/`, orchestration `AnalyticsService`, clés `dataset_version`+`run_id` normalisées, TTL 300 s, fallback MongoDB, entrée corrompue récupérée, métriques/logs, `/health` `redis: ok|unavailable`) et **benchmark réel exécuté** avec l'API et MongoDB (`reports/evidence/mission012-redis-benchmark.json`, rapport `docs/reviews/mission012-redis-cache-report.md`). **Missions 013–014 (2026-12-31)** : dashboard React/TypeScript/Recharts (5 vues : Overview, Demand Intelligence, Operational Performance, OD Flows, Forecast) et prévision horaire 24 h par zone D-11 implémentés et testés (séries T060, baselines t-24 h / t-168 h, modèle `seasonal_blend_v1` sélectionné sur validation, évaluation chronologique sans fuite, publication MongoDB `forecast_hourly_zone` 6 288 documents, endpoint `/api/v1/analytics/forecast` caché Redis, vue Forecast avec mention obligatoire 2025 ≠ 2026) ; rapports `docs/reviews/mission013-dashboard-foundation-report.md` et `docs/reviews/mission014-forecasting-report.md`. **Mission 014.1 (2026-12-31 → 2027-01-01)** : tests E2E déterministes 30/30 intégrés au job CI `e2e` (run GitHub `53087975299` vert) et benchmark concurrent 2 100 requêtes exécuté ; **restent hors périmètre** l'orchestration YARN/WebHDFS (R-031 `DEFERRED`), les tests HDFS opt-in hors CI (R-012) et la restauration de volumes HDFS (R-015b `OPEN`, Mission 014.2). **Une décision approuvée n'est pas une fonctionnalité implémentée** ; chaque limite restante est tracée dans le registre `docs/reviews/technical-debt-and-reservations-register.md` (Mission 014.2 : 20 `CLOSED`, 10 `ACCEPTED`, 5 `DEFERRED`, 2 `OPEN`). Architecture A–F de référence : [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md).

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

> **Architecture détaillée (Mission 003) :** le découpage complet du pipeline en étapes A (ingestion HDFS), B (préparation/qualité par lots Python/PyArrow), C (jobs Hadoop MapReduce/Streaming), D (rôle Python : orchestration, HDFS, validation, prévision), E (publication HDFS → MongoDB) et F (flux API/Redis/dashboard), avec comparaison des options Java/YARN vs Python/PyArrow, dimensionnement, gestion des erreurs et recommandations, est dans [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md). Cette vue reste la synthèse de référence ; la Mission 003 n'a implémenté aucun composant, et les décisions sont désormais closes par la Mission 008-A (2026-12-29).

1. Ingestion des fichiers TLC Parquet + Taxi Zone Lookup dans HDFS `raw/` / `reference/` (étape A ; contrôles d'intégrité et manifeste, originaux immuables).
2. Profilage, harmonisation des schémas et validation qualité par lots **Python/PyArrow** (séparation B/C retenue, D-03/D-13 ; socle implémenté Mission 005, règles de production D-05/D-06/D-14 implémentées et exécutées Mission 009) → `staging/`, `clean/`, `quarantine/` ; seules les lignes valides alimentent les agrégats.
3. **Lecture directe Parquet par Java MapReduce natif** (Option A retenue, D-03/D-13 : `ParquetInputFormat`/`parquet-hadoop 1.15.2`, validée par PoC sur YARN/Hadoop 3.5.0, sans échange texte ; conversion Streaming hors MVP).
4. Job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) sur un corpus texte HDFS : valide la chaîne Java/YARN/HDFS ; sans rôle analytique.
5. Traitements **Hadoop MapReduce Java natif** (D-03/D-13) : **Job A Demande+Performance** sur clé `(hour_start, pickup_location_id)` et **Job B OD** sur clé `(period_grain, period_start, origin, destination)` avec `period_grain=day` (D-07) ; 12 maps / 2 reduces mesurés en Mission 009 (aucun nombre figé a priori). Détails : `docs/14` §4.C. **D-03/D-13 closes définitivement (Mission 010)** ; aucune validation externe requise.
6. Publication des agrégats vers MongoDB (upsert idempotent, versionné) par Python après validation des sorties HDFS ; un run non `SUCCEEDED` n'est pas activé (`docs/14` §4.E et §9).
7. API backend **FastAPI** (D-09) : validation des paramètres, agrégations légères, lecture MongoDB et cache Redis cache-aside (D-10 : TTL initial 300 s, clé avec run actif, fallback MongoDB).
8. Dashboard web **React/TypeScript + Recharts** (D-09, Streamlit exclu) : consommation exclusive de l'API.
9. Prévision horaire des pickups par zone à 24 h (D-11) : construction/inspection des séries, baselines naïve (t-24 h) et saisonnière (t-168 h), split chronologique sans fuite, modèle complexe seulement si justifié, publication dans MongoDB.

Diagrammes :

- Architecture logique : [SVG](../diagrams/architecture.svg)
- Flux de données : [SVG](../diagrams/dataflow.svg)
- Traitement Hadoop (Java MapReduce natif, D-03) : [SVG](../diagrams/hadoop-processing.svg)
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
- **Limite :** mono-nœud Docker = pas de tolérance aux pannes multi-nœuds ; données 2025 + lookup chargés et vérifiés dans HDFS le 2026-12-25 (Mission 004) ; étapes B/C/D/E de production implémentées et exécutées sur 2025 par la Mission 009 (2026-12-29, publication MongoDB idempotente, `explain` représentatif IXSCAN) ; API FastAPI lecture seule implémentée et testée (Mission 011) ; cache-aside Redis avec fallback et benchmark réel implémentés/testés (Mission 012) ; dashboard (Mission 013) et prévision D-11/collection `forecast_hourly_zone` (Mission 014) sont implémentés et testés ; configuration de démonstration et tests E2E complets restent à finaliser.
- Composants Hadoop réellement nécessaires : HDFS (NameNode/DataNode), YARN, MapReduce/Streaming ; pas de Hive/Spark/HBase.
- **Job pilote WordCount Java** : `nyc-mobility-wordcount.jar` (classe `org.nycmobility.WordCount`, API `org.apache.hadoop.mapreduce`, JDK 17) compilé depuis `poc/wordcount/` et soumis via `hadoop jar ... org.nycmobility.WordCount <input> <output>` sur un corpus texte HDFS ; **exécuté le 2026-12-25 (Mission 004, T019a)** : `application_1798188482141_0008` `SUCCEEDED`, sortie conforme. Preuve de fonctionnement Java/YARN/HDFS ; ne produit pas les agrégats analytiques.

### 3.2 HDFS

- Stocke les couches `raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`.
- Persistance Docker par volumes ; sauvegarde/reconstruction : `raw/` rejouable depuis TLC, couches dérivées reconstruisibles, volumes NameNode/DataNode à sauvegarder.
- **D-04 (2026-12-29)** : deux configurations explicites — métier/dev : blocksize **128 MiB**, RF adapté à l'environnement (politique RF documentée) ; Lab B : blocksize **1 MiB** pour petit corpus synthétique. Le block size, les input splits et le nombre de reducers sont des notions distinctes ; mono-hôte = pas de tolérance aux pannes physiques. Mesurer les couches dérivées complètes avant de conclure sur la capacité.

### 3.3 Hadoop MapReduce Java natif

- **D-03/D-13 (2026-12-29)** : Option A retenue — Java MapReduce natif lisant directement les Parquet valides de `clean/` via `ParquetInputFormat` (projection des colonnes utiles), sans conversion systématique des 48,7 M de lignes en texte. Hadoop Streaming n'est pas retenu pour le MVP ; une contrainte externe future incompatible ferait l'objet d'une nouvelle décision documentée (D-03/D-13 closes définitivement, Mission 010).
- **Responsabilités analytiques et jobs retenus** (chacun testable indépendamment) :
  1. **Job A — Demande observée + Performance**, clé `(hour_start, pickup_location_id)` : compteurs de pickups ; statistiques additives (trip_count, sommes durée/distance, compteurs vitesse valide et flags) ; moyennes dérivées après réduction (`sum/count`, jamais moyenne de moyennes) ; vitesse calculée par trajet puis agrégée.
  2. **Job B — Flux OD**, clé `(period_grain, period_start, pickup_location_id, dropoff_location_id)` avec `period_grain=day` (D-07).
- **Médiane** : `median_duration_min = null` dans le MVP (D-07) ; aucune approximation silencieuse.
- **Aucun nombre de mappers/reducers figé** : le dimensionnement découle des splits/configuation YARN et de mesures ; distinguer fonction logique de mapping, classe mapper, tâche mapper, job, reducer logique et tâche reducer.
- **WordCount Java** est un job pilote séparé (validation technique Java/YARN/HDFS), sans clé analytique ni sortie publiée dans MongoDB.
- Réduction déterministe : sommes/comptages, gestion division par zéro (`mean_speed_mph=null` si `speed_valid_count=0`), format numérique fixé ; attention à la non-associativité des flottants.

### 3.4 MongoDB

- Persistance analytique de service ; **collections retenues (D-08)** : `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`.
- Clés logiques et index alignés sur les contrats et le versionnement existants, sans inventer de champs ; index ciblés créés par la Mission 009 et validés par `explain("executionStats")` sur 8 requêtes représentatives (toutes IXSCAN) ; revalidation faite en Mission 011 sur 9 requêtes API réelles (`reports/evidence/mission011_mongodb_explain.json`, D-08) ; collection `forecast_hourly_zone` créée et publiée en Mission 014 (6 288 documents, 3 index, `explain` IXSCAN, preuve `reports/evidence/mission014/mongodb-forecast-verification.json`).
- Publication idempotente par upsert et versionnée par `run_id`/`dataset_version` ; un nouveau versionnement n'écrase pas silencieusement une version publiée.
- Schémas et requêtes détaillés dans `06-data-schemas-and-api.md` et les contrats.

### 3.5 Redis (obligatoire en démonstration, via Docker)

- **Rôle :** Redis est exigé par le professeur pour la démonstration ; déployé dans la stack Docker (`redis:8.8`, volatile) et **démontré en Mission 012** (cache-aside, hit/miss, TTL 300 s, clés versionnées, fallback, entrée corrompue, benchmark réel).
- Pattern **cache-aside** sur les 5 endpoints analytiques (`overview`, `demand`, `performance`, `od-flows`, `forecast` depuis la Mission 014) ; jamais source de vérité ; non requis pour la disponibilité des données ni pour toutes les requêtes (`/health`, `/meta/runs`, `/zones` non cachés).
- **D-10 (2026-12-29)** : clés versionnées par `dataset_version`, **`run_id` actif**, `endpoint` et paramètres normalisés (`{NYC_REDIS_KEY_PREFIX}:{dataset_version}:{run_id}:{endpoint}:{paramètres}`, défaut `nyc-mob`) ; **TTL initial 300 s** configurable ; un nouveau run actif produit de nouvelles clés.
- Fallback MongoDB si Redis indisponible (`cached=false`, aucune erreur exposée, aucune écriture après échec GET) ; Redis ne doit pas faire échouer la requête.
- **Implémentation** : `src/cache/keys.py`, `src/cache/redis_cache.py`, orchestration `AnalyticsService._cache_or_compute`, `lifespan` FastAPI ; métriques `CacheMetrics` en mémoire et logs structurés sans secrets (aucun endpoint d'administration) ; cache désactivable via `NYC_REDIS_URL=""`.
- **Mesure réelle (Mission 012)** : benchmark 5 catégories × 4 modes (`no_cache`, `miss`, `hits`, `fallback`), 30 répétitions, gains médians hits vs no_cache de −21,4 % à −95,1 % selon l'endpoint ; coût résiduel des lectures MongoDB `pipeline_runs`/`zones` avant cache documenté ; preuve `reports/evidence/mission012-redis-benchmark.json` (V-08 satisfait).

### 3.6 API / Dashboard

- L'API valide et borne les filtres, réalise les agrégations légères (à partir des sommes/comptages), lit Redis puis MongoDB (fallback MongoDB si Redis indisponible, `meta.cached` dynamique).
- **État Mission 014.1 (2026-12-31 ; images Hadoop durcies le 2027-01-01)** : API FastAPI **implémentée en lecture seule** (`src/api/`, guide `src/api/README.md`) avec cache-aside Redis (`src/cache/`), sans écriture ni endpoint admin/Hadoop ; **8 endpoints GET** dont `forecast` (`from`, `to`, `zone_id`, `model_version` optionnels, résolution de la dernière version publiée, 404 `FORECAST_NOT_FOUND`, avertissements `FORECAST_HISTORICAL_WARNING` + `OBSERVED_DEMAND_WARNING`, cache Redis). Tests : 159 tests unitaires Python (dont 28 forecasting/API forecast + 2 rolling-origin), 22 tests d'intégration MongoDB/API/Redis/forecast opt-in (dont 12 MongoDB/API, 6 Redis réel, 4 forecast), 45 tests frontend, E2E 30/30 local sur fixture isolée ; benchmarks réels versionnés (Mission 012 séquentiel + Mission 014.1 concurrent 2 100 requêtes) ; scénarios de fiabilité 6/6. `/health` renvoie `redis: "ok"|"unavailable"`. Verdict Mission 014.1 : **GO WITH RESERVATIONS** (`docs/reviews/mission014-1-final-report.md`).
- Le dashboard consomme l'API et n'accède pas directement aux bases.
- **Dashboard (Mission 013–014)** : React/TypeScript/Recharts dans `frontend/`, 5 vues routées (`React.lazy` + `Suspense`) : Overview, Demand Intelligence, Operational Performance, OD Flows, Forecast ; consommation API uniquement, aucun accès direct MongoDB/Redis.
- **Frameworks retenus (D-09, 2026-12-29)** : API **FastAPI**, dashboard **React/TypeScript + Recharts** ; **Streamlit exclu**.
- **Sécurité locale (D-15)** : MVP sans authentification, API/frontend liés à `127.0.0.1`, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop ou de commandes admin.
- Les réponses portent les métadonnées de provenance (`dataset_version`, `run_id`, `timezone`, `data_period`, `cached`, `warnings`), la pagination et une gestion d'erreur structurée.

## 4. Flux de données

```text
TLC Parquet + Zone Lookup (locaux, non versionnés)
        │  ingestion
        ▼
   HDFS raw/ + reference/ (immuables, volumes Docker ; 12 fichiers 2025)
        │  profilage / harmonisation / qualité (D-05/D-06/D-14)
        ├──────────────► HDFS quarantine/ (rejets minimaux + motifs + provenance)
        ▼
   HDFS staging/ (harmonisé) → clean/ (valide + flags + features)
        │
        ▼  Java MapReduce natif, lecture directe Parquet (D-03/D-13, Option A)
   Job A Demande+Performance (hour_start, pickup_location_id)
   Job B OD (day, period_start, origin, destination)
        │
        ▼
   HDFS aggregates/ + runs/{run_id}/manifest
        │
        ├──────────────► MongoDB collections analytiques (upsert versionné, D-08)
        │                       │
        │                       ▼
        │                   API FastAPI ◄──► Redis (cache-aside, D-10)
        │                       │
        │                       ▼
        │                   Dashboard React/TS/Recharts (D-09)
        │
        └──────────────► Séries horaires → baselines naïve/saisonnière → modèle justifié → MongoDB forecast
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

- **D-15 (2026-12-29)** : MVP local **sans authentification** ; API et frontend liés à **`127.0.0.1`** ; MongoDB/Redis non exposés ; secrets hors Git (`.env` ignoré) ; **CORS limité** ; **aucun endpoint navigateur de lancement arbitraire de jobs Hadoop ou de commandes admin** ; revoir cette politique avant tout déploiement partagé/public.
- Projet pédagogique local : pas de données personnelles directes attendues dans le périmètre analytique, mais respecter les conditions de réutilisation de la source.
- Ports UI Hadoop liés à loopback en développement ; variables d'environnement et secrets hors Git.
- Valider et borner tous les filtres API (dates, zones, pagination).
- Les logs ne doivent pas contenir de secrets ni de données sensibles.

## 7. Alternatives et décisions non figées

| Sujet | Candidats | Décision / statut |
|---|---|---|
| Environnement | Docker Compose (retenu) ; cluster école ; local natif | **D-02 : Docker Compose** — stack de développement validée le 2026-12-25 ; **Lab B permanent validé en double profil HDFS** (Mission 008-B, 2026-12-29 : 1 master + 2 workers, hôte physique unique, RF=2 logique ; `docs/15`) ; démonstration et mesures D-04 à venir |
| Architecture Hadoop | Java MapReduce natif Parquet (Option A) vs Streaming Python + conversion (Option B) | **D-03/D-13 (closes définitivement, Mission 010) : Option A Java MapReduce natif**, Job A Demande+Performance, Job B OD, lecture directe Parquet, 12 maps / 2 reduces mesurés (Mission 009) ; aucune condition académique externe |
| Préparation/qualité | Java MapReduce HDFS vs Python/PyArrow par lots (fichier/row group/lot) | **B/C séparés retenus** : Python/PyArrow par lots pour B (D-03/D-13) ; **socle B (Mission 005) et règles de production D-05/D-06/D-14 implémentés et exécutés (Mission 009)** |
| Format d'échange Streaming | SANS objet MVP : lecture directe Parquet | **D-13 : pas de conversion systématique** ; JSONL possible pour agrégats intermédiaires si contrats existants ; benchmark Streaming conservé comme étude historique |
| Block size / replication | Métier/dev 128 MiB + RF selon environnement (RF=1 stack dev mono-nœud ; RF=2 Lab B) ; profil B expérimental 1 MiB sur corpus synthétique ciblé | **D-04 (2026-12-29)** : deux configurations explicites ; **Lab B permanent : profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB par surcharge explicite par fichier/RF=2** (politique RF et méthodologie : `docs/15`, Mission 008-B) ; block size ≠ splits ≠ reducers ; pas de tolérance aux pannes physiques sur un seul hôte |
| Persistance analytique | MongoDB agrégats vs lignes brutes | **D-07/D-08** : agrégats, 6 collections, clés/index alignés contrats, index ciblés puis `explain("executionStats")` ; ADR-006 Accepted |
| Cache | Redis cache-aside ciblé (déployé via Docker, cache volatile) | **D-10 (2026-12-29)** : cache-aside, TTL initial 300 s, clés avec `run_id` actif, fallback MongoDB, Redis non critique ; **implémenté, testé et benchmarké en Mission 012 (2026-12-31)** (`src/cache/`, 21 tests unitaires + 6 intégrations Redis réelles, `reports/evidence/mission012-redis-benchmark.json`) ; ADR-007 Accepted |
| API / UI | FastAPI + React/TypeScript + Recharts | **D-09 (2026-12-29)** : retenu ; Streamlit exclu ; API FastAPI lecture seule implémentée/testée (Mission 011) avec cache Redis (Mission 012), dashboard 5 vues implémenté/testé (Missions 013–014) |
| Prévision | Baseline naïve (t-24 h) + baseline saisonnière (t-168 h) puis modèle justifié | **D-11 (2026-12-29)** : prévision horaire par zone à 24 h, évaluation chronologique sans fuite ; **implémentée et publiée en Mission 014** : `seasonal_blend_v1` (`seasonal_profile_blend`), validation MAE 7,926 vs 9,837 (baseline t-168 h), test 11,022 vs 12,987, 6 288 prévisions 2025 rétrospectives (aucune prévision 2026) ; ADR-008 Accepted |

Sont réalisés et validés : le déploiement Docker de développement et ses tests d'infrastructure (Mission 001, 2026-12-25), le PoC de lecture Parquet map-only (Mission 002, 2026-12-25, non analytique), l'ingestion HDFS des 12 fichiers 2025 + lookup et le job pilote WordCount Java (Mission 004, 2026-12-25), le socle B de préparation/qualité par lots sans règles de production (Mission 005, 2026-12-28), le **Lab B permanent double profil HDFS** (Mission 008-B, 2026-12-29 : profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB/RF=2 par surcharge explicite par fichier ; validations HDFS/YARN/WordCount/redémarrage/persistance, `docs/15`) ; la Mission 003 est une étude/conception (`docs/14`) sans implémentation. **Mission 009 (2026-12-29)** : préparation B de production, agrégats C (Job A/Job B Java Parquet) et publication MongoDB implémentés et exécutés sur 2025 ; mesures des couches dérivées réalisées (staging 1,06 GB, clean 1,51 GB, quarantine 2,17 MB, agrégats 1,86 GB). Le dashboard 5 vues et la prévision horaire 24 h (Missions 013–014) sont implémentés et testés ; l'API FastAPI lecture seule, le cache-aside Redis avec repli applicatif et benchmark réel (Mission 012), la réexécution idempotente de la publication et `explain` (8 requêtes représentatives Mission 009 + 9 requêtes API réelles Mission 011 + 3 requêtes forecast Mission 014, IXSCAN) sont validés. Restent : tests E2E complets en CI, mesure sous charge concurrente, orchestration YARN/WebHDFS.
