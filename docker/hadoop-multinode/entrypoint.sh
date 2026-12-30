#!/usr/bin/env bash
set -euo pipefail

DATA=/home/ubuntu/.data/hadoop
ROLE="${LAB_ROLE:-}"

mkdir -p "$DATA"/{tmp,namenode,datanode,yarn/local,yarn/log,logs,pids}

format_namenode() {
    if [ ! -f "$DATA/namenode/current/VERSION" ]; then
        if [ "${ALLOW_NAMENODE_FORMAT:-0}" = "1" ]; then
            echo ">>> NameNode non formaté : formatage explicite autorisé (ALLOW_NAMENODE_FORMAT=1)"
            hdfs namenode -format -nonInteractive
        else
            echo "ERREUR: NameNode non formaté ($DATA/namenode/current/VERSION absent)." >&2
            echo "Refus de formater automatiquement. Utiliser uniquement l'initialisation explicite du labo (ALLOW_NAMENODE_FORMAT=1)." >&2
            exit 1
        fi
    fi
}

# Initialisation explicite et unique du NameNode du laboratoire (volume lab_namenode).
if [ "${1:-}" = "--format-namenode" ]; then
    if [ "$ROLE" != "master" ]; then
        echo "ERREUR: --format-namenode réservé au rôle master." >&2
        exit 1
    fi
    if [ -f "$DATA/namenode/current/VERSION" ]; then
        echo ">>> NameNode déjà formaté : aucun reformatage effectué."
        exit 0
    fi
    if [ "${ALLOW_NAMENODE_FORMAT:-0}" != "1" ]; then
        echo "ERREUR: ALLOW_NAMENODE_FORMAT=1 requis pour formater le NameNode du labo." >&2
        exit 1
    fi
    format_namenode
    exit 0
fi

case "$ROLE" in
    master)
        format_namenode
        ;;
    worker)
        ;;
    *)
        echo "ERREUR: LAB_ROLE doit valoir master ou worker (reçu: '${ROLE}')." >&2
        exit 1
        ;;
esac

start_daemons() {
    case "$ROLE" in
        master)
            echo ">>> Démarrage du NameNode"
            hdfs --daemon start namenode
            echo ">>> Démarrage du ResourceManager"
            yarn --daemon start resourcemanager
            ;;
        worker)
            echo ">>> Démarrage du DataNode"
            hdfs --daemon start datanode
            echo ">>> Démarrage du NodeManager"
            yarn --daemon start nodemanager
            ;;
    esac
}

stop_daemons() {
    case "$ROLE" in
        master)
            echo ">>> Arrêt gracieux du ResourceManager puis du NameNode"
            yarn --daemon stop resourcemanager >/dev/null 2>&1 || true
            hdfs --daemon stop namenode >/dev/null 2>&1 || true
            ;;
        worker)
            echo ">>> Arrêt gracieux du NodeManager puis du DataNode"
            yarn --daemon stop nodemanager >/dev/null 2>&1 || true
            hdfs --daemon stop datanode >/dev/null 2>&1 || true
            ;;
    esac
}

# Trap installé avant tout démarrage de démon et protégé contre une double
# invocation (trap - TERM INT).
CHILD_PID=""
cleanup() {
    trap - TERM INT
    stop_daemons
    if [ -n "$CHILD_PID" ]; then
        kill "$CHILD_PID" 2>/dev/null || true
        wait "$CHILD_PID" 2>/dev/null || true
    fi
    exit 0
}
trap cleanup TERM INT

start_daemons

# PID 1 reste ce shell pour recevoir SIGTERM/SIGINT.
"$@" &
CHILD_PID=$!
wait "$CHILD_PID"
