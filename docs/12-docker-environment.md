# Environnement d'exécution Docker — inventaire et architecture envisagée

**Date :** 2026-12-15 (révisé le 2026-12-22 : convention de nommage projet, périmètre 2025, job pilote WordCount Java)
**Décision :** D-02 est **retenue : Docker** pour le développement et l'exécution.
**Statut :** architecture **envisagée** ; aucun conteneur de la stack projet n'a été démarré ni testé de bout en bout. Ne pas présenter le cluster comme opérationnel.

## 1. Convention de nommage et inventaire des bases locales (2026-12-15)

**Convention projet :** les images et conteneurs du projet utilisent le préfixe `nyc-mobility-` :
- images cibles : `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-api:dev` (future) ; Redis utilise l'image officielle `redis:<tag à figer>` (D-10) ;
- conteneurs / services nommés : `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api` (les noms courts `hadoop`, `mongodb`, `redis`, `api` peuvent rester les noms de service internes du compose).

**Important :** les tags projet `nyc-mobility-*` sont les **noms cibles** à utiliser dans le compose ; ils n'ont pas encore été construits, tagués ni testés. L'inspection du 2026-12-15 a porté sur les **bases locales** suivantes, à partir desquelles ces images projet seront construites ou taguées.

Inventaire obtenu avec `docker images` (Docker CLI/daemon 29.10.1) et `docker image inspect` sans déploiement de service.

| Rôle projet | Image / tag projet cible | Base inspectée ou état local | Informations réellement observées |
|---|---|---|---|
| Hadoop / HDFS / YARN | `nyc-mobility-hadoop:3.5.0` | Base Apache Hadoop 3.5.0 (JDK 17 `jdk17-u2404`, 2,2 GB) présente localement | Configuration pseudo-distribuée : `fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=134217728` (128 MiB), `mapreduce.framework.name=yarn`, YARN local (4096 Mo, 2 vCores), `hadoop-streaming-3.5.0.jar` et JDK 17 présents. Entrypoint : démarre `sshd`, formate le NameNode au premier démarrage (`/home/ubuntu/.data/hadoop/namenode`), puis lance `start-dfs.sh` et `start-yarn.sh` si `AUTO_START_HADOOP=1` (défaut). Ports exposés : 9870, 9864, 8088, 8042. Données : `/home/ubuntu/.data/hadoop/{tmp,namenode,datanode,yarn/local,yarn/log,logs,pids}`. |
| Référence amont Hadoop | — | `apache/hadoop:3.5.0` présente | Image amont Apache Hadoop 3.5.0 (même base JDK 17, 2,18 GB), entrypoint `/opt/starter.sh`, configuration par défaut non pseudo-distribuée prête à l'emploi. Utile comme référence/base, pas déployable telle quelle sans configuration. |
| MongoDB | `nyc-mobility-mongodb:8.0` | Base officielle MongoDB 8.0.38 présente (`mongo:8.0`) | MongoDB 8.0.38, `/data/db`, port 27017. |
| Redis | `redis:<tag à figer>` (image officielle à tirer) | **Absente localement** | Aucune image `redis:*` parmi les images locales au 2026-12-15. **Redis est obligatoire pour la démonstration (exigence du professeur)** et sera déployé via Docker : tirer l'image officielle (tag à confirmer, ex. `redis:7-alpine` ou `redis:8`) lors de l'écriture du compose. Ne pas la déclarer présente tant que le tirage n'est pas exécuté. |
| Outillage Python | `python:3.14-slim` (optionnel) | Présente | Base Python 3.14 slim (peut servir à l'outillage Python ; `pyarrow` n'y est pas vérifié). |
| Base système | `ubuntu:24.04` | Présente | Base Ubuntu. |
| API / Dashboard | `nyc-mobility-api:dev` (future) | **Non fournie** | Aucune image dédiée ; le framework API/dashboard est ouvert (D-09). |

Autres constats :
- La configuration HDFS de la base Hadoop (RF=1, block 128 MiB, 1 NameNode/1 DataNode) est une configuration de développement mono-nœud : elle ne démontre **pas** la tolérance aux pannes multi-nœuds.
- Le daemon Docker répond ; cela ne prouve pas que la stack projet démarre correctement. Aucun test de démarrage HDFS/YARN/MongoDB du projet n'a été réalisé.
- Aucun conteneur de la stack projet n'a été créé ni démarré (noms cibles `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api`).

### 1.1 Ressources de la machine hôte (inventaire 2026-12-20, T010 partiel)

| Ressource | Valeur observée |
|---|---|
| CPU | 4 vCPU |
| RAM | 16 236 064 kB (~15,5 GiB) |
| Disque `/home` | 253,9 GB au total ; ~136,6 GB libres à l'inventaire du 2026-12-20, actualisé à ~139,2 GB libres le 2026-12-22 |
| Docker | CLI/daemon 29.10.1 |
| Python / DuckDB (profilage) | Python 3.12.14 via `uv` / DuckDB 2.0.1 |

Cet inventaire alimente D-04 mais **ne le tranche pas** : le dimensionnement HDFS (block size, réplication, volumes) reste à figer après démarrage Docker et mesure des couches dérivées.

## 2. Composants Hadoop réellement nécessaires

Pour le périmètre Demand-Performance 2025 en mode pseudo-distribué Docker :

| Composant | Nécessité | Commentaire |
|---|---|---|
| HDFS (NameNode, DataNode) | Oui | Stockage des couches `raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`, `validation/`. |
| YARN (ResourceManager, NodeManager) | Oui si MapReduce sur YARN | L'image cible `nyc-mobility-hadoop:3.5.0` hérite de `mapreduce.framework.name=yarn`. |
| MapReduce + Hadoop Streaming | Oui | `hadoop-streaming-3.5.0.jar` est présent dans la base Hadoop inspectée. |
| Job pilote **WordCount Java** | Oui (validation) | Jar `nyc-mobility-wordcount.jar` (API Java `org.apache.hadoop.mapreduce`, JDK 17) à compiler depuis le code source puis soumettre via `hadoop jar` sur un corpus texte HDFS. Valide Java/YARN/HDFS ; ne produit pas les agrégats analytiques. Non implémenté ni exécuté à ce jour. |
| `hdfs`/`hadoop` CLI | Oui | Chargement des fichiers, soumission des jobs (`hadoop jar`, Streaming). |
| Client Python + `pyarrow` | Oui | Profilage, harmonisation, conversion Parquet→échange. |
| SSH local | Fourni par l'image pour `start-dfs.sh`/`start-yarn.sh` | Détail d'implémentation de l'image, pas un composant applicatif. |
| Hive/Spark/HBase | Non | Hors besoin ; ne pas multiplier les technologies. |

## 3. Architecture Docker envisagée

### 3.1 Réseau

- Un réseau Docker bridge dédié, ex. `nyc-mob-net`, pour la stack projet.
- Les noms de service (`hadoop`, `mongodb`, `redis`, `api`) servent de noms d'hôte internes ; les `container_name` projet sont `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api`.
- **Exposition des ports :** aucune exposition publique par défaut pour MongoDB (27017) ni Redis ; l'interface web HDFS/YARN (9870, 8088, 8042, 9864) est utile en développement local mais doit rester liée à `127.0.0.1` si publiée.
- Aucune connexion à des réseaux externes non maîtrisés.

### 3.2 Volumes persistants

Les chemins listés sont ceux observés dans les bases locales ; leur montage en volumes nommés est une **proposition à mettre en œuvre**, pas un état constaté.

| Volume | Point de montage | Contenu | Persistance visée |
|---|---|---|---|
| `hadoop_namenode` | `/home/ubuntu/.data/hadoop/namenode` | Métadonnées NameNode | Oui, indispensable (sans quoi le NameNode est reformaté/données perdues). |
| `hadoop_datanode` | `/home/ubuntu/.data/hadoop/datanode` | Blocs HDFS | Oui. |
| `hadoop_yarn_local` | `/home/ubuntu/.data/hadoop/yarn/local` | Données temporaires YARN | Optionnel ; purge/recréation possible mais persistance utile en dev. |
| `hadoop_logs` | `/home/ubuntu/.data/hadoop/logs` et `/home/ubuntu/.data/hadoop/yarn/log` | Logs | Optionnel. |
| `mongo_data` | `/data/db` | Base MongoDB | Oui. |
| `redis_data` (optionnel) | `/data` | Snapshot AOF/RDB éventuel | Redis est obligatoire pour la démonstration mais reste un cache dérivable : la persistance n'est pas critique, ce volume est optionnel. |

Remarque : la base Hadoop n'expose pas de `VOLUME` déclaré dans sa config inspectée ; le montage doit être ajouté dans le `compose` à écrire. Le chemin de données HDFS étant dans `/home/ubuntu/.data/hadoop`, vérifier les droits (utilisateur `ubuntu`/groupe `users`) avant montage.

### 3.3 Dépendances et ordre de démarrage

```text
nyc-mobility-hadoop (HDFS NameNode/DataNode + YARN)
        ├──► nyc-mobility-mongodb (indépendant, mais requis avant publication)
        └──► nyc-mobility-redis (cache obligatoire en démonstration) ──► nyc-mobility-api (après MongoDB)
```

- Le script d'entrypoint de l'image Hadoop cible formate le NameNode au premier démarrage et lance HDFS/YARN. Il faut attendre que le NameNode sorte du safe mode et que les DataNodes soient enregistrés (**healthcheck à définir**).
- **Contrôles de santé proposés (à implémenter et tester) :**
  - Hadoop : `hdfs dfsadmin -report` / `hdfs dfs -test -d /` et vérification des ports 9870/8088 ; l'entrypoint ne fournit pas de healthcheck natif.
  - MongoDB : `mongosh --eval "db.adminCommand('ping')"` sur 27017.
  - Redis (obligatoire en démonstration) : `redis-cli ping`.
  - API : endpoint `/health` (à implémenter).
- `depends_on` avec conditions de santé (`service_healthy`) à utiliser côté compose, mais un démarrage réussi devra être prouvé par des logs/commandes réels avant toute affirmation.

### 3.4 Séparation développement / démonstration

| Aspect | Développement | Démonstration |
|---|---|---|
| Configuration Hadoop | `nyc-mobility-hadoop:3.5.0` mono-nœud, RF=1, block 128 MiB (valeurs de la base), `AUTO_START_HADOOP=1` | Même image ou cluster école si disponible ; ne pas prétendre à la tolérance aux pannes |
| Données | Échantillon / sous-période 2025 pour itérer | Périmètre retenu : **2025 uniquement** (D-01, 12 fichiers, 48 722 602 lignes) ; volumes et temps mesurés |
| MongoDB | `nyc-mobility-mongodb:8.0`, instance locale sans auth exposée uniquement sur loopback | Instance dédiée, données issues du run de démonstration |
| Redis | `nyc-mobility-redis` (image officielle à tirer), déployé et testé (obligatoire en démonstration) | Déployé et démontré avec mesures ; le benchmark peut révéler un bénéfice faible, à rapporter honnêtement (D-10) |
| WordCount Java | Job pilote `nyc-mobility-wordcount.jar` sur un corpus texte de validation HDFS | Peut être rejoué comme preuve de fonctionnement Java/YARN/HDFS, sans remplacer les agrégats Streaming |
| Variables | `.env` local ignoré par Git, ports liés à `127.0.0.1` | Secrets hors Git, pas d'exposition publique |
| Manifests | `runs/{run_id}` indicatifs | `run_id`/`dataset_version` figés et traçables |

Les fichiers `docker-compose.dev.yml` et éventuel `docker-compose.demo.yml` (ou overlays) ne sont **pas encore créés** ; ils relèvent de la Phase 1 après validation D-04 et des règles de qualité.

## 4. Ce qui reste à vérifier avant de déclarer l'environnement opérationnel

1. Écrire le compose (ou les commandes de lancement), tirer l'image Redis officielle et démarrer réellement `nyc-mobility-hadoop`, `nyc-mobility-mongodb` et `nyc-mobility-redis`.
2. Vérifier le formatage/redémarrage du NameNode avec volumes persistants (les données survivent-elles à un `docker compose down` sans `-v` ?).
3. Vérifier l'accès HDFS (`hdfs dfs -ls /`), compiler et soumettre le job pilote WordCount Java (`hadoop jar ... org.nycmobility.WordCount ...`) sur un corpus texte, puis vérifier l'accès YARN (UI/ports).
4. Vérifier MongoDB (`mongosh` ping + écriture/lecture) et l'absence d'exposition publique.
5. Vérifier les healthchecks et les dépendances.
6. Mesurer les ressources allouées (CPU/RAM/disque) et les consigner dans D-04.
7. Tirer l'image Redis officielle retenue et vérifier `redis-cli ping`, les tests miss/hit/TTL et le benchmark (D-10).

Tant que ces points ne sont pas exécutés avec sorties observées, l'environnement reste **prévu, non vérifié**.
