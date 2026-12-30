> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 006-A — Audit de provenance et réconciliation de l'environnement Hadoop multi-nœuds

- **Fenêtre d'audit** : 2026-12-28 23:31–23:34 UTC (horodatages ci-dessous en UTC).
- **Objet** : artefacts `docker-compose.lab-multinode.yml` et `docker/hadoop-multinode/`, conteneurs `nyc-mobility-lab-master` / `nyc-mobility-lab-worker1`, image, volumes et réseaux associés, état des autres conteneurs et mémoire hôte.
- **Modalité** : audit en lecture seule. Aucun démarrage, arrêt, suppression, nettoyage Docker, montage ou modification de volume, aucune modification de fichier existant, aucun commit ni push effectués par l'audit. Seul ce livrable a été créé.
- **Point de méthode** : l'état Git a changé **pendant** l'audit. Au début (23:31:38Z), les fichiers du labo étaient non suivis ; à 23:33Z, ils étaient dans le commit `f812ad8`, poussé sur `origin/main` (reflog `origin/main` à 23:32:20Z), avec deux documents modifiés. Ce changement est externe à l'audit et est consigné ci-dessous comme un fait de provenance.

---

## 1. Résumé exécutif

1. **Provenance des fichiers établie** : `docker-compose.lab-multinode.yml` et `docker/hadoop-multinode/` (9 fichiers) ont été créés dans le dépôt entre **23:21:15Z et 23:22:00Z**, immédiatement avant la construction de l'image `nyc-mobility-hadoop-lab:3.5.0` à **23:22:16–17Z**. Aucun historique Git antérieur n'existe : ils ont été ajoutés par le commit **`f812ad8`** (auteur `Julius`, 23:32:15Z), qui ajoute aussi une entrée dans `docs/10-open-decisions-and-risks.md` et modifie `docs/reviews/mission005-multinode-hadoop-study.md`.
2. **Lien fichiers → image → conteneurs vérifié** : les configurations et l'entrypoint présents dans l'image sont **bit à bit identiques** (SHA-256) aux fichiers du dépôt ; les conteneurs portent les labels Compose du projet `nyc-mobility-lab-multinode`, le chemin absolu du fichier Compose et des `config-hash` égaux à ceux du Compose courant.
3. **État des conteneurs du labo** : `nyc-mobility-lab-master` a démarré à 23:22:57Z, lancé NameNode + ResourceManager, mais n'a jamais atteint l'état `healthy` avant d'être arrêté. `nyc-mobility-lab-worker1` est resté `Created` et n'a **jamais démarré**. Aucun worker2/worker3 n'a été créé. **Aucune expérience E1–E10 ni validation A_lab n'a eu lieu.**
4. **Cause de l'arrêt du maître** : les événements Docker montrent un envoi groupé de **SIGTERM (signal 15) à 23:25:08Z** vers `nyc-mobility-redis`, `nyc-mobility-mongodb`, `nyc-mobility-lab-master` et `nyc-mobility-hadoop`, suivi de sorties propres (`exit 0`, `OOMKilled=false`). L'arrêt provient donc d'une **action externe groupée** (confirmée par l'utilisateur pour les conteneurs TLC), **pas** d'un OOM ni de la commande Compose du labo. Compose a ensuite signalé l'échec de démarrage de `worker1` faute de maître `healthy`.
5. **Isolation respectée** : seuls les volumes `lab_*` et le réseau `nyc-mob-lab-net` sont montés/attachés aux conteneurs du labo ; aucun volume `hadoop_*`, `mongo_data` ou `redis_data` n'est référencé. Les ressources TLC (volumes créés le 2026-12-22, réseau `nyc-mob-net`) sont distinctes et n'ont pas été modifiées par l'audit.
6. **Architecture globalement conforme à l'étude Mission 005**, avec des points à trancher avant reprise : démarrage du maître lent sous `cpus: 0.5` et healthcheck jamais sain dans l'essai ; `MemorySwap` effectif = 2 × `mem_limit` (3 Gi / 4 Gi) ; `dfs.replication=2` par défaut y compris pour C alors que l'étude prévoyait 3 pour C ; `capacity-scheduler` ajusté à `maximum-am-resource-percent=0.5` ; aucun test de la garde de formatage, des workers, de HDFS ni de YARN.
7. **Mémoire hôte (23:33Z)** : tous conteneurs arrêtés ou `Created`, `free -h` = **8,4 Gi utilisés / 7,1 Gi disponibles**, swap **1,0 Gi utilisé**, aucun OOM noyau récent. La charge restante est celle des applications de bureau. En pire cas « toutes limites atteintes » : marge théorique B ≈ **1,6 Gi**, C standard ≈ **−0,4 Gi**, C économe ≈ **0,35 Gi** — C est à exclure dans ces conditions, B reste serré.
8. **Décision** : ne pas reprendre directement par B ou C. Proposition de reprise en fin de rapport : valider le baseline, refaire une mesure mémoire, reprendre **A_lab uniquement**, puis B après stabilité, puis C seulement si la marge mémoire le permet.

---

## 2. Provenance des fichiers du laboratoire

### 2.1 Chronologie établie

| Heure UTC | Événement | Preuve |
|---|---|---|
| 23:21:15Z | Création de `docker/hadoop-multinode/conf/capacity-scheduler.xml` | `stat` mtime |
| 23:21:50Z | Création de `Dockerfile`, `entrypoint.sh` et des 5 autres fichiers `conf/` | `stat` mtime |
| 23:22:00Z | Création de `docker-compose.lab-multinode.yml` | `stat` mtime |
| 23:22:16–17Z | Construction de l'image `nyc-mobility-hadoop-lab:3.5.0` (`sha256:b8fa4d56…`) | `docker image inspect`, `docker history` |
| 23:22:22Z | Création du réseau `nyc-mob-lab-net` et des volumes `lab_namenode`, `lab_logs_master` | `docker network/volume inspect` |
| 23:22:49Z | NameNode du labo formaté dans `lab_namenode` | `VERSION` : `#Mon Dec 28 23:22:49 UTC 2026`, `clusterID=CID-2d6f04f8-…` |
| 23:22:57Z | Création des conteneurs `nyc-mobility-lab-master` et `nyc-mobility-lab-worker1` et des volumes `lab_worker1_*` | `docker inspect` |
| 23:22:57.649Z | Démarrage effectif du maître | `State.StartedAt` |
| 23:25:08Z | SIGTERM (signal 15) groupé sur `redis`, `mongodb`, `lab-master`, `hadoop` | `docker events` |
| 23:25:16.800Z | Sortie du maître (`exit 0`, `OOMKilled=false`) | `docker inspect` |
| 23:25:25.850Z | Sortie de `nyc-mobility-hadoop` (`exit 0`) | `docker inspect` |
| 23:32:15Z | Commit `f812ad8` ajoutant les fichiers du labo et modifiant `docs/10` et l'étude | `git show` |
| 23:32:20Z | Mise à jour de `origin/main` (reflog local) | `git reflog show origin/main` |

### 2.2 État Git avant/après

Au début de l'audit (23:31:38Z) :

```text
$ git status --short
 M docs/10-open-decisions-and-risks.md
 M docs/reviews/mission005-multinode-hadoop-study.md
?? docker-compose.lab-multinode.yml
?? docker/hadoop-multinode/

$ git log --all --oneline -- docker-compose.lab-multinode.yml docker/hadoop-multinode
(aucune sortie)
```

La commande `grep` sur le dépôt ne trouvait aucune référence à `lab-multinode`, `hadoop-multinode`, `nyc-mobility-lab`, `nyc-mob-lab-net` ou `lab_namenode` en dehors de ces nouveaux fichiers et d'une mention conceptuelle dans `docs/10-open-decisions-and-risks.md` (entrée Mission 005). Les fichiers n'étaient pas ignorés par Git.

À 23:33:27Z :

```text
$ git log -1 --format='%H | %an | %aI | %s'
f812ad8e939dfa57c604ab4c4fbdd019e5923026 | Julius <fkinaninkaya@gmail.com> | 2026-12-28T23:32:15Z | Add multi-node Hadoop setup with Docker Compose

$ git show --name-status --format='' f812ad8
A  docker-compose.lab-multinode.yml
A  docker/hadoop-multinode/Dockerfile
A  docker/hadoop-multinode/conf/capacity-scheduler.xml
A  docker/hadoop-multinode/conf/core-site.xml
A  docker/hadoop-multinode/conf/hadoop-env.sh
A  docker/hadoop-multinode/conf/hdfs-site.xml
A  docker/hadoop-multinode/conf/mapred-site.xml
A  docker/hadoop-multinode/conf/yarn-site.xml
A  docker/hadoop-multinode/entrypoint.sh
M  docs/10-open-decisions-and-risks.md
M  docs/reviews/mission005-multinode-hadoop-study.md
```

Le commit contient 11 fichiers modifiés (760 insertions, 7 suppressions). Les fichiers du labo y sont ajoutés en tant que nouveaux fichiers ; le commit ne touche pas `docker-compose.dev.yml` ni les configurations TLC. Le reflog local indique une mise à jour de `origin/main` à 23:32:20Z ; l'audit n'a effectué ni ce commit ni ce push.

### 2.3 Fichiers et empreintes

| Fichier | Taille | mtime UTC | SHA-256 |
|---|---:|---|---|
| `docker-compose.lab-multinode.yml` | 4 892 o | 23:22:00.492 | `352f228d38cac204b9ee8796f90efca1abebde5df6a22dc341622ff1b5b8d91e` |
| `docker/hadoop-multinode/Dockerfile` | 1 308 o | 23:21:50.774 | `fc1a0f6a1bed2351bbebb44e82de6b3fc4563243b125ce0f97f3733ce4d6cc5a` |
| `docker/hadoop-multinode/entrypoint.sh` | 2 901 o | 23:21:50.794 | `102a9e97e426cd1952bca304b43dd1d788567fa43e6ceb89fde03d439a5bc8e9` |
| `docker/hadoop-multinode/conf/capacity-scheduler.xml` | 9 213 o | 23:21:15.263 | `96a671c5a8cf978d6dca67cb09b05dd8ba7e38c355f67ba4482289e41d258ed0` |
| `docker/hadoop-multinode/conf/core-site.xml` | 523 o | 23:21:50.793 | `9d01b39a969b290588ded829c23960ee816cf9a6296c672565c6116eb4740d1f` |
| `docker/hadoop-multinode/conf/hadoop-env.sh` | 751 o | 23:21:50.815 | `c9c4c58cdb1063e0c71982fcd2c406e2963b4ee80724dcc0589f764ff9f7077e` |
| `docker/hadoop-multinode/conf/hdfs-site.xml` | 1 251 o | 23:21:50.793 | `ab88cadb86a5b36b63c8dc9d7ebd004e317af953b66fa27c17000475c82bb0cf` |
| `docker/hadoop-multinode/conf/mapred-site.xml` | 1 857 o | 23:21:50.793 | `066ca7d2b1fd66a049aeed845fc19d1bba64102c62b4b37de85c8bb79f7673d6` |
| `docker/hadoop-multinode/conf/yarn-site.xml` | 1 896 o | 23:21:50.793 | `4b4c34ed8eb543cbf521f9c0fc19cc64a13106e502ccd8cf1a1d1889d021a9d0` |

### 2.4 Chaîne de causalité fichiers → image → conteneurs

- L'image `nyc-mobility-hadoop-lab:3.5.0` a été construite à partir du contexte `./docker/hadoop-multinode` (`Dockerfile` : `FROM apache/hadoop:3.5.0`, copie des 6 fichiers `conf/` et de `entrypoint.sh`, `chmod 0755`, variables d'environnement, `USER ubuntu`).
- `docker history` montre les couches `COPY conf/...`, `COPY entrypoint.sh`, `RUN chmod`, `ENV`, `USER ubuntu`, `ENTRYPOINT`, `CMD ["sleep","infinity"]` datées du 23:22:16–17Z.
- Les fichiers extraits de l'image (lecture via le conteneur arrêté) ont les **mêmes SHA-256** que les fichiers du dépôt :

```text
core-site.xml          match=YES
hdfs-site.xml          match=YES
yarn-site.xml          match=YES
mapred-site.xml        match=YES
capacity-scheduler.xml match=YES
hadoop-env.sh          match=YES
entrypoint             match=YES
```

- Les conteneurs utilisent l'image `sha256:b8fa4d56c2f11270acda8d7cc419def0d5c010f66eda548a38d8234aa820d847`.
- Labels Compose des conteneurs :

```text
com.docker.compose.project = nyc-mobility-lab-multinode
com.docker.compose.project.config_files = /home/julius/.../docker-compose.lab-multinode.yml
com.docker.compose.service = master | worker1
com.docker.compose.version = 5.8.1
com.docker.compose.config-hash (master)  = 317eece0bf748df7eaa9d5ec6f89bab550299a35ce0a710fb180dcb4705bc1c4
com.docker.compose.config-hash (worker1) = 74f160647265f04d46f6080d0aa5e68c9cc2ce5b7ca1223ba9c2f4e6b9896a1a
```

Les hashes courants calculés par `docker compose -f docker-compose.lab-multinode.yml config --hash '*'` sont identiques pour `master` et `worker1`. Les conteneurs ont donc bien été créés à partir du fichier Compose et de l'image actuels.

**Incertitude de provenance** : le commit `f812ad8` attribue l'ajout à `Julius`, et les horodatages établissent la chaîne fichier → image → conteneur. Le processus outil exact ayant produit les fichiers avant le commit n'est pas enregistré dans Git (pas de blame antérieur au commit) ; cette attribution ne peut pas être davantage précisée par les seuls artefacts.

---

## 3. Conteneurs du laboratoire

### 3.1 État et configuration

| Élément | `nyc-mobility-lab-master` | `nyc-mobility-lab-worker1` |
|---|---|---|
| ID | `e687af4e6926…` | `53e99fd19ed8…` |
| Image | `nyc-mobility-hadoop-lab:3.5.0` | même image |
| Créé | 23:22:57.065Z | 23:22:57.355Z |
| État | **exited**, `ExitCode=0`, `OOMKilled=false`, `RestartCount=0` | **created**, jamais démarré (`StartedAt=0001-01-01T00:00:00Z`) |
| Health | **unhealthy** (jamais observé sain) | aucun healthcheck exécuté |
| StartedAt / FinishedAt | 23:22:57.649Z / 23:25:16.800Z | — / — |
| Rôle | `LAB_ROLE=master` (NameNode + ResourceManager) | `LAB_ROLE=worker` (DataNode + NodeManager) |
| Limite mémoire | 1 536 MiB (`Memory=1610612736`) | 2 048 MiB (`Memory=2147483648`) |
| `MemorySwap` | 3 Gi (`3221225472`) = **2 × Memory** | 4 Gi (`4294967296`) = **2 × Memory** |
| CPU | `NanoCpus=500000000` (0,5 vCPU) | `NanoCpus=1000000000` (1,0 vCPU) |
| `PidsLimit` | `None` | `None` |
| `restart` | `no` | `no` |
| `StopTimeout` | 45 s (`stop_grace_period`) | 45 s |
| Ports publiés (loopback) | `127.0.0.1:19870→9870`, `127.0.0.1:18088→8088` | `127.0.0.1:19864→9864`, `127.0.0.1:18042→8042` |
| Montages | `lab_namenode` → `/home/ubuntu/.data/hadoop/namenode` ; `lab_logs_master` → `/home/ubuntu/.data/hadoop/logs` | `lab_worker1_datanode` → `…/datanode` ; `lab_worker1_yarn_local` → `…/yarn/local` ; `lab_worker1_yarn_log` → `…/yarn/log` ; `lab_logs_worker1` → `…/logs` |
| Réseau | `nyc-mob-lab-net` (alias `master`, `nyc-mobility-lab-master`) | `nyc-mob-lab-net` (alias `worker1`, `nyc-mobility-lab-worker1`) |
| Entrée / commande | `/usr/local/bin/lab-entrypoint.sh` / `sleep infinity` | idem |
| Utilisateur / hostname | `ubuntu` / `master` | `ubuntu` / `worker1` |
| Dépendance | — | `depends_on: master: service_healthy` |

- `worker2` et `worker3` n'existent pas comme conteneurs : ils ne sont déclarés que dans Compose avec les profils `["b","c"]` et `["c"]`. Aucun `up --profile b` ou `--profile c` n'a été exécuté. Leurs volumes (`lab_worker2_*`, `lab_worker3_*`, `lab_logs_worker2/3`) sont absents.
- Le healthcheck du maître vérifie NameNode `State=active`, `FSState=Operational` et RM `state=STARTED` (sans exiger de DataNode) ; celui du worker vérifie DataNode `ActorState=RUNNING` et NM `nodeHealthy=true`. Configuration : intervalle 10 s, timeout 10 s, `start_period` 60 s (maître) / 30 s (worker), retries 18 / 12.

### 3.2 Chronologie d'exécution du maître

Extraits des logs (volume `lab_logs_master`, lus via `docker cp` sans démarrer le conteneur) :

```text
NAMENODE
STARTUP_MSG: Starting NameNode
2026-12-28 23:24:58 INFO  StateChange:411 - STATE* Leaving safe mode after 0 secs
2026-12-28 23:24:59 INFO  NameNode:1036 - NameNode RPC up at: master/172.19.0.2:9000.
2026-12-28 23:25:15 ERROR NameNode:58 - RECEIVED SIGNAL 15: SIGTERM
2026-12-28 23:25:15 INFO  NameNode:822 - SHUTDOWN_MSG:
SHUTDOWN_MSG: Shutting down NameNode at master/172.19.0.2

RESOURCE MANAGER
STARTUP_MSG: Starting ResourceManager
2026-12-28 23:25:09 ERROR ResourceManager:58 - RECEIVED SIGNAL 15: SIGTERM
2026-12-28 23:25:10 INFO  ResourceManager:1596 - Transitioning to active state
```

- Le NameNode a mis **~122 s** entre le démarrage du conteneur (23:22:57Z) et la disponibilité de son RPC (23:24:59Z) ; le RM n'était encore qu'en transition active que juste avant/pendant l'arrêt.
- Derniers contrôles de santé conservés par Docker :

```text
Health unhealthy
23:24:16Z exit=1  curl: (28) Operation timed out after 5002 milliseconds with 0 bytes received
23:24:33Z exit=1  (sortie vide)
23:24:46Z exit=1  (sortie vide)
23:24:58Z exit=1  curl: (28) Operation timed out after 5001 milliseconds with 0 bytes received
23:25:16Z exit=1  curl: (7) Failed to connect to localhost port 9870 after 0 ms: Couldn't connect to server
```

- Logs stdout du conteneur : démarrage NameNode, démarrage ResourceManager, avertissements `YARN_LOG_DIR has been replaced by HADOOP_LOG_DIR` (doublon de configuration sans impact fonctionnel apparent), puis arrêt gracieux ResourceManager puis NameNode.
- La sortie de `docker compose up -d` observée à 23:25Z :

```text
Container nyc-mobility-lab-master Started
Container nyc-mobility-lab-master Waiting
Container nyc-mobility-lab-master Error dependency master failed to start
Container nyc-mobility-lab-worker1 not started: condition "service_healthy" of service "master" not met
dependency failed to start: container nyc-mobility-lab-master exited (0)
```

- **Événements Docker d'arrêt** (23:24–23:26Z) :

```text
23:25:08Z kill signal=15  nyc-mobility-redis
23:25:08Z kill signal=15  nyc-mobility-lab-master
23:25:08Z kill signal=15  nyc-mobility-mongodb
23:25:08Z kill signal=15  nyc-mobility-hadoop
23:25:08Z stop/die exit=0 nyc-mobility-redis
23:25:08Z stop/die exit=0 nyc-mobility-mongodb
23:25:17Z stop/die exit=0 nyc-mobility-lab-master
23:25:26Z stop/die exit=0 nyc-mobility-hadoop
```

**Lecture causale** : les quatre conteneurs en marche ont reçu SIGTERM au même instant (23:25:08Z), vraisemblablement par une commande d'arrêt externe groupée ; l'utilisateur a confirmé avoir arrêté lui-même les conteneurs TLC. Le maître du labo a traité le signal dans son entrypoint et s'est arrêté proprement (`exit 0`). Ce n'est ni un OOM (`OOMKilled=false`, aucune ligne OOM noyau), ni un arrêt déclenché par un nettoyage Compose. Compose a constaté la sortie du maître alors qu'il attendait `service_healthy` et n'a donc jamais démarré `worker1`.

**Point non démontré** : le healthcheck n'a jamais été observé sain, et le maître a été arrêté avant d'avoir une fenêtre stable. Le démarrage anormalement long (~2 min pour le RPC NameNode) survient avec `cpus: 0.5` et un hôte chargé (charge ~3 sur 4 threads, conteneur TLC Hadoop actif à ~188 % CPU avant son arrêt). La part exacte entre limite CPU, contention hôte et timeouts de healthcheck ne peut pas être quantifiée sans un essai contrôlé ; **il ne faut pas conclure que le healthcheck est fonctionnellement incorrect**, ni qu'il suffit à expliquer l'échec.

### 3.3 NameNode du labo

- Volume `lab_namenode` : `VERSION` daté `Mon Dec 28 23:22:49 UTC 2026`, `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `layoutVersion=-67`.
- Taille constatée : `lab_namenode` 1,049 Mo, `lab_logs_master` 79,34 ko ; **aucun volume DataNode n'a de données** (tous les `lab_worker*` à 0 o).
- Le NameNode a été formaté **avant** le démarrage du conteneur, dans son volume dédié. Aucun reformatage ultérieur n'est observé ; la garde `ALLOW_NAMENODE_FORMAT=1` et l'option `--format-namenode` sont présentes dans l'entrypoint (refus de formatage automatique si `VERSION` absent et variable non égale à `1`). Le chemin de formatage n'a toutefois pas été testé par un scénario de refus dans cet audit.

---

## 4. Réseaux et volumes associés

### 4.1 Réseaux

| Réseau | ID | Créé | Labels | Conteneurs actifs |
|---|---|---|---|---|
| `nyc-mob-lab-net` | `9ca5ae93ada9727210e27a5a092f85d58accfe43222171f2f24b0768e203fd15` | 23:22:22.732Z | `project=nyc-mobility-lab-multinode`, `network=nyc-mob-lab-net`, `config-hash=566714f0…` | aucun (conteneurs arrêtés/créés) |
| `nyc-mob-net` | `dbd392b1bd9fcf68f62314999ffdda3282a9b32cd5233ad9c6870df1064e2d8d` | 2026-12-25T08:46:52Z | `project=nyc-mobility`, `network=nyc-mob-net`, `config-hash=8048c27b…` | aucun (conteneurs arrêtés) |

Les deux réseaux sont distincts (noms, IDs, projets, dates de création). `nyc-mob-lab-net` n'a aucun endpoint actif car aucun conteneur n'est en marche.

### 4.2 Volumes

| Volume | Créé | Taille (`docker system df -v`) | Labels / destination |
|---|---|---:|---|
| `lab_namenode` | 23:22:22Z | 1,049 Mo | projet `nyc-mobility-lab-multinode` ; monté dans master sur `…/namenode` |
| `lab_logs_master` | 23:22:22Z | 79,34 ko | projet labo ; monté dans master sur `…/logs` |
| `lab_worker1_datanode` | 23:22:57Z | 0 o | projet labo ; monté dans worker1 sur `…/datanode` |
| `lab_worker1_yarn_local` | 23:22:57Z | 0 o | projet labo ; worker1 `…/yarn/local` |
| `lab_worker1_yarn_log` | 23:22:57Z | 0 o | projet labo ; worker1 `…/yarn/log` |
| `lab_logs_worker1` | 23:22:57Z | 0 o | projet labo ; worker1 `…/logs` |
| `lab_worker2_*`, `lab_worker3_*`, `lab_logs_worker2/3` | — | **ABSENTS** | profils b/c jamais exécutés |

Volumes TLC existants (créés le 2026-12-22T16:21:40Z, labels `com.docker.compose.project=nyc-mobility`) : `hadoop_namenode` (12,72 Mo), `hadoop_datanode` (839,3 Mo), `hadoop_logs` (18,89 Mo), `hadoop_yarn_local` (0 o), `hadoop_yarn_log` (0 o), `mongo_data` (239,4 Mo), `redis_data` (571 o). Aucun n'est monté dans un conteneur du labo ; les montages du labo ne contiennent que des volumes `lab_*`.

### 4.3 Autres conteneurs et intégrité TLC

| Conteneur | Image | État actuel | Exit | OOM | Restart | Fin |
|---|---|---|---:|---|---|---|
| `nyc-mobility-lab-master` | `nyc-mobility-hadoop-lab:3.5.0` | exited, health `unhealthy` | 0 | false | `no` | 23:25:16.800Z |
| `nyc-mobility-lab-worker1` | `nyc-mobility-hadoop-lab:3.5.0` | created (jamais démarré) | 0 | false | `no` | — |
| `nyc-mobility-hadoop` | `nyc-mobility-hadoop:3.5.0` | exited, health `unhealthy` | 0 | false | `unless-stopped` | 23:25:25.850Z |
| `nyc-mobility-mongodb` | `nyc-mobility-mongodb:8.0` | exited, health `unhealthy` | 0 | false | `unless-stopped` | 23:25:08.592Z |
| `nyc-mobility-redis` | `redis:8.8` | exited, health `unhealthy` | 0 | false | `unless-stopped` | 23:25:08.557Z |
| `olist-postgres` | `postgres:15` | exited (déjà arrêté depuis ~45 h) | 0 | false | `no` | 2026-12-27T02:37:30Z |

- Les trois conteneurs TLC utilisent le projet Compose `nyc-mobility` et le fichier `docker-compose.dev.yml` ; leurs montages et réseaux sont inchangés. Ils ont été arrêtés par l'action externe du 23:25:08Z confirmée par l'utilisateur, sans suppression ni retrait de volumes.
- L'état interne HDFS de la stack TLC n'a pas été réinterrogé pendant cet audit (conteneur arrêté) ; les tailles de volumes et l'état `exited (0)` sont les seules vérifications effectuées ici. Aucune commande de l'audit n'a modifié ces volumes, ce réseau ou ces conteneurs.
- Aucun port du labo n'écoute actuellement (`ss -ltn` : aucun des ports 19870/18088/19864/18042/19865/18043/19866/18044).

---

## 5. Comparaison avec la conception Mission 005

Référence : `docs/reviews/mission005-multinode-hadoop-study.md` (topologies A_lab/B/C, §3.3–3.6, §5.2, §6, §7.2).

### 5.1 Conformités constatées

| Sujet | Conception Mission 005 | Artefacts du labo | Constat |
|---|---|---|---|
| Projet / réseau / volumes | `nyc-mobility-lab-multinode`, `nyc-mob-lab-net`, volumes `lab_*`, aucun volume Mission 001 | Projet Compose éponyme, réseau dédié, 6 volumes `lab_*` distincts | **Conforme** |
| Nommage / topologies | master + worker1 (A_lab) ; + worker2 (B) ; + worker3 (C) ; conteneurs `nyc-mobility-lab-*` | `master`, `worker1` par défaut ; `worker2` profils `b,c` ; `worker3` profil `c` | **Conforme** |
| Rôles | maître : NameNode + ResourceManager ; worker : DataNode + NodeManager ; pas de SecondaryNameNode ; pas de NM sur le maître | `LAB_ROLE=master` démarre NN + RM ; `LAB_ROLE=worker` démarre DN + NM | **Conforme** (un seul point d'entrée, variable `LAB_ROLE` au lieu de `HADOOP_ROLE`) |
| Image | base `apache/hadoop:3.5.0`, image de labo `nyc-mobility-hadoop-lab:3.5.0`, config centralisée | Image dédiée construite depuis `docker/hadoop-multinode`, image Mission 001 séparée | **Conforme** |
| HDFS de base | `fs.defaultFS=hdfs://master:9000`, blocksize `1048576`, recheck `30000`, réplication par défaut 2 ou 3, noms de nœuds via DNS Docker | `fs.defaultFS=hdfs://master:9000`, `dfs.blocksize=1048576`, `dfs.namenode.heartbeat.recheck-interval=30000`, `dfs.replication=2`, `master:9000`, WebHDFS activé | **Conforme avec écart C** (voir §5.2) |
| Répertoires de données | volume distinct par DataNode, `lab_namenode` sur le maître | `lab_namenode` et volumes DataNode/YARN/logs distincts, chemins `/home/ubuntu/.data/hadoop/...` | **Conforme sur l'isolation** ; chemins adaptés à l'image de base (l'étude proposait `/data/lab/...` à titre d'exemple) |
| YARN | 1024 Mo / 2 vCores par worker, max allocation 1024 Mo / 2 vCores, min allocation 128 ou 256 Mo, shuffle, vmem-check false, pmem-check true | `resource.memory-mb=1024`, `cpu-vcores=2`, min 128, max 1024/2, `mapreduce_shuffle`, vmem false, pmem true | **Conforme** (choix min = 128 Mo) |
| MapReduce | AM 256–384 Mo, maps/reduces 256–384 Mo, `-Xmx` ≈ 75–80 %, split ≈ 1 MiB à vérifier par compteurs | AM 256 Mo (`-Xmx192m` = 75 %), maps/reduces 384 Mo (`-Xmx288m` = 75 %), split min/max 1 048 576 | **Conforme sur le papier**, non testé |
| Heaps JVM | NN 512 Mo, RM 512 Mo, DN 256 Mo, NM 256 Mo | `HDFS_NAMENODE_OPTS=-Xmx512m`, `YARN_RESOURCEMANAGER_OPTS=-Xmx512m`, `HDFS_DATANODE_OPTS=-Xmx256m`, `YARN_NODEMANAGER_OPTS=-Xmx256m` | **Conforme** |
| Limites / CPU | maître 1,5 Gi, `cpus` 0,5–1,0 ; worker 2 Gi, 1,0 vCPU ; total B 5,5 Gi / C 7,5 Gi | master 1 536 MiB / 0,5 vCPU ; workers 2 048 MiB / 1,0 vCPU | **Conforme sur les limites**, `MemorySwap` non plafonné à la RAM (voir §5.2) |
| Ports | loopback uniquement, ports distincts de la stack TLC | 127.0.0.1:19870/18088 (master), 19864/18042 (worker1), 19865/18043 (worker2), 19866/18044 (worker3) | **Conforme** |
| Healthchecks | maître : NN actif + FSState Operational + RM STARTED sans exiger de DataNode ; worker : DN + NM ; ordre de démarrage par `service_healthy` | Healthchecks Compose conformes à cette logique ; `depends_on: master: service_healthy` | **Conforme sur la spécification**, jamais validé en exécution stable |
| Arrêt gracieux / redémarrage | piège SIGTERM/SIGINT, arrêt inverse, `stop_grace_period` 45 s, `restart: no` recommandé | Entrypoint avec trap, arrêt RM→NN / NM→DN, `stop_grace_period: 45s`, `restart: "no"` | **Conforme** ; seul l'arrêt master a été observé (exit 0), worker non testé |
| Formatage NameNode | explicite, unique, garde `ALLOW_NAMENODE_FORMAT=1`, jamais automatique | `entrypoint.sh --format-namenode`, garde présente, `VERSION` unique daté 23:22:49Z | **Conforme** ; formatage effectué dans `lab_namenode` uniquement |

### 5.2 Écarts, choix non documentés et risques de conception

1. **Réplication par défaut en C** : la config partagée fixe `dfs.replication=2` pour tous les profils, alors que l'étude prévoit `dfs.replication=3` comme défaut de C. Pour A_lab, l'écriture en RF=1 devra être explicite ; pour C, RF=3 devra être obtenu par surcharge ou `-setrep` et documenté, sinon C ne sera pas conforme à l'attendu. Aucune expérience n'ayant eu lieu, ceci n'a pas encore eu d'effet.
2. **`MemorySwap` = 2 × `mem_limit`** : l'inspection montre `MemorySwap=3 Gi` pour le maître (limite 1,5 Gi) et `4 Gi` pour le worker (limite 2 Gi), car `memswap_limit` n'est pas fixé. Le budget de l'étude porte sur les limites mémoire ; en cas de pression, ces conteneurs peuvent utiliser jusqu'à 1,5–2 Gi de swap/zram supplémentaires, ce qui peut masquer la pression et fausser les mesures de latence (l'étude dit de ne pas compter sur zram). C'est un écart d'implémentation à décider avant la reprise (fixer `memswap_limit` à la limite ou l'assumer explicitement).
3. **`capacity-scheduler.xml` : `maximum-am-resource-percent=0.5`** (au lieu du défaut de l'image à 0,1). L'adaptation est cohérente avec le besoin d'allouer une AM de 256 Mo sur une capacité de 1024 Mo (0,1 × 1024 = 102,4 Mo serait insuffisant), mais ce réglage n'est pas mentionné dans l'étude et n'a pas été validé par un job.
4. **Démarrage du maître / healthcheck** : `cpus: 0.5` est dans la plage autorisée par l'étude (0,5–1,0), mais l'essai a montré ~122 s avant le RPC NameNode et aucun healthcheck sain avant l'arrêt externe. Les curls séquentiels avec `--max-time 5` et un timeout Docker de 10 s peuvent échouer pendant ce démarrage lent. À revalider à froid après libération mémoire/CPU ; options à trancher : augmenter `start_period`/timeouts, simplifier le healthcheck, ou passer `cpus` à 1,0 (borne haute de l'étude). Aucune modification n'est faite dans cet audit.
5. **Chemins et noms de volumes** : les données sont sous `/home/ubuntu/.data/hadoop/...` (et non `/data/lab/...`), les volumes logs s'appellent `lab_logs_*` / `lab_yarn_*` au lieu des exemples de l'étude. L'isolation par volume distinct est respectée ; c'est une adaptation au layout de l'image `apache/hadoop`, sans partage entre workers.
6. **Points non testés** : `mapreduce.application.classpath` est explicitement restreint à `/opt/hadoop/share/hadoop/mapreduce/*` et `.../mapreduce/lib/*` ; le comportement effectif d'un job YARN avec cette valeur n'a pas été vérifié. De même, `split.minsize = split.maxsize = 1 048 576` doit être confirmé via les compteurs du job (l'étude exige de contrôler le nombre réel de splits/maps). Enfin, la garde de refus de formatage sans `ALLOW_NAMENODE_FORMAT=1` n'a pas été exercée dans un test dédié.
7. **Avertissements mineurs** : `YARN_LOG_DIR`/`YARN_PID_DIR` sont encore exportés dans `hadoop-env.sh` en doublon avec `HADOOP_LOG_DIR`/`HADOOP_PID_DIR`, d'où les warnings au démarrage du RM ; sans impact fonctionnel observé, à nettoyer plus tard si les fichiers sont modifiés pour d'autres raisons.

---

## 6. Ressources hôte et état mémoire (snapshot 23:33Z)

```text
$ free -h
               total        used        free      shared  buff/cache   available
Mem:            15Gi       8.4Gi       1.4Gi       1.1Gi       7.8Gi       7.1Gi
Swap:           15Gi       1.0Gi        14Gi

$ free -b
Mem:     16623296512  9007763456  1475575808  1193684992  8341299200  7615533056
Swap:    16623071232  1096994816 15526076416

$ cat /proc/pressure/memory
some avg10=0.00 avg60=0.15 avg300=0.09 total=9729786
full avg10=0.00 avg60=0.15 avg300=0.09 total=8421323

$ uptime
23:33:03 up 1 day, 10:24, 1 user, load average: 3.74, 3.15, 3.05

$ docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.PIDs}}'
(aucune ligne : aucun conteneur en marche)

$ docker ps -a
NAMES                      IMAGE                           STATUS                     CREATED AT
nyc-mobility-lab-worker1   nyc-mobility-hadoop-lab:3.5.0   Created                    2026-12-28 23:22:57 +0000
nyc-mobility-lab-master    nyc-mobility-hadoop-lab:3.5.0   Exited (0) 7 minutes ago   2026-12-28 23:22:57 +0000
nyc-mobility-hadoop        nyc-mobility-hadoop:3.5.0       Exited (0) 7 minutes ago   2026-12-25 08:46:52 +0000
nyc-mobility-redis         redis:8.8                       Exited (0) 7 minutes ago   2026-12-25 08:46:52 +0000
nyc-mobility-mongodb       nyc-mobility-mongodb:8.0        Exited (0) 7 minutes ago   2026-12-25 08:46:52 +0000
olist-postgres             postgres:15                     Exited (0) 45 hours ago    2026-12-11 01:19:34 +0000
```

- **Disque** : `/home` 237 Go, 116 Go utilisés, 120 Go disponibles (50 %) ; `/tmp` tmpfs 7,8 Go, 93 Mo utilisés.
- **OOM** : `OOMKilled=false` pour tous les conteneurs ; `journalctl -k --since '30 min ago'` ne montre aucune ligne `oom` / `killed process` / `out of memory`.
- **Charge hôte** : ~8,4 Gi utilisés **sans aucun conteneur en marche** ; les principaux processus sont des applications de bureau (ChatGPT, VS Code, opencode, navigateur, etc.). La charge moyenne est élevée (~3–3,7 sur 4 threads) au moment du snapshot ; la pression mémoire instantanée est faible (`avg10=0.00`), mais le swap a déjà 1,0 Gi utilisé.
- **Marge théorique pire cas** (toutes limites cgroup atteintes, base hôte instantanée ≈ 8,4 Gi sur 15,5 GiB nominal) :
  - B (limites 5,5 Gi) : ≈ **1,6 Gi** de marge ;
  - C standard (7,5 Gi) : ≈ **−0,4 Gi** (dépassement) ;
  - C économe (6,75 Gi) : ≈ **0,35 Gi** (sous le seuil de sécurité de 1 Gi).
  Ces calculs sont des pires cas, pas une consommation attendue ; ils montrent qu'avec la charge bureau actuelle, **C ne doit pas être lancé** et B nécessite de libérer de la mémoire ou d'accepter une marge faible, en surveillant `free`, la pression et `docker stats` en continu. Aucune décision D-04 n'est tranchée par cet audit.

---

## 7. Incertitudes

1. **Auteur/outil exact avant le commit** : la chronologie prouve l'origine des fichiers et le commit `f812ad8` les attribue à `Julius`, mais Git ne conserve pas de trace par fichier antérieure à ce commit. On ne peut pas déduire des seuls artefacts quel outil ou processus les a écrits.
2. **Origine exacte du SIGTERM** : les événements Docker montrent un `kill signal=15` simultané à 23:25:08Z sur les quatre conteneurs en marche ; l'utilisateur a confirmé avoir arrêté les conteneurs TLC. L'entrée ajoutée dans `docs/10` par `f812ad8` mentionne un `docker stop -t 45` sur tous les conteneurs en marche, mais l'audit n'a pas capturé la ligne de commande elle-même. Le point établi est : arrêt externe groupé, pas OOM, pas Compose.
3. **Cause exacte de la lenteur du maître** : le NameNode a mis ~122 s à ouvrir son RPC sous `cpus: 0.5` avec un hôte chargé. La contribution respective de la limite CPU, de la charge hôte et des timeouts de healthcheck n'est pas isolée ; le healthcheck n'a jamais été vu sain avant l'arrêt.
4. **Valeurs mémoire du run précédent** : l'entrée `docs/10` du 2026-12-29 attribue 300,9 MiB au conteneur maître (`health: starting`) et 1,255 GiB à Hadoop avant arrêt ; ces valeurs n'ont pas été reproduites par une mesure `docker stats` de cet audit (les conteneurs étaient déjà arrêtés à son début). Elles sont donc documentaires, pas des preuves brutes indépendantes.
5. **Effets des réglages non testés** : `capacity-scheduler` à 0,5, `MemorySwap` à 2×, `mapreduce.application.classpath` restreint, splits min/max à 1 MiB, garde de formatage en refus, healthcheck worker, arrêt gracieux worker, DNS inter-conteneurs en conditions réelles : tout reste à valider lors d'une reprise contrôlée.
6. **HDFS TLC** : le conteneur `nyc-mobility-hadoop` étant arrêté, l'état HDFS interne (safe mode, fichiers, blocs) n'a pas été réinterrogé ; seuls les volumes, l'état `exited (0)` et l'absence de OOM ont été vérifiés. On ne peut donc pas affirmer depuis cet audit que le contenu HDFS est intact, seulement qu'aucune ressource TLC n'a été ciblée ou modifiée par l'audit.

---

## 8. Recommandations avant toute reprise

1. **Figer et accepter le baseline Git** : prendre acte du commit `f812ad8` (déjà poussé sur `origin/main`) et vérifier que les modifications de `docs/10` et de l'étude ajoutées dans ce commit sont bien voulues. Éviter toute modification concurrente pendant les essais ; l'audit ne commit pas ce rapport.
2. **Choisir explicitement le sort des artefacts du labo** : l'image `nyc-mobility-hadoop-lab:3.5.0` (≈2,03 GiB), le réseau `nyc-mob-lab-net`, 6 volumes `lab_*` (dont `lab_namenode` formaté à 1,049 Mo) et les conteneurs `lab-master` (exited) / `lab-worker1` (created) sont cohérents et réutilisables sans reformatage (le `VERSION` existe). Si un repartir propre est préféré, supprimer uniquement les ressources `lab_*` avec une autorisation explicite ; ne jamais toucher aux volumes/réseaux/conteneurs TLC.
3. **Politique TLC explicite** : garder les conteneurs TLC arrêtés pendant les campagnes (état actuel, décidé par l'utilisateur) ; ne les redémarrer qu'avec une autorisation explicite. Ne jamais lancer `docker compose down -v` sur l'existant.
4. **Préflight mémoire obligatoire** : avant chaque campagne, inventorier tous les conteneurs (`docker ps -a`), mesurer `free -h`, `/proc/pressure/memory`, `docker stats` et la charge ; fermer les applications de bureau non nécessaires pour retrouver une marge suffisante (viser ≥ 2–3 GiB libres ; arrêter le run si < 1 GiB disponible). Avec la charge actuelle, **ne pas lancer C** ; B est serré (~1,6 Gi de marge pire cas), A_lab est la seule étape raisonnable après préflight.
5. **Revoir les points de configuration avant de relancer** (décision humaine, puis modification documentée et reconstruction/revalidation si retenue) :
   - healthcheck/CPU du maître : augmenter `start_period`/timeouts ou passer `cpus` à 1,0 selon la mesure à froid ;
   - `memswap_limit` : le fixer égal à `mem_limit` si l'on veut interdire le swap/zram, ou documenter explicitement l'écart ;
   - conserver `maximum-am-resource-percent=0.5` en le justifiant dans le rapport et le valider par un job ;
   - prévoir l'override RF=3 pour C (ou `-setrep`) puisque la config partagée est à RF=2 ;
   - vérifier au premier job le classpath MapReduce et le nombre réel de splits via les compteurs.
6. **Reprendre par A_lab uniquement** : ne pas lancer B ni C tant que A_lab n'est pas stable et documenté (voir §9). Ne mettre à jour `docs/10` que pour des résultats réellement validés.
7. **Consigner les preuves** : créer `reports/evidence/mission006-lab-validation.txt` au fil des essais, avec commandes, sorties, horodatages, mémoire/CPU/OOM/pression, et distinguer les résultats observés des hypothèses. Vérifier l'intégrité TLC avant/après sans y toucher.

---

## 9. Proposition de reprise de Mission 006 (non exécutée)

**Aucune commande de reprise n'est exécutée dans cet audit.** Proposition soumise à validation humaine :

### Étape 0 — Décisions préalables (à valider)
- Accepter le baseline `f812ad8` et l'état existant du labo (ou autoriser explicitement un nettoyage des seules ressources `lab_*`).
- Confirmer que les conteneurs TLC restent arrêtés pendant les campagnes (ou autoriser explicitement leur redémarrage avec un nouveau contrôle mémoire).
- Trancher les points de configuration du §8.5 : CPU/healthcheck du maître, `memswap_limit`, RF de C, sans modifier `docker-compose.dev.yml` ni les configs TLC.

### Étape 1 — Préflight et reprise A_lab (maître + worker1 uniquement)
1. Relever l'état hôte et Docker (lecture seule) : `docker ps -a`, `free -h`, `/proc/pressure/memory`, `uptime`, `docker system df`.
2. Si les décisions de configuration l'exigent, ajuster uniquement les fichiers du labo, reconstruire l'image et recréer les conteneurs du labo (jamais les TLC) ; sinon réutiliser l'existant.
3. Démarrer **A_lab** (profil par défaut : `master` + `worker1`), surveiller le démarrage et les healthchecks ; ne pas lancer `--profile b` ni `--profile c`.
4. Critères de sortie A_lab avant d'aller plus loin : maître et worker1 `healthy` ; `hdfs dfsadmin -report` avec 1 DataNode live ; `yarn node -list` avec 1 NodeManager RUNNING ; safe mode OFF ; écriture/lecture d'un fichier synthétique avec `-D dfs.replication=1` ; `hdfs fsck` HEALTHY ; job WordCount simple réussi ; test de persistance après redémarrage propre ; relevés mémoire/CPU/OOM/logs ; ports toujours en loopback uniquement.
5. Consigner toutes les commandes et sorties dans `reports/evidence/mission006-lab-validation.txt` ; fournir le bilan A_lab.

### Étape 2 — B après stabilité A_lab uniquement
- Nouvelle mesure mémoire/charge avant de démarrer le profil `b` ; vérifier 2 DataNodes / 2 NodeManagers, RF=2, répartition des blocs et des tâches ; exécuter le programme E1–E10 sur données synthétiques conformément à l'étude ; vérifier les compteurs de splits/maps et les ressources identiques par worker.

### Étape 3 — C après validation B uniquement
- Nouvelle mesure mémoire obligatoire ; ne lancer le profil `c` que si la marge est suffisante. Sinon, documenter l'impossibilité et conserver B comme configuration validée. Pour C, gérer explicitement RF=2 et RF=3 (le défaut partagé étant 2).

### Ligne rouge
- Aucun arrêt/redémarrage/modification des conteneurs TLC sans autorisation explicite ; aucun volume TLC monté ou supprimé ; aucun `docker compose down -v` ; aucune donnée TLC utilisée pour les expériences ; aucun benchmark TLC ; aucun commit/push par l'audit ou par la reprise sans instruction explicite.
