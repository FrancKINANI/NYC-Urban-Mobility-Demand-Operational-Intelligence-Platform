> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 008 — Construction et validation du cluster Hadoop B

- **Statut** : **terminée — cluster B fonctionnel et validé**, arrêté proprement après redémarrage de persistance ; worker3 et topologie C non démarrés.
- **Fenêtre d'exécution** : 2026-12-29 14:46:19 UTC → 15:11:51 UTC.
- **Périmètre respecté** : profil `b` uniquement (`master`, `worker1`, `worker2`) ; aucun formatage NameNode ; aucun `docker compose down -v` ; aucune suppression de volume/réseau ; aucun prune global ; TLC non redémarré ; aucune reconstruction d'image ; aucun changement d'architecture, de configuration ou de limites ; aucun commit/push.
- **Topologie effective** : 1 master (NameNode + ResourceManager) + 2 workers (DataNode + NodeManager), image `nyc-mobility-hadoop-lab:3.5.0` (`b8fa4d56c2f1`), RF=2, blocksize 1 MiB.
- **État final** : 0 conteneur en marche (`master`, `worker1`, `worker2` `Exited (0)`, `OOM=false`, `restarts=0`), **10 volumes `lab_*` conservés** (6 historiques + 4 worker2 créés au premier démarrage), TLC et `olist-postgres` inchangés (`Exited (0)`), aucun port labo en écoute, `MemAvailable` 9,12 GiB, zram 0 utilisé, aucun OOM noyau.
- **Preuves** : [`reports/evidence/mission008-cluster-b-validation.txt`](../../reports/evidence/mission008-cluster-b-validation.txt).
- **Références** : [`mission007-b-readiness-report.md`](mission007-b-readiness-report.md), [`mission005-multinode-hadoop-study.md`](mission005-multinode-hadoop-study.md), [`mission006-alab-milestone-report.md`](mission006-alab-milestone-report.md), [`mission006c-worker-healthcheck-report.md`](mission006c-worker-healthcheck-report.md), [`parquet-hadoop-ingestion-study.md`](parquet-hadoop-ingestion-study.md).

---

## 1. Résumé pour revue

1. **Baseline Git** : `HEAD=b2a6daa839680508a949daeb0d59f5598bcdbc89` (commit externe du 2026-12-29T14:39:27Z « feat: add readiness report for Hadoop cluster B preflight audit », incluant les livrables Mission 007), arbre propre. Aucun commit/push par Mission 008.
2. **Préflight GO (14:46:19Z)** : `MemAvailable` **8,09 GiB** (seuil GO ≥ 7,5 GiB ; BORDERLINE 6,5–7,5 ; NO-GO < 6,5), swap zram 0 utilisé, PSI mémoire 0.00, load 2,18, CPU occupé 45,19 %, disque 120 GiB libres, 0 conteneur actif, aucun port labo occupé, aucun OOM noyau. Aucune application hôte arrêtée. 6 volumes `lab_*` et identité NameNode intacts avant activation, TLC arrêtés.
3. **Construction contrôlée (14:46:49Z)** : `docker compose --profile b -f docker-compose.lab-multinode.yml up -d --no-build` rc=0. Création des 4 volumes worker2 et du conteneur `nyc-mobility-lab-worker2` ; `master` et `worker1` existants réutilisés. **3 conteneurs `healthy` en 116 s** (master à t+76 s, workers à t+116 s). Limites effectives : master 1536 MiB / 1,0 CPU, worker1 et worker2 2048 MiB / 1,0 CPU chacun, `MemorySwap = Memory`, image `b8fa4d56c2f1` inchangée.
4. **Services B** : NameNode `active`, safemode `OFF` ; **2 DataNodes LIVE** (`worker1`, `worker2`) ; **2 NodeManagers RUNNING** (REST et `yarn node -list`) ; `dfs.replication=2`, `dfs.blocksize=1048576` ; consommation initiale ~1,36 GiB (master 506,3 MiB, worker1 445,5 MiB, worker2 440,8 MiB) pour 5,50 GiB de limites.
5. **HDFS — historiques RF=2** : les 6 fichiers / 7 blocs créés en RF=1 en 006-A (`/lab/a_lab` : 3 fichiers, 3 blocs + `/tmp/hadoop-yarn/staging/history/done_intermediate` : 3 fichiers, 4 blocs) ont été convertis explicitement par `hdfs dfs -setrep -R -w 2` (rc=0, 30 s). Chaque fichier vérifié `%r=2`, 7/7 blocs `Live_repl=2` sur les deux DataNodes, `fsck /` HEALTHY, SHA-256 d'entrée conservé (`90990413…`).
6. **HDFS — nouveau fichier synthétique** : `synthetic_4mib.txt` (4 194 240 o, 56 540 lignes, 11 mots) déposé dans `/lab/b_validation/input`, `%r=2`, 4 blocs `Live_repl=2` sur worker1 et worker2, SHA-256 local = lecture HDFS (`a962ef94…`), `fsck` fichier HEALTHY.
7. **YARN / WordCount** : `application_1798555679585_0001` / `job_1798555679585_0001` **FINISHED / SUCCEEDED** (fin 14:58:22Z, elapsed YARN 123,5 s ; CLI 156 s). 4 splits / 4 maps data-local (2 sur chaque worker), 1 reduce (worker1), 56 540 enregistrements d'entrée, 678 480 paires map, 44 paires combinées, 11 groupes réduits, sortie 134 o conforme ligne à ligne (chaque mot 61 680 ; SHA-256 `4bd91c46…`), `Failed Shuffles=0`. Le compteur **`Killed map tasks=1` est une tentative spéculative** (`attempt_…_m_000002_1`, créée puis KILLED sans conteneur affecté après succès de l'originale) : aucun échec de conteneur.
8. **Persistance** : arrêt propre `compose stop` rc=0 (10 s) → 3 conteneurs `Exited (0)`, `OOM=false`, volumes intacts → redémarrage `up -d --no-build` rc=0 → **3 healthy en 120 s**. Après redémarrage : identité NameNode inchangée (`clusterID=CID-2d6f04f8-…`, `namespaceID=1497113036`, `blockpoolID=BP-641149703-…`, `cTime=1798500169729`, `layoutVersion=-67`), 2 DataNodes LIVE (15 blocs chacun), 2 NodeManagers RUNNING, 6 fichiers `/lab` et 6 fichiers d'historique YARN tous en réplication 2, SHA-256 et sortie WordCount identiques, `fsck /` HEALTHY (12 fichiers, 15 blocs, 100 % minimalement répliqués, 0 manquant/corrompu/sous-répliqué, réplication moyenne 2.0).
9. **Incidents / corrections** : aucun échec de conteneur, aucune OOM, aucune correction de configuration ou d'image ; seul diagnostic `Killed map tasks=1` (spéculatif, pas un échec) ; `mapred job -history` indisponible faute de JobHistoryServer (tentatives vérifiées via syslog AM et jhist HDFS).
10. **Verdict** : **cluster B fonctionnel** pour le laboratoire (HDFS distribué RF=2, 2 DataNodes, 2 NodeManagers, job YARN, persistance). Limites : hôte physique unique, pas de HA, pas de SHS, blocs 1 MiB, données de validation séparées des données TLC, worker2 et B arrêtés en fin de mission. Préparation Mission 009 : Option A Java Parquet recommandée si Java MapReduce est validé (D-03/D-13), sous réserve des décisions D-05/D-06/D-14 et du choix de l'environnement d'exécution.

---

## 2. Baseline Git et Phase A — préflight

```text
HEAD : b2a6daa839680508a949daeb0d59f5598bcdbc89 | 2026-12-29T14:39:27Z
       feat: add readiness report for Hadoop cluster B preflight audit
Précédent : c176279069d62f637c6fa95aedea97fcc21abf07 | 2026-12-29T00:34:33Z
Working tree au début : propre (git status --short vide).
```

Empreintes inchangées : Compose `docker-compose.lab-multinode.yml` SHA-256 `1d6b20fe02eeaa168b22c18b23cfb8d4da87f5f1ad8131e79f23a6e5d41670d2` ; image `nyc-mobility-hadoop-lab:3.5.0` ID `b8fa4d56c2f1` / `sha256:b8fa4d56c2f11270acda8d7cc419def0d5c010f66eda548a38d8234aa820d847` (2,18 GB) ; image TLC distincte `nyc-mobility-hadoop:3.5.0` ID `8622e2a78cbc`.

### 2.1 Mesures hôte avant activation (14:46:19Z)

| Indicateur | Valeur |
|---|---|
| Hôte / noyau | `Julie`, Linux 7.3.11-1-omarchy x86_64, boot 14:23:54Z |
| `MemTotal` | 16 623 296 512 o = 15,48 GiB |
| `MemAvailable` | **8 483 932 kB = 8,09 GiB** → **GO** (≥ 7,5 GiB) |
| Mémoire utilisée (`free`) | 7 935 750 144 o = 7,39 GiB |
| Swap / zram | 15,48 GiB, **0 utilisé** |
| PSI mémoire | `some/full avg10 = 0.00 / 0.00` |
| PSI CPU / E/S | some 5.33 / full 0.00 ; some 3.40 / full 1.81 |
| Load average | 2,18 / 2,42 / 2,18 |
| CPU (échantillon 2 s) | 45,19 % occupé |
| Disque `/` et `/home` | 120 GiB libres / 237 GiB (50 %) |
| Conteneurs en marche | 0 |
| Ports labo 19870/18088/19864/18042/19865/18043/19866/18044 | tous libres |
| OOM noyau depuis boot | aucun |

Principaux consommateurs mémoire (RSS agrégé, aucun arrêté) : `code` 2 935,8 MiB, ChatGPT 2 332,3 MiB, `brave` 899,1 MiB, `opencode` 655,4 MiB, `voxtype` 491,2 MiB, `hermes` 443,6 MiB, `quickshell` 393,4 MiB, `codex` 170,4 MiB, Hyprland 161,6 MiB, `dockerd` 92,6 MiB.

### 2.2 Intégrité avant activation

- **6 volumes `lab_*`** : `lab_namenode`, `lab_logs_master`, `lab_worker1_datanode`, `lab_worker1_yarn_local`, `lab_worker1_yarn_log`, `lab_logs_worker1` ; volumes `worker2`/`worker3` absents ; 7 volumes TLC (`hadoop_*`, `mongo_data`, `redis_data`) distincts et non touchés.
- **NameNode (relecture `VERSION` par `docker cp` sur master arrêté)** : `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `cTime=1798500169729`, `layoutVersion=-67`, en-tête `#Tue Dec 29 00:26:46 UTC 2026`, SHA-256 `ef8d2897ebe2e05d96034b4926d668907e4568ed248f69f4711eeff2f47aea04`.
- **Conteneurs existants** : `nyc-mobility-lab-master` et `nyc-mobility-lab-worker1` `Exited (0)` 14 h, `OOM=false` ; TLC `nyc-mobility-hadoop`, `nyc-mobility-redis`, `nyc-mobility-mongodb` et `olist-postgres` `Exited (0)`.

---

## 3. Phase B — construction contrôlée

### 3.1 Démarrage et santé

- Commande : `docker compose --profile b -f docker-compose.lab-multinode.yml up -d --no-build` à 14:46:49Z, rc=0.
- Créations : volumes `lab_worker2_datanode`, `lab_worker2_yarn_local`, `lab_worker2_yarn_log`, `lab_logs_worker2` + conteneur `nyc-mobility-lab-worker2` ; `master` et `worker1` réutilisés ; aucun rebuild d'image.
- Timeline : master démarré 14:46:50Z, `healthy` à 14:48:05Z (t+76 s) ; workers démarrés à 14:48:04Z, `healthy` à 14:48:45Z (**t+116 s**). Aucun `Exited`/`Dead`, aucun diagnostic d'échec.

### 3.2 Topologie effective et limites (vérifiées par `docker inspect`)

| Service | Rôle | État / santé | Mémoire (octets / GiB) | MemorySwap | NanoCpus | Image |
|---|---|---|---|---|---|---|
| `master` | NameNode + ResourceManager | running / healthy | 1 610 612 736 o (1,50 GiB) | = Memory | 1,0 | `b8fa4d56c2f1` |
| `worker1` | DataNode + NodeManager | running / healthy | 2 147 483 648 o (2,00 GiB) | = Memory | 1,0 | `b8fa4d56c2f1` |
| `worker2` | DataNode + NodeManager | running / healthy | 2 147 483 648 o (2,00 GiB) | = Memory | 1,0 | `b8fa4d56c2f1` |

`worker3` (`profiles: ["c"]`) n'est pas créé. `OOM=false`, `restarts=0`, image identique à l'existant, ports loopback conformes (19870/18088, 19864/18042, 19865/18043). Total limites = 5 905 580 032 o = 5,50 GiB.

### 3.3 Services et consommation initiale (14:48:57Z)

- NameNode JMX : `State=active`, `HostAndPort=master:9000` ; `hdfs dfsadmin -safemode get` : `Safe mode is OFF`.
- `dfsadmin -report` : **Live datanodes (2)** — `worker2` (172.19.0.3:9866, 0 bloc) et `worker1` (172.19.0.4:9866, 7 blocs historiques), 0 sous-répliqué, 0 manquant, 0 corrompu.
- ResourceManager REST : `state=STARTED`, `haState=ACTIVE`, version 3.5.0 ; `yarn node -list -states RUNNING` : **Total Nodes: 2** — `worker2:38459 RUNNING`, `worker1:40517 RUNNING`.
- Configuration effective : `dfs.replication=2`, `dfs.blocksize=1048576`.
- `docker stats` : master 506,3 MiB (4,75 % CPU, 303 PID), worker1 445,5 MiB (0,92 %, 166 PID), worker2 440,8 MiB (2,53 %, 161 PID) → ~1,36 GiB réels.
- Hôte pendant B : `MemAvailable` 7 017 548 kB = **6,69 GiB**, zram 0 utilisé.
- **État HDFS initial** : 6 fichiers / 7 blocs historiques tous en `replication=1` (`fsck /` HEALTHY mais `Average block replication: 1.0`), confirmant que `dfs.replication=2` ne convertit pas rétroactivement les fichiers existants.

---

## 4. Phase C — validations HDFS et YARN / MapReduce

### 4.1 Traitement explicite des fichiers historiques (RF=2)

- Commande : `hdfs dfs -setrep -R -w 2 /lab/a_lab /tmp/hadoop-yarn/staging/history/done_intermediate` à 14:50:10Z → **rc=0, 30 s** ; 6 fichiers traités et 6 attentes `done`.
- Fichiers convertis : `synthetic_3mib.txt` (3 145 728 o, 3 blocs), `wordcount/_SUCCESS` (0 o), `wordcount/part-r-00000` (140 o, 1 bloc), `job_1798501746338_0001…jhist` (30 778 o), `.summary` (469 o), `_conf.xml` (315 116 o).
- Vérification `%r` : **2** pour chacun des 6 fichiers ; `fsck /` à 14:53:21 : `replicated: replication=2` pour chaque fichier, **7/7 blocs `Live_repl=2`** sur worker1 et worker2, 0 sur-répliqué/sous-répliqué/mal répliqué/manquant/corrompu, `Average block replication: 2.0`, **Status: HEALTHY**.
- Intégrité : lecture HDFS de `/lab/a_lab/input/synthetic_3mib.txt` → SHA-256 `90990413f95d3fce1ed681fb2da17a5ef5c2a46e9bb875212d984934324c6009` (inchangé).

### 4.2 Nouveau fichier synthétique B

- Fichier généré localement : 4 194 240 o, 56 540 lignes, 11 mots de vocabulaire (chacun 61 680 occurrences, 678 480 tokens), SHA-256 local `a962ef94feb4bc7fc717407e3a69b8463b3f70d8f277978e6f75a384b5331bb1`.
- Déposé à 14:54:06Z sous `/lab/b_validation/input/synthetic_4mib.txt` (`hdfs dfs -put -f`).
- `hdfs dfs -stat` : 4 194 240 o, **`rep=2`** ; lecture HDFS SHA-256 identique (`a962ef94…`).
- `fsck` fichier : 4 blocs (`blk_…_1014` à `_1017`), chaque **`Live_repl=2`** sur worker1 (172.19.0.4) et worker2 (172.19.0.3), Status HEALTHY, 0 problème.

### 4.3 WordCount YARN

| Élément | Résultat |
|---|---|
| Commande | `hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount /lab/b_validation/input /lab/b_validation/output/wordcount` |
| Jar | `poc/wordcount/target/nyc-mobility-wordcount.jar`, SHA-256 `b1f402e1d55f9c472b4f8ee59c5309bf5af6955271b6b63de0a5dc4f4ba9e008` (identique local/conteneur) |
| Identifiants | `application_1798555679585_0001` / `job_1798555679585_0001` |
| Fenêtre | soumission 14:55:31Z ; YARN 14:56:19Z → 14:58:22Z (elapsed 123 523 ms) ; CLI rc=0 en 156 s, fin 14:58:25Z |
| Statut | RM `state=FINISHED`, `finalStatus=SUCCEEDED` ; sortie client `Job … completed successfully` |
| Splits / tâches | 4 splits, **4 maps** (toutes data-local : 2 sur worker1, 2 sur worker2), **1 reduce** (worker1), AM sur worker1, uber mode false |
| Compteurs | Map input records 56 540 ; map output 678 480 ; combine input 678 480 ; combine output 44 ; reduce groups 11 ; reduce input 44 ; output records 11 ; HDFS bytes read 4 587 956 ; bytes written 134 ; Failed Shuffles 0 ; Shuffle Errors toutes à 0 |
| Mémoire / temps | Peak map physical 308 805 632 o (294,5 MiB) ; peak reduce 200 294 400 o (191,0 MiB) ; temps map cumulé 150 895 ms ; reduce 27 805 ms |
| Sortie | `/lab/b_validation/output/wordcount/_SUCCESS` (0 o, `rep=2`) et `part-r-00000` (134 o, `rep=2`) ; 11 lignes `mot\t61680` identiques à la sortie attendue (`diff` vide, SHA-256 `4bd91c46327289dccc67afd216f665b69660db327f03e59a18b4373d12c46352`) |
| Historique | jhist 34 626 o, `.summary` 468 o, `_conf.xml` 315 130 o dans `/tmp/hadoop-yarn/staging/history/done_intermediate/ubuntu/`, en réplication 2 |

### 4.4 Diagnostic du compteur `Killed map tasks=1`

Le compteur de job indique `Killed map tasks=1` alors que `map 100% reduce 100%` et `SUCCEEDED` sont confirmés. L'analyse du syslog AM (`container_1798555679585_0001_01_000001/syslog`, worker1) établit :

- à 14:57:52,103Z, `DefaultSpeculator.addSpeculativeAttempt -- we are speculating task_…_m_000002` ;
- à 14:57:52,114Z, création de la tentative **`attempt_1798555679585_0001_m_000002_1`** (`NEW → UNASSIGNED`) ;
- à 14:57:52,521Z, la tâche originale `m_000002_0` transitionne `RUNNING → SUCCEEDED` (après `m_000002_0` `SUCCESS_FINISHING_CONTAINER`, task SUCCEEDED) ;
- à 14:57:52,582Z, la tentative spéculative `m_000002_1` passe **`UNASSIGNED → KILLED` sans conteneur assigné** ;
- les 4 tentatives originales `m_000000_0` à `m_000003_0` et la tentative reduce `r_000000_0` terminent `SUCCEEDED` (conteneurs `…_000002` à `…_000006` sur worker1/worker2).

Conclusion : le compteur correspond à la **tentative spéculative tuée**, pas à un échec de conteneur ni à une tentative ratée. Aucun conteneur MapReduce n'a échoué.

---

## 5. Persistance — arrêt propre, redémarrage, vérifications

### 5.1 Arrêt propre (15:05:10Z → 15:05:20Z)

`docker compose --profile b -f docker-compose.lab-multinode.yml stop` → **rc=0 en 10 s** ; master, worker1, worker2 `Exited (0)`, `OOM=false`, `restarts=0`. 10 volumes `lab_*` intacts, TLC et `olist-postgres` inchangés, `MemAvailable` 8,02 GiB, zram 0, PSI mémoire 0.00.

### 5.2 Redémarrage (15:05:26Z → 15:07:26Z)

`docker compose --profile b -f docker-compose.lab-multinode.yml up -d --no-build` → **rc=0** ; master healthy à t+84 s (15:06:50Z), worker1 et worker2 healthy à **t+120 s** (15:07:26Z). Conteneurs recréés ? Non : réutilisation des 3 conteneurs existants arrêtés, limites et image conservées (`Memory=1610612736`, `2147483648`, `2147483648`, `MemorySwap=Memory`, `NanoCpus=1000000000`, image `b8fa4d56c2f1`, `restarts=0`).

### 5.3 Vérifications après redémarrage (15:07:40Z → 15:11:19Z)

- **NameNode** : `State=active`, safemode `OFF` ; champs d'identité persistés inchangés : `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `cTime=1798500169729`, `layoutVersion=-67`. La ligne de commentaire d'en-tête `VERSION` est `#Tue Dec 29 14:47:49 UTC 2026` (contre `#Tue Dec 29 00:26:46 UTC 2026` avant démarrage, SHA-256 `710f7170…` contre `ef8d2897…`) : l'horodatage d'en-tête a été actualisé au premier démarrage du NameNode, les champs d'identité sont identiques ; aucun formatage n'a eu lieu (garde de l'entrypoint vérifiée).
- **HDFS** : 2 DataNodes LIVE (`worker2` 172.19.0.3:9866, `worker1` 172.19.0.4:9866), **15 blocs chacun**, 0 sous-répliqué/manquant/corrompu ; `fsck /` : **12 fichiers, 15 blocs validés, 15/15 (100 %) minimalement répliqués, 0 sur/sous/mal répliqué, 0 manquant, 0 corrompu, facteur par défaut 2, réplication moyenne 2.0, Status HEALTHY**.
- **Données** : 6 fichiers `/lab` tous en réplication 2 (`ls -R`) ; 6 fichiers d'historique YARN tous en réplication 2 ; `%r=2` confirmé pour `synthetic_3mib.txt`, `a_lab/output/wordcount/part-r-00000`, `synthetic_4mib.txt`, `b_validation/output/wordcount/part-r-00000` ; SHA-256 relus par HDFS identiques (`90990413…`, `a962ef94…`, `4bd91c46…`) ; contenu WordCount identique (11 lignes `mot\t61680`, 134 o, diff vide).
- **YARN** : ResourceManager `state=STARTED`, `haState=ACTIVE` ; 2 NodeManagers `RUNNING` (`worker1:33225`, `worker2:44951` sur ce redémarrage, ports éphémères), 0 conteneur en cours ; application WordCount `FINISHED/SUCCEEDED` toujours enregistrée.
- **Hôte après redémarrage** : `MemAvailable` **8 084 928 kB = 7,71 GiB**, zram 0, PSI mémoire 0.00, PSI E/S some 7.67 / full 0.56, stats master 573,8 MiB / worker1 482,1 MiB / worker2 480,9 MiB, 10 volumes `lab_*`.
- **TLC** : `nyc-mobility-hadoop`, `nyc-mobility-redis`, `nyc-mobility-mongodb`, `olist-postgres` restés `Exited (0)`, `OOM=false`.

---

## 6. Incidents et corrections

| Élément | Constat | Traitement |
|---|---|---|
| `Killed map tasks=1` | Tentative spéculative `attempt_…_m_000002_1` créée puis KILLED sans conteneur affecté, originale `m_000002_0` SUCCEEDED | Diagnostiqué via syslog AM ; aucun échec réel, aucune correction |
| Historique 006-A en RF=1 | `fsck` initial : 6 fichiers / 7 blocs à `Average block replication: 1.0` (comportement attendu, `dfs.replication=2` ne s'applique qu'aux nouveaux fichiers) | Conversion explicite `-setrep -R -w 2`, vérification `%r` + `fsck` (7/7 blocs Live_repl=2) |
| `mapred job -history` rc=1 | Aucun JobHistoryServer dans la topologie B (seuls NN/RM/DN/NM) | Tentatives vérifiées dans le syslog AM (`worker1:/home/ubuntu/.data/hadoop/yarn/log/…`) et les jhist HDFS ; limitation documentée, aucune modification d'architecture |
| Mémoire hôte variable | `MemAvailable` 8,09 GiB avant → 6,69 GiB pendant → 6,54 GiB après job → 7,71 GiB après redémarrage → 9,12 GiB après arrêt final | Aucun OOM, zram 0, PSI mémoire 0.00 ; aucune application hôte arrêtée ; préflight à refaire avant toute future activation |

Aucune modification de `docker-compose.lab-multinode.yml`, des fichiers de configuration Hadoop, des limites CPU/RAM, de l'image ou des volumes. Aucun `format`, aucun `down -v`, aucun prune, aucun redémarrage TLC, aucun commit/push.

---

## 7. Mesures avant / après et état final

| Moment | `MemAvailable` | zram utilisé | PSI mémoire | Load | Conteneurs B | Consommation B (`docker stats`) |
|---|---|---|---|---|---|---|
| Avant — préflight 14:46:19Z | 8,09 GiB | 0 | 0.00 | 2,18 | 0 | — |
| Démarrage validé 14:48:57Z | 6,69 GiB | 0 | — | — | 3 healthy | 506,3 + 445,5 + 440,8 = 1 392,6 MiB |
| Avant arrêt 15:02:59Z | 6,54 GiB | 0 | 0.00 | — | 3 healthy | 592,7 + 522,9 + 507,5 = 1 623,1 MiB |
| Après redémarrage 15:07:40Z | 7,71 GiB | 0 | 0.00 | 7,37 | 3 healthy | 573,8 + 482,1 + 480,9 = 1 536,8 MiB |
| **État final 15:11:51Z** | **9,12 GiB** | **0** | **0.00** | 4,46 | **0 (Exited 0)** | — |

État final vérifié :

- `docker ps -q | wc -l` = **0** ; `nyc-mobility-lab-master`, `worker1`, `worker2` `Exited (0)`, `OOM=false`, `restarts=0`.
- **10 volumes `lab_*`** : `lab_logs_master`, `lab_logs_worker1`, `lab_logs_worker2`, `lab_namenode`, `lab_worker1_datanode`, `lab_worker1_yarn_local`, `lab_worker1_yarn_log`, `lab_worker2_datanode`, `lab_worker2_yarn_local`, `lab_worker2_yarn_log`.
- Volumes TLC/postgres (`hadoop_*`, `mongo_data`, `redis_data`) intacts ; conteneurs TLC et `olist-postgres` `Exited (0)` ; ports labo tous libres ; image labo `b8fa4d56c2f1` inchangée ; Compose SHA-256 `1d6b20fe…` inchangé ; aucun OOM noyau depuis boot ; disque 120 GiB libres (50 %).
- Working tree final : livrables 008 non commités (`docs/10-open-decisions-and-risks.md` +1 ligne, `docs/reviews/mission008-cluster-b-report.md`, `reports/evidence/mission008-cluster-b-validation.txt`), aucun commit/push.

---

## 8. Limites et risques

1. **Un seul hôte physique** : les 3 conteneurs partagent le même noyau, le même disque, la même mémoire et le même CPU (2 cœurs physiques / 4 threads). La « distribution » est logicielle (conteneurs, réseau Docker) : aucune tolérance à une panne matérielle réelle.
2. **CPU sursouscrit** : 3,0 vCPU de limites (master 1,0 + 2 × 1,0) pour 2 cœurs / 4 threads ; throttling possible en charge concurrente. `MemAvailable` a varié de 8,09 à 6,54 GiB pendant la mission (charge bureau).
3. **Pas de haute disponibilité** : un seul NameNode et un seul ResourceManager, sans standby ni SecondaryNameNode ; le master est un point unique de défaillance. Le NameNode n'est pas formaté automatiquement (garde conservée).
4. **RF=2 avec exactement 2 DataNodes** : la perte d'un DataNode laisse les blocs lisibles (1 réplica), mais aucune re-réplication vers un troisième emplacement n'est possible avant son retour ; B démontre la détection des blocs sous-répliqués, pas la re-réplication vers un nouveau nœud.
5. **Dimensionnement de laboratoire** : blocksize 1 MiB, YARN 1024 Mo / 2 vCores par worker, heap NN/RM 512 Mo, DN/NM 256 Mo, `memswap_limit = mem_limit` (aucun swap cgroup). Les temps/mémoire du WordCount (4,2 Mo, 4 maps, 1 reduce, 123,5 s YARN, pic map 294,5 MiB) ne préjugent pas des performances sur les 12 fichiers TLC (48,7 M lignes, 0,83 Go) ; aucune campagne de benchmark n'a été exécutée, conformément à la mission.
6. **Pas de JobHistoryServer** : `mapred job -history` indisponible ; l'agrégation de logs est `DISABLED` ; l'historique applicatif reste dans les syslog des volumes de logs et les fichiers jhist HDFS.
7. **Écosystème de données séparé** : B (`lab_*`, `/lab/*`, `/tmp/hadoop-yarn/...`) est un laboratoire distinct de la stack TLC `nyc-mobility-hadoop` (`hadoop_*`, `/data/nyc_mobility/*`, RF=1, blocksize 128 MiB). Les 12 Parquet TLC 2025 ne sont pas dans HDFS B ; les fichiers `/lab/*` sont des données synthétiques de validation.
8. **Worker2 nouvellement créé** : son healthcheck et ses 4 volumes ont été validés dynamiquement ici pour la première fois ; worker3 reste non intégré et non testé dynamiquement en topologie B.
9. **Arrêt final** : B est laissé arrêté, volumes conservés et redémarrable avec `up -d --no-build`. Toute future activation doit refaire un préflight mémoire (seuil de sécurité : `MemAvailable` ≥ 7,5 GiB pour GO, arrêt si < 1 GiB).
10. **Aucune validation métier** : aucun job analytique TLC, aucune règle qualité de production, aucune publication MongoDB/Redis/API ; aucun démarrage C.

---

## 9. Verdict final

**Cluster B fonctionnel — validations de construction, HDFS RF=2, YARN/MapReduce et persistance réussies.**

- Topologie effective conforme : 1 master + 2 workers, 3 conteneurs `healthy`, limites et image inchangées.
- HDFS : 2 DataNodes LIVE, 12 fichiers / 15 blocs tous répliqués 2 fois sur worker1 et worker2 (7 blocs historiques convertis explicitement + 8 blocs nouveaux), `fsck /` HEALTHY avant et après redémarrage, SHA-256 et contenus vérifiés, aucune donnée manquante ou corrompue.
- YARN : 2 NodeManagers RUNNING, WordCount `SUCCEEDED` avec 4 maps data-local et 1 reduce, sortie exacte, aucun échec de conteneur (le compteur `Killed map tasks=1` étant une tentative spéculative).
- Persistance : arrêt propre (`Exited (0)`, `OOM=false`), redémarrage réussi en 120 s, identité NameNode et données intactes, état final propre avec 10 volumes conservés.
- Aucune topologie C, aucun worker3, aucun redémarrage TLC, aucune suppression, aucun commit/push.

---

## 10. Préparation de la Mission 009 — premier job métier

### 10.1 Audit des éléments existants

| Élément | État constaté |
|---|---|
| PoC Java Parquet | `poc/parquet-hadoop/` : `pom.xml` (Java 17, `parquet-hadoop:1.15.2`, `hadoop-client:3.5.0` `provided`, `slf4j-api:1.7.36` `provided`, shade `nyc-mobility-parquet-poc.jar`, exclusion `snappy-java` et `javax.annotation-api` car fournis par Hadoop, `zstd-jni 1.5.6-6` embarqué) ; `ParquetReadPoC.java` : `ParquetInputFormat` + `GroupReadSupport`, projection de 11/20 colonnes, mapper `Void, Group → NullWritable, Text`, `setNumReduceTasks(0)`. Jar cible présent. |
| Validation PoC (Mission 002) | Exécuté sur YARN/Hadoop 3.5.0 : fixture 120 lignes et échantillon réel 100 000 lignes, 100 % lus, NULL/timestamps microsecondes/doubles bit à bit exacts ; projection 11/20 = −9,4 % d'octets lus ; pic map ~319 MiB (1 split) ; aucun test multi-fichiers ni à l'échelle 12 fichiers, pas de `ReadSupport` typé. |
| Hadoop 3.5.0 / Parquet 1.15.2 | Image labo et image TLC : Hadoop 3.5.0 / OpenJDK 17 ; pas de Maven dans l'image → build hôte puis `docker cp` + `hadoop jar`. `parquet-hadoop 1.15.2` (compilé contre Hadoop 3.3.6 `provided`) fonctionne sans adaptation sur Hadoop 3.5.0. |
| Contrat HDFS | ADR-003 et `docs/04` §7 : `/data/nyc_mobility/{raw,reference,staging,clean,quarantine,features/exchange,aggregates,runs}`. Dans la stack TLC : `raw/` (12 Parquet + lookup, 48 722 602 lignes, 829 973 299 o), `reference/`, `runs/`, `validation/` peuplés (Mission 004) ; les 5 répertoires dérivés existent mais sont **vides** (Mission 005). Code `src/ingestion/` : contrats (`DATASET_VERSION`, `SCHEMA_VERSION`, colonnes variante C) et `HdfsClient` (CLI `hdfs`) ; `src/quality/` : `canonical_v1` (20 champs canoniques + 5 provenance), lecture/écriture bornée, partition/réconciliation, `hdfs_layout.py` — sans règles de production. |
| Architecture analytique (`docs/14`) | Étapes A–F : A ingestion faite ; B socle par lots fait, règles de production non faites ; C jobs analytiques bloqués par D-03/D-13 ; D orchestration Python (WebHDFS/CLI) ; E publication MongoDB idempotente ; F API/Redis/dashboard. Recommandation : Option A Java native si Java accepté, sinon Option B Streaming Python + TSV. Deux jobs candidats : Demande+Performance (clé `(hour_start, pickup_location_id)`) et OD (clé `(period_grain, period_start, origin, destination)`), aucun nombre de tâches figé. |
| ADR-004 et D-03/D-13 | ADR-004 `Proposed` : aucune architecture tranchée ; D-03 ouverte (Streaming Python vs Java MapReduce, jobs/classes/tâches), D-13 ouverte (format d'échange ou lecture native sans échange), D-05/D-06/D-14 ouvertes (règles qualité, fuseau/DST, `trip_id`), D-07 ouverte (grain OD, médiane). Le job pilote WordCount est une validation technique sans rôle analytique. |
| Environnements distincts | Stack TLC mono-conteneur `nyc-mobility-hadoop:3.5.0` (8 GiB, YARN 4096 Mo/2 vCores, RF=1, blocksize 128 MiB, `/data/nyc_mobility/*`) vs labo B `nyc-mobility-hadoop-lab:3.5.0` (3 conteneurs, 5,50 GiB de limites, YARN 1024 Mo/2 vCores/worker, RF=2, blocksize 1 MiB, `/lab/*`). Aucun partage de volume ni de données HDFS. |

### 10.2 Recommandation courte

1. **Ne pas coder le job métier tant que les décisions humaines bloquantes ne sont pas prises** : D-03 (Java MapReduce accepté ou Hadoop Streaming imposé), D-13 (lecture native sans échange ou TSV), et D-05/D-06/D-14 (pour produire un `clean/` réellement exploitable). ADR-004 reste `Proposed`.
2. **Chemin recommandé si Java MapReduce est accepté** : Option A — Java MapReduce natif Parquet, en réutilisant le squelette `poc/parquet-hadoop` (Java 17, `parquet-hadoop 1.15.2`, `hadoop-client 3.5.0` `provided`, build Maven hôte, jar shaded) sur le **premier job métier Demande + Performance** (clé `(hour_start, pickup_location_id)`), entrée `clean/yellow_taxi` Parquet, mappeurs émettant des compteurs/sommes additifs, combiner, moyennes calculées après réduction, médiane laissée `null` (D-07), sortie agrégats HDFS + manifeste de run et réconciliation avec `valid_rows`. Cible d'exécution : la stack TLC `nyc-mobility-hadoop:3.5.0` pour les données TLC (ou B uniquement après décision explicite et chargement des données TLC dans B, avec RF=2 et préflight mémoire).
3. **Si Hadoop Streaming Python est imposé** : finaliser D-13 avec TSV (`\N`), implémenter la conversion `clean/` Parquet → `features/exchange/` TSV en Python/PyArrow par lots, compléter le benchmark de parsing Streaming (T018/T019), puis les mappers/reducers Python ; pas de lecture Parquet directe dans un mapper Streaming.
4. **Première itération Mission 009** : périmètre minimal sur fixtures + échantillon borné (100 000 lignes) avant tout traitement des 48,7 M de lignes, avec tests de contrat, réconciliation des comptages, déterminisme/tolérance numérique et mesure durée/mémoire ; aucun benchmark massif ni topologie C.

### 10.3 Prérequis identifiés pour l'implémentation métier

- Décisions humaines : **D-03** et **D-13** (stratégie Java native vs Streaming, format), **D-05/D-06/D-14** (règles qualité, fuseau/DST, `trip_id`) pour écrire `staging/`/`clean/`/`quarantine/`, **D-07** (grain OD, médiane), **D-04** (dimensionnement/environnement d'exécution cible).
- Clarifier l'environnement cible : stack TLC mono-nœud (données 2025 déjà dans HDFS) ou labo B (données TLC non chargées, RF=2) ; ne pas mélanger les deux jeux de volumes.
- Avant toute activation de B : préflight mémoire immédiat (`MemAvailable` ≥ 7,5 GiB = GO ; 6,5–7,5 = BORDERLINE, décision humaine ; < 6,5 = NO-GO ; arrêt si < 1 GiB) et vérification des 10 volumes `lab_*`.
- Définir le contrat de sortie des agrégats (format, schéma, manifeste `runs/{run_id}`, clés de réconciliation) et le chemin de publication MongoDB (Mission ultérieure, après validation complète).
- Gouvernance des dépendances Java : conserver les versions `parquet-hadoop 1.15.2` / `hadoop-client 3.5.0` `provided`, les exclusions `snappy-java`/`javax.annotation-api` et le build hors conteneur (Maven absent de l'image) ; tracer le SHA-256 du jar.
