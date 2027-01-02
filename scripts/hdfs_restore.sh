#!/usr/bin/env bash
# Mission 015 (R-015b) — vérification et restauration d'archives de volumes HDFS
# vers un volume Docker NEUF et ISOLÉ. Ne touche jamais un volume existant.
#
# Usage :
#   hdfs_restore.sh verify <archive.tgz> <name_node|data_node>
#   hdfs_restore.sh restore <archive.tgz> <name_node|data_node> <target-volume>
#
# Sécurité :
#   - archive montée en lecture seule ;
#   - cibles autorisées uniquement préfixées `mission015_restore_` ou `restore_test_` ;
#   - refus si le volume cible existe déjà (aucun écrasement) ;
#   - en cas d'échec d'extraction/vérification, seul le volume créé par cet appel est supprimé.
set -euo pipefail

die() { echo "ERREUR: $*" >&2; exit 1; }

usage() {
  sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
}

check_archive() {
  local archive="$1" kind="$2" listing version_file version_text
  [[ -f "$archive" ]] || die "archive introuvable: $archive"
  [[ "$kind" == "name_node" || "$kind" == "data_node" ]] || die "type attendu: name_node|data_node"
  gzip -t "$archive" 2>/dev/null || die "archive gzip corrompue ou tronquée: $archive"
  listing=$(tar -tzf "$archive") || die "listing tar impossible: $archive"
  if [[ "$kind" == "name_node" ]]; then
    version_file=$(grep -Ex '\./current/VERSION|current/VERSION' <<<"$listing" | head -n 1 || true)
    [[ -n "$version_file" ]] || die "archive NameNode incomplète: current/VERSION absent"
    grep -Eq '^\./current/(fsimage_|edits_)' <<<"$listing" || \
      die "archive NameNode incomplète: aucune fsimage/edits dans current/"
  else
    version_file=$(grep -Ex '\./current/VERSION|current/VERSION' <<<"$listing" | head -n 1 || true)
    [[ -n "$version_file" ]] || die "archive DataNode incomplète: current/VERSION absent"
    grep -Eq '^\./current/BP-[^/]+/current/VERSION' <<<"$listing" || \
      die "archive DataNode incomplète: blockpool VERSION absent"
  fi
  version_text=$(tar -xOzf "$archive" "$version_file")
  if [[ "$kind" == "name_node" ]]; then
    grep -q 'storageType=NAME_NODE' <<<"$version_text" || die "VERSION ne déclare pas storageType=NAME_NODE"
  else
    grep -q 'storageType=DATA_NODE' <<<"$version_text" || die "VERSION ne déclare pas storageType=DATA_NODE"
  fi
  echo "OK archive $kind valide: $archive ($(stat -c%s "$archive") octets, $(wc -l <<<"$listing") entrées)"
}

cmd_verify() {
  [[ $# -eq 2 ]] || die "usage: verify <archive.tgz> <name_node|data_node>"
  check_archive "$1" "$2"
}

cmd_restore() {
  [[ $# -eq 3 ]] || die "usage: restore <archive.tgz> <name_node|data_node> <target-volume>"
  local archive="$1" kind="$2" target="$3" archive_dir archive_base created=0
  check_archive "$archive" "$kind"
  [[ "$target" =~ ^(mission015_restore_|restore_test_)[A-Za-z0-9_.-]+$ ]] || \
    die "volume cible refusé (préfixe mission015_restore_ ou restore_test_ requis): $target"
  if docker volume inspect "$target" >/dev/null 2>&1; then
    die "volume cible déjà existant, refus d'écrasement: $target"
  fi
  archive_dir=$(cd "$(dirname "$archive")" && pwd)
  archive_base=$(basename "$archive")
  docker volume create "$target" >/dev/null
  created=1
  restore_on_error() {
    if [[ "${created:-0}" == "1" ]]; then
      echo "Nettoyage du volume temporaire créé par cet appel: $target" >&2
      docker volume rm "$target" >/dev/null 2>&1 || true
    fi
  }
  trap restore_on_error ERR
  docker run --rm --entrypoint bash \
    -v "$target:/dst" -v "$archive_dir:/backup:ro" ubuntu:24.04 \
    -c "set -euo pipefail; tar -xzf '/backup/$archive_base' -C /dst" >/dev/null
  trap - ERR
  echo "OK archive $kind restaurée dans volume neuf $target (source non montée)"
}

case "${1:-}" in
  verify) shift; cmd_verify "$@" ;;
  restore) shift; cmd_restore "$@" ;;
  -h|--help|help|"") usage ;;
  *) die "commande inconnue: $1" ;;
esac
