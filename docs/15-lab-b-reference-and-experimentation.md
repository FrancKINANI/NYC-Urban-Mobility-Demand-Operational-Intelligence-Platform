# Lab B — référence d'environnement permanent et cadre d'expérimentation Hadoop

**Date :** 2026-12-29 (Mission 008-B ; mise à jour Mission 009)
**Statut :** **Lab B permanent validé** (master + 2 workers healthy, 2 DataNodes LIVE, 2 NodeManagers RUNNING, HDFS HEALTHY, persistance vérifiée après redémarrage contrôlé). Les volumes `lab_*` et l'identité du NameNode sont conservés ; aucun formatage, aucun `down -v`, aucune suppression de volume.
**Preuves :** [`reports/evidence/mission008b-lab-b-validation.txt`](../reports/evidence/mission008b-lab-b-validation.txt) · rapport : [`docs/reviews/mission008b-lab-b-permanent-dual-profile-report.md`](reviews/mission008b-lab-b-permanent-dual-profile-report.md)
**Documents liés :** [`10-open-decisions-and-risks.md`](10-open-decisions-and-risks.md) (D-02, D-04), [`12-docker-environment.md`](12-docker-environment.md), [`07-implementation-plan.md`](07-implementation-plan.md), [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md), ADR-003 et ADR-009.
**Portée :** cette référence décrit l'infrastructure et la méthode de comparaison ; elle ne modifie aucune règle métier D-05/D-06/D-14 ni le contenu des données TLC 2025 (stack de développement `docker-compose.dev.yml` inchangée). Le **profil A métier est prioritaire** ; le profil B expérimental est réservé aux expériences ciblées.

## 1. Rôle et portée

Le Lab B n'est plus un laboratoire temporaire jetable : c'est **l'environnement Hadoop canonique de travail** du projet (HDFS/YARN multi-conteneurs) et **l'environnement de comparaison** pour les configurations et ressources Hadoop. Il est distinct de la stack de développement mono-nœud (`docker-compose.dev.yml`, `nyc-mobility-hadoop`, RF=1), conservée pour les tests de service et l'écosystème MongoDB/Redis.

Deux profils cohabitent dans le même cluster, avec le même code et les mêmes daemons :

| Profil | Usage | Taille de bloc HDFS | Réplication | Corpus |
|---|---|---|---|---|
| **A — métier (défaut)** | Pipeline Yellow Taxi 2025, données réelles TLC, jobs Java MapReduce natifs Parquet | **128 MiB** (`dfs.blocksize=134217728`) | **RF=2** (2 DataNodes opérationnels, capacité suffisante) | Parquet TLC conservés sans conversion globale ; données/sorties versionnées par run |
| **B — expérimental (ciblé)** | Expériences Hadoop contrôlées : granularité des blocs/splits, allocation vCores, mémoire worker, réplication | **1 MiB** par surcharge explicite à la création du fichier (`-D dfs.blocksize=1048576`) | **RF=2** | Petits corpus synthétiques produisant plusieurs blocs ; jamais le défaut du pipeline TLC |

Le profil B n'est jamais un défaut de configuration : `hdfs-site.xml` fixe `dfs.blocksize=134217728` (profil A). La taille de 1 MiB s'applique uniquement fichier par fichier via `hdfs dfs -D dfs.blocksize=1048576 -put ...` lors d'une expérience documentée.

## 2. Topologie et ressources réellement observées

Topologie de référence B : **1 master + 2 workers**, réseau Docker `nyc-mob-lab-net`, projet Compose `docker-compose.lab-multinode.yml`, profil `b` (worker2 requiert le profil `b` ou `c` ; worker3 n'est jamais activé).

| Conteneur | Rôle | Limite mémoire | CPU | Ports loopback (hôte → conteneur) | Volumes montés |
|---|---|---|---|---|---|
| `nyc-mobility-lab-master` | NameNode + ResourceManager | 1536 MiB (`MemorySwap=Memory`) | 1,0 | `19870→9870` (NN UI), `18088→8088` (RM UI) | `lab_namenode`, `lab_logs_master` |
| `nyc-mobility-lab-worker1` | DataNode + NodeManager | 2048 MiB (`MemorySwap=Memory`) | 1,0 | `19864→9864` (DN UI), `18042→8042` (NM UI) | `lab_worker1_datanode`, `lab_worker1_yarn_local`, `lab_worker1_yarn_log`, `lab_logs_worker1` |
| `nyc-mobility-lab-worker2` | DataNode + NodeManager | 2048 MiB (`MemorySwap=Memory`) | 1,0 | `19865→9864`, `18043→8042` | `lab_worker2_datanode`, `lab_worker2_yarn_local`, `lab_worker2_yarn_log`, `lab_logs_worker2` |

- **Volumes `lab_*` : 10 au total**, tous conservés (y compris `lab_logs_*`). Ne jamais exécuter `docker compose down -v`, `docker volume rm`, ni reformater le NameNode. L'entrypoint refuse le formatage automatique ; en cas d'incohérence, diagnostiquer avant toute action.
- **Identité NameNode conservée** (2026-12-29, avant/après redémarrage) : `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `cTime=1798500169729`, `layoutVersion=-67`. `VERSION` inchangé (SHA-256 `ca206e07…` avant et après le redémarrage contrôlé).
- **YARN** : 1024 Mo et 2 vCores par NodeManager (2048 Mo / 4 vCores agrégés) ; AM 256 Mo (`-Xmx192m`), maps/reduces 384 Mo (`-Xmx288m`), 1 vCore par map/reduce.
- **Hôte partagé** : 4 vCPU, 15,5 GiB RAM, disque `/home` 121 GiB libres au préflight Mission 008-B. Les limites cumulées des 3 conteneurs Lab B sont 5,5 GiB ; la mémoire réellement disponible hôte est mesurée avant chaque démarrage selon le préflight Mission 007 (GO ≥ 7,5 GiB ; BORDERLINE 6,5–7,5 GiB : ne pas démarrer sans réévaluation ; NO-GO < 6,5 GiB). Au démarrage 008-B : `MemAvailable=9 572 148 kB` (~9,13 GiB, GO) ; avant le redémarrage contrôlé : `9 296 408 kB` (~8,87 GiB, GO). Pendant le job de 130 MiB, `MemAvailable` a fluctué entre ~6,7 et 7,8 GB en kB (~6,4–7,4 GiB, page cache compris) sans swap utilisé ni OOM ; à surveiller avant toute charge lourde.
- **Images** : `nyc-mobility-hadoop-lab:3.5.0`, reconstruite en Mission 008-B avec la configuration double profil (hash image et sha256 des XML dans les preuves). L'image de développement `nyc-mobility-hadoop:3.5.0` n'est pas modifiée.

## 3. Paramètres HDFS et MapReduce du double profil

Modifications contrôlées de la Mission 008-B (uniquement `docker/hadoop-multinode/conf/`) :

| Paramètre | Avant 008-B | Après 008-B | Portée |
|---|---|---|---|
| `dfs.blocksize` (`hdfs-site.xml`) | 1 048 576 (1 MiB) | **134 217 728 (128 MiB)** | Défaut à la création des nouveaux fichiers (profil A) ; n'affecte jamais les blocs déjà écrits |
| `dfs.replication` (`hdfs-site.xml`) | 2 | **2** (inchangé) | RF par défaut sur les 2 DataNodes |
| `mapreduce.input.fileinputformat.split.minsize` (`mapred-site.xml`) | 1 048 576 | **1 048 576** (inchangé) | Plancher de split aligné sur 1 MiB pour le profil B |
| `mapreduce.input.fileinputformat.split.maxsize` (`mapred-site.xml`) | 1 048 576 | **134 217 728 (128 MiB)** | Plafond de split aligné sur 128 MiB ; un fichier à blocs de 1 MiB garde des splits de 1 MiB |

Conséquences pratiques vérifiées :

- **Nouveau fichier par défaut** : blocs de 128 MiB, RF=2 (profil A). Test 130 MiB : 2 blocs de `134 217 728` et `2 097 139` octets, `Live_repl=2` sur worker1 et worker2, SHA-256 local = HDFS.
- **Fichier expérimental** : `hdfs dfs -D dfs.blocksize=1048576 -put <local> <hdfs>` crée des blocs de 1 MiB, RF=2. Test 4 MiB : 4 blocs de `1 048 576` octets, `Live_repl=2`, SHA-256 local = HDFS.
- **Fichiers existants** : un changement de `dfs.blocksize` ne convertit pas les fichiers déjà écrits. Les 12 fichiers/15 blocs historiques du Lab B (Mission 008, synthétiques 1 MiB, RF=2 après conversion explicite antérieure) restent en blocs de 1 MiB ; ils ne doivent pas être supprimés ni supposés convertis. Les nouveaux fichiers métier TLC devront être vérifiés via `hdfs fsck`/`hdfs dfs -stat` (bloc size, RF réel, blocs) avant toute conclusion.
- **Splits et slop Hadoop** : le nombre de splits découle de la taille de bloc ET de `SPLIT_SLOP=1.1` (Hadoop ne coupe pas une queue < ~10 % d'un split). Un fichier de 130 MiB avec blocs de 128 MiB a produit **1 split** dans le job WordCount (136 314 867 / 134 217 728 = 1,016 < 1,1) ; pour obtenir plusieurs maps en profil A, prendre un corpus > ~141 MiB ou plusieurs fichiers. En profil B (4 blocs de 1 MiB), 4 splits = 4 maps. Ne pas confondre taille de bloc, nombre de splits et nombre de reducers.
- **RF policy (D-04)** : RF=2 est retenu pour le Lab B car deux DataNodes sont opérationnels et la capacité est suffisante (≈241 GB restants). La stack de développement mono-nœud reste RF=1. RF=2 sur 2 conteneurs d'un **même hôte physique** répartit logiquement les répliques et permet de tester le comportement HDFS, mais **n'apporte pas de tolérance aux pannes physique** (disque/hôte/daemon Docker uniques) ; ce n'est pas un cluster HA.

## 4. Profil A — règles d'utilisation métier

- Source de vérité : Yellow Taxi 2025 uniquement (12 fichiers Parquet, 48 722 602 lignes, variante C), Taxi Zone Lookup ; aucune conversion texte globale (D-13).
- Jobs : Java MapReduce natif lisant directement Parquet (`ParquetInputFormat`, `parquet-hadoop`), orchestrés/préparés par lots en Python ; jamais 48,7 M de lignes en mémoire ; pas de logique qualité de production dans ce document.
- HDFS : `/data/nyc_mobility/...` est la référence des données ingérées (Mission 004 sur la stack dev) et **le pipeline 2025 complet y a été exécuté dans le Lab B (Mission 009, 2026-12-29)** : `raw/` (12 Parquet + lookup), `reference/`, `staging/`, `clean/`, `quarantine/`, `aggregates/yellow_2025_v001/run_20261229T1842Z_m009_c/` et `runs/`. Toute nouvelle donnée métier doit être versionnée par run (arborescence dédiée), avec vérification après écriture : `dfs.blocksize=134217728`, `dfs.replication=2`, `fsck` HEALTHY, SHA-256 source = HDFS.
- Un fichier créé avec une autre configuration (ex. 1 MiB issu des tests) n'est pas converti automatiquement par le changement de `dfs.blocksize` : examiner réellement blocs/RF avant, modifier seulement si nécessaire (`hdfs dfs -setrep` si RF insuffisant), documenter sans risque. Ne pas réécrire les données historiques de validation sans raison.
- Parquet TLC conservé tel quel ; les tests de validation synthétiques (130 MiB texte, 4 MiB texte, WordCount) sont des objets techniques distincts, non des agrégats métier.

## 5. Profil B — règles d'expérimentation ciblée

Le profil B sert uniquement à comparer des configurations Hadoop sur des **corpus synthétiques** qui produisent plusieurs blocs ; il n'est jamais le défaut du pipeline TLC.

Pour chaque expérience, consigner dans un rapport/evidence dédié :

1. **Question technique / hypothèse** testée (ex. granularité 1 MiB vs 128 MiB sur même corpus) ;
2. **Configuration initiale** exacte (image, hashes des XML, limites conteneurs, allocation YARN, `dfs.blocksize`, `dfs.replication`, split min/max) ;
3. **Variable modifiée** (une seule si possible) et comment elle est surchargée (ex. `-D dfs.blocksize=1048576` à la création du fichier ; ne pas modifier le défaut global pour une expérience ponctuelle) ;
4. **Données** : nom, taille exacte, SHA-256, nombre de blocs/répliques, répertoire HDFS versionné ;
5. **Job/commande** : jar hashé, paramètres, entrée/sortie, nombre de runs ;
6. **Ressources** : limites, `MemAvailable` avant/pendant/après, `docker stats`, PSI si disponible, swap, OOM ;
7. **Répétitions et variabilité** : au moins 2 exécutions si pertinentes ; consigner chaque run, ne pas moyenner sans dispersion ;
8. **Résultat fonctionnel** : sortie identique au calcul indépendant (comptages/sommes/checksum) ;
9. **Limites de validité** : hôte unique, conteneurs co-localisés, corpus synthétique, pas de scalabilité physique.

Exemple de schéma de création d'un fichier profil B :

```bash
docker exec -i nyc-mobility-lab-master \
  hdfs dfs -D dfs.blocksize=1048576 -put - /lab/<experience>/input/corpus.txt < corpus_local.txt
docker exec nyc-mobility-lab-master \
  hdfs dfs -stat "size=%b blocksize=%o replication=%r" /lab/<experience>/input/corpus.txt
```

## 6. Métriques comparatives et méthodologie (sans monitoring prématuré)

Aucune plateforme de monitoring n'est introduite à ce stade. Les métriques sont collectées au moment des runs avec les CLI/observations disponibles ; toute valeur non mesurée est écrite `not measured` ou `not available`, jamais inventée.

| Famille | À collecter | Comment / statut |
|---|---|---|
| Système | `MemAvailable` avant/pendant/après, pic mémoire conteneurs, CPU/durée CPU, PSI mémoire/CPU/IO si disponible, espace disque, I/O disque si mesurable, OOM éventuels | `/proc/meminfo`, `free -b`, `docker stats --no-stream`, `/proc/pressure/*`, `journalctl -k`, `docker inspect` (`OOMKilled`, `RestartCount`) ; I/O disque par conteneur : `not measured` par défaut (non isolé simplement) |
| HDFS | Nombre de blocs, blocksize, RF configuré et observé, DataNodes vivants, volume stocké, temps écriture/lecture, `fsck`, distribution des blocs (par DataNode) | `hdfs dfs -stat`, `hdfs fsck -files -blocks -locations`, `hdfs dfsadmin -report`, JMX NameNode ; temps lecture/écriture : à chronométrer si pertinent, sinon `not measured` |
| YARN / MapReduce | Durée totale, démarrage/planification, nombre réel de maps/reducers, durée des tâches, volumes lus/écrits, statut, erreurs/retries/tâches échouées, compteurs MapReduce | sortie `hadoop jar` + compteurs ; `yarn application -status` / REST RM si besoin ; distinguer tâches lancées, tuées (spéculatives) et échouées |
| Résultat applicatif | Résultat fonctionnel identique (diff/checksum), comptages/sommes réconciliés, débit lignes/s et MiB/s si compteurs disponibles, coût ressources | comparaison avec calcul indépendant ; débit calculé seulement si compteurs/mesures réels présents, sinon `not measured` |

**Méthodologie de comparaison :**

1. Définir une **baseline** reproductible (même corpus, même job, mêmes paramètres, mêmes limites de ressources).
2. Fixer corpus, job, ressources et configuration ; **ne modifier qu'une variable à la fois** (taille de bloc/split, mémoire par worker, 1 vs 2 workers si un profil A/B le permet, allocations vCores, réplication).
3. Faire des **répétitions raisonnables** dans des conditions notées ; rapporter médiane/min/max/dispersion dès que ≥ 3 runs ou à défaut les runs individuels.
4. Conserver sorties, commandes, compteurs et `reports/evidence/` de chaque run ; vérifier que le **résultat fonctionnel est identique** avant de comparer les performances.
5. Éviter tout benchmark sans question technique précise ; documenter les limites (hôte unique, conteneurs sur même CPU/RAM/disque/réseau physique, pas de mesure de scalabilité physique multi-machine).

**Exemples d'expériences futures (non exécutées en 008-B) :** 1 MiB vs 128 MiB sur corpus synthétique identique (observer blocs, splits, maps, temps, mémoire) ; mémoire par worker / allocation YARN ; 1 vs 2 workers (si un autre profil est étudié séparément) ; nombre de vCores ; impact de la réplication (RF=1 vs RF=2 sur le même corpus, en comprenant que RF=2 occupe 2 DataNodes logiques). Ne pas présenter ces comparaisons comme des mesures de scalabilité physique multi-machine.

## 7. Exploitation et vérifications rapides

```bash
# Démarrer / recréer sans supprimer les volumes (jamais de -v)
docker compose --profile b -f docker-compose.lab-multinode.yml up -d --no-build

# État et santé
docker compose --profile b -f docker-compose.lab-multinode.yml ps
docker inspect -f '{{.Name}} {{.State.Status}} {{.State.Health.Status}} oom={{.State.OOMKilled}}' \
  nyc-mobility-lab-master nyc-mobility-lab-worker1 nyc-mobility-lab-worker2

# Arrêt contrôlé (volumes conservés)
docker compose --profile b -f docker-compose.lab-multinode.yml stop

# Vérifications HDFS/YARN
docker exec nyc-mobility-lab-master hdfs dfsadmin -safemode get
docker exec nyc-mobility-lab-master hdfs fsck / | tail -30
docker exec nyc-mobility-lab-master hdfs dfsadmin -report | grep -E 'Live datanodes|Hostname:|DFS Used|DFS Remaining'
docker exec nyc-mobility-lab-master yarn node -list -states RUNNING
```

**Interdits :** `docker compose down -v`, `docker volume rm`, suppression/reformatage de `lab_namenode`, `ALLOW_NAMENODE_FORMAT=1` sur un volume existant, worker3/Lab C, benchmark complet du dataset TLC, monitoring complexe, modification du code métier sans mission dédiée. Préflight Mission 007 obligatoire avant tout redémarrage/charge lourde.

## 8. Limites matérielles et résiduelles

- **Hôte physique unique** (4 vCPU, 15,5 GiB RAM, un seul disque) : les 2 DataNodes/NodeManagers sont des conteneurs du même hôte. RF=2 et la distribution des blocs/tâches sont **logiques** ; aucune tolérance aux pannes physique, aucune scalabilité multi-machine réelle à démontrer ici.
- **NameNode unique, sans HA** ; ResourceManager unique ; pas de HistoryServer dédié ; `mapred job -history` indisponible (constat Mission 008).
- **Capacité YARN limitée** (2048 Mo / 4 vCores au total) ; le master porte NN+RM avec 1,5 GiB ; les expériences lourdes doivent rester séquentielles et mesurées.
- **Mémoire hôte** : le préflight est strict ; les mesures 008-B montrent une marge qui varie avec le cache disque et les processus hôtes (voir §2). Surveiller `MemAvailable`, le swap (zram resté à 0 pendant 008-B) et les OOM avant chaque run.
- **Profil A** : le pipeline TLC complet **a été exécuté sur le Lab B en Mission 009 (2026-12-29)** : préparation B de production (48 722 602 lus, 48 720 153 valides, 2 449 rejetés), Job A/Job B Java Parquet sur YARN (496,0 s et 342,4 s, 12 maps et 2 reduces par job), publication MongoDB ; voir `docs/reviews/mission009-production-pipeline-report.md`. Les validations 008-B restent les preuves du double profil sur corpus synthétiques 4 MiB/130 MiB.
- **Fichiers historiques** : les 12 fichiers/15 blocs 1 MiB de la Mission 008 sont conservés et restent en 1 MiB ; les nouveaux fichiers 008-B sont en 128 MiB (profil A) ou 1 MiB explicite (profil B). État final `fsck /` : 27 fichiers, 32 blocs, 100 % minimalement répliqués, moyenne 2.0, 0 bloc manquant/corrompu/sous-répliqué.
- **D-03/D-13 closes définitivement (Mission 010, 2026-12-30)** sur critères techniques ; aucune validation externe requise.

## 9. État final de la Mission 008-B

- 3 conteneurs `running healthy`, `OOMKilled=false`, `RestartCount=0` ; 2 DataNodes LIVE, 2 NodeManagers RUNNING ; NameNode actif, safemode OFF, `FSState=Operational`.
- Lab B laissé **démarré** comme environnement permanent (profil B complet) ; peut être arrêté par `compose stop` sans toucher aux volumes. 10 volumes `lab_*` conservés ; stack TLC et `olist-postgres` inchangés (`Exited (0)`).
- Aucune décision D-01..D-16 rouverte ; D-04 complétée par la politique RF et le double profil opérationnel ; **Mission 009 exécutée le 2026-12-29** (B de production, Job A/Job B, validation, publication MongoDB) ; **Missions 011–012** : API FastAPI, `explain("executionStats")` sur 9 requêtes API réelles, cache Redis applicatif/fallback et benchmark réel exécutés ; prochaine priorité : dashboard et prévision, pas de nouvelles expériences d'infrastructure non indispensables.
