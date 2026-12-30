> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 006-B — Préflight et stabilisation du laboratoire Hadoop multi-nœuds

- **Fenêtre d'exécution** : 2026-12-28 23:40–23:43 UTC (horodatages UTC ; le journal `docs/10` utilise la date de campagne 2026-12-29).
- **Objet** : vérifier le baseline Git et les artefacts `lab_*` existants, étudier les corrections de configuration, mesurer les ressources hôte et produire un plan de reprise ordonné.
- **Modalité** : aucun conteneur démarré ou arrêté, aucun formatage HDFS, aucune suppression de volume/réseau, aucun benchmark, aucun commit ni push. Seuls ce rapport et une ligne factuelle du journal `docs/10` sont écrits. **Aucune modification de configuration n'est appliquée.**
- **Références** : [`mission006a-environment-provenance-audit.md`](mission006a-environment-provenance-audit.md), [`mission005-multinode-hadoop-study.md`](mission005-multinode-hadoop-study.md), `docker-compose.lab-multinode.yml`, `docker/hadoop-multinode/`.

---

## 1. Résumé exécutif

1. **Baseline Git** : `HEAD` n'est pas littéralement `f812ad8` mais **`4de2188`** (« Implement code changes to enhance functionality and improve performance », 23:37:20Z), qui a `f812ad8` pour ancêtre direct et dont la **seule différence** est l'ajout du rapport 006-A (`docs/reviews/mission006a-environment-provenance-audit.md`, 397 lignes). L'arbre est propre et le rapport 006-A est suivi. **Proposition : accepter `4de2188` comme baseline effectif** (aucun reset/rebase).
2. **Artefacts du labo intacts** : image `nyc-mobility-hadoop-lab:3.5.0`, réseau `nyc-mob-lab-net`, 6 volumes `lab_*` dont `lab_namenode` (1,049 Mo) contenant le NameNode formaté (`VERSION` du 23:22:49Z, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`). Les volumes worker2/worker3 sont absents. `nyc-mobility-lab-master` est `Exited (0)` (`unhealthy`), `nyc-mobility-lab-worker1` est `Created`. **Aucun artefact n'a été supprimé ou modifié.**
3. **Cinq corrections à trancher avant reprise** :
   - **CPU maître** : passer `cpus` de `0,5` à **`1,0`** (limite haute autorisée par l'étude, cohérente avec les workers ; démarrage observé ~122 s pour le RPC NameNode sous 0,5 CPU).
   - **Healthcheck** : séparer **L1 démarrage JVM**, **L2 disponibilité RPC/services** (seul niveau utilisé par `depends_on`) et **L3 cluster opérationnel** (validé après enregistrement des workers). Le healthcheck maître actuel enchaîne 3 `curl --max-time 5` (pire cas 15 s > timeout Docker 10 s) et son `start_period: 60s` est inférieur aux ~122 s observés. Proposition : garde L2 = NameNode `active` + RM `STARTED` (`--max-time 3`, pire cas 6 s), `start_period: 150s` ; `FSState=Operational` déplacé dans la validation L3 ; worker : `--max-time 3`, `start_period: 60s`.
   - **MemorySwap** : les conteneurs ont aujourd'hui `MemorySwap = 2 × mem_limit` (3 Gi maître / 4 Gi worker) faute de `memswap_limit`. Proposition explicite : **`memswap_limit = mem_limit`** (1 536m maître / 2 048m workers), soit **aucun swap/zram supplémentaire**, pour que les limites cgroup soient réelles et non masquées par zram.
   - **Réplication** : conserver `dfs.replication=2` comme défaut partagé (nominal B) mais imposer **une réplication explicite à chaque écriture** : `-D dfs.replication=1` pour A_lab et R1–R3, `2` pour B/R4, `3` pour C/R5 (ou `-setrep -w 3`), avec contrôle post-écriture `hdfs dfs -stat '%r'` + `hdfs fsck` (3 répliques distinctes en C).
   - **YARN** : les valeurs sont **numériquement cohérentes** (`min=128`, AM 256, map/reduce 384, `max=1024/2 vCores`, NM 1024/2 par worker, `maximum-am-resource-percent=0.5`). Le taux 0,5 est **nécessaire** : avec le défaut 0,1, le quota AM vaudrait 102,4 Mo (A_lab) et 204,8 Mo (B), inférieur à l'AM de 256 Mo, donc aucun job ne pourrait démarrer. Point de vigilance : `DefaultResourceCalculator` ignore les vCores (sursouscription logique possible, bornée par `cpus: 1.0`), et les marges JVM `pmem` (64 Mo pour l'AM, 96 Mo pour maps/reduces) sont serrées à valider par un job réel. Aucun changement YARN proposé avant A_lab.
4. **Préflight hôte (23:40 UTC)** : `free -b` = **15,48 GiB totaux, 8,01 GiB utilisés, 7,47 GiB disponibles** ; swap `/dev/zram0` **1,00 GiB utilisé** (6,5 %) ; charge **2,03 / 2,72 / 2,91** sur 4 threads ; pression mémoire `some/full avg10=0.00` ; pression E/S notable (`some avg60=9,6`). Aucun conteneur en marche, aucun OOM noyau récent, 120 GiB libres sur `/home`.
5. **Marges pire cas** (toutes limites cgroup atteintes, à partir des 7,47 GiB disponibles) :
   - **A_lab** (3,5 GiB de limites) : marge **≈ 3,97 GiB** — **favorable** ;
   - **B** (5,5 GiB) : marge **≈ 1,97 GiB** — **limite** (cible recommandée 2,0 GiB, plancher dur 1,0 GiB) ;
   - **C standard** (7,5 GiB) : marge **≈ −0,03 GiB** — **NO-GO** ;
   - **C économe** (6,75 GiB, non configurée aujourd'hui) : marge **≈ 0,72 GiB** — **NO-GO** (< 1 GiB).
6. **Seuils proposés** : avant tout démarrage, marge pire cas ≥ **1,0 GiB** (plancher dur, repris de l'étude) et cible ≥ **2,0 GiB** pour A_lab/B ; pendant l'exécution, arrêt immédiat si `MemAvailable < 1,0 GiB`, OOM, ou pression mémoire anormale. Aujourd'hui : **A_lab GO sous réserve d'approbation**, **B seulement après libération d'au moins ~0,5 GiB** (fermeture d'applications bureau par l'utilisateur) ou acceptation explicite d'un seuil abaissé, **C NO-GO** (il faudrait libérer ~1,0 GiB pour le plancher dur de C standard, ~2,0 GiB pour la cible ; ~0,3/1,3 GiB pour C économe, qui exigerait en plus des changements de configuration).
7. **Décision** : aucun démarrage n'est effectué dans cette mission. La reprise passe par l'approbation des changements proposés (§3.6), un préflight mémoire immédiat, puis **A_lab uniquement**, avec bilan avant B, puis décision séparée pour C. Les conteneurs TLC restent arrêtés et ne doivent être redémarrés qu'avec une autorisation explicite.

---

## 2. Phase 1 — Baseline et inventaire

### 2.1 État Git et écart au baseline demandé

```text
$ git rev-parse HEAD
4de218807b021a6729c8758c19d6e9d1fdc6b5a5

$ git log -3 --format='%H | %aI | %an | %s'
4de218807b021a6729c8758c19d6e9d1fdc6b5a5 | 2026-12-28T23:37:20Z | Julius | Implement code changes to enhance functionality and improve performance
f812ad8e939dfa57c604ab4c4fbdd019e5923026 | 2026-12-28T23:32:15Z | Julius | Add multi-node Hadoop setup with Docker Compose
e60d0949bc009f28be0c97ec4bf1f86971e3862a | 2026-12-28T23:14:34Z | Julius | Refine Hadoop multi-node study documentation: ...

$ git status --short --branch
## main...origin/main
(aucune modification ni fichier non suivi avant la rédaction de ce rapport)

$ git diff --stat f812ad8..HEAD
 .../mission006a-environment-provenance-audit.md    | 397 +++++++++++++++++++++
 1 file changed, 397 insertions(+)

$ git merge-base --is-ancestor f812ad8 HEAD && echo YES
YES

$ ls -l docs/reviews/mission006a-environment-provenance-audit.md
-rw-r--r-- 1 julius julius 39577 Dec 28 23:36 docs/reviews/mission006a-environment-provenance-audit.md

$ git ls-files --error-unmatch docs/reviews/mission006a-environment-provenance-audit.md
docs/reviews/mission006a-environment-provenance-audit.md
```

| Point demandé | Constat | Statut |
|---|---|---|
| `HEAD` = `f812ad8` | `HEAD` = `4de2188`, parent direct `f812ad8` | **Écart documenté** : seul le rapport 006-A (397 lignes) a été ajouté par un commit externe à 23:37:20Z ; aucun fichier de configuration ni document existant modifié |
| Dépôt propre | Arbre propre, `main` aligné sur `origin/main` | **Conforme** avant écriture des livrables |
| Rapport 006-A présent | Présent, 39 577 octets, suivi dans `4de2188` | **Conforme** |
| Aucun artefact supprimé | Aucune opération de suppression effectuée | **Conforme** |

**Décision demandée** : accepter `4de2188` comme baseline effectif (équivalent à `f812ad8` + rapport 006-A) ou indiquer une autre action. Aucun reset, amendement ou rebase n'est proposé.

### 2.2 Conteneurs, image, réseau

```text
$ docker ps -a --format 'table {{.Names}}\t{{.Status}}'
nyc-mobility-lab-worker1   Created
nyc-mobility-lab-master    Exited (0) 15 minutes ago
nyc-mobility-hadoop        Exited (0) 15 minutes ago
nyc-mobility-redis         Exited (0) 15 minutes ago
nyc-mobility-mongodb       Exited (0) 15 minutes ago
olist-postgres             Exited (0) 45 hours ago

$ docker stats --no-stream
(aucune ligne : aucun conteneur en marche)
```

| Ressource | État observé |
|---|---|
| Image labo | `nyc-mobility-hadoop-lab:3.5.0`, ID `b8fa4d56c2f1`, 2,18 GB, construite le 2026-12-28 23:22:17Z |
| Réseau labo | `nyc-mob-lab-net` (`9ca5ae93ada9`), bridge, projet `nyc-mobility-lab-multinode` |
| `nyc-mobility-lab-master` | ID `e687af4e6926…`, `Exited (0)`, `OOM=false`, health `unhealthy`, `restart=no`, `StopTimeout=45` ; `Memory=1610612736` (1,5 GiB), `MemorySwap=3221225472` (3 GiB), `NanoCpus=500000000` (0,5) |
| `nyc-mobility-lab-worker1` | ID `53e99fd19ed8…`, `Created` (jamais démarré), `Memory=2147483648` (2 GiB), `MemorySwap=4294967296` (4 GiB), `NanoCpus=1000000000` (1,0) |
| Conteneurs TLC | `nyc-mobility-hadoop`, `nyc-mobility-redis`, `nyc-mobility-mongodb` : `Exited (0)`, non modifiés ; volumes TLC distincts (`hadoop_*`, `mongo_data`, `redis_data`) |
| Ports labo | Aucun port en écoute (aucun conteneur en marche) |

### 2.3 Volumes `lab_*` et NameNode existant

```text
$ docker volume ls --filter label=com.docker.compose.project=nyc-mobility-lab-multinode --format '{{.Name}}'
lab_logs_master
lab_logs_worker1
lab_namenode
lab_worker1_datanode
lab_worker1_yarn_local
lab_worker1_yarn_log
```

| Volume | Créé | Taille | Label projet | Destination / rôle |
|---|---:|---:|---|---|
| `lab_namenode` | 2026-12-28T23:22:22Z | 1,049 MB | `nyc-mobility-lab-multinode` | maître : `/home/ubuntu/.data/hadoop/namenode` — **NameNode formaté existant** |
| `lab_logs_master` | 2026-12-28T23:22:22Z | 79,34 kB | `nyc-mobility-lab-multinode` | maître : logs |
| `lab_worker1_datanode` | 2026-12-28T23:22:57Z | 0 B | `nyc-mobility-lab-multinode` | worker1 : blocs DataNode |
| `lab_worker1_yarn_local` | 2026-12-28T23:22:57Z | 0 B | `nyc-mobility-lab-multinode` | worker1 : stockage temporaire YARN |
| `lab_worker1_yarn_log` | 2026-12-28T23:22:57Z | 0 B | `nyc-mobility-lab-multinode` | worker1 : logs de containers YARN |
| `lab_logs_worker1` | 2026-12-28T23:22:57Z | 0 B | `nyc-mobility-lab-multinode` | worker1 : logs |
| `lab_worker2_*`, `lab_worker3_*` | — | absents | — | créés seulement au démarrage des profils `b`/`c` |

**Contenu du NameNode existant** (lecture seule par `docker cp` depuis le conteneur arrêté, sans montage ni démarrage) :

```text
#Mon Dec 28 23:22:49 UTC 2026
namespaceID=1497113036
blockpoolID=BP-641149703-172.19.0.2-1798500169630
storageType=NAME_NODE
cTime=1798500169729
clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb
layoutVersion=-67
```

**Conséquence** : le volume `lab_namenode` doit être **conservé sans formatage**. Toute reprise doit vérifier que ce `VERSION`/`clusterID` reste identique avant et après démarrage. Les volumes worker2/worker3 seront créés automatiquement et vides lors du premier passage au profil `b`/`c`.

### 2.4 Intégrité TLC

- Les conteneurs TLC sont tous `Exited (0)`, `OOMKilled=false`, volumes inchangés (`hadoop_namenode`, `hadoop_datanode`, `hadoop_logs`, `hadoop_yarn_local`, `hadoop_yarn_log`, `mongo_data`, `redis_data`).
- L'état interne HDFS/YARN/MongoDB de la stack TLC n'est pas réinterrogé dans cette mission (conteneurs arrêtés), conformément à l'interdiction de démarrer/arrêter des conteneurs. Seule l'absence de modification structurelle est constatée.
- Aucune ligne de commande de cette mission n'a ciblé les volumes, réseaux ou conteneurs TLC.

---

## 3. Phase 2 — Étude de configuration et changements proposés

### 3.1 CPU maître : `cpus: 0.5` → `1.0`

**Constat** : `docker-compose.lab-multinode.yml` fixe `cpus: 0.5` au maître (ligne 18) et `1.0` aux workers. L'essai du 2026-12-28 a montré ~122 s entre le démarrage du conteneur (23:22:57Z) et l'ouverture du RPC NameNode (23:24:59Z), avec un hôte chargé (charge ~3–3,7 sur 4 threads) et deux JVM (NN + RM, heaps 512m chacune) à initialiser simultanément. L'étude Mission 005 autorisait `0,5–1,0` pour le maître.

**Analyse** :
- À `0,5` vCPU, les deux JVM du maître se partagent l'équivalent d'un demi-thread, alors que le démarrage JVM est intensif en CPU (JIT, chargement de classes, métadonnées HDFS) ; sur un hôte déjà chargé, cela rallonge le démarrage et multiplie les échecs transitoires de healthcheck.
- `1,0` aligne le maître sur les workers, divise par deux la part CPU disponible pour le démarrage et reste dans la borne haute de l'étude.
- **Impact budget mémoire : nul** (seule la limite CPU change).
- **Impact charge hôte** : A_lab = 2,0 vCPU de limites (1 maître + 1 worker) sur 4 threads ; B = 3,0 vCPU ; C standard (si un jour lancé) = 4,0 vCPU, soit tous les threads logiques — la contrainte réelle reste le CPU hôte partagé avec le bureau. Les limites cgroup sont des plafonds, pas des réservations.

**Proposition** : passer `cpus` du maître à `1.0`. Aucune reconstruction d'image nécessaire (changement Compose seul).

### 3.2 Healthcheck : séparer démarrage JVM, disponibilité RPC et état opérationnel

**Constat du healthcheck actuel (maître, ligne 28)** :

```text
curl -fsS --max-time 5 'http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeStatus' | grep active
&& curl -fsS --max-time 5 'http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState' | grep FSState=Operational
&& curl -fsS --max-time 5 'http://localhost:8088/ws/v1/cluster/info' | grep '"state":"STARTED"'
```

avec `interval: 10s`, `timeout: 10s`, `retries: 18`, `start_period: 60s` ; worker : 2 `curl --max-time 5` (DataNode JMX + NM REST), `timeout: 10s`, `retries: 12`, `start_period: 30s`.

**Problèmes identifiés** :
1. **Budget de sonde incohérent** : le maître enchaîne 3 `curl` de 5 s maximum, soit un pire cas de **15 s** (hors surcoût shell/grep) pour un `timeout` Docker de **10 s** : Docker peut tuer la sonde avant qu'elle finisse même si les services répondent lentement. Le worker est exactement à la limite (2 × 5 s = 10 s = timeout, sans marge).
2. **`start_period: 60s` inférieur au démarrage observé (~122 s)** : les premiers contrôles échouent avant même que le RPC NameNode existe ; avec 18 retries × 10 s, la fenêtre totale est ~240 s, mais l'état reste `starting` longtemps et le worker attend `service_healthy`.
3. **Trois niveaux mélangés dans une seule sonde** : démarrage JVM, disponibilité RPC/HTTP et état opérationnel du cluster (`FSState=Operational`, qui peut dépendre de l'enregistrement des DataNodes et du safe mode). Utiliser `FSState=Operational` comme condition de `service_healthy` pour lancer `worker1` risque un **interblocage** si l'état opérationnel exige un DataNode vivant : `worker1` attend le maître sain, le maître attend un DataNode. Lors du premier essai, `Leaving safe mode after 0 secs` est apparu sans DataNode, mais **aucun healthcheck n'a jamais été observé sain** avant l'arrêt : le comportement de `FSState` avec 0 DataNode n'est pas validé.

**Proposition — séparation en trois niveaux** :

| Niveau | Signification | Contrôle | Usage |
|---|---|---|---|
| **L1 — démarrage JVM** | Entrypoint PID 1 lancé, daemons démarrés, journaux `STARTUP_MSG` | Logs uniquement (pas de HTTP) | Tolérance de démarrage : `start_period` généreux ; aucune décision de dépendance |
| **L2 — disponibilité RPC/services** | NameNode répond `State=active` (HTTP JMX + RPC actif) ; RM répond `state=STARTED` ; worker : DataNode `ActorState=RUNNING` + NM `nodeHealthy=true` | **Healthcheck Compose** (sonde courte) | `service_healthy` et `depends_on` des workers |
| **L3 — cluster opérationnel** | `FSState=Operational` (safe mode OFF), ≥ 1 DataNode live, NM enregistré `RUNNING`, `hdfs fsck` HEALTHY, job accepté | **Script/commandes de validation post-démarrage** | Critères de sortie de A_lab/B/C, pas de porte de démarrage |

**Sondes et timings proposés (non appliqués)** :
- Maître, `test` L2 (2 `curl` au lieu de 3, `--max-time 3`) :
  `curl -fsS --max-time 3 'http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeStatus' | grep -Eq '"State"[[:space:]]*:[[:space:]]*"active"' && curl -fsS --max-time 3 'http://localhost:8088/ws/v1/cluster/info' | grep -q '"state":"STARTED"'` → pire cas 6 s < timeout 10 s.
- Maître : `interval: 10s`, `timeout: 10s`, `retries: 18`, **`start_period: 150s`** (couvre les ~122 s observés à 0,5 CPU avec marge, puis ~180 s de retries, soit ~330 s de fenêtre totale).
- Retirer `FSState=Operational` du healthcheck Compose et le déplacer dans la validation L3 (avec `NumLiveDataNodes`, `SafeMode`, `yarn node -list`). Si l'on souhaite le conserver dans Compose, il faudra d'abord prouver lors d'un essai contrôlé qu'il passe avec **0 DataNode**, ce qui n'est pas établi.
- Worker : `--max-time 3` sur chacun des 2 `curl` (pire cas 6 s < 10 s), **`start_period: 60s`**, `interval: 10s`, `timeout: 10s`, `retries: 12` (fenêtre ~180 s).

### 3.3 MemorySwap : politique explicite

**Constat** : aucun `memswap_limit` n'est défini dans Compose, Docker utilise donc `MemorySwap = 2 × Memory` :

| Conteneur | `Memory` | `MemorySwap` actuel | Swap implicite maximal |
|---|---:|---:|---:|
| Maître | 1 536 MiB | 3 072 MiB (3 GiB) | 1 536 MiB |
| Workers | 2 048 MiB | 4 096 MiB (4 GiB) | 2 048 MiB |

Or l'hôte utilise `/dev/zram0` (15,5 GiB, priorité 100, **1,00 GiB déjà utilisée**). **zram n'est pas de la RAM gratuite** : les pages compressées consomment de la RAM physique ; laisser 1,5–2 GiB de swap par conteneur peut masquer la pression mémoire, dégrader les latences (compression/décompression) et invalider les mesures de la campagne. L'étude dit explicitement de ne pas compter sur zram.

**Options** :
- **Option A (recommandée)** — `memswap_limit = mem_limit` pour tous les services du labo (`1536m` maître, `2048m` workers). Docker interdit alors tout swap supplémentaire ; la limite cgroup devient un plafond réel. En cas de dépassement, le noyau tue le processus fautif (OOM cgroup), ce qui est un signal clair et mesurable. Risque : le maître (deux JVM de 512 Mo de heap + overhead ≈ 1,3–1,4 GiB estimé) et les workers (DN+NM 512 Mo de heap + containers YARN jusqu'à 1024 Mo + overhead ≈ 1,8 GiB estimé) sont proches de leurs limites ; un OOM au démarrage à froid est possible et devra être traité en réduisant les heaps ou en augmentant la limite, pas en réactivant silencieusement le swap.
- **Option B (repli explicite)** — autoriser un petit coussin borné, par exemple `memswap_limit = mem_limit + 256m` (1 792m maître / 2 304m workers), avec justification documentée et surveillance ; moins cohérent avec le budget mémoire qui ne compte que les limites RAM, et toujours consommateur de RAM via zram. Non recommandée par défaut.

**Proposition** : Option A dans `docker-compose.lab-multinode.yml` (`memswap_limit` ajouté sur `master`, `worker1`, `worker2`, `worker3`). Vérification après application : `docker inspect` doit montrer `MemorySwap == Memory` (et non `2 × Memory`). Aucune reconstruction d'image nécessaire.

### 3.4 Réplication : RF=2 pour B, RF=3 pour C, sans ambiguïté

**Constat** : `docker/hadoop-multinode/conf/hdfs-site.xml` fixe **`dfs.replication=2`** pour tous les profils (configuration commune à l'image unique). L'étude prévoyait RF=2 par défaut en B et RF=3 en C, et RF=1 pour A_lab et les runs comparatifs R1–R3. Un même défaut ne peut pas satisfaire les trois.

**Analyse** :
- En **A_lab** (1 DataNode), écrire sans surcharge donnerait RF=2 → un seul replica vivant, blocs immédiatement sous-répliqués. Toute écriture A_lab doit être explicitement en **RF=1**.
- En **B** (2 DataNodes), le défaut 2 convient, mais il faut le vérifier (nombre de répliques = 2, sur 2 DNs distincts).
- En **C** (3 DataNodes), le défaut 2 serait **non conforme** à l'attendu RF=3. Il faut soit `-D dfs.replication=3` à l'écriture, soit `hdfs dfs -setrep -w 3 <chemin>` après écriture, avec contrôle `fsck` montrant 3 répliques sur 3 DNs distincts. Noter qu'avec 3 DNs et RF=3, la perte d'un DN laisse 2 copies lisibles mais **ne permet pas la re-restauration du RF=3** sans 4ᵉ DN (limite déjà documentée dans l'étude).
- La réplication est une propriété **par fichier** : modifier le défaut ou faire `setrep` ne change pas les fichiers déjà écrits. Les fichiers créés en A_lab (RF=1) ne doivent pas être réutilisés comme support d'un test B/C sans `setrep` explicite et vérification.

**Options** :
1. **Option recommandée (sans reconstruction d'image)** : conserver `dfs.replication=2` comme « défaut nominal B » documenté, et imposer un **protocole RF explicite** dans toutes les commandes et preuves :

| Contexte | RF cible | Mise en œuvre | Contrôle obligatoire |
|---|---:|---|---|
| A_lab, R1–R3 | 1 | `hdfs dfs -D dfs.replication=1 -put ...` | `hdfs dfs -stat '%r %n'` = 1 ; `fsck` HEALTHY ; 1 replica |
| B, R4 | 2 | `hdfs dfs -D dfs.replication=2 -put ...` (défaut explicité) | `%r` = 2 ; `fsck` : 2 replicas sur 2 DNs distincts |
| C, R5 | 3 | `hdfs dfs -D dfs.replication=3 -put ...` ou `hdfs dfs -setrep -w 3` | `%r` = 3 ; `fsck` : 3 replicas sur 3 DNs distincts ; `UnderReplicatedBlocks=0` |

   Ajouter dans le rapport d'expérience la valeur lue par `hdfs getconf -confKey dfs.replication` (défaut = 2) et le RF effectif de chaque fichier écrit. En cas d'écart (ex. RF=2 observé en C), invalider l'expérience et recommencer proprement.
2. **Option alternative (plus lourde, non proposée maintenant)** : introduire un réglage par profil (variable d'environnement `LAB_DEFAULT_REPLICATION` + génération d'un `hdfs-site.xml` effectif dans l'entrypoint, ou image/config par topologie). Cela demande de modifier l'entrypoint/le Dockerfile, de reconstruire l'image et de revalider que le contenu de l'image reste bit à bit cohérent ; à envisager seulement si le protocole explicite s'avère trop error-prone.

**Proposition** : Option 1, sans modifier `hdfs-site.xml` avant la campagne ; documenter le défaut 2 comme nominal B et appliquer le tableau ci-dessus à chaque écriture.

### 3.5 YARN : cohérence des minimums, des NodeManagers et des ApplicationMasters

**Valeurs actuelles** (extraits de `yarn-site.xml`, `mapred-site.xml`, `capacity-scheduler.xml`, `hadoop-env.sh`) :

| Paramètre | Valeur | Cohérence |
|---|---:|---|
| `yarn.nodemanager.resource.memory-mb` | 1024 Mo / worker | Tient dans la limite conteneur 2 GiB avec DN+NM (heaps 256m chacun) et overhead ; marge estimée ≈ 0,2–0,3 GiB par worker |
| `yarn.nodemanager.resource.cpu-vcores` | 2 / worker | Cohérent avec `cpus: 1.0` (vCores logiques ≠ cœurs physiques) |
| `yarn.scheduler.minimum-allocation-mb` | 128 | Divise exactement 256 (AM), 384 (map/reduce) et 1024 (capacité NM) ; permet l'allocation des AM/maps |
| `yarn.scheduler.maximum-allocation-mb` | 1024 | = capacité d'un worker ; aucune demande ne peut dépasser un worker |
| `yarn.scheduler.minimum/maximum-allocation-vcores` | 1 / 2 | AM, maps et reduces demandent 1 vCore ; cohérent |
| `yarn.app.mapreduce.am.resource.mb` / `cpu-vcores` | 256 Mo / 1 vCore | 25 % de la capacité d'un worker ; `-Xmx192m` = 75 % |
| `mapreduce.map/reduce.memory.mb` / `cpu-vcores` | 384 Mo / 1 vCore | 37,5 % de la capacité ; `-Xmx288m` = 75 % ; 2 maps = 768 Mo ≤ 1024 Mo |
| `yarn.nodemanager.vmem-check-enabled` | `false` | Évite les faux positifs de mémoire virtuelle JVM sous Docker |
| `yarn.nodemanager.pmem-check-enabled` | `true` | Protection mémoire physique réelle, cohérente avec les limites |
| `yarn.scheduler.capacity.maximum-am-resource-percent` | **0,5** | Quota AM : 0,5 × capacité cluster = 512 Mo (A_lab, 1 NM), 1024 Mo (B, 2 NMs), 1536 Mo (C, 3 NMs) → au plus 2/4/6 AM de 256 Mo. **Nécessaire** : avec le défaut Hadoop 0,1, le quota serait 102,4 Mo (A_lab) et 204,8 Mo (B), inférieur à l'AM de 256 Mo → **aucun AM ne pourrait être alloué** ; 0,5 est donc justifié pour le labo. |
| `yarn.scheduler.capacity.resource-calculator` | `DefaultResourceCalculator` | ⚠️ Ignore les vCores dans les décisions d'allocation : le RM peut allouer AM 256 + 2 × 384 = 1024 Mo (3 containers, 3 vCores) sur un worker qui n'a que 2 vCores logiques et 1,0 CPU cgroup. La régulation réelle reste le cgroup `cpus: 1.0`, mais le nombre de tâches concurrentes par worker peut dépasser la capacité vCore déclarée. |

**Points de vigilance à valider par un job réel (aucun test effectué à ce jour)** :
- **Marge `pmem` des containers** : AM 256 − 192 = **64 MiB** d'overhead JVM autorisé ; map/reduce 384 − 288 = **96 MiB**. Les métadonnées JVM (metaspace, code cache, threads, buffers natifs) peuvent approcher ou dépasser ces marges ; avec `pmem-check=true`, un dépassement tue le container. C'est un risque à mesurer via les logs NM et `yarn logs` ; en cas de kill, corriger les tailles de conteneur/`-Xmx` plutôt que désactiver `pmem-check`. `vmem-check=false` évite les faux positifs de mémoire virtuelle.
- **Budget conteneur worker** : 2 GiB (2048 MiB) = DN 256m heap + NM 256m heap + containers YARN jusqu'à 1024 Mo = 1536 MiB avant overhead JVM/natif (estimé ~250–350 MiB) → marge résiduelle ≈ 0,2–0,3 GiB. Cohérent mais serré ; surtout ne pas augmenter `yarn.nodemanager.resource.memory-mb` sans revoir la limite.
- **`mapreduce.application.classpath` restreint** à `/opt/hadoop/share/hadoop/mapreduce/*:.../lib/*` : valeur proche du défaut Hadoop, mais jamais testée sur le labo ; à valider au premier job.
- **Splits 1 MiB** : `split.minsize = split.maxsize = 1048576` ; nombre réel de maps à vérifier via les compteurs (`Launched map tasks`), pas seulement par le calcul 20 MiB / 1 MiB.

**Proposition** : conserver les valeurs YARN actuelles et `maximum-am-resource-percent=0.5` (justifié ci-dessus), **aucune modification XML avant A_lab**. Valider par le premier job MapReduce réel (allocation AM, absence de kill pmem, classpath, compteurs de splits). Si les mesures montrent une sursouscription vCore gênante pour la reproductibilité, décider alors (avec reconstruction d'image) d'un passage à `DominantResourceCalculator`, sans l'improviser.

### 3.6 Synthèse des changements proposés (aucun appliqué)

| # | Fichier / emplacement | Avant | Après proposé | Justification | Rebuild image ? |
|---|---|---|---|---|---|
| 1 | `docker-compose.lab-multinode.yml`, service `master`, ligne 18 | `cpus: 0.5` | `cpus: 1.0` | Démarrage JVM ~122 s sous 0,5 CPU ; borne haute de l'étude ; aligné workers | Non |
| 2 | `docker-compose.lab-multinode.yml`, `master.healthcheck` (l. 28, 32) | 3 `curl --max-time 5` (pire cas 15 s > timeout 10 s) ; `start_period: 60s` ; inclut `FSState=Operational` | 2 `curl --max-time 3` (NameNode `active` + RM `STARTED`, pire cas 6 s) ; `start_period: 150s` ; `FSState=Operational` déplacé en validation L3 | Budget sonde < timeout ; couvre démarrage observé ; évite dépendance potentielle à un DataNode | Non |
| 3 | `docker-compose.lab-multinode.yml`, `worker1/2/3.healthcheck` (l. 54, 58, 81, 85, 108, 112) | 2 `curl --max-time 5` (10 s = timeout) ; `start_period: 30s` | 2 `curl --max-time 3` (pire cas 6 s) ; `start_period: 60s` | Marge sous timeout ; démarrage DN+NM sous charge | Non |
| 4 | `docker-compose.lab-multinode.yml`, tous services | pas de `memswap_limit` → `MemorySwap = 2 × Memory` | `memswap_limit: 1536m` (master), `2048m` (workers) → `MemorySwap == Memory` | Politique explicite sans swap/zram ; cohérence avec le budget RAM | Non |
| 5 | `hdfs-site.xml` | `dfs.replication=2` partagé | **inchangé** ; protocole RF explicite par écriture (1 A_lab / 2 B / 3 C) + contrôles `%r` et `fsck` | RF sans ambiguïté sans reconstruire l'image ; B=2 nominal, C=3 forcé et vérifié | Non |
| 6 | Configuration YARN (`yarn-site.xml`, `mapred-site.xml`, `capacity-scheduler.xml`) | valeurs actuelles | **inchangé** ; documenter `maximum-am-resource-percent=0.5` et le point `DefaultResourceCalculator` ; valider par job | Cohérence numérique vérifiée ; 0,5 nécessaire pour allouer l'AM ; pas de changement non testé | Non |

> **Aucune de ces modifications n'est appliquée dans Mission 006-B.** Elles nécessitent une validation humaine explicite avant toute écriture dans le dépôt. Les changements 1–4 sont limités au fichier Compose du labo (aucune modification de `docker-compose.dev.yml`, de l'image TLC, ni d'un volume).

---

## 4. Phase 3 — Préflight mémoire et CPU

### 4.1 Mesures hôte (2026-12-28 23:40 UTC)

```text
$ free -h
               total        used        free      shared  buff/cache   available
Mem:            15Gi       8.0Gi       864Mi       1.0Gi       8.7Gi       7.5Gi
Swap:           15Gi       1.0Gi        14Gi

$ free -b
               total        used        free      shared  buff/cache   available
Mem:     16623296512  8602976256   906534912  1079689216  9316573184  8020320256
Swap:    16623071232  1076228096 15546843136

$ cat /proc/swaps
Filename        Type       Size      Used      Priority
/dev/zram0      partition  16233468  1051004   100

$ uptime
 23:40:40 up 1 day, 10:32, 1 user, load average: 2.03, 2.72, 2.91
$ nproc
4
$ lscpu | grep -E 'Model name|CPU\(s\)|Thread|Core'
Model name: Intel(R) Core(TM) i7-6600U CPU @ 2.60GHz
CPU(s): 4 ; Thread(s) per core: 2 ; Core(s) per socket: 2
```

- **Mémoire** : 16 623 296 512 o = **15,48 GiB** ; utilisés 8 602 976 256 o = **8,01 GiB** ; disponibles 8 020 320 256 o = **7,47 GiB** (hors cache réclamable : `MemAvailable`). `shared` = 1,0 GiB, `buff/cache` = 8,7 GiB.
- **Swap** : `/dev/zram0` 16 233 468 KiB (~15,48 GiB) dont **1 051 004 KiB utilisés (≈ 1,00 GiB, 6,5 %)**, priorité 100. Rappel : zram stocke les pages compressées en RAM ; ce n'est pas une extension de capacité réelle.
- **Charge CPU** : `load average` 2,03 (1 min) / 2,72 (5 min) / 2,91 (15 min) sur 4 threads ; pression CPU `some avg10=1.63 avg60=3.23 avg300=5.32`, `full=0`. Pression mémoire : `some` et `full` à `avg10=avg60=avg300=0.00`. Pression E/S : `some avg10=9.03 avg60=9.60 avg300=10.38`, `full avg10=7.93 avg60=7.75 avg300=7.95` (à surveiller : peut affecter les temps HDFS/MapReduce et la comparabilité des runs).
- **Disque** : `/home` 237 Go, 116 Go utilisés, **120 Go disponibles** (50 %) ; `/tmp` tmpfs 7,8 Go, 69 Mo utilisés.
- **Docker** : aucun conteneur en marche (`docker stats` vide) ; aucun OOM noyau sur les 30 dernières minutes (`journalctl -k` sans ligne `oom`/`killed process`/`out of memory`).
- **Évolution récente** : le snapshot 006-A de 23:33Z donnait 8,4 GiB utilisés / 7,1 GiB disponibles ; la mesure de 23:40Z donne 8,0 GiB / 7,5 GiB. La charge bureau fluctue de ~0,4 GiB en quelques minutes : **les marges doivent être remesurées immédiatement avant chaque démarrage**, pas considérées comme acquises.

### 4.2 Processus hôte dominants (snapshot `ps` trié par RSS, top 20)

| Processus | Processus dans le top 20 | RSS cumulé indicatif | Commentaire |
|---|---:|---:|---|
| `code` (VS Code) | 7 | ≈ 2,12 GiB | Plusieurs renderers/extensions |
| `ChatGPT` | 3 | ≈ 1,16 GiB | Application Electron |
| `opencode` | 2 | ≈ 0,68 GiB | Agents en cours |
| `brave` | 3 | ≈ 0,64 GiB | Navigateur |
| `quickshell` | 1 | ≈ 353 MiB | Shell/barre |
| `hermes` | 1 | ≈ 326 MiB | — |
| `freebuff` | 1 | ≈ 295 MiB | — |
| `Hyprland` | 1 | ≈ 150 MiB | Compositeur |

Le top 20 représente ≈ 5,70 GiB de RSS cumulés (les pages partagées entre processus d'une même application sont comptées plusieurs fois ; ce n'est pas une somme exacte de la mémoire utilisée). Les processus dominants sont des applications de bureau ; **aucune n'a été arrêtée** dans cette mission. La pression E/S soutenue (`full avg60≈7,75`) coexiste avec cette charge.

### 4.3 Marges avec les limites cgroup proposées

Base : `MemAvailable` = **7,47 GiB** (23:40 UTC), aucun conteneur en marche. Les limites mémoire ne changent pas avec les propositions CPU/healthcheck/memswap (le plafond RAM reste identique). Les marges sont des **pires cas « toutes les limites cgroup atteintes simultanément »**, pas des consommations attendues.

| Topologie | Limites cgroup (maître + workers) | Total limites | Marge pire cas = 7,47 − total | Verdict vs plancher 1,0 GiB | Verdict vs cible 2,0 GiB |
|---|---|---:|---:|---|---|
| **A_lab** (maître + worker1) | 1,5 + 2,0 | **3,5 GiB** | **≈ 3,97 GiB** | ✅ | ✅ |
| **B** (maître + 2 workers) | 1,5 + 2×2,0 | **5,5 GiB** | **≈ 1,97 GiB** | ✅ (juste) | ⚠️ à 0,03 GiB de la cible |
| **C standard** (maître + 3 workers) | 1,5 + 3×2,0 | **7,5 GiB** | **≈ −0,03 GiB** | ❌ | ❌ |
| **C économe** (variante étude, non configurée) | 1,5 + 3×1,75 | **6,75 GiB** | **≈ 0,72 GiB** | ❌ | ❌ |

Comparaison avec les snapshots précédents : 006-A (23:33Z, base 8,4 GiB utilisés, 7,1 disponibles) donnait B ≈ 1,6 GiB, C standard ≈ −0,4 GiB, C économe ≈ 0,35 GiB. L'amélioration de ~0,4 GiB ne change pas les verdicts. **C standard et C économe restent exclus avec la charge actuelle.**

### 4.4 Seuils minimaux de sécurité proposés avant démarrage

Seuils opérationnels proposés (à approuver ; cohérents avec l'étude Mission 005 qui vise ≥ 2–3 GiB de marge et exclut toute topologie sous 1 GiB) :

| Moment | Indicateur | Seuil proposé |
|---|---|---|
| **Avant démarrage — plancher dur** | Marge pire cas = `MemAvailable` − somme des `mem_limit` | **≥ 1,0 GiB** ; sinon **ne pas démarrer** |
| **Avant démarrage — cible recommandée** | Marge pire cas | **≥ 2,0 GiB** pour A_lab/B (A_lab et B actuels : 3,97 et 1,97 GiB) |
| **Avant démarrage — pression** | `/proc/pressure/memory` | `full avg10 = 0` et `some avg10` faible (< 5) ; si `full > 0` ou `some > 10`, différer |
| **Avant démarrage — swap** | Swap zram utilisé | Consigner la valeur de référence ; ne pas démarrer si le swap augmente rapidement ou dépasse ~1,5 GiB |
| **Avant démarrage — CPU** | `load` 1 min / 4 threads, PSI CPU | `load 1 min < 4` et CPU `some avg60 < 10 %` ; sinon libérer la charge bureau |
| **Avant démarrage — disque** | `/home` libre | ≥ 20 GiB (actuellement 120 GiB) |
| **Pendant l'exécution — arrêt immédiat** | `MemAvailable`, PSI mémoire, OOM, swap | Arrêt si `MemAvailable < 1,0 GiB`, `memory PSI full avg10 > 1`, OOM noyau ou `OOMKilled=true`, swap en hausse > 0,5 GiB, ou latences anormales liées à zram |
| **Pendant l'exécution — CPU** | charge hôte, throttling cgroup | Arrêt/différé si `load` > 4 durablement ou si les healthchecks/timeouts échouent de façon répétée |

**Verdicts à l'instant du préflight (sous réserve d'approbation des changements §3.6)** :
- **A_lab** : **GO conditionnel** — marge 3,97 GiB > 2 GiB, pression mémoire nulle, CPU chargé mais < 4 ; préflight immédiat avant démarrage obligatoire.
- **B** : **GO conditionnel après libération ≈ 0,5 GiB** (fermer des applications bureau, action utilisateur) pour retrouver une marge ≥ 2,0 GiB, ou **acceptation explicite du seuil actuel 1,97 GiB** (au-dessus du plancher dur, mais sans coussin supplémentaire) ; surveillance renforcée. Ne pas lancer B avant validation de A_lab.
- **C standard** : **NO-GO** — marge négative (−0,03 GiB). Pour atteindre le plancher dur de 1 GiB, il faudrait `MemAvailable ≥ 8,5 GiB` (libérer ≈ 1,0 GiB) ; pour la cible 2 GiB, `≥ 9,5 GiB` (libérer ≈ 2,0 GiB). S'ajoute le risque CPU : 4,0 vCPU de limites sur 4 threads.
- **C économe** : **NO-GO** — marge 0,72 GiB < 1 GiB ; il faudrait `MemAvailable ≥ 7,75 GiB` (plancher) / `≥ 8,75 GiB` (cible), **et** des modifications de configuration non encore appliquées (workers 1,75 GiB, YARN 512 Mo, heaps NN/RM 384m, AM/maps réduits).
- **Stack TLC** : reste **arrêtée** ; aucun redémarrage n'est demandé ni autorisé implicitement. Si un jour nécessaire, nouvelle mesure mémoire et autorisation explicite.

Aucune application hôte n'a été fermée par cette mission ; les libérations de mémoire nécessitent une action de l'utilisateur ou son autorisation.

---

## 5. Phase 4 — Plan de reprise ordonné (non exécuté)

**Prérequis** : approbation explicite des points du §7 et des changements du §3.6. Chaque étape produit ses preuves dans `reports/evidence/mission006-lab-validation.txt` (commandes, sorties, horodatages UTC, mémoire/CPU/pression/swap/OOM, santé, logs) et un bilan avant passage à l'étape suivante. Aucune suppression (`down -v`, `volume rm`, `rm`), aucun formatage HDFS, aucun arrêt/redémarrage TLC sans autorisation.

### Étape 0 — Gel du baseline et préparation
1. Vérifier `git status --short`, `git rev-parse HEAD` et la présence des rapports 006-A/006-B ; figer le baseline accepté (`4de2188` ou décision utilisateur) sans commit/push non autorisé.
2. Appliquer, si approuvés, les changements 1–4 du §3.6 **uniquement** dans `docker-compose.lab-multinode.yml` ; vérifier la syntaxe avec `docker compose -f docker-compose.lab-multinode.yml config` (lecture seule) et contrôler que les services `master`/`worker1` et les profils `b`/`c` restent correctement définis. Aucune reconstruction d'image n'est nécessaire pour ces changements Compose.
3. Faire un préflight complet immédiat : `docker ps -a`, `free -h`, `free -b`, `cat /proc/swaps`, `cat /proc/pressure/*`, `uptime`, `docker system df`, `df -h /home` ; consigner les valeurs et vérifier les seuils du §4.4. Confirmer qu'aucun conteneur TLC n'est en marche.

### Étape 1 — Réutilisation du NameNode existant sans formatage
1. Relire `VERSION` et noter `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `namespaceID=1497113036`, date `23:22:49 UTC` via `docker cp nyc-mobility-lab-master:/home/ubuntu/.data/hadoop/namenode/current/VERSION -` (lecture seule).
2. **Ne jamais** exécuter `--format-namenode`, **ne jamais** positionner `ALLOW_NAMENODE_FORMAT=1`, ne jamais supprimer `lab_namenode`. Si l'entrypoint signale `VERSION` absent, **arrêter et alerter** : ne pas formater sans instruction explicite.
3. Si les changements Compose sont approuvés/appliqués, recréer les conteneurs du labo sans toucher aux volumes : `docker compose -f docker-compose.lab-multinode.yml up -d` (profil par défaut uniquement, sans `--profile b/c`, sans `down -v`). Compose recrée `master` et `worker1` avec les nouveaux réglages tout en conservant les volumes nommés `lab_*` (vérifier après recréation que `lab_namenode` existe toujours et que `VERSION` est inchangé). Si aucun changement n'est appliqué, `up -d` démarre simplement les conteneurs existants.

### Étape 2 — Démarrage contrôlé de A_lab (maître + worker1 uniquement)
1. Lancer uniquement le profil par défaut : `docker compose -f docker-compose.lab-multinode.yml up -d` (services `master` et `worker1` ; **jamais** `--profile b` ni `--profile c` à ce stade).
2. Surveiller en continu : logs maître (`>>> Démarrage du NameNode`, `>>> Démarrage du ResourceManager`, `STARTUP_MSG`), `docker inspect` santé, `docker stats`, consommation cgroup (`docker stats` / `docker inspect`), `free -h`, `/proc/pressure/memory`, `uptime`, `journalctl -k` (OOM), espace disque.
3. Vérifier que le maître atteint L2 puis que `worker1` démarre (dépendance `service_healthy`), et que `worker1` atteint L2 (DataNode `RUNNING` + NM `nodeHealthy=true`). Relever les durées de démarrage (JVM, RPC, healthchecks) pour valider le nouveau `start_period`.
4. **Arrêt immédiat** (`docker compose -f docker-compose.lab-multinode.yml stop`, sans `-v`) si un seuil du §4.4 est franchi, si un conteneur est OOM-killed, ou si le démarrage échoue anormalement. Consigner l'incident et ne pas relancer à l'aveugle.

### Étape 3 — Validation HDFS et YARN de A_lab
1. **L3 cluster opérationnel** : `hdfs dfsadmin -safemode get` = `OFF` ; `hdfs dfsadmin -report` = 1 DataNode live, 0 dead ; `yarn node -list` = 1 NodeManager `RUNNING` ; `FSState=Operational` (via JMX/validation) ; healthchecks `healthy`.
2. **Isolation réseau** : vérifier `ss -ltn` sur l'hôte : seuls les ports loopback `127.0.0.1:19870/18088` (maître) et `19864/18042` (worker1) sont publiés ; aucune écoute sur `0.0.0.0`.
3. **HDFS synthétique** : créer un fichier synthétique de quelques MiB (jamais TLC), l'écrire avec `hdfs dfs -D dfs.replication=1 -put ...` ; vérifier `hdfs dfs -stat '%r %n'` = 1 ; lecture/`cat`/`-get` + comparaison de checksum SHA-256 ; `hdfs fsck <chemin> -files -blocks -locations` = `HEALTHY`, blocs de 1 MiB, 1 replica sur `worker1` ; vérifier `Replication` = 1 et nombre de blocs = `ceil(taille/1 MiB)`.
4. **YARN / MapReduce** : soumettre le job pilote WordCount (`poc/wordcount/`, jar `nyc-mobility-wordcount.jar`) ou un job d'exemple sur un corpus synthétique HDFS ; vérifier `Final-State: SUCCEEDED`, sortie réconciliée, AM alloué (validation de `maximum-am-resource-percent=0.5`), aucune kill `pmem`, classpath valide, compteurs `Launched map tasks` / `Map input records` cohérents avec les splits 1 MiB attendus ; relever pics mémoire `docker stats`, CPU, OOM.
5. **Persistance** : `docker compose -f docker-compose.lab-multinode.yml stop` (sans `rm`, sans `-v`, sans `down`), relever la mémoire libérée, puis `docker compose -f docker-compose.lab-multinode.yml up -d` ; vérifier que `VERSION`/`clusterID` sont identiques (aucun formatage), que le fichier HDFS et la sortie du job sont toujours lisibles ; relever les temps de redémarrage.
6. **Bilan A_lab** : consigner tous les résultats et mesures dans `reports/evidence/mission006-lab-validation.txt` et produire un bilan A_lab (réussi/écarté). **Ne pas passer à B sans ce bilan et sans nouvelle autorisation/validation du jalon.** À la fin, arrêter proprement A_lab (`docker compose ... stop`, sans `-v`) ou le laisser en marche seulement si décision explicite.

### Étape 4 — Démarrage du deuxième worker (profil B)
1. **Nouveau préflight mémoire/CPU** (A_lab arrêté ou en marche, selon décision) : vérifier marge pire cas pour B ≥ 1,0 GiB (plancher) et viser ≥ 2,0 GiB ; à l'instant du préflight actuel, B est à 1,97 GiB → libérer ≈ 0,5 GiB d'applications bureau (action utilisateur) ou obtenir une acceptation explicite du seuil. Vérifier swap, pression, load, disque, absence de TLC.
2. Lancer `docker compose -f docker-compose.lab-multinode.yml --profile b up -d` : comprend `master`, `worker1`, **`worker2`** (les profils se cumulent avec les services sans profil) ; **jamais** `--profile c`. Les volumes `lab_worker2_*` sont créés vides par Compose.
3. Surveiller le démarrage de `worker2` (JVM DN+NM, healthchecks, mémoire), vérifier 3 conteneurs `healthy`, `hdfs dfsadmin -report` = **2 DataNodes live**, `yarn node -list` = **2 NodeManagers RUNNING**, `FSState=Operational`, safe mode OFF, ports loopback supplémentaires `127.0.0.1:19865/18043`.
4. Vérifier la réplication RF=2 : écrire un fichier synthétique avec `-D dfs.replication=2` ; `hdfs dfs -stat '%r'` = 2 ; `fsck` = 2 replicas sur **2 DNs distincts** ; observer `DFS Used` par DN et la répartition des blocs. Vérifier que `dfs.replication` par défaut est bien 2 mais que la commande explicite est tracée.

### Étape 5 — Validation B et programme E1–E10
1. Exécuter le programme **E1–E10** de l'étude Mission 005 sur **données synthétiques uniquement** (corpus 5–50 MiB, jamais TLC), avec hypothèse/config/procédure/observation/mesures/interprétation/limites/conclusion pour chaque expérience :
   - E1–E3 : écriture, blocs/placement, comparaison RF=1/2/3 (en B, RF=3 reste sous-répliqué : attendu, à expliquer) ;
   - E4–E6 : arrêt d'un DataNode (`docker stop`, pas `rm`), détection ~90–120 s (`recheck 30000`), blocs sous-répliqués, récupération au redémarrage, `fsck HEALTHY` ;
   - E7–E8 : job MapReduce, répartition des tâches sur 2 NMs, localité logique, compteurs ;
   - E9 : comparaison de topologies à ressources par worker identiques (2 Gi, 1,0 vCPU, YARN 1024 Mo, heaps 256m), RF=1 pour R1–R3, corpus et splits identiques, 3 répétitions, mesures brutes, aucune extrapolation ; nombre réel de splits/maps vérifié par compteurs ;
   - E10 : arrêt isolé du NodeManager (`yarn --daemon stop nodemanager`), DataNode maintenu vivant, comportement RM/YARN observé.
2. Surveiller en continu mémoire/CPU/pression/swap/OOM/logs JVM pendant chaque expérience ; arrêter immédiatement en cas de seuil franchi. Consigner chaque commande/sortie dans `reports/evidence/mission006-lab-validation.txt`.
3. **Bilan B** avant toute décision C ; produire le rapport Mission 006 (`docs/reviews/mission006-multinode-hadoop-lab.md`) avec résultats observés, écarts et limites. Aucune donnée TLC, aucun benchmark TLC, aucune mise à jour de D-04 sans résultats validés.

### Étape 6 — Décision séparée concernant C
1. **Décision humaine explicite distincte** requise après bilan B. Aucune exécution automatique de C.
2. Nouveau préflight : C standard exige `MemAvailable ≥ 8,5 GiB` (plancher 1 GiB) et viser `≥ 9,5 GiB` ; C économe exige `≥ 7,75 GiB` / viser `≥ 8,75 GiB` **et** des changements de configuration (non appliqués à ce jour : limite worker 1,75 GiB, `yarn.nodemanager.resource.memory-mb=512`, heaps NN/RM 384m, AM/maps réduits). Avec la charge actuelle (7,47 GiB disponibles), **C est refusé** ; il faut libérer ≈ 1–2 GiB d'applications bureau pour C standard et le CPU disponible (C standard = 4,0 vCPU de limites pour 4 threads ; charge hôte déjà ~2–3).
3. Si C est approuvé et la marge suffisante : `docker compose -f docker-compose.lab-multinode.yml --profile c up -d` (active `worker2` et `worker3`, soit maître + 3 workers) ; vérifier 3 DataNodes live, 3 NMs `RUNNING`, safe mode OFF.
4. **RF=3 explicite en C** : écrire avec `-D dfs.replication=3` ou `-setrep -w 3` ; vérifier `hdfs dfs -stat '%r'` = 3 et `fsck` = 3 replicas sur 3 DNs distincts, `UnderReplicatedBlocks=0` ; rappeler la limite : avec 3 DNs et RF=3, la perte d'un DN laisse 2 copies lisibles mais ne restaure pas RF=3 sans 4ᵉ DN. Ne pas réutiliser des fichiers RF=1/RF=2 sans `setrep` explicite.
5. Si C n'est pas approuvé ou si la marge est insuffisante, **s'arrêter à B** et le documenter ; ne pas dégrader les limites ou activer le swap pour « faire tenir » C.

### Ligne rouge du plan
- Aucun démarrage/arrêt/modification des conteneurs TLC sans autorisation explicite ; aucun volume TLC monté ou supprimé ; aucun `down -v`, `rm`, `volume rm`.
- Aucun formatage HDFS ; `lab_namenode` conservé ; `ALLOW_NAMENODE_FORMAT` jamais positionné à `1`.
- Aucune donnée TLC dans les expériences, aucun benchmark TLC, aucun traitement des 48,7 M de lignes.
- Aucun commit/push sans instruction explicite ; aucun changement de configuration hors validation humaine.

---

## 6. Risques et points à surveiller

| Risque | Probabilité / impact | Mitigation proposée |
|---|---|---|
| **OOM au démarrage avec swap désactivé** (maître : 2 JVM de 512m dans 1,5 GiB ; worker : DN+NM+YARN 1024 Mo dans 2 GiB) | Moyenne / Élevé | Surveiller `docker stats`, OOM cgroup et logs ; si OOM à froid sans charge, réduire les heaps ou réviser la limite avec mesure, pas réactiver zram silencieusement |
| **Charge bureau fluctuante** (8,0–8,4 GiB utilisés, variation ~0,4 GiB en 7 min) | Élevée / Moyen | Préflight immédiat avant chaque démarrage ; seuils §4.4 ; fermer des applications (action utilisateur) ; ne pas se fier aux snapshots passés |
| **CPU hôte saturé** (load ~2–3 sur 4 threads, PSI E/S élevée) | Moyenne / Moyen | `cpus` maître 1,0 ; A_lab d'abord ; C seulement avec charge réduite ; consigner charge/PSI à chaque run ; pas d'extrapolation de performance |
| **Faux échec du healthcheck par budget de sonde / lenteur JVM** (~122 s observé sous 0,5 CPU) | Élevée / Moyen | Séparer L1/L2/L3 ; 2 `curl --max-time 3` ; `start_period` 150s maître / 60s worker ; logs + `docker inspect` |
| **Interblocage maître↔worker si `FSState=Operational` exige un DataNode** | Moyenne / Élevé | Retirer `FSState=Operational` de la porte `depends_on` ; le vérifier en L3 après démarrage ; ne le remettre dans Compose qu'après preuve avec 0 DataNode |
| **Kills `pmem` des containers YARN** (AM : 64 MiB d'overhead ; map/reduce : 96 MiB) | Moyenne / Moyen | Valider par le premier job ; lire logs NM ; ajuster `-Xmx`/tailles de container si nécessaire, garder `pmem-check=true` |
| **Réplication implicite erronée** (défaut 2 en A_lab/C) | Moyenne / Moyen | Protocole RF explicite à chaque écriture + contrôles `%r` et `fsck` ; invalider l'expérience en cas d'écart ; ne pas réutiliser les fichiers entre topologies sans `setrep` |
| **Sursouscription vCore/logique** (`DefaultResourceCalculator` ignore les vCores ; 3 containers possibles sur 2 vCores) | Moyenne / Faible-Moyen | Régulation par `cpus: 1.0` ; vérifier placement/concurrence via compteurs et REST YARN ; décider plus tard d'un `DominantResourceCalculator` si besoin de reproductibilité |
| **Reconstruction/création de conteneurs par Compose** | Faible / Moyen | Comprendre que `docker compose up -d` après modification recrée les conteneurs mais **conserve les volumes nommés** ; vérifier `lab_namenode`/`VERSION` avant/après ; jamais `down -v` |
| **Saturation mémoire par C** | Élevée avec charge actuelle / Élevé | C NO-GO aujourd'hui ; décision séparée après B et préflight ; C économe non configurée |
| **Perte d'intégrité TLC non détectée** (conteneurs arrêtés) | Faible / Élevé | Ne toucher ni volumes ni configs TLC ; à la première reprise autorisée, vérifier l'état TLC (sans le modifier) avant/après ; ne jamais redémarrer sans autorisation |
| **Dérive documentation / baseline** (`HEAD` = `4de2188` au lieu de `f812ad8`) | Certaine / Faible | Accepter formellement `4de2188` comme baseline effectif ; consigner l'écart dans le journal `docs/10` ; pas de reset |

---

## 7. Autorisations nécessaires avant reprise

Aucune autorisation n'est présumée acquise. Sont nécessaires, explicitement :

1. **Baseline** : accepter `4de2188` (parent `f812ad8` + rapport 006-A) comme baseline effectif, ou choisir une autre action.
2. **Modifications de configuration du labo** (§3.6, uniquement `docker-compose.lab-multinode.yml`, aucun rebuild d'image) :
   - CPU maître `0.5` → `1.0` ;
   - healthcheck L2 (2 `curl --max-time 3`, sans `FSState=Operational` dans la porte), `start_period` 150s maître / 60s worker ;
   - `memswap_limit` = `mem_limit` (aucun swap) ;
   - protocole RF explicite (1 A_lab / 2 B / 3 C) et conservation des valeurs YARN + justification de `maximum-am-resource-percent=0.5`.
3. **Artefacts existants** : conserver `lab_namenode` et les 6 volumes `lab_*` sans suppression ni formatage ; confirmer qu'aucun nettoyage n'est demandé.
4. **Stack TLC** : confirmer qu'elle reste arrêtée pendant les campagnes ; toute remise en marche ultérieure exige une autorisation explicite et un nouveau préflight mémoire.
5. **Exécution Mission 006** : autoriser le démarrage contrôlé de **A_lab uniquement** (maître + worker1) après application des changements approuvés et préflight mémoire conforme ; **B fera l'objet d'une validation au jalon A_lab** (et d'une nouvelle vérification mémoire), **C d'une décision séparée** après B.
6. **Action utilisateur sur la charge bureau** : pour B, libérer idéalement ≥ 0,5 GiB (fermeture d'applications) ou accepter explicitement la marge actuelle de 1,97 GiB ; pour C, libérer ≈ 1–2 GiB selon le seuil visé, en plus d'une décision sur C économe.
7. **Aucun commit ni push** n'est effectué dans Mission 006-B ; toute publication ultérieure du rapport ou des modifications devra être explicitement demandée.

---

## 8. Conclusion et livrables

- **Livrables produits** : ce rapport `docs/reviews/mission006b-preflight-and-stabilization.md` et une ligne factuelle ajoutée au journal `docs/10-open-decisions-and-risks.md` (aucune décision D-01 à D-16 modifiée, D-04 reste ouverte).
- **Aucune modification appliquée** : `docker-compose.lab-multinode.yml`, `docker/hadoop-multinode/` et les fichiers de configuration n'ont pas été modifiés ; aucun conteneur démarré ou arrêté ; aucun formatage HDFS ; aucun volume/réseau supprimé ; aucun benchmark ; aucun commit/push.
- **Prochaine action proposée** : après validation des autorisations §7 et des changements §3.6, exécuter le préflight immédiat puis l'étape 1–3 (A_lab) du plan §5, avec preuves dans `reports/evidence/mission006-lab-validation.txt` et bilan avant toute décision B.
