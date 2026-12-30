> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 005 (volet cluster multi-nœuds) — Étude et conception d'un cluster Hadoop multi-nœuds avec Docker

**Date :** 2026-12-28
**Statut :** **étude et conception uniquement — aucun environnement créé, aucune modification de l'infrastructure existante, aucun conteneur arrêté/redémarré, aucun volume touché, aucun benchmark exécuté, aucun commit ni push.**
**Preuves d'audit (lecture seule) :** [`reports/evidence/mission005_multinode_hadoop_audit_2026-12-28.txt`](../../reports/evidence/mission005_multinode_hadoop_audit_2026-12-28.txt)
**Note de nommage :** ce document porte sur le volet « cluster Hadoop multi-nœuds » demandé comme Mission 005. Il est distinct du rapport [`mission005-batch-quality-report.md`](mission005-batch-quality-report.md) (socle B de préparation/qualité par lots, même date). Les deux rapports coexistent sans modifier leurs contenus respectifs.
**Décisions :** **aucune décision ouverte n'est modifiée.** D-04 (dimensionnement HDFS / nœuds) reste **ouverte** ; cette étude fournit des éléments pour la trancher, sans la trancher. Les recommandations ci-dessous sont soumises à validation humaine.
**Documents liés :** [`../10-open-decisions-and-risks.md`](../10-open-decisions-and-risks.md), [`../12-docker-environment.md`](../12-docker-environment.md), [`../14-analytical-pipeline-architecture.md`](../14-analytical-pipeline-architecture.md), [`../adr/ADR-003-hdfs-layout-and-replication.md`](../adr/ADR-003-hdfs-layout-and-replication.md), [`../adr/ADR-009-execution-environment-and-orchestration.md`](../adr/ADR-009-execution-environment-and-orchestration.md).

---

## 1. Résumé exécutif

L'infrastructure actuelle est un **pseudo-cluster mono-conteneur** : `nyc-mobility-hadoop` exécute dans le même conteneur le NameNode, un DataNode, le SecondaryNameNode, le ResourceManager et un NodeManager (`RF=1`, blocksize 128 MiB, YARN 4096 Mo / 2 vCores, limite conteneur 8 Gi). Elle est adaptée au développement mais ne permet pas d'expérimenter la distribution des blocs, la réplication, l'exécution multi-workers ni la panne d'un nœud.

**Recommandation principale (soumise à validation) : Topologie B — 1 maître (NameNode + ResourceManager) + 2 workers (DataNode + NodeManager chacun), soit 3 conteneurs, `RF=2`, blocksize de laboratoire 1 MiB, budget total ≈ 5,5 GiB de limites mémoire.**

- **Topologie B** tient sur 16 Go avec une marge hôte théorique ≈ 3,5 Gi au pire cas (toutes limites atteintes, stack Mission 001 arrêtée, base hôte hors stack ≈ 6,5 Gi), permet de démontrer la réplication (`RF=2`, panne d'un DataNode, blocs sous-répliqués, récupération), la distribution des blocs et l'exécution sur deux NodeManagers. C'est le meilleur compromis pédagogie/risque.
- **Topologie C** (1 maître + 3 workers) est la seule à permettre `RF=3` pleinement satisfait à l'état nominal et une vraie re-réplication après perte d'un DataNode **avec `RF=2`** (le 3ᵉ nœud sert de cible). Avec `RF=3`, les données restent lisibles après une panne (2 copies) mais le facteur de réplication n'est pas restauré sans 4ᵉ DataNode. Elle est **viable sous conditions** (stack applicative arrêtée, hôte allégé) et **risquée** avec le navigateur/desktop chargé ; une variante économe est proposée.
- **Séparer NameNode et ResourceManager** dans deux conteneurs dédiés est **exclu** sur cette machine : coût mémoire supplémentaire sans bénéfice pédagogique proportionné ; la séparation logique existe déjà dans le plan de contrôle (deux JVM distinctes) même colocalisées dans le conteneur maître.
- **Topologie A** reste la référence actuelle, non modifiée, et servira de base de comparaison.
- Le laboratoire futur doit être un **projet Compose isolé** (nom de projet, réseau, volumes, noms de services et de conteneurs dédiés), sans réutiliser les volumes `hadoop_*`/`mongo_data`/`redis_data` de la Mission 001. **Il n'est pas créé dans cette mission.**

**Limite fondamentale :** les conteneurs partagent **un seul CPU physique (2 cœurs / 4 threads), un seul disque physique, une seule machine et un seul hôte**. Le cluster Docker démontre le **parallélisme logiciel** et les mécanismes distribués de Hadoop, **pas** une augmentation de puissance matérielle ni une redondance matérielle réelle.

---

## 2. Phase A — Audit de l'existant (lecture seule)

### 2.1 Services et rôles actuels

| Élément | Constat (2026-12-28) |
|---|---|
| Projet Compose | `name: nyc-mobility` — fichier `docker-compose.dev.yml` |
| `hadoop` | Conteneur `nyc-mobility-hadoop`, image `nyc-mobility-hadoop:3.5.0` (base `apache/hadoop:3.5.0` + openssh-server/sudo, JDK 17), état `Up 31 hours (healthy)` |
| Rôles Hadoop dans **un** conteneur | NameNode, DataNode, SecondaryNameNode, ResourceManager, NodeManager (démarrage par `start-dfs.sh` puis `start-yarn.sh`, `workers=localhost`, SSH local) |
| `mongodb` | Conteneur `nyc-mobility-mongodb`, image `nyc-mobility-mongodb:8.0`, `Up 31 hours (healthy)` |
| `redis` | Conteneur `nyc-mobility-redis`, image `redis:8.8`, `Up 31 hours (healthy)`, cache volatile (`--save "" --appendonly no`) |
| `api` | Non déployé (future) |
| Réseau | Réseau bridge dédié `nyc-mob-net` ; DNS Docker par noms de service ; `container_name` fixes |
| Ports publiés | `127.0.0.1` uniquement : 9870 (NN UI), 9864 (DN UI), 8088 (RM UI), 8042 (NM UI), 27017 (Mongo), 6379 (Redis) |

### 2.2 Distribution des rôles et configuration HDFS/YARN

| Paramètre | Valeur actuelle | Fichier |
|---|---|---|
| `fs.defaultFS` | `hdfs://localhost:9000` | `core-site.xml` |
| `hadoop.tmp.dir` | `/home/ubuntu/.data/hadoop/tmp` | `core-site.xml` |
| `dfs.replication` | `1` | `hdfs-site.xml` |
| `dfs.blocksize` | `134217728` (128 MiB) | `hdfs-site.xml` |
| `dfs.namenode.name.dir` | `file:///home/ubuntu/.data/hadoop/namenode` | `hdfs-site.xml` |
| `dfs.datanode.data.dir` | `file:///home/ubuntu/.data/hadoop/datanode` | `hdfs-site.xml` |
| `dfs.namenode.rpc-address` | `localhost:9000` | `hdfs-site.xml` |
| `dfs.namenode.http-address` / `dfs.datanode.http.address` | `0.0.0.0:9870` / `0.0.0.0:9864` | `hdfs-site.xml` |
| WebHDFS | activé | `hdfs-site.xml` |
| `yarn.resourcemanager.hostname` | `localhost` | `yarn-site.xml` |
| `yarn.resourcemanager.webapp.address` / `yarn.nodemanager.webapp.address` | `0.0.0.0:8088` / `0.0.0.0:8042` | `yarn-site.xml` |
| `yarn.nodemanager.resource.memory-mb` | `4096` | `yarn-site.xml` |
| `yarn.scheduler.maximum-allocation-mb` | `4096` | `yarn-site.xml` |
| `yarn.nodemanager.resource.cpu-vcores` | `2` | `yarn-site.xml` |
| `yarn.scheduler.maximum-allocation-vcores` | `2` | `yarn-site.xml` |
| `yarn.nodemanager.aux-services` | `mapreduce_shuffle` | `yarn-site.xml` |
| `yarn.nodemanager.local-dirs` / `log-dirs` | `/home/ubuntu/.data/hadoop/yarn/local` / `.../yarn/log` | `yarn-site.xml` |
| `mapreduce.framework.name` | `yarn` | `mapred-site.xml` |
| `yarn.nodemanager.vmem-check-enabled` | non défini (défaut Hadoop `true`) | `yarn-site.xml` |
| `yarn.nodemanager.pmem-check-enabled` | non défini (défaut Hadoop `true`) | `yarn-site.xml` |

### 2.3 Volumes, limites, dépendances

- **Volumes nommés** : `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log`, `mongo_data`, `redis_data` (conservé non monté). Tailles observées : `hadoop_datanode` 839,3 Mo, `hadoop_namenode` 12,72 Mo, `hadoop_logs` 18,43 Mo, `mongo_data` 238,5 Mo, `hadoop_yarn_local`/`hadoop_yarn_log` 0 o.
- **Limites** : `mem_limit` 8 Gi (Hadoop), 2 Gi (MongoDB), 512 Mi (Redis) = **10,5 Gi** de limites cumulées ; **aucune limite CPU** (`NanoCpus=0`, `CpuShares=0`) ; pas de `PidsLimit`. `stop_grace_period: 30s` uniquement sur Hadoop ; `restart: unless-stopped` sur les 3 services.
- **Dépendances** : l'API future dépendra de MongoDB (et Redis) ; Hadoop, MongoDB et Redis sont indépendants au démarrage (aucun `depends_on`). L'entrypoint Hadoop démarre `sshd`, vérifie la garde `ALLOW_NAMENODE_FORMAT`, puis HDFS et YARN ; il piège SIGTERM/SIGINT pour un arrêt propre.
- **Healthcheck Hadoop** : JMX NameNode (`State=active`, `FSState=Operational`, `NumLiveDataNodes>=1`) + REST YARN (`state=STARTED`, `activeNodes>=1`), intervalle 10 s, timeout 10 s, 12 essais, `start_period` 30 s.
- **Périmètre de l'audit et conteneurs hors projet (mise à jour 2026-12-29)** : l'audit initial du 2026-12-28 ne portait que sur les services du projet `nyc-mobility` (hadoop, mongodb, redis). Un conteneur tiers `olist-postgres` était déjà arrêté (~45 h) et n'a pas été compté ; les conteneurs `nyc-mobility-lab-master` (en marche, image `nyc-mobility-hadoop-lab:3.5.0`, 300,9 MiB, health `starting`) et `nyc-mobility-lab-worker1` (`Created`) n'existaient pas lors de cet audit et n'ont pas été pris en compte dans le budget initial. Le 2026-12-29, à la demande, tous les conteneurs en marche ont été arrêtés par `docker stop` (sans suppression ni `-v`) : hadoop, mongodb, redis et lab-master sont `Exited (0)` ; worker1 reste `Created`, olist-postgres `Exited`. Toute mesure mémoire de la Mission 006 doit inventorier **tous** les conteneurs de la machine (`docker ps -a`, `docker stats`), pas seulement ceux du projet.
- **État vivant constaté** : 1 DataNode live (`127.0.0.1:9866`, hostname = ID conteneur), capacité 236,46 Go, DFS utilisé 800,64 Mo, restant 119,92 Go ; YARN `Total Nodes: 1`, 0 conteneur en cours ; `docker stats` (snapshot ponctuel) Hadoop 1,636 GiB / 8 GiB (20,45 %), MongoDB 139,7 MiB / 2 GiB, Redis 5,773 MiB / 512 MiB. *Le pic CPU ponctuel de MongoDB (85,84 %) n'est pas interprété ici (snapshot unique, hors périmètre).*

### 2.4 ressources de la machine hôte

| Ressource | Valeur observée (2026-12-28) |
|---|---|
| CPU | Intel Core i7-6600U @ 2,60 GHz — **2 cœurs physiques, 4 threads**, 4 vCPU visibles |
| RAM | **15 Gi visible** (≈15,5 GiB) ; `free -h` : 8,3 Gi utilisés, 7,2 Gi disponibles, 8,9 Gi buff/cache |
| Swap | zram 15,5 Go (209 Mo utilisés) — à ne pas considérer comme de la RAM disponible |
| Disque | `/home` 237 Go, 116 Go utilisés, **120 Go libres** (50 %) |
| Docker | Engine 29.10.1, Compose 5.8.1 |
| GPU | aucun NVIDIA |

**Lecture de l'audit pour la conception multi-nœuds :** la machine a 4 threads, pas 4 cœurs physiques ; la RAM est actuellement occupée à ~8,3 Gi par l'hôte et la stack applicative ; le disque est largement suffisant pour des jeux de tests contrôlés et pour la réplication. Toute topologie multi-nœuds doit rester **bien en dessous de 15 Go** et prévoir une marge système.

---

## 3. Phase B — Étude des topologies

### 3.1 Principes communs

- **Les conteneurs worker n'exécutent que des rôles de travail** (DataNode + NodeManager). **Le maître n'exécute que NameNode + ResourceManager** (pas de DataNode ni de NodeManager sur le maître), ce qui rend la distribution des blocs et la répartition YARN immédiatement observable.
- **SecondaryNameNode volontairement omis dans le labo** (B et C, donc absent du maître) : c'est un rôle de *checkpoint* des métadonnées (fsimage/edits), **pas** un standby ni un mécanisme de haute disponibilité, et aucune expérience E1–E10 ne l'exige. L'héberger sur le maître ajouterait une JVM (~256–384 Mo de heap + overhead ≈ 0,35–0,5 Gi) alors que la limite maître de 1,5 Gi est déjà dimensionnée pour NN 512m + RM 512m ; il faudrait la porter à ~1,8–2,0 Gi (B ≈ 5,8–6,0 Gi de limites). Limitation documentée : le labo ne démontre pas les checkpoints/compaction du fsimage, les métadonnées du labo restant minuscules. Un ajout ultérieur sur le maître avec la limite ajustée reste possible sans changer l'architecture.
- **Identité stable** : noms de service Compose `master`, `worker1`, `worker2`, `worker3` (résolution DNS Docker) ; noms de conteneurs `nyc-mobility-lab-master`, `nyc-mobility-lab-worker1`, etc. ; pas d'adresses IP fixes.
- **Réseau dédié** : projet Compose `nyc-mobility-lab-multinode`, réseau `nyc-mob-lab-net`, volumes préfixés `lab_*` — **strictement séparés** de `nyc-mobility`/`nyc-mob-net`/`hadoop_*`/`mongo_data`/`redis_data`.
- **Pas de réutilisation des volumes Mission 001.** Le laboratoire a son propre NameNode formaté une seule fois, explicitement, dans ses propres volumes.
- **Démarrage des démons par rôle**, sans dépendre d'un SSH inter-conteneurs : chaque conteneur démarre uniquement ses daemons (`hdfs --daemon start namenode` / `yarn --daemon start resourcemanager` sur le maître ; `hdfs --daemon start datanode` et `yarn --daemon start nodemanager` sur les workers). L'image de base `apache/hadoop:3.5.0` reste réutilisable ; un Dockerfile/entrypoint de laboratoire dédié est recommandé (non créé dans cette mission).
- **Configuration centralisée** : configuration Hadoop commune dans une image/configuration unique (ex. `docker/hadoop-multinode/conf/`), avec les valeurs propres au laboratoire (`hdfs://master:9000`, `yarn.resourcemanager.hostname=master`, block size réduite, timeouts réduits), et **aucune mention de `localhost`** pour les échanges inter-nœuds.

### 3.2 Topologie A — Référence (configuration actuelle, inchangée)

| Élément | Définition |
|---|---|
| Conteneurs | 1 : `nyc-mobility-hadoop` (plus MongoDB et Redis si stack complète) |
| Rôles Hadoop | NameNode + DataNode + SecondaryNameNode + ResourceManager + NodeManager dans **un** conteneur |
| Volumes | `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log` (existants, non modifiés) |
| Réseau | `nyc-mob-net` |
| Ports | loopback 9870, 9864, 8088, 8042 (+ 27017, 6379) |
| Stockage HDFS | 1 seul disque logique, 1 seul DataNode, `RF=1`, blocksize 128 MiB |
| YARN | 1 NodeManager : 4096 Mo, 2 vCores ; 1 seul nœud → aucune distribution inter-nœuds |
| Limites | Hadoop 8 Gi ; MongoDB 2 Gi ; Redis 512 Mi ; aucune limite CPU |
| Rôle dans l'étude | Référence de départ et de comparaison ; **non modifiée** |

### 3.3 Topologie B — Petit cluster (recommandée)

| Élément | Définition |
|---|---|
| Conteneurs | 3 : `nyc-mobility-lab-master`, `nyc-mobility-lab-worker1`, `nyc-mobility-lab-worker2` |
| Rôles Hadoop | Master : NameNode + ResourceManager (**SecondaryNameNode volontairement omis**, voir §3.1). Worker1/Worker2 : DataNode + NodeManager chacun |
| Volumes | `lab_namenode` (master), `lab_worker1_datanode`, `lab_worker2_datanode` (un volume distinct par DataNode), `lab_worker1_yarn_local`, `lab_worker2_yarn_local`, `lab_logs_master`, `lab_logs_worker1`, `lab_logs_worker2`, `lab_yarn_log_worker1`, `lab_yarn_log_worker2` (les logs peuvent être des binds locaux hors dépôt) |
| Réseau | `nyc-mob-lab-net` (projet `nyc-mobility-lab-multinode`) |
| Ports | Loopback uniquement : 9870 et 8088 sur le maître ; UIs workers optionnelles via ports hôte distincts (ex. 19864/18042/19865/18043) ou inspection par `docker exec`/HTTP interne |
| Dépendances | `worker*` `depends_on` `master` (`condition: service_healthy`) ; le healthcheck du maître **ne doit pas** exiger de DataNode vivant avant le démarrage des workers (sinon blocage) |
| HDFS | `fs.defaultFS=hdfs://master:9000` ; `dfs.replication=2` (défaut du labo, modifiable par fichier avec `-setrep`) ; **`dfs.blocksize=1048576` (1 MiB)** pour le laboratoire ; `dfs.namenode.name.dir` sur `lab_namenode` ; `dfs.datanode.data.dir` sur le volume propre au worker ; `dfs.namenode.heartbeat.recheck-interval=30000` (détection ~90 s au lieu de ~10,5 min) |
| YARN | `yarn.resourcemanager.hostname=master` ; par worker : `yarn.nodemanager.resource.memory-mb=1024`, `cpu-vcores=2`, `yarn.nodemanager.aux-services=mapreduce_shuffle` ; RM `maximum-allocation-mb=1024`, `maximum-allocation-vcores=2` ; pas de NodeManager sur le maître |
| CPU/RAM proposés | Master : limite **1,5 Gi**, `cpus: 0.5–1.0` ; chaque worker : limite **2 Gi**, `cpus: 1.0` → **total 5,5 Gi de limites**, 2,5–3 vCPU logiques |
| Capacité HDFS | 2 DataNodes → `RF=2` pleinement satisfait ; `RF=3` volontairement sous-répliqué (démonstration de limite) |
| Statut | **Viable — recommandée** |

### 3.4 Topologie C — Cluster étendu

| Élément | Définition |
|---|---|
| Conteneurs | 4 : `nyc-mobility-lab-master`, `nyc-mobility-lab-worker1`, `...worker2`, `...worker3` |
| Rôles Hadoop | Master : NameNode + ResourceManager (**SecondaryNameNode volontairement omis**, voir §3.1). 3 workers : DataNode + NodeManager chacun |
| Volumes | `lab_namenode` + `lab_worker{1..3}_datanode` + `lab_worker{1..3}_yarn_local` + logs par nœud |
| Réseau | `nyc-mob-lab-net` |
| Ports | Idem B, plus UIs des 3 workers (ports hôte distincts ou interne) |
| HDFS | `dfs.replication=3` (défaut du labo) ; `dfs.blocksize=1 MiB` ; timeouts réduits ; à l'état nominal, `RF=3` est pleinement satisfait sur 3 DataNodes. Après perte d'un DataNode : données lisibles (2 copies), mais **pas de restauration de RF=3** sans 4ᵉ DataNode (2 DNs restants < RF=3) ; le retour du worker restaure RF=3. La **re-réplication effective après panne** est démontrée avec `RF=2` sur les 3 DNs (le 3ᵉ nœud sert de cible) ; `RF=3` nécessite un 4ᵉ DataNode |
| YARN | 3 NodeManagers × 1024 Mo = 3072 Mo agrégés, 6 vCores logiques (au-delà des 4 threads physiques → sursouscription assumée et documentée) |
| CPU/RAM proposés | Master 1,5 Gi + 3 × 2 Gi = **7,5 Gi de limites**, `cpus` 0,5 + 3 × 1,0 = 3,5 vCPU ; variante économe : master 1,5 Gi (NN/RM 384m) + 3 × 1,75 Gi = **6,75 Gi** (workers `yarn.nodemanager.resource.memory-mb=512`, heaps DN/NM 256m, marge ≈ 0,35 Gi par worker ; détail §6.2) |
| Statut | **Viable sous conditions** (stack applicative arrêtée, hôte peu chargé, ≤ ~6–7 Gi utilisés ; marge pire cas ≈ 1,5 Gi) ; **risquée** stack en marche (7,5 Gi + hôte ≈ 8,3 Gi ≈ 15,8 Gi, quasi sans marge) ; variante économe recommandée si contrainte mémoire |

### 3.5 Séparer NameNode et ResourceManager : évaluation

| Option | Conteneurs | Coût | Bénéfice | Verdict |
|---|---|---|---|---|
| Master colocalisé (NN + RM) | 1 maître | ~1,25–1,5 Gi (2 JVM + overhead) | Sépare déjà les deux rôles et leurs JVM ; suffit pour observer NameNode, RM, DataNodes et NodeManagers distincts | **Retenu pour B et C** |
| Conteneurs séparés `namenode` et `resourcemanager` | 2 maîtres | +1–1,5 Gi de limite/conteneur et une JVM de plus, complexité Compose/healthcheck | Instruction pédagogique : observer que le plan de contrôle est composé de deux services indépendants | **Non retenu** sur 16 Go : bénéfice marginal, coût mémoire direct sur la marge hôte |

### 3.6 Comparaison structurée

| Critère | A — Référence | B — Petit cluster (recommandé) | C — Cluster étendu |
|---|---|---|---|
| Conteneurs Hadoop | 1 | 3 | 4 |
| NameNode / ResourceManager | 1 / 1 (colocalisés) | 1 / 1 (colocalisés) | 1 / 1 (colocalisés) |
| DataNodes / NodeManagers | 1 / 1 | 2 / 2 | 3 / 3 |
| SecondaryNameNode | 1 (dans le conteneur Hadoop existant) | 0 (omis volontairement, voir §3.1) | 0 (omis volontairement, voir §3.1) |
| `RF` pleinement satisfait | 1 | 1 ou 2 | 1, 2 ou 3 |
| Panne d'un DataNode | perte totale des blocs | lecture OK, blocs sous-répliqués, pas de re-réplication possible sans 3ᵉ nœud ; retour du nœud = récupération | lecture OK, blocs sous-répliqués ; avec **RF=2**, re-réplication effective sur le 3ᵉ nœud ; avec **RF=3**, pas de restauration du RF tant que le worker n'est pas revenu (il faut un 4ᵉ DataNode) ; retour du nœud = réplication restaurée |
| Distribution MapReduce | aucune (1 NM) | 2 NMs | 3 NMs |
| RAM YARN agrégée | 4096 Mo | 2048 Mo | 3072 Mo (ou 1536 Mo en variante économe) |
| vCores YARN | 2 | 4 | 6 (ou 6) |
| Limites mémoire conteneurs | 8 Gi (Hadoop seul) ; 10,5 Gi avec stack | 5,5 Gi | 7,5 Gi (ou 6,75 Gi) |
| Blocs de test (blocksize 1 MiB) | 1 DataNode ; R1 comparable = référence labo à 1 MiB ; A existante en 128 MiB = R0 contextuel, voir §5.4 | répartis sur 2 DNs, 2 répliques | répartis sur 3 DNs, 3 répliques |
| Isolation vs Mission 001 | existant | projet/réseau/volumes dédiés | idem |
| Viable sur 16 Go | oui (référence) | **oui** | **sous conditions / risquée** |
| Intérêt pédagogique | base | élevé : réplication, panne, 2 workers | maximal : + re-réplication effective avec RF=2, et RF=3 nominalement satisfait (mais non restauré après panne sans 4ᵉ DN) |

**Choix de blocksize :** laisser 128 MiB ne permettrait pas d'observer la distribution entre DataNodes avec de petits fichiers de test (un fichier de 20 Mo = 1 bloc = 1 seul DataNode). Le laboratoire doit utiliser **1 MiB** (ou 2–4 MiB selon la taille des jeux de test), valeur clairement marquée « laboratoire uniquement » et distincte de la configuration de production (`D-04` non tranchée).

**Règle de comparabilité A/B/C :** la configuration Mission 001 (A, 128 MiB) n'est **pas modifiée**. Pour comparer A/B/C à nombre de splits identique, toutes les mesures comparables utilisent le **même blocksize de 1 MiB**, le **même corpus** (ex. 20 MiB visant ≈20 blocs/splits ; nombre réel de splits contrôlé via les paramètres de split et les compteurs du job, voir §5.4), le même job et le même nombre de reduces : la référence « A » comparable est alors **A_lab**, exécutée dans le labo avec les mêmes images/configurations et **un seul worker actif** (DN+NM). Une mesure de la stack A existante reste possible uniquement comme **contexte R0** (128 MiB → 1 split), explicitement exclue de la comparaison A/B/C.

---

## 4. Phase C — Étude HDFS

### 4.1 Comparaison RF=1 / RF=2 / RF=3

| Critère | RF=1 | RF=2 | RF=3 |
|---|---|---|---|
| DataNodes minimaux pour satisfaction complète | 1 | 2 | 3 |
| Distribution des répliques | 1 copie sur 1 DataNode | 1 copie sur chacun de 2 DataNodes distincts | 1 copie sur chacun de 3 DataNodes distincts |
| Nombre de pannes DataNode tolérées (lecture des données) | 0 | 1 | 2 (pour la lecture ; 1 pour conserver une réplication complète) |
| Blocs sous-répliqués après arrêt d'un DN | tous les blocs perdus (missing blocks) | `replication=2`, `liveReplicas=1` → tous les blocs sont sous-répliqués mais lisibles | `replication=3`, `liveReplicas=2` → tous les blocs sont sous-répliqués mais lisibles |
| Re-réplication automatique | impossible | avec seulement 2 DNs : impossible tant que le nœud est arrêté ; possible avec 3 DNs si un 3ᵉ nœud libre | impossible avec seulement 3 DNs quand 1 est arrêté (2 DNs restants = RF-1) ; possible si un 4ᵉ nœud existe ou au retour du nœud |
| Récupération au redémarrage | non applicable (données perdues si volume perdu) | le DataNode revient, block reports + réconciliation restaurent `RF=2` | idem, restaure `RF=3` |
| Consommation de stockage | 1× les données (+ overhead) | 2× les données (+ overhead) | 3× les données (+ overhead) |
| Exemple volume brut 2025 (829 973 299 o) | ≈ 0,83 GB | ≈ 1,66 GB | ≈ 2,49 GB |
| Remarque | configuration actuelle de dev | défaut recommandé pour le labo B | défaut du labo C ; `dfs.replication` Hadoop vaut 3 par défaut |

**Point important — disponibilité des données ≠ restauration du facteur de réplication :** ce sont deux questions distinctes. La *disponibilité* demande s'il reste au moins une copie lisible ; la *restauration du RF* demande si HDFS peut réécrire une copie manquante sur un DataNode vivant.

| Question | RF=2, 2 DNs, 1 arrêté | RF=2, 3 DNs, 1 arrêté | RF=3, 3 DNs, 1 arrêté | RF=3, 4 DNs, 1 arrêté |
|---|---|---|---|---|
| Les données restent-elles lisibles ? | Oui (1 copie) | Oui (2 copies) | Oui (2 copies) | Oui (3 copies) |
| Le facteur de réplication peut-il être restauré **sans** le nœud perdu ? | Non | Oui (3ᵉ DN libre) | Non (2 DNs restants < RF=3) | Oui |

Avec exactement 2 DataNodes et `RF=2`, arrêter un DataNode laisse le cluster lisible mais **le facteur de réplication ne peut pas être restauré** tant que le nœud n'est pas revenu (aucun troisième emplacement où écrire la copie manquante). La re-réplication (écriture effective d'une nouvelle copie vers un autre DataNode) nécessite **au moins 3 DataNodes** pour un `RF=2` ou **4 DataNodes** pour un `RF=3`. La Topologie B démontre donc la *détection* des blocs sous-répliqués et la *récupération au retour du nœud* ; la Topologie C avec `RF=2` permet en plus la *re-réplication effective*, et avec `RF=3` elle démontre la tolérance à 1 panne avec répliques restantes (mais pas la restauration du RF=3 sans 4ᵉ DataNode).

### 4.2 Mécanismes HDFS à observer

| Mécanisme | Comportement | Paramètres / commandes d'observation |
|---|---|---|
| Placement des blocs | Politique par défaut `BlockPlacementPolicyDefault` (conscience du rack désactivée ici : un seul rack / une seule machine). À l'écriture, le client reçoit du NameNode une liste de DataNodes distincts cibles, puis écrit dans un **pipeline** de taille `RF` ; chaque DataNode transmet au suivant et renvoie les acquittements. | `hdfs fsck /chemin -files -blocks -locations` ; UI NameNode → « Datanodes » / blocs ; `hdfs dfsadmin -report`. Sans script de topologie, tous les nœuds sont dans `/default-rack`. |
| Block reports | Chaque DataNode envoie au NameNode la liste de ses blocs (rapport complet au démarrage/enregistrement, puis rapports incrémentaux et complets périodiques). Le NameNode construit la carte bloc → emplacements. | `dfs.blockreport.intervalMsec` (défaut 6 h = 21600000 ms) ; `dfs.blockreport.initialDelay` (défaut 0). En labo, les rapports incrémentaux accélèrent la prise en compte ; sinon attendre ou redémarrer le DataNode. |
| Heartbeats | Chaque DataNode envoie un heartbeat au NameNode pour dire qu'il est vivant et recevoir des ordres. | `dfs.heartbeat.interval` = 3 s par défaut. |
| Détection d'un DataNode indisponible | Un DataNode sans heartbeat est d'abord « stale » puis « dead » après `2 × dfs.namenode.heartbeat.recheck-interval + 10 × dfs.heartbeat.interval`. Avec les défauts : `2×300 s + 10×3 s = 630 s` (10,5 min), trop long pour un TP. | Labo proposé : `dfs.namenode.heartbeat.recheck-interval=30000` → `2×30 s + 30 s = 90 s` (accepter ~90–120 s). Observation : `hdfs dfsadmin -report` (Live/Dead datanodes), JMX NameNode `NumLiveDataNodes`/`NumDeadDataNodes`. |
| Under-replicated blocks | Le NameNode compte les blocs dont le nombre de répliques vivantes est inférieur à `dfs.replication`. Ils restent lisibles si au moins 1 réplique est vivante (`dfs.namenode.replication.min` = 1 par défaut). | `hdfs fsck / -files -blocks` ; JMX `FSNamesystem` (`UnderReplicatedBlocks`) ; `hdfs dfsadmin -metasave` / rapports. |
| Re-replication | Tant que le nœud est mort, le NameNode planifie la création de copies manquantes vers des DataNodes vivants ; il ne peut aboutir que s'il existe un DataNode cible disposant de place. | `dfs.namenode.replication.work.multiplier.per.iteration` (défaut 2), `dfs.namenode.replication.max-streams` (défaut 2) ; observer `UnderReplicatedBlocks` diminuer et `fsck` montrer `RF` copies. |
| Safe mode | Au démarrage, le NameNode attend que les DataNodes s'enregistrent (seuil `dfs.namenode.safemode.threshold-pct` = 0,999) avant d'autoriser les écritures. Un NameNode seul sans DataNode reste en safe mode. | `hdfs dfsadmin -safemode get` ; healthcheck maître ne doit pas dépendre du nombre de DataNodes tant que les workers ne sont pas là. |
| DataNode recovery | Au redémarrage, le DataNode relit ses volumes, envoie un block report ; le NameNode réconcilie (suppression des répliques excédentaires, conservation des blocs valides) ; les blocs redeviennent répliqués. Un DataNode mort peut aussi être mis hors service explicitement (`hdfs dfsadmin -shutdownDatanode` / decommission) mais le labo utilisera l'arrêt de conteneur pour simuler une panne. | Volume DataNode persistant par worker ; vérifier `fsck` après retour, puis de nouveau bloque. |

### 4.3 Réplication logique HDFS vs redondance matérielle réelle

- **Ce que HDFS réplique ici :** des **blocs logiques** stockés dans des **volumes Docker distincts** mais sur **le même disque physique** (`/home`, système de fichiers de l'hôte) et dans **la même machine**. La perte d'un conteneur DataNode (arrêt, suppression, corruption de son volume) laisse les autres répliques accessibles : c'est une **tolérance logicielle à la panne d'un processus/conteneur**, pas une tolérance matérielle.
- **Ce que le labo ne démontre pas :** perte d'un disque physique, panne d'alimentation, corruption RAM non détectée, perte de la machine hôte, incendie/site. Si le disque hôte ou la VM tombe, **toutes** les répliques disparaissent. Une véritable redondance matérielle exige des disques/machines/sites distincts et, pour HDFS, une topologie rack (`dfs.network.script`).
- **Point de défaillance unique du plan de contrôle :** un seul NameNode, sans haute disponibilité (pas de standby/JournalNode/ZKFC). L'arrêt du maître rend HDFS inaccessible en écriture et en lecture (sauf si un client garde un chemin direct, non prévu ici) même si les DataNodes tournent.

---

## 5. Phase D — Étude YARN et MapReduce

### 5.1 Rôles et flux d'exécution

| Composant | Rôle en mode multi-workers |
|---|---|
| **ResourceManager (RM)** | Sur le maître. Arbitre central des ressources : reçoit les demandes des ApplicationMasters, alloue des **containers** sur les NodeManagers selon la politique du scheduler (capacité par défaut / FIFO), suit les applications. UI 8088, REST `/ws/v1/cluster/*`. |
| **NodeManager (NM)** | Un par worker. Gère les ressources locales du nœud (`yarn.nodemanager.resource.memory-mb`, `cpu-vcores`), lance/arrête les containers, surveille leur mémoire (pmem) et relaie les logs. UI 8042. |
| **ApplicationMaster (AM)** | Conteneur spécial, un par application, alloué sur un NM. Négocie avec le RM les containers des tâches, surveille leur progression, gère les échecs et relances, écrit le statut final. |
| **Containers YARN** | Unités d'exécution isolées (mémoire/vCores réservés) hébergeant l'AM, les mappers, les reducers. La mémoire **demandée** est `yarn.app.mapreduce.am.resource.mb` / `mapreduce.map.memory.mb` / `mapreduce.reduce.memory.mb` ; la **JVM** utilise `mapreduce.*.java.opts` (`-Xmx` ≤ ~80 % de la mémoire du container). |
| **Scheduling** | Avec 2 ou 3 NMs, le RM combine les ressources de tous les NMs ; une application peut obtenir plusieurs containers répartis sur plusieurs workers. Sans scheduler de capacité configuré finement, le comportement par défaut suffit au labo. |
| **Locality** | Le RM privilégie, pour chaque tâche map, un NM dont le DataNode local héberge le bloc d'entrée (locality `NODE_LOCAL`). Le labo peut l'observer via les compteurs/l'UI (nombre de tâches NODE_LOCAL vs RACK_LOCAL vs OFF_SWITCH). En Docker sur une seule machine, la localité reste *logique* (même CPU/disque physique). |
| **Shuffle et Reduce** | Les sorties des mappers sont triées/partionnées, puis transférées par HTTP (`mapreduce_shuffle`, port 13562 par défaut) vers le(s) NM hébergeant les reducers. Avec plusieurs NMs, le shuffle traverse le réseau Docker bridge (virtuel). Les reducers agrègent par clé ; leur nombre et leur placement dépendent des ressources allouées. |

### 5.2 Paramètres YARN/MapReduce proposés pour le laboratoire

| Paramètre | Valeur labo proposée | Raison |
|---|---|---|
| `yarn.nodemanager.resource.memory-mb` | 1024 par worker (A_lab/B/C standard) ou 512 (C économe) | Tient dans la limite conteneur avec DN+NM+overhead (C économe : 0,45 + 0,45 + 0,5 = 1,4 Gi pour 1,75 Gi) |
| `yarn.nodemanager.resource.cpu-vcores` | 2 par worker | Permet AM + 1 tâche, ou 2 tâches par worker |
| `yarn.scheduler.maximum-allocation-mb` | = valeur NM d'un worker (1024 ; 512 en C économe) | Empêche de demander plus qu'un worker ne peut offrir |
| `yarn.scheduler.minimum-allocation-mb` | 128 ou 256 (à fixer) | Le défaut Hadoop 1024 empêcherait l'allocation des containers AM/maps de 192–384 Mo ; doit rester ≤ la plus petite demande |
| `yarn.scheduler.maximum-allocation-vcores` | 2 | Cohérent |
| `yarn.nodemanager.vmem-check-enabled` | `false` | Évite les faux positifs de mémoire virtuelle JVM sous Docker |
| `yarn.nodemanager.pmem-check-enabled` | `true` | Garder la protection mémoire réelle |
| `yarn.app.mapreduce.am.resource.mb` | 256–384 (standard) / 192–256 (C économe) | AM léger pour les petits jeux de test |
| `mapreduce.map.memory.mb` / `reduce.memory.mb` | 256–384 (standard) / 192–256 (C économe) | Permet plusieurs containers par worker |
| `mapreduce.map.java.opts` / `reduce.java.opts` | `-Xmx` ≈ 75–80 % de la mémoire du container | Éviter le dépassement du container |
| `yarn.nodemanager.local-dirs` / `log-dirs` | volumes/binds par worker | Isolation des données temporaires YARN |
| `mapreduce.job.reduces` | fixé explicitement par expérience (0, 1, 2…) | Comparer de façon contrôlée |

> Ces valeurs sont des **propositions pour le laboratoire** (12–16 Go partagés), pas des recommandations de production. `D-04` reste ouverte.

### 5.3 Parallélisme logiciel vs ressources matérielles réelles

Sur cette machine :

- **CPU** : 2 cœurs physiques / 4 threads pour **tous** les conteneurs, le maître, les AM et l'hôte. Passer de 1 à 2 ou 3 NodeManagers **ne crée aucun cœur supplémentaire** : au mieux, un job qui n'utilisait qu'un cœur peut en utiliser plusieurs en parallèle ; au pire, les JVM supplémentaires (DN/NM/AM) consomment du CPU et de la RAM et **ralentissent** l'ensemble.
- **Disque** : tous les DataNodes écrivent sur le même disque physique ; la réplication ×2/×3 multiplie les écritures et la lecture concurrente sur le même support. Le gain d'E/S d'une réplication (lecture depuis le nœud local) est atténué par le partage du disque.
- **Réseau** : le « réseau » entre nœuds est un bridge virtuel en mémoire, bien plus rapide qu'un réseau réel mais partageant le même CPU ; le shuffle et la réplication ne coûtent pas ce qu'ils coûteraient sur un cluster physique.
- **Conclusion honnête** : plus de workers = plus de **parallélisme logiciel observable** (tasks réparties, NMs, blocs répartis, réplication) mais **pas** plus de puissance matérielle. Aucun gain de performance n'est promis ; un ralentissement ou un plateau est plausible dès que le CPU/la RAM de l'hôte saturent, et doit être **mesuré**, pas supposé.

### 5.4 Benchmark reproductible proposé (non exécuté dans cette mission)

Objectif : comparer A_lab / B / C **à ressources hôte comparables** et faire apparaître la différence entre parallélisme logiciel et débit réel.

**Aucun benchmark n'a été exécuté dans cette mission** : les lignes ci-dessous décrivent un protocole et des résultats attendus, pas des mesures ; aucune conclusion de gain ou de perte de performance n'est tirée avant les mesures de la Mission 006.

**Principes :**
1. **Même image, même configuration de labo** (blocksize **1 MiB**, timeouts, heaps) et **même corpus / même nombre de splits** pour toutes les runs comparables ; seuls le nombre de workers et les tailles de YARN changent. La stack Mission 001 (A, 128 MiB) n'est pas modifiée : elle ne sert que de contexte R0 non comparable ; la référence comparable **A_lab** est un seul worker actif (DN+NM) dans le labo. **Ressources constantes par worker** entre A_lab, B et C : même `mem_limit` worker (2 Gi), mêmes `cpus` (1,0), mêmes heaps DN/NM (256m) et même `yarn.nodemanager.resource.memory-mb` (1024 Mo) ; le maître garde 1,5 Gi et la même configuration. La capacité YARN agrégée augmente donc naturellement avec le nombre de workers (1024 → 2048 → 3072 Mo) : c'est l'effet observé, pas une variable cachée.
2. **Jeux de données contrôlés et synthétiques**, jamais les 48,7 M de lignes TLC : par exemple, générer des fichiers texte (ou Parquet) de 5, 20, 50 MiB, **répliqués sur HDFS au préalable**, avec un nombre de splits connu (blocksize 1 MiB → cible 5, 20, 50 blocs). Privilégier un corpus à clés distribuées (ex. lignes `zone=XX,heure=YY,montant=…`) pour un WordCount-like / agrégat simple. **20 MiB / 1 MiB ne garantit pas automatiquement 20 maps** : le nombre réel de splits dépend de l'InputFormat et de ses paramètres (pour un fichier texte, `mapreduce.input.fileinputformat.split.minsize/maxsize` ; pour Parquet, les row groups et la taille de split). Fixer explicitement la taille de split visée (1 MiB) et vérifier les compteurs du job (`Total input paths`, `Launched map tasks`, `Map input records`) ; si le nombre de splits diffère, l'ajuster ou adapter la cible et le consigner.
3. **Job de référence stable** : le job pilote WordCount Java déjà validé (`poc/wordcount/`, `nyc-mobility-wordcount.jar`) ou un job de comptage simple fourni par Hadoop (`hadoop-mapreduce-examples`), **sans modifier le code** entre topologies.
4. **Réplication contrôlée** : pour les comparaisons inter-topologies A_lab/B/C (R1–R3), utiliser **RF=1 partout** afin que le coût de réplication (écritures, réseau) soit identique et que la seule variable soit le nombre de workers ; l'effet de RF est mesuré séparément à topologie fixe (E3, R4–R5). Toujours documenter RF, blocksize, nombre de splits/maps/reduces (`mapreduce.job.reduces` fixé).
5. **Répétitions** : minimum 3 exécutions par configuration (à froid/à chaud précisé), rapporter médiane et min/max, pas une seule mesure.
6. **Collecte** : temps mural de l'application YARN (`Application-Id`, `StartTime`/`FinishTime`/`Elapsed` via REST `/ws/v1/cluster/apps` ou UI 8088), compteurs MapReduce (nombre de maps, reduces, bytes lus/écrits, `Spilled Records`, `Shuffle`), nombre de containers et leur répartition (NM hostnames), durée par phase (map, shuffle, reduce), `docker stats` échantillonné, `free -h` hôte, `hdfs fsck` avant/après.
7. **Conditions de validité** : même charge hôte, stack applicative Mission 001 **arrêtée** pendant le benchmark, aucun autre job concurrent ; consigner l'état hôte (`free`, load average) avant chaque run.
8. **Pas d'extrapolation** : les mesures sur petits jeux ne prédisent pas les performances sur 48,7 M de lignes ; les écarts doivent être interprétés avec le CPU partagé.

**Grille d'interprétation attendue :** nombre de tâches exécutées sur plusieurs NMs (preuve du parallélisme logiciel), temps mural relatif, CPU hôte moyen, pics mémoire ; conclusion à formuler après mesures (« avec N workers sur ce CPU, le temps observe X ; le gain provient de la parallélisation de tâches I/O/CPU légères, pas d'un CPU supplémentaire »).

**Exemple de matrice de runs (à exécuter en Mission 006, pas ici) :**

| Run | Topologie | RF | Blocksize | Données | Maps attendues | Reduces | Mesure principale |
|---|---|---|---|---|---|---|---|
| R0 | A (Mission 001 inchangée) | 1 | 128 MiB | 20 MiB | 1 bloc / 1 split | 1 | contexte seul, **non comparable** (splits différents) |
| R1 | A_lab (maître + 1 worker DN/NM, labo) | 1 | 1 MiB | 20 MiB | ≈20 | 1 | référence comparable |
| R2 | B | 1 | 1 MiB | 20 MiB | ≈20 répartis sur 2 NMs | 1 | distribution + temps |
| R3 | C | 1 | 1 MiB | 20 MiB | ≈20 répartis sur 3 NMs | 1 | distribution + temps |
| R4 | B | 2 | 1 MiB | 20 MiB | ≈20 | 1 | coût de la réplication (comparer à R2) |
| R5 | C | 3 | 1 MiB | 20 MiB | ≈20 | 1 | coût de la réplication ×3 (comparer à R3) |

> R1–R3 partagent blocksize (1 MiB), corpus (20 MiB), nombre de splits **vérifié par les compteurs** (cible ≈20), job et nombre de reduces : seule la topologie change. Ressources par worker identiques (2 Gi, 1,0 vCPU, YARN 1024 Mo, heaps DN/NM 256m) ; seule la capacité agrégée croît avec le nombre de workers. Pour observer le shuffle/plusieurs reducers, exécuter une variante de R2/R3 avec `mapreduce.job.reduces=2` (mêmes blocs/splits). R4–R5 ne servent pas à comparer les workers entre eux mais le coût de la réplication à topologie fixe.

---

## 6. Phase E — Budget des ressources

### 6.1 Hypothèses de dimensionnement

- **Hôte (snapshot 2026-12-28 + mesure 2026-12-29)** : 15,5 GiB nominal ; au snapshot, ~8,3 GiB utilisés **stack Mission 001 en marche** (dont ~1,8 GiB de conteneurs : Hadoop 1,64 GiB, MongoDB 0,14 GiB, Redis 0,006 GiB), ~7,2 GiB « available » ; base hôte hors stack estimée ≈ 6,5 GiB ; zram 15,5 Go (ne pas compter dessus). **Mesure du 2026-12-29 après arrêt de tous les conteneurs en marche** (hadoop, mongodb, redis, lab-master) : `free -h` = **8,2 Gi utilisés, 7,3 Gi disponibles, 986 MiB de swap** ; avant arrêt (9,9 Gi utilisés, 5,6 Gi disponibles), les conteneurs totalisaient **≈1,7 GiB** (Hadoop 1,255 GiB, MongoDB 149,6 MiB, Redis 2,9 MiB, lab-master 300,9 MiB). L'arrêt des conteneurs libère donc ~1,7 GiB ; le reste (~8,2 GiB) est consommé par les applications hôte (IDE, navigateur, agents…). La base hôte hors conteneurs est **variable** (≈6,5 GiB au snapshot, ≈8,2 GiB mesurés avec la charge bureau actuelle) : mesurer `free -h` et fermer les applications hôte non nécessaires avant chaque campagne (le cache réclamable peut fausser une lecture naïve de `free`).
- **Trois notions distinctes** : (1) **limite cgroup** = plafond (`mem_limit`), jamais une consommation ; (2) **consommation réelle** = usage effectif à mesurer (`docker stats`, pics) ; (3) **mémoire disponible** = ce que l'hôte peut encore allouer après arrêt de la stack, mesurée avant chaque run. Le budget ci-dessous vérifie le pire cas « toutes limites atteintes » ; il ne remplace pas les mesures.
- **Marge de sécurité hôte visée : ≥ 2–3 GiB libres en permanence** (hors cache), jamais d'allocation de la totalité de la RAM.
- **Heaps JVM explicites** (ne pas dépendre des défauts Hadoop, ~1 Go par daemon) : NameNode 512 Mo, ResourceManager 512 Mo, DataNode 256 Mo, NodeManager 256 Mo ; overhead JVM/natif estimé 100–200 Mo par JVM.
- **Les containers YARN s'exécutent dans le conteneur worker** : la limite mémoire du worker doit couvrir DN + NM + overhead + `yarn.nodemanager.resource.memory-mb`. Un worker limité à 2 Gi avec `yarn.nodemanager.resource.memory-mb=1024` laisse ~1 Gi pour DN/NM/overhead.
- **MongoDB et Redis** (si lancés) : limites existantes 2 Gi (cache WiredTiger 1 Gi) et 512 Mi ; usage réel observé ~140 Mi et ~6 Mi au repos. **Ne pas les lancer simultanément avec le cluster multi-nœuds** dans les expériences (voir stratégie §6.5).

### 6.2 Budget par composant et par topologie

| Poste | A (actuel) | B (recommandé) | C (standard) | C (économe) |
|---|---:|---:|---:|---:|
| NameNode (JVM heap + overhead) | inclus dans 8 Gi | 512 Mo heap ≈ 0,7 Gi | 512 Mo heap ≈ 0,7 Gi | 384 Mo heap ≈ 0,6 Gi |
| ResourceManager (JVM heap + overhead) | inclus dans 8 Gi | 512 Mo heap ≈ 0,7 Gi | 512 Mo heap ≈ 0,7 Gi | 384 Mo heap ≈ 0,6 Gi |
| **Limite conteneur maître** | — | **1,5 Gi** | **1,5 Gi** | **1,5 Gi** |
| DataNode × N (256 Mo heap + overhead) | 1 (dans Hadoop 8 Gi) | 2 × ≈0,45 Gi | 3 × ≈0,45 Gi | 3 × ≈0,45 Gi |
| NodeManager × N (256 Mo heap + overhead) | 1 (dans Hadoop 8 Gi) | 2 × ≈0,45 Gi | 3 × ≈0,45 Gi | 3 × ≈0,45 Gi |
| Containers YARN (AM + maps/reduces) | 4096 Mo sur 1 NM | 2 × 1024 Mo = 2048 Mo | 3 × 1024 Mo = 3072 Mo | 3 × 512 Mo = 1536 Mo |
| **Limite conteneur par worker** | — | **2 Gi** | **2 Gi** | **1,75 Gi** |
| **Total limites Hadoop multi-nœuds** | 8 Gi (1 conteneur) | **5,5 Gi** (3 conteneurs) | **7,5 Gi** (4 conteneurs) | **6,75 Gi** (4 conteneurs) |
| MongoDB (si lancé) | 2 Gi | 2 Gi (à arrêter) | 2 Gi (à arrêter) | 2 Gi (à arrêter) |
| Redis (si lancé) | 512 Mi | 512 Mi (à arrêter) | 512 Mi (à arrêter) | 512 Mi (à arrêter) |
| Docker daemon / système hôte | ~0,2+ Gi + hôte | ~0,2+ Gi + hôte | ~0,2+ Gi + hôte | ~0,2+ Gi + hôte |
| Total avec stack applicative complète | 10,5 Gi de limites | 8,0 Gi (B + Mongo + Redis) | 10,0 Gi (C + Mongo + Redis) | 9,25 Gi |
| **Marge théorique pire cas — stack Mission 001 arrêtée** (base hôte hors stack ≈ 6,5 Gi) | référence | 15,5 − (6,5 + 5,5) = **≈ 3,5 Gi** | 15,5 − (6,5 + 7,5) = **≈ 1,5 Gi** | 15,5 − (6,5 + 6,75) = **≈ 2,25 Gi** |
| **Marge théorique pire cas — stack Mission 001 en marche** (hôte ≈ 8,3 Gi utilisé, limites atteintes) | référence (mesuré : 8,3 Gi utilisés, 7,2 Gi disponibles) | 15,5 − (8,3 + 5,5) = **≈ 1,7 Gi** (tight) | 15,5 − (8,3 + 7,5) = **≈ −0,3 Gi** | 15,5 − (8,3 + 6,75) = **≈ 0,45 Gi** |
| **Marge théorique pire cas — mesure 2026-12-29, tous conteneurs arrêtés** (base hôte ≈ 8,2 Gi, charge bureau actuelle) | référence | 15,5 − (8,2 + 5,5) = **≈ 1,8 Gi** | 15,5 − (8,2 + 7,5) = **≈ −0,2 Gi** | 15,5 − (8,2 + 6,75) = **≈ 0,55 Gi** |

> **Lecture du budget :** les « limites » sont des plafonds cgroup, pas la consommation réelle. Les marges ci-dessus sont des **pires cas « toutes limites atteintes »** ; la consommation réelle attendue est plus basse (au repos, estimations non mesurées : worker B DN+NM ~0,7–1,2 Gi, maître ~1,2–1,6 Gi) et sera mesurée en Mission 006. La base hôte hors stack ≈ 6,5 Gi est une estimation à partir du snapshot (8,3 Gi utilisés − ~1,8 Gi de conteneurs) ; la mesure du 2026-12-29 après arrêt de tous les conteneurs donne une base hôte ≈ 8,2 Gi (applications bureau) et 7,3 Gi disponibles. Avec cette charge bureau, la marge pire cas de B tombe à ≈ 1,8 Gi et celles de C standard/C économe à ≈ −0,2/≈ 0,55 Gi : fermer les applications hôte non nécessaires ou rester en B. Le tableau sert à vérifier qu'**aucune limite ne peut être franchie sans marge** et à interdire les configurations qui dépassent la RAM.
>
> **Cohérence du budget C économe (corrigé) :** par worker, DN 0,45 Gi (256 Mo heap + ~0,2 Gi overhead) + NM 0,45 Gi + containers YARN 0,5 Gi (512 Mo) = **1,4 Gi pour une limite de 1,75 Gi**, soit ≈ 0,35 Gi de marge pour les processus natifs/cache ; le maître 1,5 Gi couvre NN 0,6 Gi + RM 0,6 Gi = 1,2 Gi (marge ≈ 0,3 Gi). Les allocations YARN sont des plafonds, pas une consommation permanente, mais la somme des plafonds tient ici sous la limite du conteneur (l'ancienne combinaison 1,5 Gi avec 768 Mo de YARN et des heaps inchangés était incohérente : 1,65 Gi estimés > 1,5 Gi).

### 6.3 CPU

| Topologie | Propositions `cpus` Docker | vCores YARN logiques | Commentaire |
|---|---|---:|---|
| A | aucune (actuel) | 2 | Référence |
| B | maître 0,5–1,0 ; worker 1,0 chacun | 4 | Total 2,5–3 vCPU sur 4 threads ; laisse du CPU à l'hôte et à Docker |
| C | maître 0,5 ; worker 1,0 chacun | 6 | Total 3,5 vCPU sur 4 threads ; sursouscription logique assumée : les vCores YARN ne sont pas des cœurs physiques |

Sans limite CPU, un worker peut monopoliser les 4 threads et affamer l'hôte ; avec une limite trop basse, on mesure l'effet du throttling plutôt que celui de Hadoop. Le compromis proposé (worker 1,0, maître 0,5) est un choix de **reproductibilité**, à documenter dans chaque protocole ; une variante sans limite peut être comparée comme expérience distincte.

### 6.4 Configurations viables / risquées / à exclure

| Configuration | Verdict | Justification |
|---|---|---|
| A (actuelle, 1 conteneur 8 Gi + stack) | **Viable — référence** | Validée Mission 001 (10 tests) ; limites cumulées 10,5 Gi mais usage réel faible |
| B (1 maître 1,5 Gi + 2 workers 2 Gi, stack applicative arrêtée) | **Viable — recommandée** | 5,5 Gi de limites ; marge théorique ≈ 3,5 Gi au pire cas (base hôte hors stack ≈ 6,5 Gi ; consommation réelle attendue plus basse, à mesurer), ≈ 1,8 Gi avec la base mesurée le 2026-12-29 (≈8,2 Gi de charge bureau) ; ~1,7 Gi seulement si la stack reste en marche et toutes les limites sont atteintes ; permet réplication, panne, 2 NMs |
| B + MongoDB + Redis + apps hôte chargées | **Risquée** | 8,0 Gi de limites labo + base hôte hors stack ≈ 6,5 Gi ≈ 14,5 Gi si tout atteint ses limites → marge théorique ≈ 1 Gi ; arrêter la stack applicative |
| C standard (1,5 + 3×2 = 7,5 Gi, stack arrêtée, hôte ≈ 6–7 Gi utilisés) | **Viable sous conditions** | Marge théorique ≈ 1,5 Gi au pire cas (base 6,5 Gi) ; ≈ −0,2 Gi avec la base mesurée le 2026-12-29 (≈8,2 Gi de charge bureau → fermer les applications hôte) ; à surveiller ; recommandé uniquement pour les expériences RF=3 et la re-réplication RF=2 |
| C standard avec hôte à 8,3 Gi utilisés (stack en marche) | **Risquée** | Marge théorique ≈ −0,3 Gi aux limites → OOM-kill possible, swap zram → latences |
| C économe (1,5 + 3×1,75 = 6,75 Gi, stack arrêtée) | **Viable — repli recommandé de C** | Marge théorique ≈ 2,25 Gi au pire cas (base 6,5 Gi) ; ≈ 0,55 Gi avec la base mesurée le 2026-12-29 (≈8,2 Gi de charge bureau → fermer les applications hôte) ; budget par worker cohérent (1,4 Gi estimés pour 1,75 Gi de limite) ; `RF=3` et 3 NMs conservés, mémoire YARN par worker réduite à 512 Mo (heaps NN/RM 384m, DN/NM 256m) |
| C économe avec stack Mission 001 en marche | **Risquée** | Marge théorique ≈ 0,45 Gi aux limites (< 1 Gi) → arrêter la stack applicative |
| Master séparé en 2 conteneurs NN + RM | **À exclure sur cette machine** | +1–1,5 Gi pour un bénéfice pédagogique marginal ; sur 64 Go pourquoi pas, pas ici |
| C avec `yarn.nodemanager.resource.memory-mb=4096` par worker (défaut actuel) | **À exclure** | 3 × 4 Gi = 12 Gi de containers YARN seuls > RAM disponible, incohérent avec les limites conteneur (OOM garanti) |
| Multi-nœuds + traitement complet 48,7 M lignes TLC | **À exclure** | Hors périmètre de l'étude et des ressources ; jeux contrôlés uniquement |
| Toute topologie dont les limites cumulées + hôte laissent < 1 Gi de marge | **À exclure** | Pas de marge de sécurité ; risque OOM/instabilité |

### 6.5 Stratégie d'exécution sans contention mémoire

1. **Ne pas lancer la stack applicative Mission 001 en parallèle des expériences Hadoop multi-nœuds** : arrêter proprement (pas supprimer) les services de développement avant chaque campagne :
   ```bash
   # Procédure FUTURE (Mission 006), à ne pas exécuter pendant cette étude :
   docker compose -f docker-compose.dev.yml stop
   ```
   Les volumes restent intacts ; `docker compose -f docker-compose.dev.yml start` les remet en service après les expériences. Vérifier la mémoire libre (`free -h`) avant de démarrer le labo.
2. **Ne pas lancer MongoDB ni Redis du labo pour les expériences HDFS/YARN** : ils ne sont nécessaires qu'à l'application, pas aux mécanismes distribués étudiés.
3. **Démarrer les workers après le maître** (healthcheck) et **les arrêter avant le maître** (ordre inverse) pour un arrêt gracieux.
4. **Surveiller pendant chaque run** : `docker stats` et `free -h` ; consigner avant/après ; si la mémoire disponible hôte passe sous ~1 Gi, arrêter le run et réduire (C → C économe ou B).
5. **Éviter le swap zram comme solution** : il masque la pression mémoire et fausse les mesures de latence.
6. **Exécuter une campagne à la fois** (une topologie à la fois, un run à la fois) sur cette machine ; pas de benchmarks concurrents.

---

## 7. Phase F — Conception Docker (proposition, non créée)

### 7.1 Architecture Compose recommandée (Topologie B)

```mermaid
flowchart LR
    subgraph HOST["Hôte unique — 1 CPU physique (2 cœurs / 4 threads), 15,5 GiB RAM, 1 disque"]
        subgraph LAB["Projet Compose nyc-mobility-lab-multinode — réseau dédié nyc-mob-lab-net"]
            M["master<br/>nyc-mobility-lab-master<br/>NameNode + ResourceManager<br/>JVM NN 512m + RM 512m<br/>limite 1,5 Gi / 0,5–1 vCPU<br/>volumes: lab_namenode, lab_logs_master"]
            W1["worker1<br/>nyc-mobility-lab-worker1<br/>DataNode + NodeManager<br/>limite 2 Gi / 1 vCPU<br/>volume: lab_worker1_datanode"]
            W2["worker2<br/>nyc-mobility-lab-worker2<br/>DataNode + NodeManager<br/>limite 2 Gi / 1 vCPU<br/>volume: lab_worker2_datanode"]
            N1["worker3 (Topologie C uniquement)<br/>DataNode + NodeManager<br/>limite 2 Gi / 1 vCPU"]
        end
        OLD["Stack Mission 001 — nyc-mobility (hadoop, mongodb, redis)<br/>INCHANGÉE — arrêtée pendant les expériences, volumes jamais réutilisés"]
    end

    W1 -- "DNS Docker: master:9000 / master:8032<br/>heartbeats, block reports, shuffle" --> M
    W2 -- "heartbeats, block reports, shuffle" --> M
    N1 -. "uniquement Topologie C" .-> M
    M -. "pipeline d'écriture HDFS (client) vers les DataNodes" .-> W1
    M -. "pipeline d'écriture HDFS" .-> W2

    M -->|"ports publiés loopback:<br/>9870 NameNode UI, 8088 RM UI"| USER["Poste hôte (curl / navigateur / CLI)"]
    W1 -->|"UIs optionnelles loopback dediees<br/>ou inspection docker exec"| USER

    classDef master fill:#1f6feb,color:#fff,stroke:#0b3d91,stroke-width:2px
    classDef worker fill:#238636,color:#fff,stroke:#0b4f1d,stroke-width:2px
    classDef old fill:#6e7781,color:#fff,stroke-dasharray: 5 5
    classDef user fill:#8250df,color:#fff
    class M master
    class W1,W2,N1 worker
    class OLD old
    class USER user
```

> Schéma logique de la **Topologie B recommandée** ; `worker3` (grisé) n'existe qu'en Topologie C. Les volumes sont indépendants par DataNode : **aucun DataNode ne partage son répertoire de données**.

### 7.2 Décisions de conception Docker

| Sujet | Proposition |
|---|---|
| **Projet / isolation** | Projet Compose `nyc-mobility-lab-multinode`, fichier futur `docker-compose.multinode-lab.yml` (ou `docker/multinode-lab/`), **distinct** de `docker-compose.dev.yml` ; aucun service partagé. |
| **Réseau et DNS** | Réseau bridge dédié `nyc-mob-lab-net` ; résolution par noms de service `master`, `worker1`, `worker2`, `worker3` ; `container_name` fixes `nyc-mobility-lab-*` ; pas d'IP statiques. |
| **Image** | Réutiliser la base locale `apache/hadoop:3.5.0` avec un Dockerfile de labo (ex. `docker/hadoop-multinode/Dockerfile`) ou une image `nyc-mobility-hadoop-lab:3.5.0` ; configuration commune embarquée ; entrypoint par rôle. Aucune reconstruction de l'image Mission 001. |
| **Rôles** | Script d'entrée unique paramétré par `HADOOP_ROLE` (`master` : NameNode + ResourceManager ; `worker` : DataNode + NodeManager), ou commandes distinctes par service. Pas de SSH inter-conteneurs nécessaire. |
| **Volumes** | Un volume nommé **par DataNode** : `lab_worker1_datanode` → `/data/lab/datanode` dans worker1, etc. `lab_namenode` → `/data/lab/namenode` dans master. `lab_yarn_local_*`, `lab_logs_*`, `lab_yarn_log_*` séparés par nœud. **Interdiction absolue** de monter `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log`, `mongo_data`, `redis_data` dans le labo. |
| **Formatage NameNode** | Volontairement **explicite et unique** : première initialisation par commande dédiée dans le conteneur maître, garde similaire à `ALLOW_NAMENODE_FORMAT=1` limitée aux volumes `lab_*` ; jamais de formatage automatique. |
| **Configuration centralisée** | Répertoire unique `docker/hadoop-multinode/conf/` (ou config montée en lecture seule) avec `core-site.xml`, `hdfs-site.xml`, `yarn-site.xml`, `mapred-site.xml`, `hadoop-env.sh` (heaps explicites) ; paramètres de labo : `fs.defaultFS=hdfs://master:9000`, `yarn.resourcemanager.hostname=master`, `dfs.blocksize=1048576`, `dfs.namenode.heartbeat.recheck-interval=30000`, heaps réduits, `yarn.nodemanager.vmem-check-enabled=false`. `dfs.replication` par défaut 2 (B) ou 3 (C), surchargeable par fichier (`hdfs dfs -setrep`). |
| **Ports** | Publication **loopback uniquement** : `127.0.0.1:9870:9870` et `127.0.0.1:8088:8088` sur le maître (UIs NameNode/RM). UIs workers optionnelles via ports hôte distincts (ex. 19864/18042, 19865/18043, 19866/18044) ou laissées non publiées avec inspection par `docker exec`/`curl` interne. Aucune exposition 0.0.0.0. |
| **Healthchecks** | Maître : HTTP JMX NameNode `State=active` + `FSState=Operational` (NameNode seul, **sans** exiger `NumLiveDataNodes>=1` pour ne pas bloquer le démarrage des workers) + REST RM `state=STARTED` ; `start_period` généreux (ex. 40–60 s), `interval 10s`, `retries` ~12–18. Worker : HTTP DataNode 9864 répond + NodeManager 8042 répond (ou JMX NM), `start_period` 20–30 s. Vérification post-démarrage distincte : `NumLiveDataNodes == N`, `activeNodes == N`. |
| **Ordre de démarrage** | `worker1/worker2` `depends_on: master: condition: service_healthy` ; le maître démarre NN et RM sans attendre les workers ; les DataNodes s'enregistrent ensuite (le NameNode sort du safe mode une fois les blocs/seuil atteints ; sur un cluster neuf vide, il sort du safe mode après l'enregistrement des DataNodes). |
| **Arrêt gracieux** | Chaque conteneur piège SIGTERM/SIGINT et arrête ses daemons dans l'ordre : worker = NodeManager puis DataNode ; maître = ResourceManager puis NameNode ; attendre la fin de l'arrêt. `stop_grace_period: 45s` (au moins 30 s) ; les workers s'arrêtent avant le maître (Compose arrête les dépendants en premier) ; `restart: unless-stopped` (ou `no` pour le labo afin d'éviter des redémarrages pendant les expériences de panne — **recommandé : `no` ou `unless-stopped` avec arrêt explicite des conteneurs pour simuler la panne** ; utiliser `docker stop worker1` qui est suffisant). |
| **Persistance après redémarrage** | Volumes nommés par nœud : `lab_namenode` conserve les métadonnées, chaque `lab_workerN_datanode` conserve les blocs de son DataNode ; un `docker compose restart` ou un redémarrage hôte retrouve l'état ; test de persistance à réaliser en Mission 006. |
| **Identité stable** | Noms de conteneurs/services fixes ; volumes nommés ; pas de recréation destructive. Pour les expériences de panne : `docker stop` (pas `rm`, pas `down -v`). |
| **Ressources** | `mem_limit` maître 1,5 Gi, worker 2 Gi ; `cpus` maître 0,5–1,0, worker 1,0 ; pas de `PidsLimit` nécessaire ; pas de `deploy.resources` Swarm. |

### 7.3 Ce qui ne doit PAS être fait dans le futur labo

- Réutiliser un volume `hadoop_*`, `mongo_data`, `redis_data` ou le réseau `nyc-mob-net`/projet `nyc-mobility`.
- Modifier `docker-compose.dev.yml`, l'image `nyc-mobility-hadoop:3.5.0` ou les configurations actuelles pour y introduire du multi-nœuds.
- Exécuter `docker compose down -v` ou `docker volume rm` sur les volumes existants.
- Exposer les UIs sur `0.0.0.0`.
- Partager un volume DataNode entre deux workers.
- Lancer le labo et la stack applicative complète simultanément sur cette machine.

---

## 8. Phase G — Programme d'expérimentation (pour la future Mission 006)

**Prérequis communs :** stack Mission 001 arrêtée (`compose stop`, volumes conservés) ; labo Topologie B ou C démarré et `healthy` ; vérifications `hdfs dfsadmin -report` (N DataNodes live), `yarn node -list` (N NMs RUNNING), `hdfs dfsadmin -safemode get` (`OFF`) ; jeux de données **synthétiques contrôlés** (ex. générés localement, quelques Mo, jamais TLC 48,7 M lignes) ; journal horodaté de chaque commande/sortie dans `reports/evidence/`.

| # | Expérience | Hypothèse | Procédure | Outils / commandes d'observation | Résultat attendu | Mesures | Critères de réussite |
|---|---|---|---|---|---|---|---|
| E1 | Écrire des fichiers dans HDFS | Un fichier écrit dans HDFS est découpé en blocs et répliqué selon `dfs.replication` | Créer un fichier synthétique de ~10 MiB (10 blocs en 1 MiB) ; `hdfs dfs -put` ; attendre réplication ; `chmod`/permissions inchangés | `hdfs dfs -put`, `hdfs dfs -ls -h`, `hdfs fsck /lab/in -files -blocks -locations`, `hdfs dfsadmin -report`, JMX NameNode, UI 9870 | Fichier présent, taille identique, blocs visibles avec leurs emplacements | nb blocs, taille, temps `put`, `fsck` (HEALTHY), répliques par bloc | `fsck` OK ; nombre de blocs = ceil(taille/blocksize) ; `Replication` = RF configuré ; toutes les répliques `live` |
| E2 | Observer la répartition entre DataNodes | Les blocs (et répliques) sont distribués sur des DataNodes distincts, pas tous sur un seul | Lire `fsck -blocks -locations` et les blocs dans l'UI ; compter les blocs/répliques par hostname DataNode | `hdfs fsck ... -locations`, UI NameNode → blocs, `hdfs dfsadmin -report` par DN (DFS Used) | Répliques sur des hôtes distincts ; volume `DFS Used` augmente sur plusieurs DataNodes ; en B (RF=2) chaque bloc sur 2 DNs différents | nb blocs par DN, répliques par DN, octets utilisés par DN | Chaque bloc a RF répliques sur RF nœuds distincts ; au moins 2 DNs (B) / 3 (C) impliqués ; aucune violation de placement |
| E3 | Comparer RF=1, RF=2, RF=3 | L'augmentation de RF augmente l'espace utilisé et la tolérance aux pannes ; RF=3 ne peut être satisfait qu'avec ≥3 DNs | Sur le même fichier de test : `hdfs dfs -setrep -w 1`, puis 2, puis 3 (en B et C) ; relever `fsck`, `DFS Used`, et en B constater que RF=3 reste sous-répliqué | `hdfs dfs -setrep -w N /lab/in`, `hdfs fsck`, `hdfs dfsadmin -report`, JMX `UnderReplicatedBlocks` | B : RF=1 OK, RF=2 OK, RF=3 → blocs sous-répliqués (2 répliques max) ; C : RF=1/2/3 satisfaits ; stockage ≈ RF × données | `DFS Used` par RF, nb répliques par bloc, `UnderReplicatedBlocks`, temps `setrep` (approx.) | Pour RF ≤ nb DNs : `fsck` réplication = RF et `UnderReplicatedBlocks=0` ; pour RF > nb DNs : sous-réplication détectée et expliquée, pas de perte de données |
| E4 | Arrêter un DataNode | L'arrêt d'un DataNode rend ses répliques indisponibles ; si RF≥2 les données restent lisibles, les blocs deviennent sous-répliqués après détection | En B (RF=2 sur 2 DNs) ou C (RF=2 ou 3 sur 3 DNs) : `docker stop nyc-mobility-lab-worker1` ; attendre la détection (~90 s avec recheck 30 s) ; relire le fichier ; `fsck` | `docker stop ...worker1` ; `hdfs dfsadmin -report` (Live/Dead), `hdfs fsck / -files -blocks`, `hdfs dfs -cat` ou `-get`, JMX `NumLiveDataNodes`/`NumDeadDataNodes`/`UnderReplicatedBlocks` | `Dead datanodes (1)` ; `Live datanodes (N-1)` ; fichier toujours lisible si RF≥2 ; blocs sous-répliqués (`UnderReplicatedBlocks` > 0) ; si RF=1 → blocs manquants, lecture impossible | temps de détection, nb blocs sous-répliqués, `fsck` avant/après, lecture OK/KO | Détection ≤ ~2 min ; lecture réussie pour RF≥2 ; `UnderReplicatedBlocks` > 0 ; comportement attendu et documenté pour RF=1 |
| E5 | Observer les blocs sous-répliqués | Sans DataNode cible supplémentaire, la sous-réplication persiste ; elle est visible et quantifiée | Pendant E4 : relever `fsck` détaillé (bloc par bloc), `UnderReplicatedBlocks`, nombre de répliques vivantes | `hdfs fsck / -files -blocks -locations`, `hdfs dfsadmin -metasave`, JMX | Chaque bloc répliqué sur N-1 DNs au lieu de RF ; `Missing blocks: 0` si RF≥2 ; `Under-replicated blocks: > 0` | nb blocs sous-répliqués, répliques vivantes par bloc, `Missing blocks`, `UnderReplicatedBlocks` | Rapport `fsck` explicite cohérent ; aucun bloc perdu si RF≥2 ; pas de re-réplication impossible expliquée (B) vs possible (C RF=2 avec 3 DNs) |
| E6 | Observer la récupération après redémarrage | Le redémarrage du DataNode restaure les répliques de ses blocs ; HDFS revient à l'état nominal | `docker start nyc-mobility-lab-worker1` ; attendre enregistrement/heartbeat/block report ; `fsck` et `report` ; relire le fichier | `docker start`, `hdfs dfsadmin -report`, `hdfs fsck`, JMX, `hdfs dfs -get` | `Live datanodes (N)` ; `UnderReplicatedBlocks` revient à 0 (après réconciliation) ; `fsck HEALTHY` ; fichier lisible | durée de récupération, état `UnderReplicatedBlocks`/`fsck`, `DFS Used` | Retour à `NumLiveDataNodes=N`, `UnderReplicatedBlocks=0`, `fsck HEALTHY`, fichier lisible ; volume du worker intact |
| E7 | Soumettre un job MapReduce | Un job s'exécute sur YARN, lit HDFS et écrit HDFS, avec AM + containers sur les NMs | Utiliser le jar pilote WordCount (`poc/wordcount/`, déjà validé) ou un job d'exemple sur un corpus synthétique HDFS ; soumettre via `hadoop jar` depuis le maître ou le worker ; suivre l'application | `hadoop jar ...`, UI/REST 8088 `/ws/v1/cluster/apps`, `yarn logs -applicationId`, `hdfs dfs -cat` sortie, compteurs | Application `SUCCEEDED`, sortie conforme et réconciliée (comptage attendu), containers visibles | Application-Id, temps mural, nb maps/reduces, compteurs, sortie vérifiée | `Final-State : SUCCEEDED` ; sortie exacte (réconciliation) ; application visible avec NMs actifs |
| E8 | Observer la répartition des tâches entre NodeManagers | Avec plusieurs NMs et assez de splits, les maps sont distribuées sur plusieurs workers (localité NODE_LOCAL privilégiée) | Job sur un corpus de plusieurs blocs (ex. 10–20 Mo / blocs 1 MiB, RF=2 sur 2 DNs), `mapreduce.job.reduces=1` puis 0 ; relever l'affectation des containers | REST `/ws/v1/cluster/apps/{app}/...`, `yarn logs`, UI 8088 (containers par node), compteurs de localité | Maps réparties sur worker1 et worker2 (puis worker3 en C) ; lieux des blocs alignés avec les DNs (NODE_LOCAL quand possible) | nb containers par NM, hôte des maps, nb NODE_LOCAL/RACK_LOCAL/OFF_SWITCH, temps par phase | Au moins 2 NMs utilisés (B) / 3 (C) pour assez de splits ; localité cohérente avec le placement des blocs ; sortie identique entre topologies |
| E9 | Comparer les performances avec différents nombres de workers | Plus de workers/logique de parallélisme ne garantit pas un gain proportionnel : le CPU/disque physique est partagé | Même corpus 20 MiB, même blocksize 1 MiB, même job, même RF=1, même nb de reduces ; **mêmes ressources par worker** (2 Gi, 1,0 vCPU, YARN 1024 Mo, heaps DN/NM 256m) entre A_lab, B et C ; **vérifier le nombre réel de maps/splits via les compteurs** (cible ≈20, dépend de l'InputFormat : fixer les tailles de split, sinon ajuster/documenter) ; 3 répétitions par topologie à charge hôte comparable ; R0 (A existante 128 MiB) séparé et non comparé ; mesurer et rapporter médiane/min/max | REST YARN (temps inicio/fin), compteurs, `docker stats`, `free -h`, `uptime`/load, journal des runs | Résultats mesurés et honnêtes : gain éventuel sur certaines charges, plateau/dégradation possible par saturation CPU/disque ; aucune extrapolation TLC | temps mural, CPU moyen par conteneur, pic RAM, temps map/shuffle/reduce, écart-type | Protocole identique respecté (ressources par worker identiques, nombre réel de splits/maps consigné et contrôlé) ; mesures répétées et brutes archivées ; conclusion distinguant parallélisme logiciel et ressources matérielles ; aucun chiffre inventé |
| E10 | Arrêter un NodeManager | L'arrêt d'un NM retire ses ressources du RM ; les tâches en cours sur ce NM échouent/relancées ; les DataNodes restent disponibles si le même conteneur héberge DN et NM (attention à l'arrêt couplé) | Arrêter le NodeManager isolément (commande interne au conteneur worker, ex. `yarn --daemon stop nodemanager`) plutôt que le conteneur entier si on veut garder le DataNode ; lancer ou soumettre un job avant/après et observer le RM | `yarn node -list`, REST `/ws/v1/cluster/nodes`, UI 8088, `yarn --daemon stop/start nodemanager`, logs YARN, `hdfs dfsadmin -report` | RM voit `N-1` NMs actifs ; capacité YARN réduite ; nouvelle application s'exécute avec moins de containers ou reste en attente ; si un conteneur tournait sur le NM arrêté, l'AM le relaie/détecte l'échec selon le cas ; DataNode toujours live si arrêt NM seul | `activeNodes`, capacité mémoire/vCores RM, états des applications, temps de reprise après redémarrage NM | `yarn node -list` reflète la perte ; le job soumis après s'exécute sur les NMs restants ou reste en attente de ressources (attendu et documenté) ; HDFS non affecté si DN conservé ; redémarrage NM ⇒ `activeNodes=N` |

**Jeux de données contrôlés :** fichiers texte synthétiques générés localement (ex. quelques fichiers de 5–20 MiB avec lignes structurées simples), copiés dans le HDFS du **labo** uniquement. **Aucune donnée TLC, aucun des 48 722 602 lignes.** Les sorties des expériences restent dans le HDFS du labo ou sont exportées localement ; preuves archivées dans le dépôt.

**Critères de réussite de la campagne :** les 10 expériences exécutées avec commandes et sorties archivées ; chaque hypothèse confirmée ou infirmée explicitement ; aucune extrapolation de performance ; aucune modification des volumes Mission 001 ; environnement labo arrêté ou laissé en état documenté à la fin ; aucun commit/push sans autorisation.

---

## 9. Limites de la simulation Docker (à documenter partout)

| Limite | Ce que cela signifie | Ce que le labo permet d'apprendre | Ce qu'il ne permet **pas** de démontrer |
|---|---|---|---|
| **CPU physique partagé** | 2 cœurs / 4 threads pour tous les conteneurs, le maître et l'hôte | Parallélisme logiciel, répartition des tâches, scheduling YARN, localité logique | Accélération réelle proportionnelle au nombre de nœuds ; scalabilité CPU |
| **Disque physique partagé** | Tous les volumes DataNode sur le même système de fichiers / disque | Réplication logique, blocs, récupération de processus, occupation ×RF | Redondance face à une panne de disque ; gain d'E/S réel de la localité |
| **Réseau virtuel** | bridge Docker en mémoire sur le même hôte | DNS, communication inter-conteneurs, shuffle, pipeline d'écriture | Latences/pertes réelles d'un réseau physique ; topologie rack réelle |
| **Absence de redondance matérielle** | Une seule machine, une seule alimentation, un seul disque | Tolérance à la panne d'un **conteneur** DataNode ; mécanismes HDFS | Tolérance à une panne matérielle, site, rack, disque |
| **NameNode unique** | Un seul NameNode, pas de standby | Rôle critique du NameNode, safe mode, métadonnées | Haute disponibilité du plan de contrôle, bascule automatique |
| **Pas de vraie HA du plan de contrôle** | RM unique aussi ; pas de ZKFC/JournalNode | Comportement en cas d'arrêt du maître (indisponibilité) | Continuité de service, failover, split-brain |
| **Même noyau / même hôte** | Tous les conteneurs partagent le noyau, l'horloge, la RAM de l'hôte | Isolation cgroup mémoire/CPU, orchestration Compose | Isolation réelle, performances multi-machines, profils de panne réalistes |

**Formulation à utiliser dans le cahier des charges / la soutenance :** « le laboratoire reproduit sur une seule machine un **cluster Hadoop multi-conteneurs** destiné à **observer les mécanismes distribués** (placement et réplication des blocs, détection et récupération de DataNodes, répartition YARN, localité logique, pannes de processus). Il ne constitue **pas** un cluster physique tolérant aux pannes ni une mesure de scalabilité matérielle. »

---

## 10. Risques, décisions à valider et proposition de Mission 006

### 10.1 Risques spécifiques

| Risque | Probabilité | Impact | Mitigation |
|---|---|---|---|
| Contention mémoire (hôte ≈ 6,5–8,2 Gi hors conteneurs selon charge bureau, ≈ 8,3 Gi stack en marche, + cluster) | Élevée | Élevé | Tous les conteneurs arrêtés avant campagne (vérifier `docker ps -a`) ; fermer les applications hôte non nécessaires ; topologie B par défaut ; C économe si besoin ; surveiller la mémoire disponible réelle et la consommation (pas seulement les limites) via `free -h` et `docker stats` ; arrêter le run si < 1 Gi disponible |
| OOM-kill d'un worker (DN/NM + containers YARN dans la limite cgroup) | Moyenne | Moyen | Limites conteneur cohérentes avec `yarn.nodemanager.resource.memory-mb` ; heaps explicites ; `pmem-check=true` |
| Détection de panne DataNode trop lente (~10,5 min par défaut) | Certaine avec défauts | Moyen (TP trop long) | `dfs.namenode.heartbeat.recheck-interval=30000` (≈90 s) ; documenter le seuil |
| Confusion des volumes avec la Mission 001 | Faible si discipline | Élevé (perte de données) | Projet/noms/volumes `lab_*` distincts ; interdiction explicite de monter `hadoop_*`/`mongo_data`/`redis_data` ; garde de formatage |
| Démarrage bloqué par healthcheck maître exigeant un DataNode | Moyenne si copié du compose actuel | Moyen | Healthcheck maître = NN+RM seulement ; vérification des N DataNodes séparée |
| Interprétation abusive des benchmarks (gain inventé) | Moyenne | Élevé (crédibilité) | Protocole répété, mesures brutes, distinction parallélisme logiciel / matériel, aucune extrapolation TLC |
| Saturation CPU / throttling dû aux limites `cpus` | Moyenne | Moyen | Limites documentées ; comparer si nécessaire avec/sans limite dans une expérience dédiée |
| Blocs sous-répliqués permanents en B avec RF=3 | Attendue | Faible | Expliquer la limite (2 DNs) ; utiliser C pour RF=3 ; ne pas présenter comme un bug |

### 10.2 Décisions nécessitant validation humaine (aucune tranchée ici)

1. **Valider la topologie recommandée** : B (1 maître + 2 workers, 5,5 Gi) par défaut, avec C (standard ou économe) réservée aux expériences RF=3 et de re-réplication RF=2.
2. **Valider le budget** : heaps (NN/RM 512 Mo, DN/NM 256 Mo), limites conteneurs (maître 1,5 Gi, worker 2 Gi), `yarn.nodemanager.resource.memory-mb=1024`, `cpus` (maître 0,5–1,0, worker 1,0), `yarn.scheduler.minimum-allocation-mb` à fixer (128 ou 256, ≤ AM/maps) ; **budget C économe recalculé** : maître 1,5 Gi (NN/RM 384m), worker 1,75 Gi (DN/NM 256m + YARN 512 Mo = 1,4 Gi estimés), total 6,75 Gi.
3. **Valider le nommage et l'isolation** : projet `nyc-mobility-lab-multinode`, réseau `nyc-mob-lab-net`, volumes `lab_*`, fichier Compose futur dédié. Ne pas toucher à `docker-compose.dev.yml` ni aux volumes Mission 001.
4. **Valider les paramètres de laboratoire HDFS** : blocksize 1 MiB, `dfs.replication` par défaut 2 (B) / 3 (C), `dfs.namenode.heartbeat.recheck-interval=30000` (détection ~90 s), formatage explicite unique du NameNode de labo.
5. **Valider la politique d'arrêt pendant les expériences** : arrêter la stack Mission 001 (`compose stop`, sans suppression de volumes) et ne pas lancer MongoDB/Redis pendant les campagnes HDFS/YARN.
6. **Valider le programme d'expérimentation E1–E10** et les jeux de données synthétiques (aucun TLC).
7. **Maintenir D-04 ouverte** : ces éléments ne tranchent pas le dimensionnement HDFS de production ; ils préparent une décision ultérieure après mesures.
8. **Valider les mises à jour documentaires** proposées (référence dans `docs/12`, `docs/14`, `docs/10`).
9. **Valider l'omission volontaire du SecondaryNameNode dans le labo** (A la conserve ; ajout possible plus tard sur le maître avec limite portée à ~1,8–2,0 Gi) et la règle de comparabilité (A_lab à 1 MiB, R0 A existante en 128 MiB contextuelle uniquement).

### 10.3 Proposition de Mission 006 (à valider avant toute création)

**Mission 006 — Mise en œuvre et expérimentation du laboratoire Hadoop multi-nœuds (Topologie B, puis C si validée).**

1. **Préparation** : créer le projet Compose isolé `nyc-mobility-lab-multinode` (fichier dédié, Dockerfile/entrypoint par rôle, configuration centralisée, heaps explicites, healthchecks, volumes `lab_*`). **Ne pas modifier** l'infrastructure Mission 001.
2. **Validation de démarrage** : maître healthy, `worker1`/`worker2` healthy, `hdfs dfsadmin -report` (2 DataNodes live), `yarn node -list` (2 NMs RUNNING), NameNode formaté une seule fois explicitement.
3. **Exécution du programme E1–E10** sur jeux synthétiques contrôlés, avec archivage des preuves (`reports/evidence/mission006_*`), rapport `docs/reviews/mission006-multinode-lab-report.md`, aucune mesure extrapolée au corpus TLC.
4. **Mesures D-04 utiles** : consommation réelle au repos et en charge, comportement mémoire de B (et C économe si testée), occupation disque par RF ; ces mesures nourriront D-04 sans la trancher unilatéralement.
5. **Optionnel** : expérience de panne du maître (arrêt du NameNode/RM) pour démontrer l'absence de HA ; expérience Mongo/Redis non requise (hors périmètre multi-nœuds).
6. **Règles** : aucun traitement des 48,7 M de lignes, aucun commit/push sans autorisation explicite, aucun volume Mission 001 touché, état final du labo documenté (arrêté ou laissé en marche selon décision).

---

## 11. Rapport final (synthèse demandée)

1. **Audit de l'existant** : un conteneur Hadoop unique `nyc-mobility-hadoop` (NameNode + DataNode + SecondaryNameNode + ResourceManager + NodeManager), `RF=1`, blocksize 128 MiB, YARN 4096 Mo / 2 vCores, limite 8 Gi, aucune limite CPU ; MongoDB 2 Gi, Redis 512 Mi, réseau `nyc-mob-net`, volumes `hadoop_*`/`mongo_data`/`redis_data`, ports loopback ; hôte i7-6600U 2 cœurs/4 threads, 15,5 GiB (≈8,3 Gi utilisés), 120 Go libres, Docker 29.10.1. Preuves : `reports/evidence/mission005_multinode_hadoop_audit_2026-12-28.txt`.
2. **Topologies comparées** : A référence (1 conteneur) ; **B recommandée** (1 maître NN+RM + 2 workers DN+NM, 3 conteneurs, 5,5 Gi, RF=2, 2 NMs) ; C (1 maître + 3 workers, 4 conteneurs, 7,5 Gi standard / 6,75 Gi économe, RF=3 nominal, re-réplication effective avec RF=2, 3 NMs) viable sous conditions ; séparation NN/RM exclue sur 16 Go.
3. **Budget de ressources** : NN 512m + RM 512m (maître 1,5 Gi) ; DN 256m + NM 256m + YARN 1024 Mo par worker (worker 2 Gi) ; total B 5,5 Gi, C standard 7,5 Gi, C économe 6,75 Gi (maître 1,5 Gi, worker 1,75 Gi, YARN 512 Mo/worker, marge par worker ≈ 0,35 Gi) ; limites cgroup ≠ consommation réelle ; marge théorique pire cas ≈ 3,5 Gi en B stack arrêtée (base hôte estimée ≈ 6,5 Gi), ≈ 1,7 Gi si la stack reste en marche, ≈ 2,25 Gi en C économe stack arrêtée ; **mesure 2026-12-29 tous conteneurs arrêtés** : `free -h` 8,2 Gi utilisés / 7,3 Gi disponibles / 986 MiB de swap (les conteneurs ne représentaient que ≈ 1,7 GiB avant arrêt ; le reste est la charge bureau) → marge pire cas B ≈ 1,8 Gi, C standard ≈ −0,2 Gi, C économe ≈ 0,55 Gi : fermer les applications hôte ou rester en B ; arrêter MongoDB/Redis et la stack Mission 001 pendant les campagnes ; configs risquées/exclues identifiées.
4. **Architecture Docker recommandée** : projet `nyc-mobility-lab-multinode`, réseau `nyc-mob-lab-net`, DNS par noms de service, noms de conteneurs fixes `nyc-mobility-lab-*`, volumes indépendants par DataNode (`lab_*`), aucun volume Mission 001 réutilisé, healthchecks adaptés, démarrage maître → workers, arrêt gracieux inverse, configuration centralisée, ports loopback uniquement. **Non créée dans cette mission.**
5. **Configurations HDFS/YARN proposées** : `fs.defaultFS=hdfs://master:9000`, `dfs.replication=2` (B) / 3 (C), `dfs.blocksize=1 MiB` (labo), `dfs.namenode.heartbeat.recheck-interval=30000` (détection ~90 s), heaps explicites, YARN `memory-mb=1024` et `cpu-vcores=2` par worker, `maximum-allocation-mb=1024`, AM 256–384 Mo, maps/reduces 256–384 Mo, `vmem-check=false`, `pmem-check=true`, `aux-services=mapreduce_shuffle`.
6. **Programme d'expérimentation** : E1 écriture HDFS, E2 répartition des blocs, E3 RF=1/2/3, E4 arrêt DataNode, E5 blocs sous-répliqués, E6 récupération, E7 job MapReduce, E8 répartition des tâches, E9 comparaison A_lab/B/C à blocksize 1 MiB, splits vérifiés par compteurs et ressources constantes par worker (R0 A existante en 128 MiB contextuelle, aucun benchmark exécuté, aucun gain inventé), E10 arrêt NodeManager — hypothèse, procédure, commandes d'observation, résultat attendu, mesures et critères fournis au §8 ; jeux synthétiques uniquement.
7. **Risques et limites** : CPU/disque uniques, réseau virtuel, pas de redondance matérielle, NameNode/RM uniques sans HA, même noyau/hôte ; risques mémoire/OOM, détection lente par défauts, confusion de volumes, interprétation abusive des benchmarks ; mitigations listées.
8. **Décisions nécessitant validation** : topologie B par défaut, budget/RAM/CPU, nommage/isolation, paramètres labo HDFS/YARN, arrêt de la stack applicative, programme E1–E10, maintien de D-04 ouverte, mises à jour documentaires (§10.2).
9. **Proposition de Mission 006** : mise en œuvre du labo isolé (Topologie B, extension C si validée), validation de démarrage, exécution E1–E10 avec preuves, mesures utiles à D-04, rapport dédié, sans traiter le corpus TLC ni toucher à l'infrastructure Mission 001 (§10.3).
