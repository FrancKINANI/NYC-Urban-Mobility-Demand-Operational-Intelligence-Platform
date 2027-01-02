# Runbook — Restauration HDFS isolée (NameNode + DataNodes)

**Date :** 2027-01-02 (Mission 015, réserve R-015b)
**Statut :** procédure **testée** sur une cible isolée à partir des archives réelles du Lab B (`lab_namenode`, `lab_worker1_datanode`, `lab_worker2_datanode`). Preuves : `reports/evidence/mission015/hdfs-restore-validation.json`, `reports/evidence/mission015/hdfs-restore-inventory.json`, `reports/evidence/mission015/hdfs-restore-drill/`, audit `docs/reviews/mission015-hdfs-restore-audit.md`.
**Périmètre :** restaurer un NameNode et ses DataNodes dans des **volumes neufs** et un **réseau isolé**, vérifier les métadonnées, les blocs, le listing et les lectures, puis supprimer uniquement les ressources temporaires créées. Cette procédure **ne restaure jamais** les volumes de production/Lab B en place.

## 1. Règles de sécurité (non négociables)

1. **Ne jamais restaurer par-dessus un volume existant** : les volumes source `lab_*`, `hadoop_*`, `mongo_data`, `redis_data` ne doivent être ni montés par le conteneur de restauration, ni modifiés, ni supprimés. La cible doit être un volume **neuf** dont le nom commence par `mission015_restore_` ou `restore_test_`.
2. **Ne jamais arrêter, recréer ni `docker compose down -v`** la stack Lab B ou la stack de développement pour cet exercice. Le Lab B reste actif et n'est lu qu'en lecture seule pour prouver son intégrité (`docker inspect`, `hdfs dfs -ls -R /`, lecture de `VERSION`).
3. **Ne jamais formater un NameNode** : `ALLOW_NAMENODE_FORMAT` doit rester absent (ou `0`). L'image `nyc-mobility-hadoop-lab:3.5.0` refuse de démarrer un NameNode sans `VERSION` ; ne pas contourner cette garde.
4. **Isolation réseau** : réseau Docker dédié `mission015_restore_net` créé avec `--internal`, **aucun port publié** (`-p` interdit), aucun rattachement au réseau `nyc-mob-lab-net`.
5. **Ne pas supprimer les archives ni les snapshots source** dans `/home/julius/backups/nyc-mobility-mission015/` (hors dépôt Git). Ne pas supprimer une ressource non identifiée formellement comme temporaire.
6. **En cas de doute ou d'échec** : ne rien nettoyer à l'aveugle, utiliser `--keep` pour conserver les conteneurs/réseau/volumes temporaires, collecter les logs et arrêter le drill.

## 2. Fichiers nécessaires

Répertoire par défaut : `/home/julius/backups/nyc-mobility-mission015/` (`--backup-dir`).

| Fichier | Rôle |
|---|---|
| `lab_namenode_STAMP=*.tgz` | Archive du volume `lab_namenode` (métadonnées NameNode : `current/VERSION`, `fsimage`, `edits`, etc.) |
| `lab_worker1_datanode_STAMP=*.tgz` | Archive du volume `lab_worker1_datanode` (blocs et `current/VERSION` du DataNode `worker1`) |
| `lab_worker2_datanode_STAMP=*.tgz` | Archive du volume `lab_worker2_datanode` (blocs et `current/VERSION` du DataNode `worker2`) |
| `backup_hashes.txt` | Empreintes SHA-256 des 3 archives (`sha256sum -c`) |
| `source_namenode_VERSION.txt`, `source_worker1_datanode_VERSION.txt`, `source_worker2_datanode_VERSION.txt` | Identité attendue des volumes (`namespaceID`, `blockpoolID`, `clusterID`, `storageID`, `datanodeUuid`) |
| `source_fsck.txt`, `source_hdfs_ls_R.txt` | Référence `fsck` et listing HDFS de la source |
| `source_file_checksums.sha256`, `source_hdfs_checksum.txt` | SHA-256 des lectures et checksums HDFS des 4 fichiers témoins |
| `lab_containers_before.txt`, `volumes_before.txt` | Preuve d'état des conteneurs Lab B et des volumes avant intervention |

Outils : Docker, image locale `nyc-mobility-hadoop-lab:3.5.0` (Hadoop 3.5.0, entrypoint `/usr/local/bin/lab-entrypoint.sh`), `ubuntu:24.04`, scripts `scripts/hdfs_restore.sh` et `scripts/hdfs_restore_drill_mission015.sh`.

Dimensionnement : prévoir ~7 Go pour les archives et ~11 Go pour l'extraction ; les conteneurs de drill sont limités à `1536m` mémoire / `1.0` CPU chacun. **Ne pas publier de port** et ne pas lancer les DataNodes avant que le NameNode restauré soit actif.

## 3. Contrôle d'intégrité des archives

```bash
cd /home/julius/backups/nyc-mobility-mission015
sha256sum -c backup_hashes.txt

# Vérification de structure (gzip valide, entrée current/VERSION attendue, etc.)
scripts/hdfs_restore.sh verify lab_namenode_STAMP=20270101T234831Z.tgz name_node
scripts/hdfs_restore.sh verify lab_worker1_datanode_STAMP=20270101T234831Z.tgz data_node
scripts/hdfs_restore.sh verify lab_worker2_datanode_STAMP=20270101T234831Z.tgz data_node
```

Une archive tronquée/corrompue, sans `current/VERSION` ou d'un type incohérent doit être **refusée** (`rc=1`). Tester aussi les garde-fous : cible préfixée obligatoire, refus d'écrasement d'un volume existant, absence de volume résiduel après échec.

## 4. Procédure recommandée : drill automatisé

Depuis le dépôt :

```bash
# Drill complet : vérifie les hashes, restaure les 3 archives dans des volumes neufs,
# démarre le cluster isolé, collecte les preuves, teste les garde-fous, vérifie la source
# et nettoie les seules ressources mission015_restore_*.
scripts/hdfs_restore_drill_mission015.sh \
  --backup-dir /home/julius/backups/nyc-mobility-mission015

# Reprise après interruption si les volumes mission015_restore_* sont déjà restaurés :
scripts/hdfs_restore_drill_mission015.sh --reuse-restored-volumes \
  --backup-dir /home/julius/backups/nyc-mobility-mission015

# Diagnostic uniquement (laisse conteneurs/réseau/volumes temporaires en place) :
scripts/hdfs_restore_drill_mission015.sh --keep
```

Options : `--reuse-restored-volumes` (ne réextrait pas), `--keep` (pas de nettoyage final), `--backup-dir DIR`, `--evidence-dir DIR` (défaut `reports/evidence/mission015/hdfs-restore-drill`), `-h/--help`.

Sortie attendue : **`DRILL_RESULT=PASS`**, fichier `checks.tsv` sans ligne `FAIL`, et `archive_sha256_check.txt` avec 3 `OK`. Artefacts produits dans `reports/evidence/mission015/hdfs-restore-drill/` : `drill.log`, `checks.tsv`, `restored_dfsadmin_report.txt`, `restored_fsck.txt`, `restored_hdfs_ls_R.txt`, `restored_*_VERSION.txt`, `restored_hdfs_checksum.txt`, `restored_file_checksums.sha256`, `isolation.txt`, `negative_tests.txt`, `source_after_*`, `volumes_after.txt`.

Durée observée (2027-01-02) : extraction ~6 min (NameNode ~3 s, DataNodes ~2–3 min chacun), démarrage/vérifications ~3 min, nettoyage quelques secondes.

## 5. Procédure manuelle équivalente (si le script n'est pas utilisable)

### 5.1 Restaurer chaque archive dans un volume neuf

```bash
# La cible doit être neuve et préfixée mission015_restore_ ou restore_test_.
scripts/hdfs_restore.sh restore \
  /home/julius/backups/nyc-mobility-mission015/lab_namenode_STAMP=20270101T234831Z.tgz \
  name_node mission015_restore_namenode
scripts/hdfs_restore.sh restore \
  /home/julius/backups/nyc-mobility-mission015/lab_worker1_datanode_STAMP=20270101T234831Z.tgz \
  data_node mission015_restore_worker1_datanode
scripts/hdfs_restore.sh restore \
  /home/julius/backups/nyc-mobility-mission015/lab_worker2_datanode_STAMP=20270101T234831Z.tgz \
  data_node mission015_restore_worker2_datanode
```

Le script refuse une cible existante ou non préfixée, monte le volume source uniquement en lecture seule pour créer l'archive, et supprime la cible créée en cas d'échec (aucun volume source n'est jamais monté en écriture).

### 5.2 Créer le réseau et démarrer les 3 conteneurs isolés

```bash
docker network create --driver bridge --internal mission015_restore_net

DATA=/home/ubuntu/.data/hadoop
IMAGE=nyc-mobility-hadoop-lab:3.5.0

docker run -d --name mission015-restore-master --hostname master \
  --network mission015_restore_net --network-alias master \
  --memory 1536m --memory-swap 1536m --cpus 1.0 -e LAB_ROLE=master \
  -v mission015_restore_namenode:$DATA/namenode "$IMAGE"

# Attendre que le NameNode soit actif (JMX http://localhost:9870, State=active) avant les workers :
docker exec mission015-restore-master bash -c \
  "curl -fsS --max-time 3 'http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeStatus' | grep -E '\"State\"[[:space:]]*:[[:space:]]*\"active\"'"

docker run -d --name mission015-restore-worker1 --hostname worker1 \
  --network mission015_restore_net --network-alias worker1 \
  --memory 1536m --memory-swap 1536m --cpus 1.0 -e LAB_ROLE=worker \
  -v mission015_restore_worker1_datanode:$DATA/datanode "$IMAGE"
docker run -d --name mission015-restore-worker2 --hostname worker2 \
  --network mission015_restore_net --network-alias worker2 \
  --memory 1536m --memory-swap 1536m --cpus 1.0 -e LAB_ROLE=worker \
  -v mission015_restore_worker2_datanode:$DATA/datanode "$IMAGE"
```

Aucune option `-p`/`--publish` ; `ALLOW_NAMENODE_FORMAT` n'est jamais défini. Le script de drill fait de même et journalise l'absence de port et de volume source monté dans `isolation.txt`.

### 5.3 Vérifier le démarrage, les métadonnées, les blocs et les lectures

```bash
M=mission015-restore-master
DATA=/home/ubuntu/.data/hadoop
docker exec $M hdfs dfsadmin -report          # 2 DataNodes LIVE
docker exec $M hdfs dfsadmin -safemode get    # Safe mode is OFF

# Identité des volumes restaurée == source
docker exec $M cat $DATA/namenode/current/VERSION
docker run --rm --entrypoint cat -v mission015_restore_worker1_datanode:/vol:ro ubuntu:24.04 /vol/current/VERSION
docker run --rm --entrypoint cat -v mission015_restore_worker2_datanode:/vol:ro ubuntu:24.04 /vol/current/VERSION
diff -q <(grep -v '^#' source_namenode_VERSION.txt) <(grep -v '^#' restored_namenode_VERSION.txt)  # ligne d'en-tête "#<date>" réécrite par Hadoop au démarrage

# Cohérence HDFS
docker exec $M hdfs fsck / -files -blocks     # Status HEALTHY, 99 fichiers, 112 blocs, 5 433 221 928 B, 0 missing/corrupt
docker exec $M hdfs dfs -ls -R / > restored_hdfs_ls_R.txt
diff -q source_hdfs_ls_R.txt restored_hdfs_ls_R.txt

# Checksums et lectures effectives des fichiers témoins
docker exec $M hdfs dfs -checksum /lab/a_lab/output/wordcount/part-r-00000
docker exec $M bash -c "hdfs dfs -cat /lab/a_lab/output/wordcount/part-r-00000 | sha256sum"
# Comparer les 4 fichiers à source_file_checksums.sha256 et source_hdfs_checksum.txt
```

Attendre la sortie du safe mode (`dfsadmin -safemode get` → `Safe mode is OFF`) et 2 DataNodes `LIVE` avant de lancer `fsck`/`ls`/lectures. En cas de blocs manquants, ne pas poursuivre : consigner `restored_fsck.txt` et le diagnostic (le backup NameNode seul ne restaure pas les blocs).

### 5.4 Vérifier l'isolation et l'intégrité de la source

- `docker inspect` des 3 conteneurs : `HostConfig.PortBindings = {}` et `PublishAllPorts = false` (aucun port publié sur l'hôte ; `NetworkSettings.Ports` peut lister des ports `EXPOSE` de l'image, non reliés à l'hôte et joignables seulement dans le réseau `--internal`), seuls les volumes `mission015_restore_*` montés, réseau `mission015_restore_net` uniquement, `ALLOW_NAMENODE_FORMAT` absent.
- Conteneurs Lab B : IDs, `StartedAt` et santé identiques à `lab_containers_before.txt`.
- `VERSION` source identique aux snapshots ; `docker exec nyc-mobility-lab-master hdfs dfs -ls -R /` identique à `source_hdfs_ls_R.txt`.
- Ensemble des volumes Docker (hors `mission015_restore_*`) identique à `volumes_before.txt`.
- Tests négatifs : archive incomplète, gzip corrompu, cible interdite, cible existante, archive incomplète vers cible autorisée → 5 refus, aucun volume résiduel.

### 5.5 Nettoyage des seules ressources temporaires

```bash
docker rm -f mission015-restore-master mission015-restore-worker1 mission015-restore-worker2
docker network rm mission015_restore_net
docker volume rm mission015_restore_namenode mission015_restore_worker1_datanode mission015_restore_worker2_datanode
docker ps -a --format '{{.Names}}' | grep mission015 || true
docker network ls --format '{{.Name}}' | grep mission015 || true
docker volume ls --format '{{.Name}}' | grep mission015 || true
```

Ne supprimer **que** ces noms exacts. Vérifier avant/après que les volumes `lab_*`, `hadoop_*`, `mongo_data`, `redis_data` et les conteneurs `nyc-mobility-lab-*` sont intacts. Ne jamais lancer `docker volume prune` ni `docker system prune`.

## 6. Procédure d'abandon / incident

1. Arrêter le script si une vérification critique échoue (NameNode non actif, < 2 DataNodes LIVE, safe mode bloqué, `fsck` non `HEALTHY`, listing/checksums différents, source modifiée).
2. Conserver les preuves et les conteneurs temporaires pour diagnostic (`--keep` ou ne pas exécuter le nettoyage). Ne pas toucher au Lab B ni aux volumes source.
3. Si l'extraction ou le démarrage échoue, supprimer uniquement les ressources `mission015_restore_*` nommées ci-dessus (les volumes peuvent être restaurés à nouveau depuis les archives, jamais réutiliser un volume partiellement extrait sans `--reuse-restored-volumes` explicite).
4. Rédiger un constat : vérification en échec, cause, état de la source, état des volumes temporaires. Un échec partiel de restauration DataNode ne permet pas de déclarer une restauration complète.

## 7. Limites et précisions de récupération

- **Métadonnées vs blocs** : restaurer l'archive du NameNode seule vérifie les métadonnées (namespace, inodes, `fsck` peut signaler des blocs manquants sans DataNodes restaurés). La **restauration complète** exige les archives de tous les DataNodes contenant les blocs ; c'est ce que fait ce drill (NameNode + worker1 + worker2, RF=2, 112 blocs validés, lectures et checksums identiques).
- **Cohérence de sauvegarde** : les archives ont été prises Lab B actif, chaque volume monté en lecture seule séquentiellement (pas de snapshot atomique multi-volumes). L'identité restaurée (VERSION, listing, `fsck`, SHA-256, checksums HDFS) démontre la cohérence de cet état ; toute écriture postérieure à la sauvegarde n'est pas présente dans la restauration.
- **Portée testée** : volumes `lab_namenode`, `lab_worker1_datanode`, `lab_worker2_datanode` (Lab B multi-nœuds, RF=2) sur image `nyc-mobility-hadoop-lab:3.5.0`. La pile de développement mono-nœud (`hadoop_namenode`/`hadoop_datanode`, RF=1) n'a pas été restaurée dans cette mission ; la même mécanique s'applique avec un seul DataNode, mais elle n'est pas revendiquée comme testée ici.
- **Hôte unique** : RF=2 sur deux conteneurs du même hôte n'est pas une tolérance à une panne physique (R-026) ; les archives et le drill sont sur le même disque.
- **Automatisation future** : la politique de sauvegarde périodique (R-016) reste à planifier ; ce runbook prouve une restauration réelle, pas une rotation automatique.
