# Mission 015 — Lot B (R-015b) — Audit de la restauration HDFS isolée

**Date :** 2027-01-02
**Objet :** démontrer une restauration réelle des volumes HDFS (métadonnées NameNode **et** blocs DataNodes) dans un environnement temporaire isolé, sans modifier le Lab B ni les volumes existants, et produire la procédure reproductible associée.
**Preuves :** `reports/evidence/mission015/hdfs-restore-inventory.json`, `reports/evidence/mission015/hdfs-restore-validation.json`, `reports/evidence/mission015/hdfs-restore-drill/` (artefacts bruts), archives et snapshots source dans `/home/julius/backups/nyc-mobility-mission015/` (hors dépôt Git).
**Procédure :** `docs/runbooks/hdfs-restore.md`.
**Scripts :** `scripts/hdfs_restore.sh` (vérification/restauration sécurisée vers volume neuf), `scripts/hdfs_restore_drill_mission015.sh` (orchestration complète du drill isolé).

## 1. État initial et périmètre

L'audit initial (`docs/reviews/mission015-initial-audit.md` §3) a constaté :

- Lab B actif et sain (`nyc-mobility-lab-master`, `nyc-mobility-lab-worker1`, `nyc-mobility-lab-worker2`), 2 DataNodes LIVE, `hdfs fsck /` `HEALTHY` ;
- 3 répertoires racine HDFS (`/data`, `/lab`, `/tmp`), **99 fichiers, 129 répertoires, 112 blocs validés, 5 433 221 928 octets**, facteur de réplication 2, 0 bloc manquant/corrompu/sous-répliqué ;
- identité NameNode : `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` ;
- **aucune sauvegarde HDFS préexistante localisée** avant la mission (ni archive `tar` NameNode/DataNode, ni script de restauration HDFS) ;
- 33 volumes Docker préexistants inventoriés dans `volumes_before.txt` ; aucun volume `lab_*`, `hadoop_*`, `mongo_data`, `redis_data` ne doit être supprimé, modifié ou monté en écriture.

Contraintes respectées pendant tout le lot : **Lab B jamais arrêté ni recréé**, aucun volume source monté en écriture, aucun formatage de NameNode (`ALLOW_NAMENODE_FORMAT` absent), aucune suppression de ressource non identifiée, archives conservées hors dépôt Git.

## 2. Sauvegardes réalisées (inventaire et intégrité)

Sauvegardes créées le 2027-01-01 dans `/home/julius/backups/nyc-mobility-mission015/` (hors dépôt Git), par conteneur temporaire `ubuntu:24.04` avec chaque volume source monté **`/src:ro`** (`tar -C /src -czf … .`). Lab B laissé actif (interdiction d'arrêt) ; aucun job applicatif n'écrivait pendant la copie.

| Volume source | Archive | Taille | Entrées tar | SHA-256 | Durée |
|---|---|---:|---:|---|---:|
| `lab_namenode` | `lab_namenode_STAMP=20270101T234831Z.tgz` | 64 329 o | 20 | `c6928e0a9d85347d3e1c1de7b9a75328caf4eaf273bfb5112db84f1a0d3a0469` | 3 s |
| `lab_worker1_datanode` | `lab_worker1_datanode_STAMP=20270101T234831Z.tgz` | 3 340 873 523 o | 238 | `9e895650c8b80294ca914fb5ac29f1a6e8d00131009db0981c491e7fe6831700` | 148 s (extraction ; copie 286 s) |
| `lab_worker2_datanode` | `lab_worker2_datanode_STAMP=20270101T234831Z.tgz` | 3 340 871 530 o | 238 | `93cd24ac661f75eb0e016ceb2ec0911e36e846264c49a92a203bafa23edee855` | 135 s (extraction ; copie 220 s) |

Empreintes consignées dans `backup_hashes.txt` ; snapshots source conservés : `source_{namenode,worker1_datanode,worker2_datanode}_VERSION.txt`, `source_fsck.txt`, `source_hdfs_ls_R.txt` (227 entrées), `source_file_checksums.sha256`, `source_hdfs_checksum.txt`, `lab_containers_before.txt`, `volumes_before.txt`. Détail complet et empreintes des snapshots : `hdfs-restore-inventory.json`.

Fichiers témoins suivis (lecture HDFS + SHA-256) :

- `/lab/a_lab/output/wordcount/part-r-00000` (140 o) ;
- `/data/nyc_mobility/quarantine/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.quarantine.parquet` (277 874 o) ;
- `/data/nyc_mobility/apps/nyc-mobility-analytics-mapreduce.jar` (15 660 583 o) ;
- `/data/nyc_mobility/aggregates/yellow_2025_v001/run_20261229T1842Z_m009_c/job_a/demand_hourly_zone/part-r-00000` (130 975 497 o).

**Limite de cohérence assumée :** les 3 archives ont été prises séquentiellement sur un cluster actif, sans snapshot atomique multi-volumes. L'identité observée après restauration (VERSION, listing, `fsck`, SHA-256 et checksums HDFS identiques) valide la cohérence de cet état pour les données présentes au moment de la copie ; toute écriture postérieure au 2027-01-01T23:48:31Z ne serait pas restaurée.

## 3. Environnement de restauration isolé et garde-fous

- **Volumes cibles neufs** préfixés `mission015_restore_` : `mission015_restore_namenode`, `mission015_restore_worker1_datanode`, `mission015_restore_worker2_datanode`.
- **Réseau dédié** `mission015_restore_net` créé en `--internal`, **aucun port publié** (`PortBindings={}`), aucun rattachement au réseau Lab B `nyc-mob-lab-net`.
- **Conteneurs isolés** `mission015-restore-master` / `worker1` / `worker2` depuis l'image locale `nyc-mobility-hadoop-lab:3.5.0` (Hadoop 3.5.0, image ID `sha256:afe1e5f64f15cefc9f85886a04377c49c1b13e5c28c450855a16b6d052b5726f`), limites `1536m`/`1.0` CPU, rôles `LAB_ROLE=master|worker`, volumes `mission015_restore_*` montés uniquement sur `/home/ubuntu/.data/hadoop/{namenode,datanode}`, **jamais** de volume `lab_*`/`hadoop_*`/`mongo_data`/`redis_data`, `ALLOW_NAMENODE_FORMAT` absent.
- **Garde-fous du script de restauration** (`scripts/hdfs_restore.sh`) : vérification gzip + structure (`current/VERSION` requis, type d'archive cohérent), cible neuve obligatoire avec préfixe `mission015_restore_` ou `restore_test_`, refus d'écraser un volume existant, montage source uniquement en lecture pour la vérification/archivage, suppression du volume cible créé si l'extraction échoue.
- **Nettoyage** : le drill supprime uniquement les conteneurs, le réseau et les volumes `mission015_restore_*` qu'il a créés (trap `EXIT` + vérification finale) ; il ne touche jamais aux volumes préexistants ni aux archives.

### 3.1 Configuration Hadoop vérifiée (image `nyc-mobility-hadoop-lab:3.5.0`)

Hadoop `3.5.0` (`hdfs version` : commit `dbcc7cd797100e6b32cd84f85b53a5193a5f9af0`, JDK 17). Configuration (empreintes dans `hdfs-restore-inventory.json`) : `fs.defaultFS=hdfs://master:9000`, `dfs.namenode.name.dir=file:///home/ubuntu/.data/hadoop/namenode`, `dfs.datanode.data.dir=file:///home/ubuntu/.data/hadoop/datanode`, `dfs.replication=2`, `dfs.blocksize=134217728`, NameNode/DataNode/RM écoutant sur `0.0.0.0` dans le réseau interne (aucun port publié). Entrypoint : refuse de formater un NameNode sans `VERSION` si `ALLOW_NAMENODE_FORMAT!=1` ; le drill ne définit jamais cette variable.

### 3.2 Tests négatifs des garde-fous (exécutés dans le drill)

| Cas | Résultat attendu | Résultat observé |
|---|---|---|
| Archive NameNode incomplète (sans `current/VERSION`) | refus `rc=1` | refus, message explicite `current/VERSION absent` |
| gzip corrompu/tronqué | refus `rc=1` | refus, message explicite |
| Cible interdite `forbidden_target` | refus `rc=1` | refus préfixe requis |
| Cible existante `mission015_restore_guard_test` | refus `rc=1` | refus d'écrasement |
| Archive incomplète → cible autorisée | refus + aucun volume résiduel | refus, volume `mission015_restore_should_not_exist` absent |

Sorties brutes : `reports/evidence/mission015/hdfs-restore-drill/negative_tests.txt` (`5` refus `rc=1`, aucun volume résiduel).

## 4. Exécution réelle du drill (2027-01-02)

### 4.1 Déroulement et résultat

Commande : `scripts/hdfs_restore_drill_mission015.sh --backup-dir /home/julius/backups/nyc-mobility-mission015` (extraction complète depuis les 3 archives, sans réutilisation de volumes). Sortie : **`DRILL_RESULT=PASS`**, **21/21 contrôles PASS, 0 FAIL** (`checks.tsv`, `drill.log`).

| Étape | Résultat | Détail |
|---|---|---|
| Intégrité archives | PASS | `archive_sha256_check.txt` : 3/3 `OK` contre `backup_hashes.txt` (SHA-256 identiques, tailles/entrées conformes) |
| Restauration NameNode | PASS | `lab_namenode_STAMP=20270101T234831Z.tgz` → volume neuf `mission015_restore_namenode` |
| Restauration worker1 | PASS | `lab_worker1_datanode_STAMP=20270101T234831Z.tgz` → volume neuf `mission015_restore_worker1_datanode` |
| Restauration worker2 | PASS | `lab_worker2_datanode_STAMP=20270101T234831Z.tgz` → volume neuf `mission015_restore_worker2_datanode` |
| Réseau isolé | PASS | `mission015_restore_net` `--internal`, `HostConfig.PortBindings={}`, `PublishAllPorts=false` (4 ports `EXPOSE` de l'image restent internes, aucun `-p`) |
| Démarrage | PASS | NameNode actif (JMX `state=active`), 2 DataNodes `LIVE` (`worker1`, `worker2`), `Safe mode is OFF` |
| Identité volumes | PASS | Champs `VERSION` identiques à la source (hors commentaire `#<date>` réécrit par Hadoop au démarrage) : NameNode `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` ; DataNodes `datanodeUuid`/`storageID`/`blockpoolID` identiques |
| Cohérence HDFS | PASS | `hdfs fsck /` : `HEALTHY`, 129 répertoires, **99 fichiers**, **112 blocs validés**, **5 433 221 928 B**, RF 2, **0 bloc manquant/corrompu/sous-répliqué**, 0 réplique manquante ; 2 DataNodes LIVE |
| Listing HDFS | PASS | `hdfs dfs -ls -R /` restauré **identique au caractère près** à `source_hdfs_ls_R.txt` (227 entrées, diff vide ; SHA-256 comparés dans le JSON de validation) |
| Lectures effectives | PASS | 4 fichiers témoins relus par `hdfs dfs -cat | sha256sum`, **SHA-256 identiques** à `source_file_checksums.sha256` ; lectures de 140 o, 277 874 o, 15 660 583 o et 130 975 497 o |
| Checksums HDFS | PASS | 4 checksums `MD5-of-0MD5-of-512CRC32C` identiques à `source_hdfs_checksum.txt` |
| Isolation | PASS | 3 conteneurs sur `mission015_restore_net` seulement, volumes `mission015_restore_*` seuls montés, aucun port publié, `ALLOW_NAMENODE_FORMAT` absent des 3 conteneurs, `aucun formatage détecté` dans les logs |
| Garde-fous archives/cibles | PASS | 5/5 refus `rc=1` (archive incomplète, gzip corrompu, cible interdite, cible existante, absence de volume résiduel après échec) |
| Source intacte | PASS | Conteneurs Lab B : IDs, `StartedAt` et santé `healthy` identiques à `lab_containers_before.txt` ; 3 `VERSION` source identiques aux snapshots ; listing HDFS source identique (lecture seule) ; 33 volumes préexistants toujours présents |
| Nettoyage | PASS | Conteneurs `mission015-restore-*`, réseau `mission015_restore_net` et 3 volumes `mission015_restore_*` supprimés ; aucun volume/conteneur/réseau `mission015_*` résiduel ; archives et snapshots source conservés |

Durées observées (tentative finale) : restauration NameNode ~2 s, worker1 ~149 s, worker2 ~159 s ; démarrage NameNode ~67 s ; DataNodes enregistrés ~31 s ; sortie du safe mode ~63 s ; vérifications `fsck`/listing/lectures/checksums ~164 s ; total ≈ 10,9 min.

### 4.2 Historique des tentatives (traçabilité honnête, sans masquage)

Le script de drill a été corrigé deux fois après des **échecs de contrôle imputables au harnais de test, pas à la restauration** ; les preuves brutes des tentatives sont conservées :

| Tentative | Répertoire de preuves | Résultat | Contrôles en échec | Cause (harnais) |
|---|---|---|---|---|
| 1 (réutilisation des volumes déjà restaurés) | `reports/evidence/mission015/hdfs-restore-drill-attempt1/` | `FAIL` (15/19 PASS) | `namenode_VERSION_identiques`, `worker1_datanode_VERSION_identiques`, `worker2_datanode_VERSION_identiques`, `isolation` | Comparaison `VERSION` ligne à ligne incluant le commentaire d'en-tête `#<date>` réécrit au démarrage par Hadoop (champs d'identité identiques) ; `ports_count=4` confondait ports `EXPOSE` internes et ports publiés (`PortBindings={}`) |
| 2 (extraction complète) | `reports/evidence/mission015/hdfs-restore-drill-attempt2/` | `FAIL` (20/21 PASS) | `isolation` | Motif `grep 'formatage détecté'` matchait la ligne `aucun formatage détecté` ; les 3 `VERSION` étaient déjà PASS |
| 3 (extraction complète, script corrigé) | `reports/evidence/mission015/hdfs-restore-drill/` | **`PASS` (21/21)** | aucun | — |

Dans les tentatives 1 et 2, toutes les vérifications de données et d'intégrité de la source étaient déjà PASS (`fsck`, listing 227 entrées, SHA-256 des 4 lectures, checksums HDFS, sortie `invalid_archive_guards`, source intacte, nettoyage). Corrections apportées au script (SHA-256 final `25c10ee46fd730efcdcd5607482681db5f05b64ee116cd38c0eb905bc25a09ab`) : comparaison `VERSION` hors commentaire `#`, contrôle des ports publiés via `HostConfig.PortBindings`/`PublishAllPorts`, motif de formatage ancré sur `formatage détecté (anormal)`. Le runbook et le JSON de validation documentent ces contrôles corrigés.

### 4.3 Configuration et reproductibilité

- Empreintes des scripts : `scripts/hdfs_restore.sh` `c272e7e8d966b23f1579249b7b66a017000dfcdc0ba12a5d92fba537b5452537` ; `scripts/hdfs_restore_drill_mission015.sh` `25c10ee46fd730efcdcd5607482681db5f05b64ee116cd38c0eb905bc25a09ab`.
- Image : `nyc-mobility-hadoop-lab:3.5.0` ID `sha256:afe1e5f64f15cefc9f85886a04377c49c1b13e5c28c450855a16b6d052b5726f` ; Hadoop 3.5.0 ; configs hashées dans `hdfs-restore-inventory.json`.
- Artefacts : 22 fichiers dans `reports/evidence/mission015/hdfs-restore-drill/` (dont `checks.tsv`, `drill.log`, `master.log`, `worker*.log`, `restored_dfsadmin_report.txt`, `restored_fsck.txt`, `restored_hdfs_ls_R.txt`, `restored_*_VERSION.txt`, `restored_hdfs_checksum.txt`, `restored_file_checksums.sha256`, `isolation.txt`, `negative_tests.txt`, `source_after_*`, `volumes_after.txt`), listés avec tailles et SHA-256 dans `hdfs-restore-validation.json`.
- Procédure reproductible : `docs/runbooks/hdfs-restore.md` (script automatisé ou étapes manuelles équivalentes, contrôles attendus, procédure d'abandon).

## 5. Ce qui est prouvé et ce qui ne l'est pas

**Prouvé par cette mission :**

- restauration réelle et complète des **métadonnées NameNode et des blocs des deux DataNodes** du Lab B (RF=2) à partir d'archives `tar.gz` réelles, dans des volumes neufs et un réseau isolé, sans toucher au Lab B ni aux volumes existants ;
- cohérence complète : identité `VERSION`, `fsck HEALTHY` (99 fichiers, 112 blocs, 5 433 221 928 B, 0 missing/corrupt/under-replicated), listing identique (227 entrées), lectures effectives des 4 fichiers témoins avec SHA-256 identiques, checksums HDFS identiques ;
- garde-fous contre archives invalides/cibles interdites, isolation réseau sans port publié, nettoyage des seules ressources temporaires, source intacte (conteneurs, volumes, `VERSION`, listing).

**Limites explicites (non revendiquées) :**

- Les archives ont été prises **Lab B actif**, séquentiellement (pas de snapshot atomique multi-volumes) ; la cohérence concerne l'état sauvegardé au 2027-01-01T23:48:31Z, pas les écritures ultérieures.
- Seul le Lab B multi-nœuds (`lab_namenode`/`lab_worker1_datanode`/`lab_worker2_datanode`, RF=2) a été restauré ; la stack dev mono-nœud (`hadoop_namenode`/`hadoop_datanode`, RF=1) n'a pas été exercée.
- Une sauvegarde du seul NameNode ne restaure pas les blocs ; ce drill inclut bien les DataNodes, mais un sinistre réel nécessiterait les archives cohérentes de tous les nœuds (RF=1 dev : NameNode + DataNode ensemble).
- RF=2 sur deux conteneurs d'un même hôte physique ne protège pas d'une panne matérielle (R-026) ; les archives et le drill utilisent le même disque.
- Aucune rotation/politique d'exécution automatique ajoutée (R-016) : la procédure est reproductible manuellement/par script, pas planifiée par un ordonnanceur.

## 6. Conclusion — statut R-015b

**R-015b passe à `CLOSED`** : restauration réelle NameNode + DataNodes exécutée en environnement isolé, source intacte, métadonnées et blocs cohérents (`fsck HEALTHY`), listing et 4 lectures/checksums identiques, limites DataNodes traitées explicitement (les 2 DataNodes restaurés et leurs 112 blocs validés ; limite de portée dev mono-nœud documentée), procédure reproductible (`docs/runbooks/hdfs-restore.md`) et preuves conservées (`hdfs-restore-validation.json`, `hdfs-restore-drill/`, archives hors dépôt). Les conditions de fermeture fixées en Mission 014.2 sont satisfaites.
