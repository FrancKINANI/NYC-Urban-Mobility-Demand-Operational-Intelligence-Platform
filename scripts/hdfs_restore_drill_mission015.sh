#!/usr/bin/env bash
# Mission 015 (R-015b) — exercice réel de restauration HDFS en environnement isolé.
#
# Restaure les archives des volumes `lab_namenode`, `lab_worker1_datanode` et
# `lab_worker2_datanode` dans des volumes NEUFS préfixés `mission015_restore_`,
# démarre un cluster Hadoop isolé (réseau `mission015_restore_net`, aucun port
# publié, aucune connexion aux conteneurs/volumes Lab B), vérifie les
# métadonnées, l'état des DataNodes, `fsck`, le listing, les lectures et les
# checksums des fichiers témoins, prouve que la source Lab B est intacte, teste
# les garde-fous d'archive invalide, puis supprime uniquement les ressources
# temporaires `mission015_*` créées par cet exercice.
#
# Usage :
#   scripts/hdfs_restore_drill_mission015.sh [options]
# Options :
#   --reuse-restored-volumes  réutilise des volumes mission015_restore_* déjà
#                             restaurés (reprise après interruption) au lieu de
#                             réextraire les archives
#   --keep                    laisse les conteneurs/réseau/volumes temporaires
#                             en place pour diagnostic (ne nettoie pas)
#   --backup-dir DIR          répertoire des archives et snapshots source
#                             (défaut : /home/julius/backups/nyc-mobility-mission015)
#   --evidence-dir DIR        répertoire de sortie des preuves brutes
#                             (défaut : reports/evidence/mission015/hdfs-restore-drill)
#   -h, --help
#
# Sécurité : ne monte JAMAIS un volume `lab_*`/`hadoop_*`/`mongo_data`/`redis_data`
# dans les conteneurs de restauration ; ne supprime que les conteneurs, le réseau
# et les volumes `mission015_restore_*` créés par ce script ; n'arrête pas Lab B.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-/home/julius/backups/nyc-mobility-mission015}"
EVIDENCE_DIR="${EVIDENCE_DIR:-$ROOT_DIR/reports/evidence/mission015/hdfs-restore-drill}"
IMAGE="${HADOOP_IMAGE:-nyc-mobility-hadoop-lab:3.5.0}"
NET="mission015_restore_net"
MASTER="mission015-restore-master"
WORKER1="mission015-restore-worker1"
WORKER2="mission015-restore-worker2"
NN_VOL="mission015_restore_namenode"
W1_VOL="mission015_restore_worker1_datanode"
W2_VOL="mission015_restore_worker2_datanode"
DATA="/home/ubuntu/.data/hadoop"
SOURCE_MASTER="nyc-mobility-lab-master"
SOURCE_WORKER1="nyc-mobility-lab-worker1"
SOURCE_WORKER2="nyc-mobility-lab-worker2"

REUSE=0
KEEP=0
FAILS=0
CLEANED=0

usage() {
  sed -n '2,31p' "$0" | sed 's/^# \{0,1\}//'
}

die() { echo "ERREUR: $*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --reuse-restored-volumes) REUSE=1; shift ;;
    --keep) KEEP=1; shift ;;
    --backup-dir) [[ $# -ge 2 ]] || die "--backup-dir requiert un argument"; BACKUP_DIR="$2"; shift 2 ;;
    --evidence-dir) [[ $# -ge 2 ]] || die "--evidence-dir requiert un argument"; EVIDENCE_DIR="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) die "option inconnue: $1 (voir --help)" ;;
  esac
done

log() { echo "[$(date -u +%FT%TZ)] $*" | tee -a "$EVIDENCE_DIR/drill.log"; }

record() {
  local status="$1" name="$2" detail="${3:-}"
  printf '%s\t%s\t%s\n' "$status" "$name" "$detail" >> "$EVIDENCE_DIR/checks.tsv"
  if [[ "$status" == "PASS" ]]; then
    log "PASS $name ${detail}"
  else
    FAILS=$((FAILS + 1))
    log "FAIL $name ${detail}"
  fi
}

cleanup_resources() {
  [[ "$CLEANED" == "1" ]] && return 0
  docker rm -f "$MASTER" "$WORKER1" "$WORKER2" >/dev/null 2>&1 || true
  docker network rm "$NET" >/dev/null 2>&1 || true
  docker volume rm "$NN_VOL" "$W1_VOL" "$W2_VOL" >/dev/null 2>&1 || true
  CLEANED=1
}

on_exit() {
  local rc=$?
  if [[ "$KEEP" != "1" ]]; then
    cleanup_resources
  fi
  exit "$rc"
}
trap on_exit EXIT

# --- Prévol : répertoires, outils, aucune ressource temporaire préexistante ---
mkdir -p "$EVIDENCE_DIR"
: > "$EVIDENCE_DIR/drill.log"
: > "$EVIDENCE_DIR/checks.tsv"
command -v docker >/dev/null || die "docker introuvable"
command -v sha256sum >/dev/null || die "sha256sum introuvable"
[[ -d "$BACKUP_DIR" ]] || die "répertoire de sauvegarde introuvable: $BACKUP_DIR"
docker image inspect "$IMAGE" >/dev/null 2>&1 || die "image introuvable: $IMAGE"

NN_ARCHIVE=$(find "$BACKUP_DIR" -maxdepth 1 -name 'lab_namenode_*.tgz' | sort | head -n 1)
W1_ARCHIVE=$(find "$BACKUP_DIR" -maxdepth 1 -name 'lab_worker1_datanode_*.tgz' | sort | head -n 1)
W2_ARCHIVE=$(find "$BACKUP_DIR" -maxdepth 1 -name 'lab_worker2_datanode_*.tgz' | sort | head -n 1)
[[ -n "$NN_ARCHIVE" && -n "$W1_ARCHIVE" && -n "$W2_ARCHIVE" ]] || die "archives lab_namenode / lab_worker1_datanode / lab_worker2_datanode introuvables dans $BACKUP_DIR"

log "=== Mission 015 — drill de restauration HDFS isolé ==="
log "backup_dir=$BACKUP_DIR evidence_dir=$EVIDENCE_DIR image=$IMAGE reuse=$REUSE"

for c in "$MASTER" "$WORKER1" "$WORKER2"; do
  if docker container inspect "$c" >/dev/null 2>&1; then
    die "conteneur temporaire déjà existant (refus): $c"
  fi
done
if docker network inspect "$NET" >/dev/null 2>&1; then
  die "réseau temporaire déjà existant (refus): $NET"
fi
if [[ "$REUSE" == "1" ]]; then
  for v in "$NN_VOL" "$W1_VOL" "$W2_VOL"; do
    docker volume inspect "$v" >/dev/null 2>&1 || die "--reuse-restored-volumes: volume manquant $v"
  done
else
  for v in "$NN_VOL" "$W1_VOL" "$W2_VOL"; do
    if docker volume inspect "$v" >/dev/null 2>&1; then
      die "volume cible déjà existant (refus d'écrasement): $v"
    fi
  done
fi

# --- Intégrité des archives (empreintes sauvegardées) ---
if [[ -f "$BACKUP_DIR/backup_hashes.txt" ]]; then
  if (cd "$BACKUP_DIR" && sha256sum -c backup_hashes.txt) >"$EVIDENCE_DIR/archive_sha256_check.txt" 2>&1; then
    record PASS archives_sha256 "3 archives vérifiées contre backup_hashes.txt"
  else
    record FAIL archives_sha256 "échec sha256sum -c backup_hashes.txt (voir archive_sha256_check.txt)"
  fi
else
  record FAIL archives_sha256 "backup_hashes.txt absent"
fi

# --- Restauration dans volumes neufs (ou réutilisation explicite) ---
if [[ "$REUSE" == "1" ]]; then
  log "réutilisation des volumes mission015_restore_* déjà restaurés (--reuse-restored-volumes)"
  record PASS restore_reused "volumes mission015_restore_namenode / worker1 / worker2 déjà restaurés"
else
  for pair in "$NN_ARCHIVE:name_node:$NN_VOL" "$W1_ARCHIVE:data_node:$W1_VOL" "$W2_ARCHIVE:data_node:$W2_VOL"; do
    IFS=: read -r archive kind target <<<"$pair"
    if "$ROOT_DIR/scripts/hdfs_restore.sh" restore "$archive" "$kind" "$target" >>"$EVIDENCE_DIR/drill.log" 2>&1; then
      record PASS "restore_$target" "archive $(basename "$archive") restaurée dans volume neuf"
    else
      die "échec de restauration $archive -> $target (voir drill.log)"
    fi
  done
fi

# --- Réseau isolé sans port publié ---
docker network create --driver bridge --internal "$NET" >/dev/null
NET_ID=$(docker network inspect "$NET" --format '{{.Id}}')
log "réseau isolé créé: $NET ($NET_ID, internal=true, aucun port publié)"

# --- Démarrage isolé : NameNode d'abord, puis DataNodes ---
docker run -d --name "$MASTER" --hostname master \
  --network "$NET" --network-alias master \
  --memory 1536m --memory-swap 1536m --cpus 1.0 \
  -e LAB_ROLE=master \
  -v "$NN_VOL:$DATA/namenode" \
  "$IMAGE" >/dev/null
log "conteneur master démarré: $MASTER"

NN_ACTIVE=0
for _ in $(seq 1 30); do
  if docker exec "$MASTER" bash -c "curl -fsS --max-time 3 'http://localhost:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeStatus' 2>/dev/null | grep -Eq '\"State\"[[:space:]]*:[[:space:]]*\"active\"'"; then
    NN_ACTIVE=1
    break
  fi
  sleep 5
done
if [[ "$NN_ACTIVE" == "1" ]]; then
  record PASS namenode_http_active "NameNode actif (JMX http://localhost:9870 state=active)"
else
  docker logs "$MASTER" >"$EVIDENCE_DIR/master.log" 2>&1 || true
  record FAIL namenode_http_active "NameNode non actif dans le délai imparti"
fi

for spec in "$WORKER1:worker1:$W1_VOL" "$WORKER2:worker2:$W2_VOL"; do
  IFS=: read -r cname host vol <<<"$spec"
  docker run -d --name "$cname" --hostname "$host" \
    --network "$NET" --network-alias "$host" \
    --memory 1536m --memory-swap 1536m --cpus 1.0 \
    -e LAB_ROLE=worker \
    -v "$vol:$DATA/datanode" \
    "$IMAGE" >/dev/null
  log "conteneur worker démarré: $cname (hostname=$host)"
done

# Attendre l'enregistrement des 2 DataNodes et la sortie du safe mode.
DN_LIVE=0
for _ in $(seq 1 36); do
  DN_REPORT=$(docker exec "$MASTER" hdfs dfsadmin -report 2>/dev/null || true)
  if grep -q 'Live datanodes (2)' <<<"$DN_REPORT"; then
    DN_LIVE=1
    break
  fi
  sleep 5
done
if [[ "$DN_LIVE" == "1" ]]; then
  record PASS datanodes_live "2 DataNodes LIVE vus par le NameNode restauré"
else
  record FAIL datanodes_live "2 DataNodes LIVE non observés dans le délai imparti"
fi

SAFE_OFF=0
for _ in $(seq 1 48); do
  SAFE_STATE=$(docker exec "$MASTER" hdfs dfsadmin -safemode get 2>/dev/null || true)
  if grep -q 'Safe mode is OFF' <<<"$SAFE_STATE"; then
    SAFE_OFF=1
    break
  fi
  sleep 5
done
if [[ "$SAFE_OFF" == "1" ]]; then
  record PASS safe_mode_off "NameNode sorti du safe mode"
else
  record FAIL safe_mode_off "NameNode toujours en safe mode (voir restored_fsck.txt)"
fi

# --- Preuves brutes ---
docker logs "$MASTER" >"$EVIDENCE_DIR/master.log" 2>&1 || true
docker logs "$WORKER1" >"$EVIDENCE_DIR/worker1.log" 2>&1 || true
docker logs "$WORKER2" >"$EVIDENCE_DIR/worker2.log" 2>&1 || true

if docker exec "$MASTER" hdfs dfsadmin -report >"$EVIDENCE_DIR/restored_dfsadmin_report.txt" 2>&1; then
  :
fi
docker exec "$MASTER" cat "$DATA/namenode/current/VERSION" >"$EVIDENCE_DIR/restored_namenode_VERSION.txt" 2>/dev/null || true
docker run --rm --entrypoint cat -v "$W1_VOL:/vol:ro" ubuntu:24.04 /vol/current/VERSION >"$EVIDENCE_DIR/restored_worker1_datanode_VERSION.txt" 2>/dev/null || true
docker run --rm --entrypoint cat -v "$W2_VOL:/vol:ro" ubuntu:24.04 /vol/current/VERSION >"$EVIDENCE_DIR/restored_worker2_datanode_VERSION.txt" 2>/dev/null || true

if docker exec "$MASTER" hdfs fsck / -files -blocks >"$EVIDENCE_DIR/restored_fsck.txt" 2>&1; then
  :
fi
docker exec "$MASTER" hdfs dfs -ls -R / >"$EVIDENCE_DIR/restored_hdfs_ls_R.txt" 2>/dev/null || true

# Checksums HDFS des fichiers témoins + lectures effectives (sha256).
: > "$EVIDENCE_DIR/restored_hdfs_checksum.txt"
: > "$EVIDENCE_DIR/restored_file_checksums.sha256"
while read -r _sha path; do
  [[ -n "$path" ]] || continue
  docker exec "$MASTER" hdfs dfs -checksum "$path" >>"$EVIDENCE_DIR/restored_hdfs_checksum.txt" 2>/dev/null || true
  digest=$(docker exec "$MASTER" bash -c "hdfs dfs -cat '$path' | sha256sum | awk '{print \$1}'" 2>/dev/null || true)
  printf '%s  %s\n' "$digest" "$path" >>"$EVIDENCE_DIR/restored_file_checksums.sha256"
done <"$BACKUP_DIR/source_file_checksums.sha256"

# --- Vérifications métadonnées / données ---
# La première ligne de VERSION est un commentaire "#<date>" réécrit par Hadoop au démarrage ;
# l'identité (namespaceID/blockpoolID/clusterID/storageID/datanodeUuid/cTime/layoutVersion) est comparée hors commentaire.
if diff -q <(grep -v '^#' "$BACKUP_DIR/source_namenode_VERSION.txt") <(grep -v '^#' "$EVIDENCE_DIR/restored_namenode_VERSION.txt") >/dev/null; then
  record PASS namenode_VERSION_identiques "champs d'identité identiques (namespaceID/blockpoolID/clusterID/cTime/layoutVersion), ligne d'en-tête datée exclue"
else
  record FAIL namenode_VERSION_identiques "VERSION NameNode restauré différent de la source"
fi
if diff -q <(grep -v '^#' "$BACKUP_DIR/source_worker1_datanode_VERSION.txt") <(grep -v '^#' "$EVIDENCE_DIR/restored_worker1_datanode_VERSION.txt") >/dev/null; then
  record PASS worker1_datanode_VERSION_identiques "champs d'identité identiques (storageID/datanodeUuid/blockpoolID), ligne d'en-tête datée exclue"
else
  record FAIL worker1_datanode_VERSION_identiques "VERSION DataNode worker1 restauré différent"
fi
if diff -q <(grep -v '^#' "$BACKUP_DIR/source_worker2_datanode_VERSION.txt") <(grep -v '^#' "$EVIDENCE_DIR/restored_worker2_datanode_VERSION.txt") >/dev/null; then
  record PASS worker2_datanode_VERSION_identiques "champs d'identité identiques (storageID/datanodeUuid/blockpoolID), ligne d'en-tête datée exclue"
else
  record FAIL worker2_datanode_VERSION_identiques "VERSION DataNode worker2 restauré différent"
fi

if grep -q 'Status: HEALTHY' "$EVIDENCE_DIR/restored_fsck.txt" && \
   grep -q 'The filesystem under path .* is HEALTHY' "$EVIDENCE_DIR/restored_fsck.txt" && \
   grep -q 'Total files:[[:space:]]*99' "$EVIDENCE_DIR/restored_fsck.txt" && \
   grep -q 'Total blocks (validated):[[:space:]]*112' "$EVIDENCE_DIR/restored_fsck.txt" && \
   grep -q 'Missing blocks:[[:space:]]*0' "$EVIDENCE_DIR/restored_fsck.txt" && \
   grep -q 'Corrupt blocks:[[:space:]]*0' "$EVIDENCE_DIR/restored_fsck.txt" && \
   grep -q 'Total size:[[:space:]]*5433221928 B' "$EVIDENCE_DIR/restored_fsck.txt"; then
  record PASS fsck_healthy "HEALTHY, 99 fichiers, 112 blocs, 5 433 221 928 B, 0 missing/corrupt"
else
  record FAIL fsck_healthy "résumé fsck restauré non conforme à la source"
fi

if diff -q "$BACKUP_DIR/source_hdfs_ls_R.txt" "$EVIDENCE_DIR/restored_hdfs_ls_R.txt" >/dev/null; then
  record PASS hdfs_listing_identique "227 entrées identiques au snapshot source"
else
  record FAIL hdfs_listing_identique "listing HDFS restauré différent du snapshot source"
fi

if diff -q "$BACKUP_DIR/source_file_checksums.sha256" "$EVIDENCE_DIR/restored_file_checksums.sha256" >/dev/null; then
  record PASS file_read_sha256 "4 fichiers témoins relus par hdfs dfs -cat, SHA-256 identiques"
else
  record FAIL file_read_sha256 "SHA-256 des lectures restaurées différent de la source"
fi

if diff -q "$BACKUP_DIR/source_hdfs_checksum.txt" "$EVIDENCE_DIR/restored_hdfs_checksum.txt" >/dev/null; then
  record PASS hdfs_checksums "4 checksums HDFS (MD5-of-0MD5-of-512CRC32C) identiques"
else
  record FAIL hdfs_checksums "checksums HDFS restaurés différents de la source"
fi

# --- Isolation : aucun port publié, aucun volume source monté, pas de formatage ---
{
  echo "=== conteneurs de restauration : ports et montages ==="
  for c in "$MASTER" "$WORKER1" "$WORKER2"; do
    docker inspect "$c" --format 'container={{.Name}} network={{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{end}}published_ports={{len .HostConfig.PortBindings}} publishAllPorts={{.HostConfig.PublishAllPorts}} portBindings={{json .HostConfig.PortBindings}} exposed_ports={{len .NetworkSettings.Ports}}'
    docker inspect "$c" --format '{{range .Mounts}}mount {{.Type}} {{.Name}} -> {{.Destination}}{{println}}{{end}}'
  done
  echo "=== variables ALLOW_NAMENODE_FORMAT ==="
  for c in "$MASTER" "$WORKER1" "$WORKER2"; do
    envs=$(docker inspect "$c" --format '{{range .Config.Env}}{{println .}}{{end}}' | grep '^ALLOW_NAMENODE_FORMAT=' || true)
    echo "$c: ${envs:-ALLOW_NAMENODE_FORMAT absent}"
  done
  echo "=== recherche de formatage dans les logs ==="
  if grep -Ril 'formatage\|Formatting' "$EVIDENCE_DIR/master.log" "$EVIDENCE_DIR/worker1.log" "$EVIDENCE_DIR/worker2.log" 2>/dev/null; then
    echo "formatage détecté (anormal)"
  else
    echo "aucun formatage détecté"
  fi
} >"$EVIDENCE_DIR/isolation.txt" 2>&1
if ! grep -Eq 'published_ports=[1-9]' "$EVIDENCE_DIR/isolation.txt" && \
   ! grep -q 'publishAllPorts=true' "$EVIDENCE_DIR/isolation.txt" && \
   ! grep -Eq 'portBindings=\{[^}]' "$EVIDENCE_DIR/isolation.txt" && \
   ! grep -Eq 'network=([^ ]+ ){2,}published_ports' "$EVIDENCE_DIR/isolation.txt" && \
   grep -q 'network=mission015_restore_net published_ports=0' "$EVIDENCE_DIR/isolation.txt" && \
   ! grep -Eq 'Lab B|hadoop_|lab_|mongo_data|redis_data' "$EVIDENCE_DIR/isolation.txt" && \
   ! grep -q 'formatage détecté (anormal)' "$EVIDENCE_DIR/isolation.txt" && \
   grep -q 'mission015_restore_' "$EVIDENCE_DIR/isolation.txt"; then
  record PASS isolation "aucun port publié (PortBindings vide, publishAllPorts=false ; ports EXPOSE internes non publiés), réseau mission015_restore_net seul, seuls volumes mission015_restore_* montés, pas de formatage"
else
  record FAIL isolation "contrôle d'isolation non conforme (voir isolation.txt)"
fi

# --- Garde-fous : archives invalides / cibles interdites / cible existante ---
TMPD=$(mktemp -d /tmp/opencode/mission015-neg.XXXXXX)
mkdir -p "$TMPD/empty"
echo "x" > "$TMPD/empty/README"
tar -C "$TMPD/empty" -czf "$TMPD/incomplete_namenode.tgz" .
printf 'not-a-gzip-archive' > "$TMPD/notarchive.tgz"
GUARD_VOL="mission015_restore_guard_test"
docker volume rm "$GUARD_VOL" >/dev/null 2>&1 || true
{
  set +e
  echo "--- incomplete_namenode.tgz verify ---"
  "$ROOT_DIR/scripts/hdfs_restore.sh" verify "$TMPD/incomplete_namenode.tgz" name_node 2>&1; echo "rc=$?"
  echo "--- notarchive.tgz verify ---"
  "$ROOT_DIR/scripts/hdfs_restore.sh" verify "$TMPD/notarchive.tgz" name_node 2>&1; echo "rc=$?"
  echo "--- cible non autorisée forbidden_target ---"
  "$ROOT_DIR/scripts/hdfs_restore.sh" restore "$NN_ARCHIVE" name_node forbidden_target 2>&1; echo "rc=$?"
  echo "--- cible existante $GUARD_VOL ---"
  docker volume create "$GUARD_VOL" >/dev/null
  "$ROOT_DIR/scripts/hdfs_restore.sh" restore "$NN_ARCHIVE" name_node "$GUARD_VOL" 2>&1; echo "rc=$?"
  docker volume rm "$GUARD_VOL" >/dev/null
  echo "--- archive incomplète vers cible autorisée (aucun volume ne doit rester) ---"
  "$ROOT_DIR/scripts/hdfs_restore.sh" restore "$TMPD/incomplete_namenode.tgz" name_node mission015_restore_should_not_exist 2>&1; echo "rc=$?"
  set -e
  echo "--- volumes mission015 restants hors drill (doit être vide) ---"
  docker volume ls --format '{{.Name}}' | grep -E '^mission015_restore_(guard|should_not_exist)' || true
} >"$EVIDENCE_DIR/negative_tests.txt" 2>&1
rm -rf "$TMPD"
NEG_RCS=$(grep -c '^rc=1$' "$EVIDENCE_DIR/negative_tests.txt" || true)
if [[ "$NEG_RCS" == "5" ]] && ! docker volume inspect mission015_restore_should_not_exist >/dev/null 2>&1; then
  record PASS invalid_archive_guards "5 refus attendus (archive incomplète, gzip corrompu, cible interdite, cible existante, aucun volume résiduel)"
else
  record FAIL invalid_archive_guards "résultats des tests négatifs non conformes (voir negative_tests.txt)"
fi

# --- Source Lab B intacte (lecture seule) ---
{
  for c in "$SOURCE_MASTER" "$SOURCE_WORKER1" "$SOURCE_WORKER2"; do
    docker inspect "$c" --format '{{.Name}}|{{.Id}}|{{.State.StartedAt}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}'
  done
} >"$EVIDENCE_DIR/source_after_lab_containers.txt" 2>&1
if diff -q "$BACKUP_DIR/lab_containers_before.txt" "$EVIDENCE_DIR/source_after_lab_containers.txt" >/dev/null; then
  record PASS source_lab_containers_inchanges "IDs, StartedAt et santé des 3 conteneurs Lab B identiques"
else
  record FAIL source_lab_containers_inchanges "les conteneurs Lab B ont changé"
fi

docker exec "$SOURCE_MASTER" cat "$DATA/namenode/current/VERSION" >"$EVIDENCE_DIR/source_after_namenode_VERSION.txt" 2>/dev/null || true
docker exec "$SOURCE_WORKER1" cat "$DATA/datanode/current/VERSION" >"$EVIDENCE_DIR/source_after_worker1_datanode_VERSION.txt" 2>/dev/null || true
docker exec "$SOURCE_WORKER2" cat "$DATA/datanode/current/VERSION" >"$EVIDENCE_DIR/source_after_worker2_datanode_VERSION.txt" 2>/dev/null || true
if diff -q "$BACKUP_DIR/source_namenode_VERSION.txt" "$EVIDENCE_DIR/source_after_namenode_VERSION.txt" >/dev/null && \
   diff -q "$BACKUP_DIR/source_worker1_datanode_VERSION.txt" "$EVIDENCE_DIR/source_after_worker1_datanode_VERSION.txt" >/dev/null && \
   diff -q "$BACKUP_DIR/source_worker2_datanode_VERSION.txt" "$EVIDENCE_DIR/source_after_worker2_datanode_VERSION.txt" >/dev/null; then
  record PASS source_versions_inchangees "VERSION NameNode/DataNodes source identiques"
else
  record FAIL source_versions_inchangees "VERSION source modifié"
fi

docker exec "$SOURCE_MASTER" hdfs dfs -ls -R / >"$EVIDENCE_DIR/source_after_hdfs_ls_R.txt" 2>/dev/null || true
if diff -q "$BACKUP_DIR/source_hdfs_ls_R.txt" "$EVIDENCE_DIR/source_after_hdfs_ls_R.txt" >/dev/null; then
  record PASS source_hdfs_listing_inchange "listing HDFS source identique au snapshot (lecture seule)"
else
  record FAIL source_hdfs_listing_inchange "listing HDFS source modifié"
fi

docker volume ls --format '{{.Name}}' | sort >"$EVIDENCE_DIR/volumes_after.txt"
if [[ ! -s "$BACKUP_DIR/volumes_before.txt" ]] || ! diff -q <(sort "$BACKUP_DIR/volumes_before.txt") <(grep -v '^mission015_restore_' "$EVIDENCE_DIR/volumes_after.txt") >/dev/null; then
  record FAIL source_volumes_presents "ensemble des volumes existants modifié (hors mission015_restore_*)"
else
  record PASS source_volumes_presents "tous les volumes préexistants toujours présents"
fi

# --- Nettoyage des seules ressources temporaires créées ---
if [[ "$KEEP" == "1" ]]; then
  log "--keep demandé : conteneurs, réseau et volumes mission015_restore_* laissés en place"
else
  cleanup_resources
  if ! docker container inspect "$MASTER" >/dev/null 2>&1 && \
     ! docker container inspect "$WORKER1" >/dev/null 2>&1 && \
     ! docker container inspect "$WORKER2" >/dev/null 2>&1 && \
     ! docker network inspect "$NET" >/dev/null 2>&1 && \
     ! docker volume inspect "$NN_VOL" >/dev/null 2>&1 && \
     ! docker volume inspect "$W1_VOL" >/dev/null 2>&1 && \
     ! docker volume inspect "$W2_VOL" >/dev/null 2>&1; then
    record PASS cleanup "conteneurs, réseau et volumes mission015_restore_* supprimés"
  else
    record FAIL cleanup "ressources temporaires restantes"
  fi
fi

log "=== Résultat : $FAILS échec(s) ==="
if [[ "$FAILS" -eq 0 ]]; then
  echo "DRILL_RESULT=PASS" | tee -a "$EVIDENCE_DIR/drill.log"
  exit 0
else
  echo "DRILL_RESULT=FAIL" | tee -a "$EVIDENCE_DIR/drill.log"
  exit 1
fi
