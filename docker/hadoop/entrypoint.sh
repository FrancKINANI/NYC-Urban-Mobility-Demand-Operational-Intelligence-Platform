#!/usr/bin/env bash
set -euo pipefail

DATA=/home/ubuntu/.data/hadoop
mkdir -p "$DATA"/{tmp,namenode,datanode,yarn/local,yarn/log,logs,pids}

# Arrêt propre sur SIGTERM/SIGINT (docker stop, compose down, arrêt système).
# Trap installé avant tout démarrage de démon et protégé contre une double
# invocation (trap - TERM INT) pour éviter deux arrêts concurrents.
CHILD_PID=""
cleanup() {
    trap - TERM INT
    echo ">>> Signal d'arrêt reçu : arrêt de YARN et HDFS"
    if [ "${AUTO_START_HADOOP:-1}" = "1" ]; then
        stop-yarn.sh >/dev/null 2>&1 || true
        stop-dfs.sh >/dev/null 2>&1 || true
    fi
    if [ -n "$CHILD_PID" ]; then
        kill "$CHILD_PID" 2>/dev/null || true
        wait "$CHILD_PID" 2>/dev/null || true
    fi
    exit 0
}
trap cleanup TERM INT

# Serveur SSH local : nécessaire aux scripts start-dfs.sh / start-yarn.sh.
sudo mkdir -p /run/sshd
sudo chmod 0755 /run/sshd
sudo /usr/sbin/sshd

# Un NameNode non formaté n'est jamais formaté implicitement : un formatage
# efface les métadonnées. Il exige une action explicite (ALLOW_NAMENODE_FORMAT=1).
if [ ! -f "$DATA/namenode/current/VERSION" ]; then
    if [ "${ALLOW_NAMENODE_FORMAT:-0}" = "1" ]; then
        echo ">>> NameNode non formaté : formatage explicite autorisé (ALLOW_NAMENODE_FORMAT=1)"
        hdfs namenode -format -nonInteractive
    else
        echo "ERREUR: NameNode non formaté ($DATA/namenode/current/VERSION absent)." >&2
        echo "Refus de formater automatiquement. Vérifier le volume hadoop_namenode puis, pour une installation neuve uniquement, définir ALLOW_NAMENODE_FORMAT=1." >&2
        exit 1
    fi
fi

# Démarrage automatique des démons (AUTO_START_HADOOP=0 pour le désactiver).
if [ "${AUTO_START_HADOOP:-1}" = "1" ]; then
    echo ">>> Démarrage HDFS"
    start-dfs.sh
    echo ">>> Démarrage YARN"
    start-yarn.sh
fi

# PID 1 doit rester le shell pour recevoir les signaux : la commande tourne en arrière-plan.
"$@" &
CHILD_PID=$!
wait "$CHILD_PID"
