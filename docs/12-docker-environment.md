# Environnement d'exécution Docker — inventaire, architecture, exploitation et vérification

**Date :** 2026-12-15 (révisé le 2026-12-22 : convention de nommage projet, périmètre 2025, job pilote WordCount Java ; révisé le 2026-12-23 : première mise en service de la stack ; révisé le 2026-12-25 : audit, stabilisation et validation Mission 001 ; révisé le 2026-12-25 : PoC de lecture Parquet Mission 002 ; révisé le 2026-12-25 : renvoi architecture pipeline Mission 003 ; révisé le 2026-12-29 : décisions D-01 à D-16 closes, Mission 008-A ; révisé le 2026-12-29 : Mission 008-B — Lab B permanent et double profil HDFS 128 MiB/1 MiB ; révisé le 2026-12-30 : Mission 010 — audit global, clôture technique définitive D-03/D-13, état pipeline A–E exécuté sur 2025 ; révisé le 2026-12-30 : correctif runtime `snappy-java 1.1.10.9`, images Hadoop reconstruites ; révisé le 2027-01-01 : durcissement OS/jars des images Hadoop et scans Trivy avant/après ; révisé le 2027-01-01 : Mission 014.2 — réconciliation documentaire Docker, distinction R-015a/R-015b)
**Décision :** D-02 est **retenue : Docker Compose** pour le développement et l'exécution locale ; D-04 distingue la configuration métier/dev (128 MiB, RF selon environnement) du **Lab B permanent** (double profil : **A métier par défaut 128 MiB, RF=2** ; **B expérimental 1 MiB par surcharge explicite par fichier, RF=2**, corpus synthétique ciblé) — référence complète [`15-lab-b-reference-and-experimentation.md`](15-lab-b-reference-and-experimentation.md).
**Statut :** stack Docker de développement **auditée, stabilisée et validée le 2026-12-25** par 10 tests réels (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`). Preuves : `reports/evidence/mission001_docker_2026-12-25.txt` ; diagnostic initial et rapport : `docs/reviews/audit-infrastructure-docker-2026-12-25.md`. Mission 002 (2026-12-25) : un job Java map-only de lecture Parquet (`poc/parquet-hadoop/`) a été compilé hors conteneur et exécuté avec succès sur YARN (fixture 120 lignes + échantillon réel limité 100 000 lignes ; rapport `docs/reviews/parquet-hadoop-ingestion-study.md`, preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt`). Mission 004 (2026-12-25) : 12 fichiers Parquet 2025 + Taxi Zone Lookup ingérés et vérifiés dans HDFS (`/data/nyc_mobility/raw/`, `reference/`, `runs/`) et job pilote WordCount Java T019a exécuté sur YARN/HDFS (`SUCCEEDED`) ; rapport `docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`. Limites : cluster **pseudo-distribué mono-conteneur** (RF=1, pas de tolérance aux pannes multi-nœuds) ; Redis est un cache **volatile** (aucune persistance AOF/RDB). **Mission 009 (2026-12-29)** : préparation B de production, Job A/Job B Java MapReduce natifs Parquet et publication MongoDB exécutés sur le **Lab B** (voir `docs/15` et `docs/reviews/mission009-production-pipeline-report.md`) ; la stack de développement décrite dans ce document (HDFS/YARN 8 Go, 4096 Mo/2 vCores, 1 DataNode ; MongoDB 2 Go ; Redis 512 Mo volatile) reste inchangée. **Implémentés depuis (hors images Docker, lancés localement en loopback)** : API FastAPI lecture seule (Mission 011), cache applicatif Redis avec fallback et benchmark réel (Mission 012), dashboard React/TypeScript/Recharts 5 vues (Missions 013–014) et prévision horaire 24 h par zone D-11 avec publication `forecast_hourly_zone`, endpoint `/api/v1/analytics/forecast` et vue Forecast (Mission 014). **Aucune image API/frontend dédiée ni service Compose correspondant n'est fourni** : l'API et le dashboard sont lancés hors Docker via `.venv`/`uvicorn` et Vite (R-036 `DEFERRED`) ; la migration Kiri reste à venir (`docs/17`).
**Décisions humaines du 2026-12-25 :** Redis sans persistance **approuvé** ; garde `ALLOW_NAMENODE_FORMAT=1` **approuvée** ; override systemd `TimeoutStopSec>=60s` **à examiner** (analyse en lecture seule §3.8, **non appliqué**).

## 1. Convention de nommage et inventaire des bases locales

**Convention projet :** les images et conteneurs du projet utilisent le préfixe `nyc-mobility-` :
- images : `nyc-mobility-hadoop:3.5.0` (construite depuis `docker/hadoop/Dockerfile` sur la base locale `apache/hadoop:3.5.0`), `nyc-mobility-mongodb:8.0` (tag de `mongo:8.0`), `nyc-mobility-api:dev` (image **non fournie** ; l'application API est implémentée et lancée hors Docker) ; Redis utilise l'image officielle locale `redis:8.8` ;
- conteneurs / services : `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api` (conteneur **non fourni** ; l'API tourne en processus local `uvicorn` sur `127.0.0.1`).

**Important :** les images/conteneurs TP (`tp-hadoop:3.5.0`, `tp04-mongodb:8.0`, `tp05-redis`) ont été supprimés le 2026-12-23. L'image `nyc-mobility-hadoop:3.5.0` a été reconstruite le 2026-12-24/25 pour embarquer l'entrypoint stabilisé (arrêt propre sur SIGTERM, garde de non-formatage du NameNode).

Inventaire obtenu avec `docker images` (Docker CLI/daemon 29.10.1, Compose 5.8.1) et `docker image inspect` ; état au 2026-12-25.

| Rôle projet | Image / tag projet | Base inspectée ou état local | Informations réellement observées |
|---|---|---|---|
| Hadoop / HDFS / YARN | `nyc-mobility-hadoop:3.5.0` (construite, ~2,2 GB ; ID `64cb6a339a29…` après durcissement du 2027-01-01 ; image Lab B `nyc-mobility-hadoop-lab:3.5.0` ID `afe1e5f64f15…`) | Base Apache Hadoop 3.5.0 (JDK 17 `jdk17-u2404`, 2,18 GB) durcie | Configuration pseudo-distribuée : `fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=134217728` (128 MiB), `mapreduce.framework.name=yarn`, YARN local (4096 Mo, 2 vCores), `hadoop-streaming-3.5.0.jar`, `hadoop-mapreduce-examples-3.5.0.jar` et JDK 17 présents. Entrypoint : démarre `sshd`, **refuse de formater automatiquement** un NameNode absent (`ALLOW_NAMENODE_FORMAT=1` requis explicitement pour une installation neuve), puis lance `start-dfs.sh` et `start-yarn.sh` si `AUTO_START_HADOOP=1` ; piège SIGTERM/SIGINT pour arrêter YARN et HDFS proprement. Ports publiés sur loopback : 9870, 9864, 8088, 8042. Images reconstruites le 2026-12-30 avec `snappy-java 1.1.10.9`, puis le 2027-01-01 avec `apt-get -y upgrade`, remplacement de 63 jars vulnérables (SHA-256 vérifié, dont `commons-configuration2 2.15.1` / `commons-io 2.22.0` / `commons-lang3 3.20.0` / `commons-text 1.15.0` après correctif ABI), reconstruction du WAR YARN et retrait de composants optionnels non utilisés ; scans Trivy avant/après dans `reports/evidence/mission014-1/security-trivy-hardening.txt`. Données : `/home/ubuntu/.data/hadoop/{tmp,namenode,datanode,yarn/local,yarn/log,logs,pids}`. |
| Référence amont Hadoop | — | `apache/hadoop:3.5.0` présente | Image amont Apache Hadoop 3.5.0 (même base JDK 17, 2,18 GB), point de départ du Dockerfile projet. |
| MongoDB | `nyc-mobility-mongodb:8.0` (tag de `mongo:8.0`) | Base officielle MongoDB 8.0.38 présente (`mongo:8.0`) | MongoDB 8.0.38, `/data/db`, port 27017 publié sur loopback ; cache WiredTiger plafonné à 1 Go (`--wiredTigerCacheSizeGB 1`), conteneur limité à 2 Go. |
| Redis | `redis:8.8` (image officielle locale) | Présente (`redis:8.8`, Redis 8.8.6) | **Redis est obligatoire pour la démonstration (exigence du professeur)** et déployé via Docker. Depuis la Mission 001 : cache **volatile uniquement** (`--save "" --appendonly no`), aucun volume monté, conteneur limité à 512 Mo. `redis-cli ping` → `PONG` vérifié les 2026-12-23 et 2026-12-25. |
| Outillage Python | `python:3.14-slim` (optionnel) | Présente | Base Python 3.14 slim (outillage Python ; `pyarrow` non vérifié dans cette image). |
| Base système | `ubuntu:24.04` | Présente | Utilisée aussi pour les sauvegardes de volumes via conteneur temporaire. |
| API / Dashboard | `nyc-mobility-api:dev` (future) | **Non fournie** | Aucune image dédiée ; API FastAPI (Missions 011–014, 8 endpoints) et dashboard React/TypeScript + Recharts (Missions 013–014, 5 vues) implémentés et lancés localement via `.venv`/Vite (guides `src/api/README.md`, `frontend/README.md`) ; image API non construite ; migration Kiri à venir (`docs/17`). |

### 1.1 Ressources de la machine hôte (inventaire 2026-12-20, actualisé 2026-12-25)

| Ressource | Valeur observée |
|---|---|
| CPU | 4 vCPU |
| RAM | 15,5 GiB (16 236 064 kB) ; `free -h` du 2026-12-25 : 15 Gi, ~7,5 Gi utilisés, ~8,0 Gi disponibles (charge hôte élevée pendant les tests) |
| Disque `/home` | 237 GB au total ; 125 GB libres au 2026-12-25 (48 % utilisés) |
| Docker | CLI/daemon 29.10.1 ; Compose 5.8.1 |
| Limite systemd hôte | `docker.service` : `TimeoutStopUSec=5s` hérité de `/etc/systemd/system.conf.d/10-faster-shutdown.conf` (`DefaultTimeoutStopSec=5s`) ; examen complet et procédure proposée §3.8 |
| Python / DuckDB (profilage) | Python 3.12.14 via `uv` / DuckDB 2.0.1 |

Cet inventaire a alimenté **D-04** (décidée le 2026-12-29) : configuration métier/dev blocksize 128 MiB + RF adapté à l'environnement (politique RF documentée), distincte du labo B (1 MiB, RF=2, petit corpus synthétique). Les couches dérivées ont été mesurées en Mission 009 sur le Lab B : staging 1,06 GB, clean 1,51 GB, quarantine 2,17 MB, agrégats JSONL 1,86 GB ; blocksize ≠ input splits ≠ nombre de reducers.

## 2. Composants Hadoop réellement nécessaires

Pour le périmètre Demand-Performance 2025 en mode pseudo-distribué Docker :

| Composant | Nécessité | Commentaire |
|---|---|---|
| HDFS (NameNode, DataNode) | Oui | Stockage des couches `raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`, `validation/`. |
| YARN (ResourceManager, NodeManager) | Oui si MapReduce sur YARN | `mapreduce.framework.name=yarn` ; 1 seul nœud local. |
| MapReduce Java natif Parquet (D-03/D-13) | Oui | JDK 17 + Hadoop 3.5.0 ; **Option A retenue** : lecture directe Parquet via `ParquetInputFormat`/`parquet-hadoop 1.15.2` ; job piloté par `hadoop jar` (build Maven hors image). Un job d'exemple Hadoop (`wordcount` sur corpus texte temporaire) et le PoC Java map-only de lecture Parquet (Mission 002, `hadoop jar` sur YARN le 2026-12-25) ont été exécutés avec succès ; le PoC valide la lecture Parquet, pas un agrégat analytique. Le jar Streaming n'est utile qu'au repli historique si une contrainte académique imposait Streaming. |
| Maven / jars Parquet | Non (image actuelle) | L'image fournit JDK 17 et Hadoop 3.5.0 mais **ni Maven ni jars Parquet**, et le conteneur n'a pas d'accès à Maven Central. Le PoC Mission 002 a été compilé sur l'hôte (JDK 17 + Maven 3.9.11) en jar shaded `parquet-hadoop 1.15.2` (~15 Mo, `zstd-jni` embarqué pour ZSTD), copié puis soumis par `docker cp` + `hadoop jar`. |
| Job pilote **WordCount Java** | Oui (validation) | Jar `nyc-mobility-wordcount.jar` (API Java `org.apache.hadoop.mapreduce`, JDK 17) compilé hors conteneur depuis `poc/wordcount/` et soumis via `hadoop jar` sur un corpus texte HDFS. Valide Java/YARN/HDFS ; ne produit pas les agrégats analytiques. **Implémenté, compilé et exécuté le 2026-12-25 (Mission 004, T019a : `application_1798188482141_0008` `SUCCEEDED`, sortie conforme sous `/data/nyc_mobility/validation/wordcount/`).** |
| `hdfs`/`hadoop` CLI | Oui | Chargement des fichiers, soumission des jobs (`hadoop jar` pour les jobs Java natifs ; Streaming uniquement en repli historique). |
| Client Python + `pyarrow` | Oui | Profilage, harmonisation, qualité ; **aucune conversion texte de production** (D-13 : lecture directe Parquet ; conversion Option B = repli historique mesuré sur 100 000 lignes par la Mission 002). |
| SSH local | Fourni par l'image pour `start-dfs.sh`/`start-yarn.sh` | Détail d'implémentation de l'image, pas un composant applicatif. |
| Hive/Spark/HBase | Non | Hors besoin ; ne pas multiplier les technologies. |

## 3. Architecture Docker réalisée

Fichiers versionnés : `docker-compose.dev.yml`, `docker/hadoop/Dockerfile`, `docker/hadoop/entrypoint.sh`, `docker/hadoop/conf/*.xml`. Commande : `docker compose -f docker-compose.dev.yml up -d`.

### 3.1 Réseau et interfaces

- Un réseau Docker bridge dédié, `nyc-mob-net`, pour la stack projet.
- Les noms de service (`hadoop`, `mongodb`, `redis` ; `api` image non fournie) sont les noms d'hôte internes résolus par le DNS Docker ; les `container_name` sont `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` (`nyc-mobility-api` image non fournie).
- **Communication inter-conteneurs vérifiée le 2026-12-25** : résolution DNS et TCP depuis `nyc-mobility-hadoop` vers `mongodb:27017`, `redis:6379`, `hadoop:9870` ; requête MongoDB réelle depuis un conteneur temporaire `mongo:8.0` sur `nyc-mob-net` (`ping` = 1) ; `redis-cli -h redis ping` depuis un conteneur temporaire `redis:8.8` → `PONG`.
- **Ports publiés (loopback `127.0.0.1` uniquement)** : 9870 (NameNode UI), 9864 (DataNode UI), 8088 (ResourceManager UI), 8042 (NodeManager UI), 27017 (MongoDB), 6379 (Redis). Aucune exposition publique ; la publication loopback sert au développement/diagnostic local. MongoDB et Redis n'ont pas d'authentification dans ce profil de développement local (**D-15** : MVP local sans auth, API/frontend sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité ; à revoir avant déploiement partagé/public) ; ne pas les exposer hors loopback.

### 3.2 Volumes et persistance

Les 7 volumes nommés existants (créés le 2026-12-22, tous **préservés** par la Mission 001 sans suppression ni reformatage) sont déclarés dans `docker-compose.dev.yml` :

| Volume | Point de montage | Contenu | Persistance / remarque |
|---|---|---|---|
| `hadoop_namenode` | `/home/ubuntu/.data/hadoop/namenode` | Métadonnées NameNode | Oui, indispensable ; jamais formaté automatiquement (garde `ALLOW_NAMENODE_FORMAT`) ; `VERSION` inchangé (SHA-256 identique avant/après recréation le 2026-12-25). |
| `hadoop_datanode` | `/home/ubuntu/.data/hadoop/datanode` | Blocs HDFS | Oui. |
| `hadoop_yarn_local` | `/home/ubuntu/.data/hadoop/yarn/local` | Données temporaires YARN | Persistant (utile en dev). |
| `hadoop_logs` | `/home/ubuntu/.data/hadoop/logs` | Logs Hadoop | Persistant. |
| `hadoop_yarn_log` | `/home/ubuntu/.data/hadoop/yarn/log` | Logs YARN | Persistant. |
| `mongo_data` | `/data/db` | Base MongoDB | Oui, vérifiée avant/après recréation le 2026-12-25. |
| `redis_data` | **non monté** | Ancien volume créé le 2026-12-23 | **Conservé intact** (aucune suppression) mais plus monté : Redis est un cache volatile sans persistance justifiée (MongoDB source de vérité). La clé Redis disparaît après recréation, comportement attendu et vérifié. |

- **Redis sans persistance** : `redis-server --save "" --appendonly no` ; `CONFIG GET appendonly` → `no`, `CONFIG GET save` → vide ; aucun montage (`Mounts=[]`). **D-10** : cache-aside, TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB ; **cache, fallback et benchmark réel implémentés/testés en Mission 012** (`src/cache/`, `reports/evidence/mission012-redis-benchmark.json`).
- **MongoDB** : volume `mongo_data` monté sur `/data/db`, cache WiredTiger limité à 1 Go, limite conteneur 2 Go. Un volume anonyme `/data/configdb` est créé par l'image officielle ; ne pas le confondre avec `mongo_data`.
- Les répertoires de données appartiennent à `ubuntu` dans l'image Hadoop ; l'entrypoint crée les sous-répertoires manquants mais **ne formate le NameNode que si `ALLOW_NAMENODE_FORMAT=1` est explicitement fourni et que `namenode/current/VERSION` est absent**.

### 3.3 Démarrage, arrêt, redémarrage et healthchecks

```text
nyc-mobility-hadoop (HDFS NameNode/DataNode + YARN RM/NM, 1 seul conteneur)
        ├──► nyc-mobility-mongodb (source de vérité analytique)
        └──► nyc-mobility-redis (cache volatile obligatoire en démonstration) ──► API FastAPI (processus local hors Docker, image non fournie)
```

- **Démarrage (`up -d`)** : l'entrypoint Hadoop démarre `sshd`, vérifie la présence de `namenode/current/VERSION` (sinon erreur explicite sans formatage sauf `ALLOW_NAMENODE_FORMAT=1`), lance `start-dfs.sh` puis `start-yarn.sh`, puis garde le shell en PID 1. MongoDB et Redis démarrent indépendamment. `restart: unless-stopped` sur les 3 services (redémarrage automatique après reboot hôte constaté le 2026-12-25).
- **Arrêt propre (`docker compose down` / `docker stop`)** : l'entrypoint piège SIGTERM/SIGINT et exécute `stop-yarn.sh` puis `stop-dfs.sh` ; `stop_grace_period: 30s` laisse le temps à cet arrêt (mesuré ~26–28 s pour `compose down` le 2026-12-25, dû aux scripts d'arrêt Hadoop). Sortie propre constatée (exit 0 des conteneurs lors des arrêts `compose down` ; message `>>> Signal d'arrêt reçu` dans les logs Hadoop).
- **Healthchecks (dans `docker-compose.dev.yml`)** :
  - Hadoop : requêtes HTTP légères (~0,15–0,3 s en régime établi) — `NameNodeStatus` `State=active`, `FSNamesystemState` `FSState=Operational` + `NumLiveDataNodes>=1`, RM `state=STARTED`, métriques RM `activeNodes>=1` ; `interval 10s`, `timeout 10s`, `retries 12`, `start_period 30s`. Remplace l'ancien contrôle `hdfs dfsadmin`/`hdfs dfs -ls` qui prenait 9–24 s par appel JVM et ne vérifiait pas YARN.
  - MongoDB : `mongosh --quiet --eval "db.adminCommand('ping').ok" | grep -q 1` (`timeout 10s`, `start_period 20s`).
  - Redis : `redis-cli ping` (`timeout 5s`, `start_period 5s`).
  - API : endpoint `/health` implémenté (Mission 011), statut Redis `ok`/`unavailable` (Mission 012).
- **Durées observées le 2026-12-25** (hôte chargé, load ~10–12) : `compose down` 26–28 s ; `up -d` jusqu'à 3 services `healthy` 79–84 s ; redémarrage Redis seul ~6 s. Prévoir cette latence au démarrage ; `start_period`/`retries` couvrent la montée en charge.

### 3.4 Configuration finale, limites de ressources et variables

| Service | Image | Conteneur | Commande / limites | Ports loopback | Volumes | Santé |
|---|---|---|---|---|---|---|
| `hadoop` | `nyc-mobility-hadoop:3.5.0` (build `./docker/hadoop`, `network: host`) | `nyc-mobility-hadoop` | `entrypoint.sh` + `sleep infinity` ; `mem_limit: 8g` ; `stop_grace_period: 30s` ; `restart: unless-stopped` | 9870, 9864, 8088, 8042 | `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log` | JMX NameNode + REST YARN (10 s / 10 s / 12 / 30 s) |
| `mongodb` | `nyc-mobility-mongodb:8.0` | `nyc-mobility-mongodb` | `mongod --wiredTigerCacheSizeGB 1` ; `mem_limit: 2g` ; `restart: unless-stopped` | 27017 | `mongo_data` → `/data/db` | `mongosh ping` (10 s / 10 s / 12 / 20 s) |
| `redis` | `redis:8.8` | `nyc-mobility-redis` | `redis-server --save "" --appendonly no` ; `mem_limit: 512m` ; `restart: unless-stopped` | 6379 | aucun (`redis_data` conservé non monté) | `redis-cli ping` (10 s / 5 s / 12 / 5 s) |

- Configuration Hadoop (`docker/hadoop/conf/`) : `fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=128 MiB`, `dfs.namenode.name.dir=/home/ubuntu/.data/hadoop/namenode`, `dfs.datanode.data.dir=/home/ubuntu/.data/hadoop/datanode`, UI sur `0.0.0.0:9870/9864`, WebHDFS activé ; YARN : `yarn.resourcemanager.hostname=localhost`, UI `0.0.0.0:8088`, NM UI `0.0.0.0:8042`, `yarn.nodemanager.resource.memory-mb=4096`, `yarn.scheduler.maximum-allocation-mb=4096`, `yarn.nodemanager.resource.cpu-vcores=2`, `yarn.scheduler.maximum-allocation-vcores=2`, `yarn.nodemanager.aux-services=mapreduce_shuffle` ; `mapreduce.framework.name=yarn`.
- **Dimensionnement retenu (dev)** : 4 vCPU / 15,5 GiB hôte ; limites conteneurs 8 Gi (Hadoop) + 2 Gi (MongoDB) + 512 Mi (Redis) = **10,5 Gi** de limites cumulées, laissant de la marge à l'hôte et aux autres applications ; YARN alloue 4 Gi / 2 vCores (volontairement sous-dimensionné par rapport au conteneur pour rester sobre). À mesure des couches dérivées, D-04 pourra ajuster ; pas de surdimensionnement.
- **Variables d'environnement** : `AUTO_START_HADOOP=1` (défaut ; `0` pour ne pas lancer HDFS/YARN) ; `ALLOW_NAMENODE_FORMAT` **absent/0 par défaut** (ne doit être mis à `1` que pour une installation neuve après diagnostic et validation, jamais sur un volume existant) ; `HADOOP_HOME`, `HADOOP_CONF_DIR`, `HADOOP_LOG_DIR`, `HADOOP_PID_DIR` définis dans l'image ; aucune variable secrète dans le compose (`.env` local ignoré par Git pour l'avenir).
- **Build Hadoop** : `docker compose -f docker-compose.dev.yml build hadoop` ; `build.network: host` est nécessaire sur cette machine car le DNS Docker par défaut (`172.17.0.1`) ne résout pas `apt` dans le build (constat 2026-12-23). Le build Lab B (`docker-compose.lab-multinode.yml`, `x-lab-common.build`) utilise également `network: host` depuis le 2026-12-30 pour résoudre Maven Central (`snappy-java 1.1.10.9`, SHA-256 vérifié dans les Dockerfiles). Les images locales (`apache/hadoop:3.5.0`, `mongo:8.0`, `redis:8.8`, `ubuntu:24.04`) suffisent au build/à l'exécution.

### 3.5 Commandes d'exploitation

```bash
# Démarrer / recréer les conteneurs (volumes conservés)
docker compose -f docker-compose.dev.yml up -d

# État et santé
docker compose -f docker-compose.dev.yml ps
docker inspect -f '{{.Name}} {{.State.Status}} {{.State.Health.Status}}' \
  nyc-mobility-hadoop nyc-mobility-mongodb nyc-mobility-redis

# Logs
docker logs nyc-mobility-hadoop --tail 50
docker logs nyc-mobility-mongodb --tail 50
docker logs nyc-mobility-redis --tail 50

# Arrêt / recréation sans toucher aux volumes
docker compose -f docker-compose.dev.yml down
docker compose -f docker-compose.dev.yml up -d --force-recreate

# Reconstruire l'image Hadoop après modification de docker/hadoop/
docker compose -f docker-compose.dev.yml build hadoop
docker compose -f docker-compose.dev.yml up -d
```

**Interdits sans diagnostic + autorisation explicite :** `docker compose down -v`, `docker volume rm`, suppression/reformatage du NameNode, suppression des volumes `hadoop_*`, `mongo_data`, `redis_data`. En cas d'absence de `VERSION`, le conteneur s'arrête avec une erreur explicite ; ne jamais définir `ALLOW_NAMENODE_FORMAT=1` sur un volume existant suspect.

### 3.6 Sauvegarde et restauration (procédure documentée)

Les sauvegardes doivent être prises **conteneurs arrêtés** (cohérence des volumes) et stockées hors du dépôt Git. Exemple avec l'image locale `ubuntu:24.04` (lecture seule du volume, aucune écriture dans le volume) :

```bash
# 1) Arrêter la stack SANS supprimer les volumes
docker compose -f docker-compose.dev.yml stop

# 2) Sauvegarder les volumes critiques
mkdir -p /tmp/nyc-mobility-backup
for v in hadoop_namenode hadoop_datanode mongo_data; do
  docker run --rm -v "$v:/src:ro" -v /tmp/nyc-mobility-backup:/backup ubuntu:24.04 \
    tar czf "/backup/${v}_$(date -u +%Y%m%dT%H%M%SZ).tgz" -C /src .
done
sha256sum /tmp/nyc-mobility-backup/*.tgz

# 3) Redémarrer
docker compose -f docker-compose.dev.yml start
```

Restauration (opération sensible, **à valider** et à exécuter uniquement après diagnostic, sur une stack arrêtée) :

```bash
docker compose -f docker-compose.dev.yml stop
# Exemple de restauration d'un volume dans un volume vide existant (remplace son contenu) :
docker run --rm -v hadoop_namenode:/dst -v /tmp/nyc-mobility-backup:/backup ubuntu:24.04 \
  bash -c 'find /dst -mindepth 1 -maxdepth 1 -exec rm -rf {} + && tar xzf /backup/hadoop_namenode_YYYYMMDDTHHMMSSZ.tgz -C /dst'
docker compose -f docker-compose.dev.yml start
```

- Sauvegarder **ensemble** `hadoop_namenode` et `hadoop_datanode` (métadonnées et blocs cohérents) ; restaurer un NameNode avec un DataNode désynchronisé peut rendre des blocs indisponibles.
- `redis_data` ne contient aucun état critique (Redis volatile, dérivé de MongoDB) : pas de sauvegarde nécessaire.
- Alternative MongoDB à chaud : `mongodump`/`mongorestore` via `docker exec` (non exécuté dans la Mission 001).
- **Ce qui a été fait le 2026-12-25** : création d'une archive tar du volume `hadoop_namenode` en lecture seule et vérification de son contenu (`tar tzf` affiche `current/VERSION`, `fsimage`, `edits`) ; **la restauration n'a pas été testée** (volontairement non exécutée pour ne pas risquer les volumes existants).

#### 3.6.1 Mise à jour 2026-12-31 — restauration testée et politique de sauvegarde (Mission 014.1)

**Restauration contrôlée testée (R-015a MongoDB / R-015b HDFS, Mission 014.1 puis 014.2)** : `scripts/verify_reliability.py` a créé un `mongodump` complet à chaud de `nyc_mobility` (archive gzip 125,9 Mo, 23,8 s) et l'a restauré **uniquement** dans une base éphémère `nyc_mobility_restore_test_<uuid>` (`mongorestore` 133,1 s), puis supprimée. Vérifications : comptages identiques pour les 6 collections (`demand_hourly_zone` 1 430 167, `performance_hourly_zone` 1 430 167, `od_flows` 4 349 888, `forecast_hourly_zone` 6 288, `zones` 265, `pipeline_runs` 1), `dbHash` identique collection par collection, index identiques, source `nyc_mobility` inchangée (comptages et dbHash avant/après), archive temporaire supprimée. Preuve : `reports/evidence/mission014-1/reliability-scenarios.json` (scénario `R-015/R-016`, PASS). **Décomposition actée par la Mission 014.2** : **R-015a (MongoDB) `CLOSED`** sur ces preuves ; **R-015b (HDFS) `OPEN`** — la restauration de volumes HDFS (tar NameNode/DataNode) n'a toujours pas été exécutée, seule la sauvegarde `tar` en lecture seule du NameNode a été vérifiée. Procédure documentée ci-dessus, à tester uniquement sur cible temporaire isolée avec validation préalable ; ne pas prétendre l'avoir testée. Détail : `docs/reviews/mission014-2-r015-reconciliation.md`.

**Politique de sauvegarde minimale (R-016)** :

| Élément | Contenu | Fréquence | Rétention | Emplacement |
|---|---|---|---|---|
| MongoDB `nyc_mobility` | `mongodump --gzip --archive` à chaud (agrégats, prévisions, `pipeline_runs`, index) | après chaque publication/run validé, sinon mensuelle ; avant toute opération sensible | 3 dernières archives (J-0/J-7/J-30) | hors dépôt Git (ex. `~/backups/nyc-mobility/` ou support externe), `sha256sum` enregistré |
| HDFS (`hadoop_namenode` + `hadoop_datanode`, ou volumes `lab_*`) | archive tar conteneurs arrêtés, NameNode et DataNode **ensemble** | avant/après pipeline complet ou changement de schéma ; avant mise à jour d'image | 2 dernières archives | idem, hors dépôt Git |
| Redis | aucun (cache volatile dérivé de MongoDB, D-10) | — | — | — |
| Code, docs, preuves | Git + `origin/main` | à chaque commit | historique Git | dépôt + remote |

Règles : ne jamais restaurer une archive par-dessus la base/les volumes de production sans validation explicite ; tester la restauration au moins une fois par trimestre dans une cible temporaire (`*_restore_test_*` ou volume vide dédié) avec vérification comptages/`dbHash`/index puis suppression de la cible ; ne jamais exécuter `docker compose down -v`, `docker volume rm` ni supprimer une archive avant vérification d'une nouvelle sauvegarde. Le test de restauration MongoDB de la Mission 014.1 constitue le premier test effectif de cette politique.

**Politique de tags d'images (R-014, S-08)** : les images locales `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-hadoop-lab:3.5.0`, `nyc-mobility-mongodb:8.0` sont construites depuis les Dockerfiles du dépôt (version figée dans le tag) ; les images amont (`redis:8.8`, `ubuntu:24.04`, actions GitHub) utilisent des tags de version majeure/mineure mutables. Décision pour ce projet local (D-15, loopback uniquement) : conserver ces tags pour la démonstration locale, **épingler les digests** (`image: nom@sha256:...`) et les actions avant toute exposition publique ou déploiement reproductible (migration Kiri / CI de production), après validation par scan. Ne pas prétendre que les digests sont épinglés aujourd'hui.

**Durcissement OS/jars des images Hadoop (R-013, 2027-01-01)** : les Dockerfiles `docker/hadoop/Dockerfile` et `docker/hadoop-multinode/Dockerfile` exécutent `apt-get -y upgrade` et appellent le script partagé `harden-jars.sh` (copie dans `docker/hadoop/` et `docker/hadoop-multinode/`). Le script télécharge 63 jars corrigés depuis Maven Central avec vérification SHA-256 (dont `commons-configuration2 2.15.1`, `commons-io 2.22.0`, `commons-lang3 3.20.0`, `commons-text 1.15.0` pour la compatibilité ABI), remplace les versions vulnérables dans `common/lib`, `hdfs/lib`, `yarn/lib`, `tools/lib` et `yarn/timelineservice/lib`, reconstruit le WAR `hadoop-yarn-applications-catalog-webapp-3.5.0.war`, retire `hadoop-client-runtime`, `hadoop-client-minicluster`, `hadoop-tos`, `hadoop-gcp`, `hbase-shaded-client` (non utilisés en local) ainsi que l'outillage pipx/robotframework de l'image de base, puis contrôle l'absence des jars remplacés. Images reconstruites : dev `sha256:64cb6a339a294bc8a1e8cc12f364d86e683c3c3c23e5d48cff59c38fae398fc4` et Lab B `sha256:afe1e5f64f15cefc9f85886a04377c49c1b13e5c28c450855a16b6d052b5726f`. **Incident ABI corrigé** : un premier rebuild avec `commons-configuration2 2.15.0` (et `commons-io 2.16.1` hérité de l'image de base) faisait échouer le démarrage du NameNode (`java.lang.NoSuchMethodError: org.apache.commons.configuration2.io.HomeDirectoryLocationStrategy$Builder.getUnchecked()`), master Lab B `Exited` ; correctif dans les scripts : `commons-configuration2 2.15.1` + `commons-io 2.22.0` + `commons-lang3 3.20.0` + `commons-text 1.15.0` (63 fetchs SHA-256 vérifiés, jars remplacés dans les répertoires Hadoop et dans le WAR YARN), puis rebuild validé : Lab B recréé sans perte (identité NameNode inchangée, HDFS 79 fichiers / 65 répertoires / 5 282 862 461 octets, 2 DataNodes LIVE, 2 NodeManagers RUNNING), smoke `hadoop version`, `Snappy.compress` aller-retour (`snappy=1.1.10`) et lecture Parquet SNAPPY 5 lignes (`parquet_snappy_rows=5 snappy=1.1.10.9`). Scans Trivy 0.77.0 avant/après (`reports/evidence/mission014-1/security-trivy-hardening.txt`, `security-trivy-dev-final.json`, `security-trivy-lab-final.json`) : OS Ubuntu 24.04 13 HIGH / 1 036 MEDIUM / 78 LOW → 0 HIGH / 145 MEDIUM / 15 LOW (aucun `FixedVersion`) ; jars 12 CRITICAL / 211 HIGH / 179 MEDIUM / 6 LOW → 0 CRITICAL / 8 HIGH / 9 MEDIUM / 0 LOW ; Python 9 findings → 0. **Résiduel assumé en loopback (R-013 `ACCEPTED`)** : `hadoop-shaded-guava-1.5.0.jar` (guava 33.4.8-jre, CVE-2026-102554 HIGH, 3 copies ; rebuild testé dans `/tmp` non intégré au dépôt), jetty 9.4.58 (9.4.60/9.4.63 absents de Maven Central, branche 9.4 EOL), `commons-lang` 2.6 et `jsonschema2pojo-core` 1.0.2 (MEDIUM sans fix). La stack n'est **pas** déclarée exempte de vulnérabilités ; avant toute exposition publique/Kiri, intégrer le rebuild `hadoop-shaded-guava` ou une image de base corrigée, re-scanner et re-valider. Trivy n'est pas exécuté en CI (stratégie : scans locaux ponctuels lors des modifications d'images).

**Services API/frontend (R-036)** : `docker-compose.dev.yml` ne contient volontairement ni API ni frontend ; le démarrage local reste en deux processus loopback (`uvicorn` + `npm run dev`/`preview`), documenté dans `README.md`, `src/api/README.md`, `frontend/README.md` et `docs/16-frontend-dashboard.md`. Un compose de démonstration intégré reste hors périmètre de la Mission 014.1 (condition de reprise : migration Kiri ou demande explicite).

### 3.7 Diagnostic de l'arrêt Hadoop historique (code 255)

**Symptôme initial (constat 2026-12-24 sur l'état du 2026-12-23)** : `nyc-mobility-hadoop` en `Exited (255)` depuis le 2026-12-23 22:09:27 UTC, tandis que `nyc-mobility-mongodb` et `nyc-mobility-redis` étaient `Exited (0)` à 22:06:19 UTC ; aucune politique de redémarrage (`RestartPolicy=no`), `OOMKilled=false`.

**Preuves collectées :**
- `journalctl` : le 2026-12-23 à 22:06:19, `reboot requested from client ... systemctl`, `The system will reboot now!` ; `dockerd` reçoit `terminated` puis `docker.service: State 'stop-sigterm' timed out. Killing.` / `SIGKILL` à 22:06:24 (5 s, `TimeoutStopUSec=5s`) ; redémarrage de la machine à 22:06:58, redémarrage de `dockerd` à 22:09:26–30 (d'où la date `FinishedAt=22:09:27` enregistrée pour le conteneur Hadoop).
- Ancienne image (`01ca52ca9d33…`) : entrypoint se terminant par `exec "$@"` (soit `exec sleep infinity`), **sans piège SIGTERM** ; à l'arrêt de l'hôte, Docker attend l'arrêt des conteneurs ; Redis et MongoDB sortent proprement (0) mais Hadoop, PID 1 sans gestion du signal, ne s'arrête pas dans le délai ; `dockerd` est tué par systemd, puis au redémarrage le conteneur est marqué `Exited (255)` (code de conteneur perdu lors de l'arrêt brutal du daemon).
- Le volume `hadoop_namenode` est resté intact (`VERSION` lisible, `cTime` initial inchangé, aucun formatage au redémarrage) ; aucun OOM.
- Un second reboot hôte le 2026-12-24 à 22:48 a reproduit le même schéma (`docker.service` tué après 5 s) ; avec l'entrypoint corrigé, le conteneur a bien reçu le signal (`>>> Signal d'arrêt reçu : arrêt de YARN et HDFS`) et la stack est remontée automatiquement au boot suivant grâce à `restart: unless-stopped` (observé le 2026-12-25).
- Cause distincte déjà corrigée le 2026-12-23 : le premier échec de démarrage Hadoop (`ERROR: Unable to write in /home/ubuntu/.data/hadoop/logs. Aborting.`) venait d'un volume `hadoop_logs` possédé par root et de la création de répertoires par `/bin/sh` sans brace expansion ; corrigé par l'entrypoint bash et le chown de l'image. Ce n'est **pas** la cause du code 255 du 2026-12-23.

**Conclusion :** l'arrêt code 255 n'était pas un crash Hadoop/NameNode ni une corruption de données, mais la conséquence d'un reboot de l'hôte pendant lequel `docker.service` a été tué après 5 s car l'ancien conteneur Hadoop ne gérait pas SIGTERM. **Corrections appliquées** : piège SIGTERM + arrêt propre YARN/HDFS, `stop_grace_period: 30s`, `restart: unless-stopped`, garde de non-formatage du NameNode. **Limite résiduelle** : `TimeoutStopUSec=5s` de `docker.service` est plus court que l'arrêt Hadoop (~26–28 s) et `stop_grace_period` n'y change rien au niveau systemd ; un reboot peut encore tuer `dockerd` avant la fin de l'arrêt propre. HDFS récupère au redémarrage et la politique `unless-stopped` remonte la stack. La cause exacte du délai de 5 s est la configuration systemd **globale** `/etc/systemd/system.conf.d/10-faster-shutdown.conf` (`DefaultTimeoutStopSec=5s`) ; l'examen complet de la procédure de démarrage/arrêt est au §3.8. Un override systemd (`TimeoutStopSec>=60s`) reste **non appliqué** (décision humaine du 2026-12-25 : à examiner avant toute modification système).

### 3.8 Procédure complète de démarrage et d'arrêt de l'hôte — examen du 2026-12-25 (lecture seule)

Cet examen fait suite à la décision humaine du 2026-12-25 de **ne pas modifier la configuration système avant d'avoir examiné la procédure complète**. Preuves : `reports/evidence/mission001_host_start_stop_analysis_2026-12-25.txt`. **Aucune modification système n'a été appliquée** (ni systemd, ni `daemon.json`, ni reboot de test).

**Chaîne de démarrage observée (boot du 2026-12-25) :**
- `docker.socket` est **activé** (`WantedBy=sockets.target`) ; `docker.service` est **désactivé** mais `TriggeredBy=docker.socket`, `Requires=docker.socket`, `Restart=always`. Un drop-in existant (antérieur à la mission) `/etc/systemd/system/docker.service.d/no-block-boot.conf` contient `[Unit] DefaultDependencies=no` et est conservé tel quel.
- Journal du boot : socket à `08:35:30`, démarrage de `dockerd` à `08:35:55` (`dockerd -H fd:// --containerd=/run/containerd/containerd.sock`), les 3 conteneurs `restart: unless-stopped` rejoignent `nyc-mob-net` à `08:35:57`, `Started Docker` à `08:36:01` ; les healthchecks les passent `healthy` ensuite. Aucune commande `docker compose up` n'est nécessaire après un reboot.
- `dockerd` lit `/etc/docker/daemon.json` (sans `shutdown-timeout` ni `default-stop-timeout` : valeurs par défaut Docker 15 s et 10 s). Les conteneurs : Hadoop `StopTimeout=30` (via `stop_grace_period: 30s`), MongoDB/Redis `StopTimeout` non défini (défaut 10 s), tous `unless-stopped`.

**Chaîne d'arrêt observée et cause exacte du délai de 5 s :**
- `docker.socket` est `Before=shutdown.target` et `wanted` par `sockets.target` ; son arrêt arrête `docker.service` (`Requires=docker.socket`). Systemd envoie `SIGTERM` à `dockerd` (`KillSignal=15`, `KillMode=process`) puis attend `TimeoutStopSec`.
- Le délai de 5 s observé sur `docker.service` vient de la configuration **globale** de l'hôte `/etc/systemd/system.conf.d/10-faster-shutdown.conf` : `DefaultTimeoutStopSec=5s` (systemd 262) ; l'unité `docker.service` n'a pas de `TimeoutStopSec` propre.
- À `5 s`, systemd tue `dockerd` (`SIGKILL`, journal des 2026-12-23 et 2026-12-24). Or l'arrêt propre Hadoop (trap SIGTERM → `stop-yarn.sh`/`stop-dfs.sh`) prend **26–28 s** (`compose down` mesuré). Avec l'ancien entrypoint, aucun trap → arrêt non propre et `Exited (255)` ; avec le nouvel entrypoint, le signal est bien reçu mais les scripts d'arrêt sont interrompus par le `SIGKILL` de `dockerd` à 5 s.
- Côté Docker Engine, lors de l'arrêt du daemon, la fenêtre accordée aux conteneurs est `max(--shutdown-timeout du daemon [défaut 15 s], max(StopTimeout conteneur + 5 s))` (code Moby `daemon.shutdownTimeout`, `daemon/daemon.go`) → pour Hadoop `max(15, 30+5) = 35 s`. `docker compose down` n'utilise pas ce chemin systemd et a donc fonctionné normalement (26–28 s).

**Procédure proposée (non appliquée ; modification de la configuration système de l'hôte hors périmètre projet, à décider par son administrateur) :**
1. Créer un drop-in dédié `/etc/systemd/system/docker.service.d/timeout-stop.conf` : `[Service]` / `TimeoutStopSec=60s` (ne pas toucher à `no-block-boot.conf` ni au `DefaultTimeoutStopSec=5s` global).
2. `systemctl daemon-reload` puis vérifier `systemctl show docker -p TimeoutStopUSec` → `1min` (60 s).
3. Aucun changement de `daemon.json` n'est nécessaire tant que `stop_grace_period` Hadoop vaut 30 s (fenêtre dockerd 35 s < 60 s) ; si ce délai augmente, recalculer `TimeoutStopSec > max(shutdown-timeout, StopTimeout+5) + marge`.
4. Valider par un reboot contrôlé : absence de `docker.service: State 'stop-sigterm' timed out` dans le journal, présence de `>>> Signal d'arrêt reçu : arrêt de YARN et HDFS` dans les logs du conteneur, puis remontée automatique `healthy` au boot suivant et volumes/NameNode intacts.
5. Rollback : supprimer le drop-in, `systemctl daemon-reload`.

**Impact attendu :** l'arrêt de l'hôte sera allongé d'environ 25–30 s lors d'un reboot (attente de l'arrêt propre Hadoop), avec 60 s côté systemd contre une fenêtre dockerd de 35 s et un arrêt mesuré de 26–28 s. **Statut : non appliqué** (configuration hôte hors périmètre du dépôt ; diagnostiqué et documenté, aucun changement système n'est requis pour le projet).

## 4. Vérifications exécutées le 2026-12-25 (Mission 001)

Preuves complètes (commandes, sorties, statuts) : `reports/evidence/mission001_docker_2026-12-25.txt` (exécution interrompue une fois par redémarrage de l'environnement pendant le Test 8, reprise explicitement notée dans le fichier ; tous les tests ont été exécutés). Rapport : `docs/reviews/audit-infrastructure-docker-2026-12-25.md`.

| # | Test | Statut | Résultat observé (extraits) |
|---|---|---|---|
| 1 | Démarrage / arrêt / redémarrage | OK | `compose down` exit 0 en 26 s ; `up -d` + 3 services `healthy` en 81 s ; aucun formatage NameNode dans les logs (0 occurrence). |
| 2 | Santé / healthchecks | OK | 3 conteneurs `running healthy`, `RestartCount=0` ; HDFS `Safe mode is OFF`, 1 DataNode live, 124,97 GB restants ; YARN `Total Nodes:1`, `activeNodes=1`, 4096 MB / 2 vCores ; Mongo `ping=1`, Redis `PONG` ; ports tous sur `127.0.0.1`. |
| 3 | HDFS mkdir/put/read/rm | OK | Fichier de test `/tmp/mission001-2026-12-25/hdfs/test.txt` créé, relu (`nyc mobility mission 001` / `line2`), supprimé (`No such file or directory` ensuite). |
| 4 | YARN RM/NM + job test | OK | RM STARTED, NM `RUNNING` ; `hadoop-mapreduce-examples-3.5.0.jar wordcount` sur corpus temporaire : `application_1798188112946_0001` `Final-State : SUCCEEDED` ; sortie `hello 2`, `hadoop 1`, `mission 1`, `world 1`. |
| 5 | MongoDB insert/read/delete | OK | Base temporaire `nyc_mobility_infra_check` : `count_before=0`, insertion/lecture du document `mission001-temp`, `deletedCount=1`, `count_after_delete=0` ; base supprimée ensuite. |
| 6 | Redis write/read/expiration | OK | `SET`/`GET` OK ; `EXPIRE 2` → TTL 2 → après 3 s `EXISTS=0` ; `appendonly=no`, `save` vide. |
| 7 | Communication inter-conteneurs | OK | `nyc-mob-net` : `mongodb 172.18.0.4:27017`, `redis 172.18.0.2:6379`, `hadoop 172.18.0.3:9870` résolus/joignables ; `mongosh --host mongodb` ping=1 ; `redis-cli -h redis ping` → `PONG`. |
| 8 | Persistance après arrêt/recréation | OK (Redis volatile attendu) | IDs de conteneurs changés ; `down` 28 s + `up --force-recreate` + healthy 87 s ; fichier HDFS `mission001-persist-check` relu ; document MongoDB retrouvé ; clé Redis absente (`EXISTS=0`) ; hash SHA-256 de `namenode/current/VERSION` identique, 0 formatage. Nettoyage des données temporaires effectué (HDFS racine vide, base supprimée, clé supprimée). |
| 9 | Redis indisponible | OK (infra) / non testable (applicatif) | `docker stop nyc-mobility-redis` : Hadoop et MongoDB restent `running healthy` ; MongoDB `ping=1` ; HDFS `Safe mode OFF`, YARN `activeNodes=1` ; Redis redémarré et `healthy` en 6 s, `PONG`. Le repli applicatif (API) est désormais couvert par les tests d'intégration Redis/API réels en base éphémère (Missions 012–014) ; ce test infra historique n'a pas été rejoué. |
| 10 | Logs, healthchecks, ressources | OK | 3 services `healthy`, `RestartCount=0` ; logs Hadoop sans erreur `FATAL/ERROR` dans `hadoop_logs` ; avertissements bénins `YARN_LOG_DIR replaced` et Redis sans auth (attendu en local) ; `docker stats` : Hadoop ~1,3 GiB/8 GiB, MongoDB ~100 MiB/2 GiB, Redis ~5,8 MiB/512 MiB ; `hdfs fsck /` → `HEALTHY`. |

Vérifications complémentaires : `hdfs dfs -ls /` vide en fin de Mission 001 (les données temporaires de test ont été supprimées ; aucune donnée 2025 chargée à ce stade, avant la Mission 004, et aucun traitement des 48,7 M de lignes) ; `docker compose config --quiet` OK ; sauvegarde tar de `hadoop_namenode` créée et contenu listé (restauration non testée).

## 5. Limites connues, conditions résiduelles et points restants

- **Lab B permanent (Mission 008-B, 2026-12-29)** : le cluster multi-conteneurs `docker-compose.lab-multinode.yml` (profil `b` : master NameNode+ResourceManager + worker1/worker2 DataNode+NodeManager, réseau `nyc-mob-lab-net`, 10 volumes `lab_*` conservés) est **l'environnement Hadoop permanent et la plateforme de comparaison** ; référence complète `docs/15-lab-b-reference-and-experimentation.md`, preuves `reports/evidence/mission008b-lab-b-validation.txt`, rapport `docs/reviews/mission008b-lab-b-permanent-dual-profile-report.md`. Configuration actuelle : `dfs.blocksize=134217728` (128 MiB, **profil A métier par défaut**) et `dfs.replication=2` ; **profil B expérimental** = surcharge explicite `hdfs dfs -D dfs.blocksize=1048576 -put ...` par fichier pour petits corpus synthétiques. Validations réelles : 2 DataNodes LIVE, 2 NodeManagers RUNNING, HDFS HEALTHY, fichier 130 MiB (2 blocs 128 MiB+queue, RF=2, SHA-256 identique), fichier 4 MiB explicite (4 blocs 1 MiB, RF=2), WordCount Java réussi sur les deux profils, redémarrage contrôlé `compose stop` puis `up -d --no-build` sans suppression de volumes, identité NameNode (`VERSION`) et SHA-256 des fichiers identiques, 27 fichiers/32 blocs RF=2, aucun OOM. Les 12 fichiers/15 blocs historiques 1 MiB de la Mission 008 sont conservés et non convertis automatiquement. Limites : hôte physique unique (4 vCPU/15,5 GiB), RF=2 logique sur 2 conteneurs, pas de tolérance aux pannes physique, pas de HA ; préflight Mission 007 requis avant charge lourde. **Ne jamais** faire `down -v`, supprimer un volume `lab_*` ou formater le NameNode.
- **Étude multi-nœuds (Mission 005 — volet cluster, 2026-12-28)** : l'étude et la conception d'un laboratoire Hadoop multi-conteneurs (topologies A/B/C, HDFS/YARN, budget RAM/CPU, conception Docker isolée, programme d'expérimentation) sont consignées dans `docs/reviews/mission005-multinode-hadoop-study.md` (preuves d'audit en lecture seule : `reports/evidence/mission005_multinode_hadoop_audit_2026-12-28.txt`). **Aucun environnement multi-nœuds n'avait été créé lors de l'étude ; l'infrastructure décrite dans ce document reste inchangée** ; le cluster labo B a été validé en Mission 008 (alors 1 MiB/RF=2) puis rendu permanent et adapté au double profil en Mission 008-B ; **D-04 est décidée le 2026-12-29** (deux configurations explicites, politique RF documentée dans `docs/15`, couches dérivées à mesurer). Le laboratoire utilise un projet Compose, un réseau et des volumes (`lab_*`) distincts, sans jamais réutiliser les volumes `hadoop_*`/`mongo_data`/`redis_data` de la Mission 001.

- **Mono-nœud / pseudo-distribué** : un seul conteneur Hadoop, 1 NameNode + 1 DataNode + 1 NodeManager ; ce n'est **pas** un cluster multi-nœuds tolérant aux pannes (RF=1). Ne pas le présenter comme tel.
- **Arrêt sur reboot hôte** : `docker.service` a `TimeoutStopUSec=5s` (global `/etc/systemd/system.conf.d/10-faster-shutdown.conf`) alors que l'arrêt propre Hadoop prend ~26–28 s et que la fenêtre dockerd est de 35 s ; un reboot peut tuer `dockerd` avant la fin. Atténué par l'entrypoint (signal géré), `restart: unless-stopped` et la garde de non-formatage. Procédure complète examinée le 2026-12-25 (§3.8) : drop-in `TimeoutStopSec=60s` proposé, **non appliqué** (configuration système de l'hôte, hors périmètre projet).
- **Redis** : volatilité **approuvée par l'humain le 2026-12-25** (cache dérivable, MongoDB source de vérité) ; le volume historique `redis_data` est conservé non monté. Le repli applicatif réel (try/except, `cached=false`, lecture MongoDB) est **implémenté et testé avec l'API (Mission 012)** ; **D-10** : TTL initial 300 s, clé `run_id` actif, fallback MongoDB, benchmark réel exécuté avec l'API. Redis n'a pas d'authentification dans le profil local (**D-15** : MVP local sans auth, loopback uniquement, non exposé).
- **MongoDB** : pas d'authentification dans le profil local (**D-15** : MVP local sans auth sur `127.0.0.1`, non exposé ; à revoir avant déploiement partagé/public).
- **Job pilote WordCount Java (T019a)** : implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (Mission 004, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme ; code `poc/wordcount/`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`). Le **PoC de lecture Parquet** (Mission 002, `poc/parquet-hadoop/`, job Java map-only non analytique) reste distinct ; **D-03/D-13** (Option A Java MapReduce natif Parquet, Job A Demande+Performance, Job B OD, 12 maps / 2 reduces mesurés) **sont closes définitivement (Mission 010)**. **Mission 009 (2026-12-29)** : Job A et Job B Java MapReduce natifs Parquet implémentés et exécutés sur le Lab B (`application_1798566101940_0001` et `_0002` `SUCCEEDED`, 12 maps / 2 reduces chacun ; rapport `docs/reviews/mission009-production-pipeline-report.md`).
- **Données 2025** : 12 fichiers + lookup chargés et vérifiés dans HDFS le 2026-12-25 (Mission 004, `src/ingestion/`, manifeste `SUCCEEDED` vérifié indépendamment ; détail `docs/reviews/mission004-hdfs-ingestion-report.md`) ; **Mission 009 (2026-12-29)** : couches dérivées `staging/`, `clean/`, `quarantine/` produites dans HDFS Lab B (12 fichiers chacune, 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés), agrégats publiés dans `aggregates/yellow_2025_v001/run_20261229T1842Z_m009_c/` et MongoDB `nyc_mobility` (état Mission 009 : 5 collections ; `forecast_hourly_zone` publiée depuis la Mission 014 avec 6 288 documents rétrospectifs 2025, portant le total à 6 collections), `features/exchange/` non utilisé par D-13 ; **D-04** : configuration métier/dev 128 MiB + RF selon environnement, labo B 1 MiB/RF=2, couches dérivées mesurées (préparation 813,1 s / pic RSS 247,6 MiB ; jobs 496,0 s et 342,4 s).
- **Sauvegarde/restauration** : procédure documentée et sauvegarde tar testée (lecture) ; **restauration MongoDB testée le 2026-12-31** (archive 125,9 Mo restaurée dans `nyc_mobility_restore_test_*`, comptages/`dbHash`/index identiques, source intacte ; **R-015a `CLOSED`**) et politique de sauvegarde définie au §3.6.1 (Mission 014.1, R-016) ; **la restauration de volumes HDFS reste non exécutée et est suivie comme R-015b `OPEN`** (Mission 014.2, à tester uniquement sur cible temporaire isolée avec validation préalable).
- **Configuration de démonstration** : `docker-compose.demo.yml` non créé ; API FastAPI (8 endpoints) et dashboard React/TypeScript + Recharts (5 vues) implémentés et vérifiés localement (Missions 011–014) ; **migration Kiri** (URL publique de démonstration en classe) à venir, planifiée dans `docs/17-migration-kiri-demonstration-publique.md`.
- **Environnement hôte** : pendant les tests, la charge hôte était élevée (~10–12), ce qui explique les temps de démarrage (~80 s) ; les healthchecks restent rapides en régime établi.
- **Documentation** : cahier des charges **Markdown v1.8 et PDF v1.8 régénérés le 2026-12-30** (Chromium headless, 28 pages A4, ~1,18 Mo) ; Mission 010 documentée dans `docs/reviews/mission010-global-audit-report.md` (état final consolidé) et clôture documentaire dans `docs/reviews/mission010c-final-closure-report.md` ; compléments post-audit 2026-12-30 : 87 tests unitaires Python, 37 tests JUnit Java, 5 tests d'intégration HDFS contre le Lab B, scans CVE (`pip-audit`/`trivy`) documentés, diagrammes 6/6 à jour, CI GitHub Actions `success` sur `539687a` (run `52776410451`) ; `curl`/`jq` rendus explicites dans les Dockerfiles Hadoop ; **images runtime reconstruites le 2026-12-30 avec `snappy-java 1.1.10.9`** (jar unique + WAR YARN, SHA-256 vérifié, scan Trivy 0 vuln `snappy-java`, non-régression Snappy/Parquet/Lab B, conteneurs Lab B recréés `healthy` sans perte de données, conteneur dev recréé arrêté sur la nouvelle image) ; vulnérabilités résiduelles de l'image de base tracées dans `docs/10-open-decisions-and-risks.md` §3 ; rapport `docs/reviews/runtime-snappy-java-remediation-2026-12-30.md`.

- **Durcissement images (2027-01-01)** : images Hadoop dev/Lab B reconstruites avec `apt-get -y upgrade`, 63 jars remplacés (SHA-256 vérifié, dont `commons-configuration2 2.15.1` / `commons-io 2.22.0` / `commons-lang3 3.20.0` / `commons-text 1.15.0` après correctif ABI) et WAR YARN reconstruit, non-régression Lab B et 37 tests JUnit + 5 tests d'intégration HDFS revalidés ; scans Trivy OS/jars/Python consignés (`reports/evidence/mission014-1/security-trivy-hardening.txt`), résiduels upstream documentés (R-013 `ACCEPTED`) ; la stack n'est pas exempte de vulnérabilités et reste limitée au loopback (D-15).

**Distinction explicite (mise à jour Mission 014.2) :** implémenté = compose + Dockerfile/entrypoint stabilisé, healthchecks, garde NameNode, Redis volatile, `restart`, limites mémoire ; **application API/cache/dashboard/prévision implémentée hors Docker** (aucune image API/frontend ni service Compose) ; approuvé par l'humain le 2026-12-25 = Redis sans persistance, garde `ALLOW_NAMENODE_FORMAT=1` ; testé OK = 10 tests infra ci-dessus, sauvegarde `tar` HDFS en lecture seule, repli applicatif Redis et scénarios de fiabilité (Missions 012/014.1), **restauration MongoDB** (R-015a, Mission 014.1) ; échoué = aucun échec bloquant ; **non testé = restauration des volumes HDFS (R-015b `OPEN`)** ; à examiner = override systemd (`TimeoutStopSec=60s`, analyse §3.8, non appliqué) ; conditions résiduelles = orchestration YARN/WebHDFS (R-031), tests HDFS hors CI (R-012), politique RF et mesures D-04, revue visuelle des diagrammes (R-029).
