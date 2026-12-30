> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 006 — Jalon A_lab (maître + worker1) — Rapport de validation

- **Statut** : **jalon A_lab validé fonctionnellement** (HDFS, YARN, WordCount, persistance), avec **un défaut de healthcheck worker1** découvert et documenté, non bloquant pour les fonctions mais à corriger avant toute extension.
- **Fenêtre d'exécution** : 2026-12-28 23:46:56 UTC → 2026-12-29 00:15:26 UTC.
- **Autorisation** : démarrage contrôlé de **A_lab uniquement**, quatre corrections dans `docker-compose.lab-multinode.yml`, aucun rebuild d'image, conservation des volumes `lab_*` et de `lab_namenode` sans formatage, YARN inchangé, RF=1 pour A_lab, TLC maintenu arrêté.
- **État final** : A_lab **arrêté proprement** (`docker compose ... stop`, sans suppression), TLC arrêtés, aucun benchmark, aucun démarrage de B ou C, aucun commit/push.
- **Preuves** : [`reports/evidence/mission006-lab-validation.txt`](../../reports/evidence/mission006-lab-validation.txt).
- **Références** : [`mission006b-preflight-and-stabilization.md`](mission006b-preflight-and-stabilization.md), [`mission006a-environment-provenance-audit.md`](mission006a-environment-provenance-audit.md), [`mission005-multinode-hadoop-study.md`](mission005-multinode-hadoop-study.md).

---

## 1. Résumé pour revue

1. **Baseline et périmètre respectés** : le baseline approuvé `4de2188` a été vérifié ; le checkout de reprise `eea65a4` ne contient que les livrables 006-B en plus de `4de2188` et les fichiers labo sont identiques. Aucun reset.
2. **Quatre corrections appliquées** dans `docker-compose.lab-multinode.yml` uniquement : CPU maître `0.5 → 1.0`, healthcheck maître L2 (`2 × curl --max-time 3`, `start_period: 150s`, `FSState=Operational` sorti de la porte Compose), `memswap_limit = mem_limit`, healthchecks workers `--max-time 3` / `start_period: 60s` ; YARN inchangé, image `b8fa4d56c2f1` non reconstruite.
3. **A_lab démarre et fonctionne** : maître `healthy` en ~81 s ; 1 DataNode live, 1 NodeManager `RUNNING`, safe mode OFF, `FSState=Operational`. Le worker1 est fonctionnel mais Docker le marque `unhealthy` à cause d'une **regex de healthcheck incorrecte** (champ `ActorState` échappé dans `BPServiceActorInfo`).
4. **HDFS validé** : fichier synthétique 3 MiB écrit et lu en **RF=1**, SHA-256 identique, 3 blocs de 1 MiB, `fsck` HEALTHY, ports limités au loopback.
5. **WordCount validé** : `application_1798501746338_0001` / `job_1798501746338_0001` **SUCCEEDED**, 3 splits / 3 maps / 1 reduce, sortie exacte sur 12 groupes, aucun kill `pmem`, aucun OOM. Le compteur `Killed map tasks=1` est une tentative spéculative tuée avant allocation de conteneur, pas un échec.
6. **RF=1 corrigé** : le job a d'abord produit une sortie en RF=2 (défaut partagé ; le jar T019a n'utilise pas `ToolRunner`). `setrep` explicite sur la sortie et les métadonnées YARN internes ; `fsck /` final : HEALTHY, **0 bloc sous-répliqué**.
7. **Persistance validée** : arrêt/redémarrage sans suppression ; `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` et `namespaceID=1497113036` inchangés, fichier d'entrée et sortie WordCount intacts, `fsck` HEALTHY.
8. **Seuils de sécurité non franchis** : `MemAvailable` minimum observé **5.58 GiB** (seuil 1 GiB), aucun OOM, pression mémoire `full avg10` max **0.55** pendant le job ; swap zram 1.00 → 1.08 GiB.
9. **A_lab arrêté** à 00:15:25Z ; volumes `lab_*` intacts ; TLC intacts et arrêtés. **Aucune extension B/C n'est engagée.**

---

## 2. Baseline et modifications appliquées

### 2.1 Baseline Git

```text
HEAD à la reprise : eea65a4c49273605811c02405142dbbd838d5975
git diff --stat 4de2188..HEAD :
  docs/10-open-decisions-and-risks.md                |   3 +-
  docs/reviews/mission006b-preflight-and-stabilization.md | 456 +++++++++
git diff 4de2188..HEAD -- docker-compose.lab-multinode.yml docker/hadoop-multinode : identique
```

`eea65a4` = `4de2188` + livrables 006-B uniquement, ajoutés par un acteur externe à 23:45:23Z. Aucun reset n'a été effectué ; les fichiers de configuration du labo étaient identiques au baseline approuvé avant application des quatre corrections.

### 2.2 Quatre corrections appliquées (uniquement `docker-compose.lab-multinode.yml`)

| # | Correction | Vérification |
|---|---|---|
| 1 | Maître `cpus: 0.5 → 1.0` | `NanoCpus=1000000000` inspecté sur master et worker1 |
| 2 | Healthcheck maître L2 : `State=active` + RM `STARTED`, 2 `curl --max-time 3`, `start_period: 150s` ; `FSState=Operational` retiré de la porte Compose | `start_period` suffisant (maître sain en ~81 s), 2 curls ⇒ pire cas 6 s < timeout 10 s |
| 3 | `memswap_limit = mem_limit` (master 1536m, workers 2048m) | `docker inspect` : master `Memory=1610612736 / MemorySwap=1610612736` ; worker1 `2147483648 / 2147483648` |
| 4 | Healthchecks workers `--max-time 3`, `start_period: 60s` ; RF=1 explicite pour A_lab | `NanoCpus`/health params appliqués ; RF=1 vérifié sur les fichiers HDFS (voir §6) |

- **Aucun rebuild d'image** : `nyc-mobility-hadoop-lab:3.5.0`, ID `b8fa4d56c2f1`, 2.18 GB, créée le 2026-12-28 23:22:17Z.
- **YARN inchangé** : `yarn-site.xml`, `mapred-site.xml`, `capacity-scheduler.xml` non modifiés.
- **TLC non modifié** : `docker-compose.dev.yml` identique à HEAD ; conteneurs TLC restés `Exited (0)` ; volumes TLC non montés/supprimés.
- **Volumes labo conservés** : `docker compose up -d` a recréé master et worker1 avec la nouvelle configuration Compose en conservant les volumes nommés `lab_*`.

---

## 3. Préflight avant démarrage (23:47:41Z)

| Indicateur | Valeur observée | Seuil / commentaire |
|---|---|---|
| `clusterID` avant démarrage | `CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` | Conforme ; `VERSION` du 2026-12-28 23:22:49Z |
| `MemAvailable` | 8 036 089 856 o ≈ **7.48 GiB** | Marge pire cas A_lab (3.5 GiB de limites) ≈ **3.98 GiB** |
| Swap `/dev/zram0` | ≈ 1.00 GiB utilisé | Pas de hausse anormale |
| Pression mémoire | `some/full` à 0.00 | Conforme |
| Charge CPU | load 2.79 / 2.58 / 2.71 sur 4 threads | Hôte chargé mais sous le seuil indicatif |
| Conteneurs | master `Exited (0)`, worker1 `Created`, TLC arrêtés | Aucun conteneur en marche, aucun port labo en écoute |

---

## 4. Démarrage, santé et surveillance

### 4.1 Chronologie

| Événement | Horodatage UTC | Durée / commentaire |
|---|---|---|
| `docker compose up -d` (profil par défaut) | 23:47:46Z | master + worker1 uniquement |
| Master démarré | 23:47:47.316Z | — |
| Master `healthy` observé | 23:49:08Z | **~81 s** (vs ~122 s observé à 0.5 CPU lors de l'essai 006-A/006) |
| Worker1 démarré (après master sain) | 23:49:08.173Z | `depends_on: service_healthy` respecté |
| Worker1 `unhealthy` (Docker) | 23:52:04Z | Faux négatif du healthcheck, voir §4.2 |
| Levée du test | 00:10:12Z | WordCount et validations terminés |

### 4.2 Défaut identifié : healthcheck worker1/2/3

Le healthcheck worker échoue systématiquement (`exit=1`) alors que DataNode et NodeManager fonctionnent :

- La sonde cherche `"ActorState":"RUNNING"` au premier niveau du JSON `DataNodeInfo`.
- En Hadoop 3.5.0, `ActorState` est **à l'intérieur d'une chaîne JSON échappée** `BPServiceActorInfo` :
  `"BPServiceActorInfo" : "[{\"maxDataLength\":\"134217728\",\"LastHeartbeat\":\"2\",\"ActorState\":\"RUNNING\",...}]"`.
- Vérifié dans worker1 : `grep` sur `ActorState` → rc=1 ; `grep` sur `"nodeHealthy":true` → rc=0 ; commande healthcheck exacte → rc=1.
- Conséquence : worker1 `healthy` jamais atteint, statut Docker `unhealthy` ; **aucun impact fonctionnel constaté** (DataNode enregistré/live, NodeManager `RUNNING`, jobs YARN exécutés avec succès).
- **Correction non appliquée** : elle n'était pas dans les quatre changements approuvés et nécessite une autorisation explicite. Piste testée sur la chaîne échappée : faire correspondre `\\\"ActorState\\\"...\\\"RUNNING\\\"` (par exemple `grep -Fq '\"ActorState\":\"RUNNING\"'` avec l'échappement YAML adéquat), rc=0.

### 4.3 Surveillance pendant le démarrage

- 36 échantillons (23:47:56Z → 23:53:57Z) : `MemAvailable` **7.37 → min 6.60 GiB** ; swap 1.00 → 1.03 GiB ; pression mémoire `full avg10` max **0.18** ; load1 max **4.31** ; aucun OOM ; aucun arrêt de sécurité.
- Consommation après démarrage : master ≈ 547 MiB / 1.5 GiB ; worker1 ≈ 451 MiB / 2 GiB.

---

## 5. Validation HDFS

- Fichier synthétique `/lab/a_lab/input/synthetic_3mib.txt` : **3 145 728 octets** (3 MiB), SHA-256 `90990413f95d3fce1ed681fb2da17a5ef5c2a46e9bb875212d984934324c6009`.
- Écriture explicite : `hdfs dfs -D dfs.replication=1 -put ...` → **`stat %r = 1`**, `%b = 3145728`, `%o = 1048576`.
- `hdfs dfs -get` puis `sha256sum` et `hdfs dfs -cat | sha256sum` : **SHA-256 identique** à la source.
- `hdfs fsck /lab/a_lab/input/synthetic_3mib.txt -files -blocks -locations` : **HEALTHY**, 3 blocs de 1 MiB, 1 replica par bloc, 0 sous-répliqué, 0 manquant, 0 corrompu.
- `hdfs dfsadmin -report` : **1 DataNode live** (`worker1`, `172.19.0.3:9866`), 0 dead ; blocks ×3.
- Réseau : seuls les ports loopback `127.0.0.1:19870` et `18088` (master), `19864` et `18042` (worker1) sont en écoute.

---

## 6. Validation YARN et WordCount

### 6.1 Job

| Élément | Résultat |
|---|---|
| Commande | `hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount /lab/a_lab/input /lab/a_lab/output/wordcount` |
| Identifiants | `application_1798501746338_0001` / `job_1798501746338_0001` |
| Fenêtre | 23:58:58Z → 00:01:43Z (≈ 165 s), **rc=0**, **SUCCEEDED** |
| Splits / tâches | 3 splits, 3 maps lancés, 1 reduce lancé, 3 maps data-local, uber mode false |
| Compteurs | Map input records 46261 ; map output 462610 ; combine output 32 ; reduce groups 12 ; output records 12 ; bytes read 3 407 872 ; bytes written 140 |
| Sortie | 12 groupes exactement égaux à l'attendu (comparaison JSON = True) |
| Conteneurs | 1 AM + 3 maps + 1 reduce = 5 conteneurs, tous `EXITED_WITH_SUCCESS` dans le NM |
| Kills | Aucun kill `pmem` / OOM ; RM `finalStatus=SUCCEEDED`, diagnostics vide |

**Compteur `Killed map tasks=1`** : le 3e map original (`m_000002_0`, conteneur `000004`) a démarré lentement sous charge CPU hôte ; le spéculateur a créé `m_000002_1` à 00:01:05Z, **restée `UNASSIGNED` sans conteneur**, puis l'a tuée à 00:01:38Z quand `m_000002_0` a réussi. Ce n'est pas un échec de tâche ni une perte de données ; la sortie est complète et exacte. *(Pour des mesures comparatives ultérieures, envisager `mapreduce.map.speculative=false` ou une charge hôte plus basse si la reproductibilité l'exige ; aucune modification faite ici.)*

### 6.2 Ressources pendant le job

| Indicateur | Valeur observée |
|---|---|
| `MemAvailable` | 6.51 → **min 5.58 GiB** → 5.66 GiB (seuil 1 GiB très au-dessus) |
| Swap zram | 1.04 → 1.08 GiB |
| Pression mémoire `full avg10` | max **0.55** ; aucun OOM master/worker |
| Worker1 | pic **1.241 GiB / 2 GiB**, CPU max 104.68 % (limite cgroup 1.0) |
| Master | pic ~782 MiB / 1.5 GiB, CPU max 103.51 % (limite cgroup 1.0) |
| Charge hôte | load1 max **5.44** en fin de job ; PSI I/O `some avg60` ≈ 8.6 |
| Kills pmem | aucun (logs NM : transitions `EXITED_WITH_SUCCESS` pour les 5 conteneurs) |

---

## 7. Réplication RF=1 : écart initial et correction

- `hdfs-site.xml` conserve `dfs.replication=2` (défaut partagé, non modifié). Le jar WordCount n'utilise pas `ToolRunner` ; le log indique `Hadoop command-line option parsing not performed...`. La sortie du job a donc été écrite initialement en **RF=2** : `_SUCCESS` et `part-r-00000` à `%r=2`, avec **1 bloc sous-répliqué / 1 réplica manquant** (fsck `/lab/a_lab` : Under-replicated blocks=1, Missing replicas=1, status global HEALTHY car aucun bloc manquant/corrompu).
- Correction : les deux fichiers de sortie ont été passés explicitement à **RF=1** (`setrep`), vérifiés `%r=1` ; `fsck /lab/a_lab` : **0 sous-répliqué, 0 réplica manquant, HEALTHY**.
- Les 3 fichiers internes YARN (`jhist`, `summary`, `conf.xml` sous `/tmp/hadoop-yarn/staging/history/...`) étaient aussi en RF=2 et sous-répliqués ; passés explicitement à RF=1. `fsck /` final : **6 fichiers, 7 blocs, Under-replicated 0, Missing replicas 0, HEALTHY**.
- **Limite/documentation** : le défaut global reste 2. Chaque nouveau job MapReduce en A_lab recréera des métadonnées et une sortie en RF=2 tant qu'un mécanisme explicite n'est pas appliqué. Options avant les campagnes : (a) `setrep -w 1` après chaque job sur `/lab/...` et les métadonnées YARN ; (b) adapter le driver WordCount pour accepter les options génériques/configurer la réplication de sortie (hors périmètre, non fait) ; (c) en B le défaut 2 est conforme, en C il faudra forcer RF=3 sur les sorties et vérifier `fsck`.

---

## 8. Persistance

| Étape | Horodatage UTC | Résultat |
|---|---|---|
| Arrêt `docker compose ... stop` | 00:11:13Z → 00:11:23Z | rc=0 ; master et worker1 `Exited (0)`, OOM=false |
| Mémoire après arrêt | 00:11:24Z | `MemAvailable` ≈ **7.42 GiB** (~1.19 GiB libérés) |
| ClusterID après arrêt | — | **inchangé** (`CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`) |
| Volumes après arrêt | — | 6 volumes `lab_*` présents |
| Redémarrage `up -d` | 00:11:25Z → 00:12:53Z | rc=0 ; master healthy, worker1 démarré ; surveillance : `MemAvailable` min **7.11 GiB**, aucun OOM, PSI 0.00 |
| Contrôles post-redémarrage | 00:12:58Z | `clusterID` identique ; aucun message de formatage ; input SHA-256 identique ; sortie WordCount identique (12 groupes, match=True) ; `fsck /lab/a_lab` et `/` HEALTHY sans sous-réplication ; safe mode OFF ; 1 DataNode live ; 1 NM `RUNNING` ; `FSState=Operational` ; ports loopback uniquement |
| Arrêt final (suspension) | 00:15:20Z → 00:15:25Z | rc=0 ; master/worker1 `Exited (0)`, OOM=false ; `clusterID` inchangé ; volumes `lab_*` intacts ; `MemAvailable` ≈ 7.39 GiB |

**Note d'exécution** : lors des contrôles post-redémarrage, le `curl` vers `localhost:8042/ws/v1/node/info` a été lancé par erreur dans le conteneur **master** (aucun NodeManager sur master), d'où un `connection refused` sans signification de panne ; `yarn node -list` et `hdfs dfsadmin -report` ont confirmé worker1 `RUNNING` et DataNode live. Ce point est consigné dans les preuves.

---

## 9. Sécurité, intégrité et conformité

| Exigence | Vérification | Statut |
|---|---|---|
| `clusterID` vérifié avant démarrage | `CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` avant/après/à l'arrêt | ✅ |
| Aucun formatage NameNode | `VERSION` identique (`cTime=1798500169729`, date 2026-12-28 23:22:49Z) ; aucun message de format ; `ALLOW_NAMENODE_FORMAT` jamais utilisé | ✅ |
| `MemAvailable ≥ 1 GiB` | minimum observé **5.58 GiB** | ✅ |
| Aucun OOM / pression mémoire anormale | OOM false partout ; PSI `full avg10` max 0.55 | ✅ |
| Marge théorique d'extension ≥ 2 GiB | Non applicable à A_lab seule ; avec `MemAvailable` final ≈ 7.39 GiB, B (5.5 GiB de limites) aurait une marge ≈ **1.89 GiB < 2 GiB** → **ne pas étendre sans nouveau préflight et libération mémoire** | ⚠️ pour B |
| Volumes `lab_*` conservés | 6 volumes identiques avant/après, `lab_namenode` intact | ✅ |
| Aucun volume TLC touché | volumes `hadoop_*`, `mongo_data`, `redis_data` non touchés ; TLC `Exited (0)` | ✅ |
| TLC non redémarré | jamais démarré | ✅ |
| Aucun rebuild d'image | ID `b8fa4d56c2f1` inchangé | ✅ |
| B/C non démarrés | seuls master + worker1 créés/démarrés | ✅ |
| Aucun benchmark comparatif | uniquement validations fonctionnelles A_lab | ✅ |
| Aucun commit/push | modifications laissées dans l'arbre de travail | ✅ |

**Snapshot final après arrêt** : `MemAvailable` ≈ 7.39 GiB ; swap zram ≈ 1.08 GiB ; PSI mémoire 0.00 ; scénarios théoriques indicatifs : B ≈ 1.89 GiB (sous cible 2 GiB), C standard ≈ −0.11 GiB (NO-GO), C économe ≈ 0.64 GiB (NO-GO). Ces valeurs doivent être remesurées avant toute décision d'extension.

---

## 10. Écarts et points à trancher avant extension

1. **Healthcheck worker (obligatoire avant B)** : corriger la regex `ActorState` pour les workers 1/2/3 dans `docker-compose.lab-multinode.yml` (champ dans `BPServiceActorInfo` échappé). Correction testée sur échantillon (`rc=0`), mais **non appliquée sans autorisation** ; nécessite recréation des conteneurs (sans rebuild d'image, volumes conservés) et vérification du statut `healthy`.
2. **Réplication des sorties MapReduce** : décider de la procédure systématique (setrep explicite après job, ou modification du driver/config) pour A_lab et C ; le défaut 2 convient à B. À formaliser avant E1–E10 pour ne pas fausser les `fsck`.
3. **Charge hôte** : le job a subi un pic `load1=5.44` et une pression I/O notable ; prévoir un préflight et une charge plus basse avant B et les mesures comparatives. B nécessite une marge théorique ≥ 2 GiB (actuellement ~1.89 GiB au snapshot final) ; C reste NO-GO en l'état.
4. **Spéculation MapReduce** : le `Killed map tasks=1` est expliqué (tentative spéculative non allouée) ; si la reproductibilité des mesures E7/E9 l'exige, discuter de `mapreduce.map.speculative=false` (non modifié ici).
5. **Aucune extension** : B, C et le redémarrage TLC restent hors autorisation ; attendre la revue de ce jalon.

---

## 11. Livrables et prochaine étape

- **Fichiers produits/modifiés** :
  - `docker-compose.lab-multinode.yml` (quatre corrections approuvées, non commité) ;
  - `reports/evidence/mission006-lab-validation.txt` (preuves brutes consolidées) ;
  - `docs/reviews/mission006-alab-milestone-report.md` (ce rapport).
- **Décisions** : aucune décision D-01 à D-16 modifiée ; D-04 reste ouverte ; aucune donnée TLC utilisée.
- **Prochaine étape proposée** : revue de ce rapport, puis autorisation explicite (a) de corriger la regex du healthcheck worker et (b) d'un préflight frais pour B avec marge théorique ≥ 2 GiB. A_lab est laissé **arrêté** en attente de cette revue.
