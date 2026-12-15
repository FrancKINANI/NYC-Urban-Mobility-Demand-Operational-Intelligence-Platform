# ADR-009 — Environnement d'exécution Docker et orchestration

- **Status:** Accepted pour le choix Docker (2026-12-15) — configuration de déploiement, dimensionnement et validation d'exécution en attente (D-02/D-04)
- **Date:** 2026-12-15 (révisé le 2026-12-15)
- **Décisions liées :** D-02 (environnement), D-04 (dimensionnement HDFS)

## Contexte

Le projet doit démontrer HDFS, Hadoop Streaming, MongoDB et Redis. L'inspection du 2026-12-15 a montré :
- Hadoop/HDFS/Java/mongosh/redis-cli absents du PATH de la machine ;
- Docker CLI/daemon 29.10.1 présents et répondant ;
- images locales : `tp-hadoop:3.5.0`, `apache/hadoop:3.5.0`, `mongo:8.0`, `tp04-mongodb:8.0`, `python:3.14-slim`, `ubuntu:24.04` ;
- aucune image Redis locale ;
- 130 GB libres sur `/home`.

Le choix de l'environnement était ouvert dans la version précédente de cette ADR. Le professeur impose par ailleurs Redis pour la démonstration (voir ADR-007).

## Décision

**D-02 est retenue : Docker.** Le projet est développé et exécuté dans un environnement Docker, avec une configuration de développement distincte d'une éventuelle configuration de démonstration.

L'inventaire détaillé des images, l'architecture réseau/volumes/healthchecks et les points restant à vérifier sont dans [`docs/12-docker-environment.md`](../12-docker-environment.md). Points structurants :

- **Image Hadoop de développement** : `tp-hadoop:3.5.0` (Apache Hadoop 3.5.0, JDK 17, configuration pseudo-distribuée : `hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=128 MiB`, YARN local, `hadoop-streaming-3.5.0.jar` présent). Le script d'entrypoint formate le NameNode au premier démarrage puis lance HDFS/YARN.
- **Persistance** : volumes Docker nommés pour `/home/ubuntu/.data/hadoop/namenode` et `/home/ubuntu/.data/hadoop/datanode` (HDFS) et `/data/db` (MongoDB). Ces montages sont à mettre en œuvre et à tester.
- **Réseau** : réseau bridge interne dédié ; MongoDB/Redis non exposés publiquement ; ports UI Hadoop liés à loopback en développement.
- **MongoDB** : `mongo:8.0` ou `tp04-mongodb:8.0` (MongoDB 8.0.38).
- **Redis** : **obligatoire pour la démonstration (exigence du professeur)** et inclus dans la stack Docker comme service cache-aside ; aucune image locale trouvée au 2026-12-15, l'image officielle sera tirée lors de l'écriture du compose (tag à confirmer). Il reste non critique pour la disponibilité des données (fallback MongoDB) ; TTL/invalidation/benchmark ouverts (D-10).
- **Contrôles de santé** : à définir (HDFS/YARN prêt, `mongosh ping`, `redis-cli ping`, `/health` API).
- **Développement vs démonstration** : configurations/overlays séparés ; la démonstration ne prétend pas à la tolérance aux pannes multi-nœuds (RF=1 sur mono-nœud).
- **Hadoop réellement nécessaire** : NameNode/DataNode HDFS, YARN, MapReduce/Streaming ; pas de Hive/Spark/HBase.

## Conséquences

- **Aucune affirmation d'opérationnalité** : aucun conteneur de la stack projet n'a été démarré ni testé. Le cluster reste « prévu et décrit », pas « opérationnel ».
- Le dimensionnement HDFS (block size, réplication, nœuds) reste ouvert (D-04) ; la configuration de l'image est un point de départ de développement, pas une décision de production.
- Les benchmarks devront préciser l'environnement Docker exact et ses limites mono-nœud.
- Les ports MongoDB/Redis ne doivent pas être exposés publiquement et les secrets restent hors Git.
- Redis doit être tiré, démarré et démontré (tests miss/hit/TTL/fallback, benchmark) : le déclarer « prévu » ne suffit pas pour la soutenance.
- Un éventuel basculement vers un cluster école nécessiterait une révision de cette ADR.

## Alternatives

- **Cluster fourni par l'école** : pourrait être retenu plus tard si un accès est confirmé, mais le choix actuel est Docker.
- **Installation locale native de Hadoop** : plus de maintenance, écartée.
- **Traitement local Python uniquement** : ne démontre pas HDFS/Hadoop, écarté pour la livraison finale (autorisé uniquement pour les calculs de référence de tests).

## Questions ouvertes

D-02 (configuration de déploiement et validation d'exécution), D-04 (dimensionnement), D-10 (TTL/invalidation/tag d'image/benchmark Redis), D-03 (orchestration des jobs dans l'environnement).
