# Environnement d'exécution Docker — inventaire et architecture envisagée

**Date :** 2026-12-15
**Décision :** D-02 est **retenue : Docker** pour le développement et l'exécution.
**Statut :** architecture **envisagée** ; aucun conteneur de la stack projet n'a été démarré ni testé de bout en bout. Ne pas présenter le cluster comme opérationnel.

## 1. Inventaire réel des images locales (2026-12-15)

Inventaire obtenu avec `docker images` (Docker CLI/daemon 29.10.1) et `docker image inspect` / inspection de configuration de `tp-hadoop:3.5.0` sans déploiement de service.

| Image | Présente | Informations réellement observées |
|---|---:|---|
| `tp-hadoop:3.5.0` | Oui | Image personnalisée construite à partir d'Apache Hadoop 3.5.0 (labels `org.opencontainers.image.version`/révision, JDK 17 `jdk17-u2404`, 2,2 GB). Entrypoint `/usr/local/bin/entrypoint.sh` : démarre `sshd`, formate le NameNode au premier démarrage (`/home/ubuntu/.data/hadoop/namenode`), puis lance `start-dfs.sh` et `start-yarn.sh` si `AUTO_START_HADOOP=1` (valeur par défaut). Configuration pseudo-distribuée : `fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=134217728` (128 MiB), `mapreduce.framework.name=yarn`, YARN local, 4096 Mo de mémoire et 2 vCores exposés, `hadoop-streaming-3.5.0.jar` présent dans `/opt/hadoop/share/hadoop/tools/lib/`. Ports exposés dans l'image : 9870, 9864, 8088, 8042. Répertoires de données : `/home/ubuntu/.data/hadoop/{tmp,namenode,datanode,yarn/local,yarn/log,logs,pids}`. |
| `apache/hadoop:3.5.0` | Oui | Image amont Apache Hadoop 3.5.0 (même base JDK 17, 2,18 GB), entrypoint `/opt/starter.sh`, configuration par défaut (non pseudo-distribuée prête à l'emploi). Utile comme référence/base, pas déployable telle quelle sans configuration. |
| `mongo:8.0` | Oui | MongoDB 8.0.38 (image officielle, `/data/db`, port 27017). |
| `tp04-mongodb:8.0` | Oui | Même MongoDB 8.0.38, encapsulée dans un compose de cours (`tp04-mongodb`, service `mongo`, port 27017). |
| `python:3.14-slim` | Oui | Base Python 3.14 slim (peut servir à l'outillage Python ; `pyarrow` n'y est pas vérifié). |
| `ubuntu:24.04` | Oui | Base Ubuntu. |
| **Redis** | **Non trouvée localement** | Aucune image `redis:*` parmi les images locales au 2026-12-15. **Redis est obligatoire pour la démonstration (exigence du professeur)** et sera déployé via Docker : tirer l'image officielle (tag à confirmer, ex. `redis:7-alpine` ou `redis:8`) lors de l'écriture du compose. Ne pas la déclarer présente tant que le tirage n'est pas exécuté. |
| **Dashboard / API** | **Non fournie** | Aucune image dédiée ; le framework API/dashboard est ouvert (D-09). |

Autres constats :
- Le dimensionnement HDFS de `tp-hadoop` (RF=1, block 128 MiB, 1 NameNode/1 DataNode) est une configuration de développement mono-nœud : elle ne démontre **pas** la tolérance aux pannes multi-nœuds.
- Le daemon Docker répond ; cela ne prouve pas que la stack projet démarre correctement. Aucun test de démarrage HDFS/YARN/MongoDB du projet n'a été réalisé.

## 2. Composants Hadoop réellement nécessaires

Pour le périmètre Demand-Performance en mode pseudo-distribué Docker :

| Composant | Nécessité | Commentaire |
|---|---|---|
| HDFS (NameNode, DataNode) | Oui | Stockage des couches `raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`. |
| YARN (ResourceManager, NodeManager) | Oui si MapReduce sur YARN | L'image `tp-hadoop` configure `mapreduce.framework.name=yarn`. |
| MapReduce + Hadoop Streaming | Oui | `hadoop-streaming-3.5.0.jar` est présent dans l'image. |
| `hdfs`/`hadoop` CLI | Oui | Chargement des fichiers, soumission des jobs. |
| Client Python + `pyarrow` | Oui | Profilage, harmonisation, conversion Parquet→échange. |
| SSH local | Fourni par l'image pour `start-dfs.sh`/`start-yarn.sh` | Détail d'implémentation de l'image, pas un composant applicatif. |
| Hive/Spark/HBase | Non | Hors besoin ; ne pas multiplier les technologies. |

## 3. Architecture Docker envisagée

### 3.1 Réseau

- Un réseau Docker bridge dédié, ex. `nyc-mob-net`, pour la stack projet.
- Les noms de service (`hadoop`, `mongodb`, `redis`, `api`) servent de noms d'hôte internes.
- **Exposition des ports :** aucune exposition publique par défaut pour MongoDB (27017) ni Redis ; l'interface web HDFS/YARN (9870, 8088, 8042, 9864) est utile en développement local mais doit rester liée à `127.0.0.1` si publiée.
- Aucune connexion à des réseaux externes non maîtrisés.

### 3.2 Volumes persistants

Les chemins listés sont ceux observés dans les images ; leur montage en volumes nommés est une **proposition à mettre en œuvre**, pas un état constaté.

| Volume | Point de montage | Contenu | Persistance visée |
|---|---|---|---|
| `hadoop_namenode` | `/home/ubuntu/.data/hadoop/namenode` | Métadonnées NameNode | Oui, indispensable (sans quoi le NameNode est reformaté/données perdues). |
| `hadoop_datanode` | `/home/ubuntu/.data/hadoop/datanode` | Blocs HDFS | Oui. |
| `hadoop_yarn_local` | `/home/ubuntu/.data/hadoop/yarn/local` | Données temporaires YARN | Optionnel ; purge/recréation possible mais persistance utile en dev. |
| `hadoop_logs` | `/home/ubuntu/.data/hadoop/logs` et `/home/ubuntu/.data/hadoop/yarn/log` | Logs | Optionnel. |
| `mongo_data` | `/data/db` | Base MongoDB | Oui. |
| `redis_data` (optionnel) | `/data` | Snapshot AOF/RDB éventuel | Redis est obligatoire pour la démonstration mais reste un cache dérivable : la persistance n'est pas critique, ce volume est optionnel. |

Remarque : `tp-hadoop` n'expose pas de `VOLUME` déclaré dans sa config inspectée ; le montage doit être ajouté dans le `compose` à écrire. Le chemin de données HDFS étant dans `/home/ubuntu/.data/hadoop`, vérifier les droits (utilisateur `ubuntu`/groupe `users`) avant montage.

### 3.3 Dépendances et ordre de démarrage

```text
hadoop (HDFS NameNode/DataNode + YARN) ──► MongoDB (indépendant, mais requis avant publication)
                                        └─► Redis (cache obligatoire en démonstration) ──► API (après MongoDB)
```

- Le script d'entrypoint de `tp-hadoop` formate le NameNode au premier démarrage et lance HDFS/YARN. Il faut attendre que le NameNode sorte du safe mode et que les DataNodes soient enregistrés (**healthcheck à définir**).
- **Contrôles de santé proposés (à implémenter et tester) :**
  - Hadoop : `hdfs dfsadmin -report` / `hdfs dfs -test -d /` et vérification des ports 9870/8088 ; l'entrypoint ne fournit pas de healthcheck natif.
  - MongoDB : `mongosh --eval "db.adminCommand('ping')"` (ou `mongosh` présent dans l'image officielle) sur 27017.
  - Redis (obligatoire en démonstration) : `redis-cli ping`.
  - API : endpoint `/health` (à implémenter).
- `depends_on` avec conditions de santé (`service_healthy`) à utiliser côté compose, mais un démarrage réussi devra être prouvé par des logs/commandes réels avant toute affirmation.

### 3.4 Séparation développement / démonstration

| Aspect | Développement | Démonstration |
|---|---|---|
| Configuration Hadoop | `tp-hadoop:3.5.0` mono-nœud, RF=1, block 128 MiB (valeurs de l'image), `AUTO_START_HADOOP=1` | Même image ou cluster école si disponible ; ne pas prétendre à la tolérance aux pannes |
| Données | Échantillon/sous-période pour itérer | Période retenue (D-01) ; volumes et temps mesurés |
| MongoDB | Instance locale sans auth exposée uniquement sur loopback | Instance dédiée, données issues du run de démonstration |
| Redis | Déployé et testé (obligatoire en démonstration) | Déployé et démontré avec mesures ; le benchmark peut révéler un bénéfice faible, à rapporter honnêtement (D-10) |
| Variables | `.env` local ignoré par Git, ports liés à `127.0.0.1` | Secrets hors Git, pas d'exposition publique |
| Manifests | `runs/{run_id}` indicatifs | `run_id`/`dataset_version` figés et traçables |

Les fichiers `docker-compose.dev.yml` et éventuel `docker-compose.demo.yml` (ou overlays) ne sont **pas encore créés** ; ils relèvent de la Phase 1 après validation D-04 et des règles de qualité.

## 4. Ce qui reste à vérifier avant de déclarer l'environnement opérationnel

1. Écrire le compose (ou les commandes de lancement), tirer l'image Redis officielle et démarrer réellement `tp-hadoop` + MongoDB + Redis.
2. Vérifier le formatage/redémarrage du NameNode avec volumes persistants (les données survivent-elles à un `docker compose down` sans `-v` ?).
3. Vérifier l'accès HDFS (`hdfs dfs -ls /`), la soumission d'un job Streaming minimal et l'accès YARN (UI/ports).
4. Vérifier MongoDB (`mongosh` ping + écriture/lecture) et l'absence d'exposition publique.
5. Vérifier les healthchecks et les dépendances.
6. Mesurer les ressources allouées (CPU/RAM/disque) et les consigner dans D-04.
7. Tirer l'image Redis officielle retenue et vérifier `redis-cli ping`, les tests miss/hit/TTL et le benchmark (D-10).

Tant que ces points ne sont pas exécutés avec sorties observées, l'environnement reste **prévu, non vérifié**.
