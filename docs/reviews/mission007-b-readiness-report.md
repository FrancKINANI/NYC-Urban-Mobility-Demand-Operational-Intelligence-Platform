> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 007 — Readiness du cluster Hadoop B (préflight lecture seule)

- **Statut** : **terminée — verdict GO maintenu** pour le cluster B (marge mémoire théorique 4,11–4,15 GiB à 14:29–14:30Z puis 2,23–2,24 GiB à 14:33Z après apparition du processus `code`, toujours ≥ 2 GiB), **aucun conteneur démarré**.
- **Fenêtre d'exécution** : 2026-12-29 14:29:24 UTC → 14:31:12 UTC.
- **Périmètre respecté** : lecture seule ; aucun démarrage de conteneur (B, C, TLC, worker2/worker3 exclus) ; aucun benchmark/job MapReduce ; aucune modification de configuration, limites CPU/RAM ou image ; aucun formatage NameNode ; aucune suppression de volume/réseau ; aucun commit/push.
- **État final** : tous les conteneurs arrêtés (`Exited (0)`), master/worker1 `OOM=false`, 6 volumes `lab_*` intacts, `lab_namenode` inchangé, TLC intacts, worker2/3 absents, aucun port labo en écoute, working tree contenant uniquement les livrables 007 (non commités).
- **Preuves** : [`reports/evidence/mission007-b-readiness.txt`](../../reports/evidence/mission007-b-readiness.txt).
- **Références** : [`mission005-multinode-hadoop-study.md`](mission005-multinode-hadoop-study.md), [`mission006b-preflight-and-stabilization.md`](mission006b-preflight-and-stabilization.md), [`mission006-alab-milestone-report.md`](mission006-alab-milestone-report.md), [`mission006c-worker-healthcheck-report.md`](mission006c-worker-healthcheck-report.md).

---

## 1. Résumé pour revue

1. **Baseline Git** : `HEAD=c176279069d62f637c6fa95aedea97fcc21abf07` (commit externe du 2026-12-29T00:34:33Z incluant les livrables 006-C et les healthchecks corrigés), arbre propre au début et après les contrôles. Aucun commit/push par Mission 007.
2. **Configuration B auditée** : profil `b` = `master` + `worker1` + `worker2` (worker3 exclu, profil `c` uniquement). Limites : master 1536 MiB / 1,0 CPU, worker1 et worker2 2048 MiB / 1,0 CPU chacun, `memswap_limit = mem_limit`, total **5,50 GiB** de limites cgroup. Healthchecks workers identiques (`jq`), `depends_on master: service_healthy`, ports loopback distincts (19870/18088, 19864/18042, 19865/18043), image unique `nyc-mobility-hadoop-lab:3.5.0` (`b8fa4d56c2f1`).
3. **Mesures hôte** (trois snapshots, ~6–10 min après le boot de 14:23:54Z) : `MemAvailable` **9,61 GiB** (14:29:52Z), **9,65 GiB** (14:30:30Z), puis **7,73–7,74 GiB** (14:33:13–19Z, apparition du processus `code` ≈ 3,08 GiB) ; mémoire utilisée 5,83–5,87 GiB puis 7,74 GiB ; swap zram 15,48 GiB avec **0 utilisé** aux trois mesures ; PSI mémoire `some/full avg10=0.00` aux trois mesures ; load 2,72 → 2,27 → 4,62 ; CPU 65,21 % (pic de boot) puis 7,95 % ; disque 120 GiB libres (50 % utilisé) ; aucun OOM noyau ; aucun conteneur en marche ; aucun port labo occupé.
4. **Marge théorique B (pire cas, toutes limites atteintes)** : **4,11 GiB** (14:29:52Z), **4,10 GiB** (relecture), **4,15 GiB** (14:30:30Z), puis **2,23–2,24 GiB** (14:33:13–19Z) ; **toujours ≥ 2 GiB** → **GO** selon les seuils Mission 007 (GO ≥ 2 GiB ; BORDERLINE 1–2 GiB ; NO-GO < 1 GiB). `MemAvailable` 7,73–9,65 GiB, très au-dessus du seuil d'arrêt (< 1 GiB), mais la chute de 1,9 GiB en ~3 min impose un préflight immédiat avant démarrage.
5. **Intégrité/persistance** : 6 volumes `lab_*` intacts (dont `lab_namenode`, 4,197 MB), `VERSION` relu par `docker cp` sans démarrer master : `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `cTime=1798500169729`, `layoutVersion=-67`, SHA-256 `ef8d2897…` inchangés. Image, réseau et volumes TLC inchangés ; volumes worker2 absents (création au premier démarrage B).
6. **Points d'attention pour la future mission B** : refaire un préflight immédiat avant démarrage (charge bureau fluctuante) ; relever explicitement en RF=2 les 6 fichiers/7 blocs existants créés en RF=1 en 006-A (le défaut `dfs.replication=2` ne concerne que les nouveaux fichiers) ; le jar WordCount sans `ToolRunner` ignore `-D dfs.replication` (défaut 2 conforme à B, sinon `setrep` + vérification `%r`/`fsck`) ; pression E/S hôte non nulle ; CPU 3,0 vCPU de limites sur 2 cœurs/4 threads ; validation dynamique de worker2/B non faite par cette mission en lecture seule.
7. **Limites de vérification** : aucun démarrage autorisé → non testés : démarrage B, santé master/worker2, 2 DataNodes LIVE / 2 NodeManagers RUNNING, réplication RF=2 effective, `fsck`, YARN 2 NMs, consommation réelle des 3 conteneurs. Ces points restent à valider lors du run B autorisé.

---

## 2. Baseline Git et périmètre

```text
HEAD : c176279069d62f637c6fa95aedea97fcc21abf07 | 2026-12-29T00:34:33Z
       feat: add healthcheck validation for workers in docker-compose.lab-multinode.yml
Historique :
  e5e08beb29586b31732c091036685a7877538ff4 | 2026-12-29T00:18:56Z
  eea65a4c49273605811c02405142dbbd838d5975 | 2026-12-28T23:45:23Z
  4de218807b021a6729c8758c19d6e9d1fdc6b5a5 | 2026-12-28T23:37:20Z
  f812ad8e939dfa57c604ab4c4fbdd019e5923026 | 2026-12-28T23:32:15Z
Working tree au début de Mission 007 : propre (git status --short vide).
```

- Le HEAD a avancé après 006-C par un commit externe (`c176279`, 00:34:33Z) contenant les livrables 006-C et les healthchecks corrigés ; la Mission 007 part de cet état propre, sans reset ni modification.
- Aucun fichier de configuration, aucune limite CPU/RAM, aucune image, aucun volume ou réseau n'a été modifié. Aucun conteneur n'a été démarré, arrêté, supprimé ou recréé.
- Empreintes SHA-256 relevées pour traçabilité : Compose `1d6b20fe…`, `hdfs-site.xml` `ab88cadb…`, `yarn-site.xml` `4b4c34ed…`, `mapred-site.xml` `066ca7d2…`, `capacity-scheduler.xml` `96a671c5…`, `hadoop-env.sh` `c9c4c58c…`, `Dockerfile` `fc1a0f6a…`, `entrypoint.sh` `102a9e97…`.

---

## 3. Phase A — Audit de la configuration B

### 3.1 Services et profils

| Profil | Services rendus |
|---|---|
| défaut | `master`, `worker1` |
| `b` | `master`, `worker1`, `worker2` |
| `c` | `master`, `worker1`, `worker2`, `worker3` |

B cible 3 services : `master` + `worker1` + `worker2` ; `worker3` (`profiles: ["c"]`) est exclu.

### 3.2 Ressources, ports, volumes, dépendances, santé

| Service | Limite mémoire | CPU | Ports (loopback) | Volumes | Dépendance | Healthcheck |
|---|---|---|---|---|---|---|
| `master` | 1536 MiB (1,50 GiB) | 1,0 | 19870→9870, 18088→8088 | `lab_namenode`, `lab_logs_master` | — | NN `active` + RM `STARTED` ; 10s/10s/18/150s |
| `worker1` | 2048 MiB (2,00 GiB) | 1,0 | 19864→9864, 18042→8042 | 4 volumes worker1 | `master` sain | `jq` DN `RUNNING` + NM sain ; 10s/10s/12/60s |
| `worker2` | 2048 MiB (2,00 GiB) | 1,0 | 19865→9864, 18043→8042 | 4 volumes worker2 (absents) | `master` sain | `jq` identique worker1/worker3 ; 10s/10s/12/60s |

Autres constantes : image `nyc-mobility-hadoop-lab:3.5.0`, `restart: "no"`, `stop_grace_period: 45s`, `memswap_limit = mem_limit` pour chaque service, réseau `nyc-mob-lab-net`, `LAB_ROLE` master/worker. `jq` est présent dans l'image (`/usr/bin/jq`, vérifié par `docker cp` sur worker1 arrêté) ; aucune dépendance ajoutée. Les conteneurs existants master/worker1 portent déjà les limites attendues (`Memory` 1 610 612 736 et 2 147 483 648 o, `MemorySwap` égaux, `NanoCpus=1000000000`).

### 3.3 Configuration HDFS / YARN / MapReduce

- **HDFS** : `dfs.replication=2`, `dfs.blocksize=1 048 576` (1 MiB), `fs.defaultFS=hdfs://master:9000`, NameNode `file:///home/ubuntu/.data/hadoop/namenode`, DataNode `file:///home/ubuntu/.data/hadoop/datanode`, HTTP 9870/9864, RPC 9000, `heartbeat.recheck-interval=30000`.
- **YARN** : RM `master`, webapp 8088, NM webapp 8042, `yarn.nodemanager.resource.memory-mb=1024`, `cpu-vcores=2`, max allocation 1024 Mo / 2 vCores, min 128 Mo / 1 vCore, `vmem-check=false`, `pmem-check=true`, aux `mapreduce_shuffle`.
- **MapReduce** : AM 256 Mo / 1 vCore / `-Xmx192m` ; map et reduce 384 Mo / 1 vCore / `-Xmx288m` ; splits min/max 1 MiB.
- **CapacityScheduler** : `maximum-am-resource-percent=0.5`, `DefaultResourceCalculator` (mémoire seule), file `default` 100 %.
- **Heaps JVM** : NN/RM `-Xmx512m`, DN/NM `-Xmx256m`.
- **Entrypoint** : refuse de démarrer le master sans `current/VERSION` si `ALLOW_NAMENODE_FORMAT≠1` ; formatage uniquement sur `--format-namenode` explicite ; démarre NN+RM (master) ou DN+NM (worker) ; trap TERM/INT pour arrêt gracieux ; `PID1` = shell.

### 3.4 Cohérence de la configuration B

- Budget de limites : 1536 + 2048 + 2048 = **5632 MiB = 5,50 GiB**.
- YARN agrégé : 2 NM × 1024 MiB = **2048 MiB (2,0 GiB)**, 2 × 2 = **4 vCores déclarés**. Capacité AM = 2048 × 0,5 = 1024 MiB (jusqu'à 4 AM de 256 MiB).
- Master : NN 512m + RM 512m = 1024 MiB de heaps pour 1536 MiB de limite (≈ 512 MiB pour l'overhead JVM/natif).
- Worker : DN 256m + NM 256m + conteneurs YARN jusqu'à 1024 Mo = 1536 MiB avant overhead JVM/natif (estimé 250–350 MiB) pour 2048 MiB de limite → marge résiduelle estimée ≈ 0,2–0,3 GiB.
- `memswap_limit = mem_limit` : aucune réserve swap cgroup additionnelle (zram non utilisé pour masquer la pression).
- Ports, volumes et dépendances cohérents ; worker2 et ses 4 volumes seront créés au premier démarrage B.

---

## 4. Phase B — Mesures système hôte

Hôte `Julie`, Linux 7.3.11-1-omarchy x86_64, boot 2026-12-29 14:23:54 UTC ; CPU Intel i7-6600U 2,60 GHz, **2 cœurs physiques / 4 threads** ; Docker 29.10.1, Docker Compose 5.8.1.

| Indicateur | Mesure 1 — 14:29:52Z | Mesure 2 — 14:30:30Z |
|---|---|---|
| `MemTotal` | 16 623 296 512 o = 15,48 GiB | idem |
| `MemAvailable` | **10 321 514 496 o = 9,61 GiB** | **10 362 093 568 o = 9,65 GiB** |
| Mémoire utilisée (`free`) | 6 301 782 016 o = 5,87 GiB | 6 261 202 944 o = 5,83 GiB |
| Swap zram0 | 15,48 GiB, **0 utilisé** | 15,48 GiB, **0 utilisé** |
| PSI mémoire `some/full avg10` | **0.00 / 0.00** | **0.00 / 0.00** |
| PSI CPU `some/full avg10` | 4.43 / 0.00 | 1.79 / 0.00 |
| PSI E/S `some/full avg10` | 10.99 / 8.30 | 3.83 / 2.87 |
| Load average (1/5/15 min) | 2,72 / 2,52 / 1,26 | 2,27 / 2,45 / 1,29 |
| CPU (échantillon 2 s) | 65,21 % occupé (pic de boot) | 7,95 % occupé |
| Disque `/` et `/home` | 120 GiB libres / 236,4 GiB (50 %) | idem |
| Conteneurs en marche | aucun | aucun |
| Ports labo occupés | aucun | aucun |
| OOM noyau depuis boot | aucun | aucun |

**Mesure 3 (14:33:13–14:33:19Z, contrôle final)** : un processus `code` (VS Code) est apparu, RSS agrégé 3 075,7 MiB ; aucun processus arrêté. `MemAvailable` = 8 109 652 kB (14:33:13Z) soit **7,73 GiB**, puis 8 115 984 kB (14:33:19Z) soit **7,74 GiB** ; `free` utilisé 7,74 GiB ; swap zram 0 utilisé ; PSI mémoire 0.00 ; load 4,62 / 3,59 / 1,91 ; `code` 3 075,7 MiB, ChatGPT 2 343,1 MiB, brave 898,6 MiB, opencode 663,2 MiB, voxtype 491,2 MiB, hermes 440,2 MiB, quickshell 386,7 MiB, codex 250,8 MiB ; aucun conteneur en marche ; aucun port labo.

Principaux consommateurs mémoire (RSS agrégé, mesure 2, aucun arrêté) : ChatGPT 2 284 MiB, brave 899 MiB, opencode 669 MiB, voxtype 491 MiB, hermes 440 MiB, quickshell 383 MiB, codex 252 MiB, Hyprland 162 MiB, dockerd 98 MiB. Aucun conteneur actif (`docker stats` vide). 285 processus. Ports occupés hors labo : SSH 22, DNS 53, CUPS 631, services locaux/Tailscale — aucun conflit avec 19870/18088/19864/18042/19865/18043/19866/18044/9870/8088/9864/8042.

### 4.1 Calcul de la marge théorique B

```text
Limites B (pire cas) = 1536 + 2048 + 2048 MiB = 5632 MiB = 5 905 580 032 o = 5,50 GiB

Mesure 1 (14:29:52Z) : 10 321 514 496 − 5 905 580 032 = 4 415 934 464 o = 4,11 GiB
Relecture /proc/meminfo : 10 312 331 264 − 5 905 580 032 = 4 406 751 232 o = 4,10 GiB
Mesure 2 (14:30:30Z) : 10 362 093 568 − 5 905 580 032 = 4 456 513 536 o = 4,15 GiB
Mesure 3 (14:33:13Z) :  8 304 283 648 − 5 905 580 032 = 2 398 703 616 o = 2,23 GiB
Mesure 3 (14:33:19Z) :  8 310 767 616 − 5 905 580 032 = 2 405 187 584 o = 2,24 GiB
```

| Seuil Mission 007 | Condition | Mesure | Conclusion |
|---|---|---|---|
| **GO** | marge ≥ 2 GiB | 4,11–4,15 GiB puis 2,23–2,24 GiB | ✅ **GO maintenu** |
| BORDERLINE | 1 GiB ≤ marge < 2 GiB | — | non applicable (mais marge 3 proche du seuil) |
| NO-GO | marge < 1 GiB | — | non applicable |
| Arrêt expérience ultérieure | `MemAvailable < 1 GiB` | 9,61–9,65 GiB puis 7,73–7,74 GiB | non atteint |

---

## 5. Phase C — Intégrité et persistance (sans démarrage)

| Élément | Constat |
|---|---|
| `nyc-mobility-lab-master` | `Exited (0)`, `OOMKilled=false`, fin 2026-12-29T00:29:50Z |
| `nyc-mobility-lab-worker1` | `Exited (0)`, `OOMKilled=false`, fin 2026-12-29T00:29:47Z |
| TLC (`hadoop`, `redis`, `mongodb`) | `Exited (0)` 15 h ; `olist-postgres` `Exited (0)` 2 j |
| worker2 / worker3 | absents (aucun conteneur créé) |
| Volumes `lab_*` | 6 volumes présents et intacts : `lab_namenode` (4,197 MB, créé 2026-12-28T23:22:22Z), `lab_logs_master`, `lab_logs_worker1`, `lab_worker1_datanode` (3,52 MB), `lab_worker1_yarn_local`, `lab_worker1_yarn_log` |
| Volumes worker2/3 | absents (création prévue au premier `up` profil b) |
| Volumes TLC | `hadoop_*`, `mongo_data`, `redis_data` présents, inchangés |
| Réseau `nyc-mob-lab-net` | id `9ca5ae93…`, bridge local, 0 conteneur attaché |
| Image labo | `nyc-mobility-hadoop-lab:3.5.0`, ID `b8fa4d56c2f1`, 2,18 GB, créée 2026-12-28 23:22:17Z ; aucun rebuild |
| Image TLC | `nyc-mobility-hadoop:3.5.0` (`8622e2a78cbc`) distincte, non touchée |
| `clusterID` | `CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` (inchangé) |
| `namespaceID` | `1497113036` (inchangé) |
| `blockpoolID` | `BP-641149703-172.19.0.2-1798500169630` (inchangé) |
| `cTime` / `layoutVersion` | `1798500169729` / `-67` (inchangés) |
| En-tête `VERSION` | `#Tue Dec 29 00:26:46 UTC 2026` ; SHA-256 `ef8d2897ebe2e05d96034b4926d668907e4568ed248f69f4711eeff2f47aea04` |
| Ports labo en écoute | aucun |
| OOM noyau | aucun |

Lecture de `VERSION` effectuée par `docker cp` sur le conteneur master **arrêté** ; master et worker1 sont restés `exited` avant/après les lectures. Aucun formatage, aucune suppression.

---

## 6. Phase D — Évaluation de faisabilité B

### 6.1 Verdict : **GO** (maintenu après mesure 3)

- Marge mémoire théorique pire cas **4,11–4,15 GiB** (14:29–14:30Z) puis **2,23–2,24 GiB** (14:33Z), toujours **≥ 2 GiB** (seuil GO) et au-dessus du plancher 1 GiB ; la marge s'est réduite de ~1,9 GiB en ~3 min (apparition `code` ≈ 3,08 GiB).
- `MemAvailable` 9,61–9,65 GiB puis 7,73–7,74 GiB, PSI mémoire 0.00 aux trois mesures, swap zram 0 utilisé, aucun OOM, aucun conteneur actif, 120 GiB libres, aucun conflit de ports.
- Configuration B cohérente : 3 services, 5,50 GiB de limites, RF=2 satisfiable avec 2 DataNodes, YARN 2 NMs / 2,0 GiB / 4 vCores déclarés, healthchecks workers identiques et validés statiquement, `jq` présent, image unique conservée.

### 6.2 Risques et points à traiter avant/par la future mission B

| # | Point | Impact / action |
|---|---|---|
| 1 | Mesures prises ~6–10 min après boot ; charge bureau très fluctuante : `MemAvailable` 9,61 → 9,65 → 7,73 GiB en ~3 min (apparition `code` ≈ 3,08 GiB ; ChatGPT ≈ 2,34 GiB, brave ≈ 0,90 GiB, opencode ≈ 0,66 GiB) | Refaire un préflight immédiat avant démarrage B : GO si `MemAvailable ≥ 7,5 GiB` (marge ≥ 2 GiB), BORDERLINE 6,5–7,5 GiB, NO-GO < 6,5 GiB ; arrêt si `MemAvailable < 1 GiB` ; à 14:33Z la marge (2,23–2,24 GiB) était proche du seuil : libérer des applications bureau ou accepter le risque de bascule BORDERLINE |
| 2 | Pression E/S hôte non nulle (PSI io some 3,83–10,99, full 2,87–8,30) | Latences HDFS/YARN possibles ; pression mémoire nulle ; surveiller pendant les runs |
| 3 | CPU 2 cœurs / 4 threads ; limites B 3,0 vCPU et YARN 4 vCores (2 par NM pour 1,0 CPU cgroup) | Sursouscription logique possible ; `DefaultResourceCalculator` ordonnance en mémoire seule ; ne pas augmenter les limites sans nouvelle mesure |
| 4 | 6 fichiers / 7 blocs existants dans `lab_namenode` créés en RF=1 (006-A) | `dfs.replication=2` ne s'applique qu'aux nouveaux fichiers ; pour la cible RF=2, relever explicitement (`hdfs dfs -setrep -w 2 ...`) puis vérifier `hdfs dfs -stat %r` et `hdfs fsck` — non fait en Mission 007 |
| 5 | Jar WordCount sans `ToolRunner` : `-D dfs.replication` ignoré | Défaut 2 conforme à B ; sinon `setrep` explicite après job et vérification `%r=2` + absence de blocs sous-répliqués |
| 6 | worker2 et ses 4 volumes absents | Création normale au premier `docker compose --profile b up` ; healthcheck worker2 validé statiquement seulement, validation dynamique au run B autorisé |
| 7 | `memswap_limit = mem_limit` | Pas de swap cgroup ; OOM-kill possible si limite atteinte ; surveiller `docker stats`, OOM et PSI |
| 8 | Limites de vérification (lecture seule) | Non testés : démarrage B, master/worker2 `healthy`, 2 DN LIVE / 2 NM RUNNING, RF=2 effective, `fsck`, YARN 2 NMs, consommation réelle des 3 conteneurs |

### 6.3 Écarts/décisions conservés

- `docs/10-open-decisions-and-risks.md` n'a reçu qu'une **ligne factuelle** au journal §4 ; aucune décision ouverte ni aucun autre contenu n'a été modifié.
- Aucun démarrage de B/C/TLC/worker2/worker3, aucun benchmark, aucun formatage, aucune suppression, aucun commit/push.
- La prochaine étape (démarrage B et validation dynamique) reste soumise à revue humaine et autorisation explicite, avec préflight immédiat avant démarrage.

---

## 7. État final et livrables

| Élément | État final |
|---|---|
| Conteneurs en marche | aucun (labo et TLC `Exited (0)`, worker2/3 absents) |
| Volumes `lab_*` | 6 intacts, `lab_namenode` inchangé (même `VERSION`/SHA-256) |
| Ports labo | aucun en écoute |
| Image labo | `b8fa4d56c2f1` inchangée, aucun rebuild |
| Fichiers créés | `reports/evidence/mission007-b-readiness.txt`, `docs/reviews/mission007-b-readiness-report.md` |
| Fichier modifié | `docs/10-open-decisions-and-risks.md` : ajout d'une seule ligne au journal §4 |
| Commit/push | aucun |
