# ADR-009 — Environnement d'exécution Docker et orchestration

- **Status:** Accepted pour le choix Docker (2026-12-15) — stack de développement auditée, stabilisée et validée le 2026-12-25 ; garde `ALLOW_NAMENODE_FORMAT=1` approuvée par l'humain le 2026-12-25 ; override systemd `TimeoutStopSec>=60s` à examiner (analyse `docs/12` §3.8, non appliqué) ; dimensionnement D-04, configuration de démonstration et API à venir
- **Date:** 2026-12-15 (révisé le 2026-12-22 : convention de nommage projet, WordCount Java, périmètre 2025 ; révisé le 2026-12-25 : Mission 001 — stack stabilisée et validée par 10 tests réels)
- **Décisions liées :** D-01 (2025 uniquement, tranchée), D-02 (environnement), D-04 (dimensionnement HDFS)

## Contexte

Le projet doit démontrer HDFS, Hadoop Streaming, MongoDB et Redis, et valider Java/YARN/HDFS via un job pilote **WordCount Java**. L'inspection du 2026-12-15 a montré :
- Hadoop/HDFS/Java/mongosh/redis-cli absents du PATH de la machine ;
- Docker CLI/daemon 29.10.1 présents et répondant ;
- bases locales : Hadoop 3.5.0 configurée pseudo-distribuée (base de l'image projet), `apache/hadoop:3.5.0`, `mongo:8.0` (MongoDB 8.0.38), `python:3.14-slim`, `ubuntu:24.04`, `redis:8.8` ; images projet `nyc-mobility-hadoop:3.5.0` construite et `nyc-mobility-mongodb:8.0` taguée ;
- Redis `redis:8.8` présent localement et déployé ;
- ~125 GB libres sur `/home` au 2026-12-25.

Le choix de l'environnement était ouvert dans la version précédente de cette ADR. Le professeur impose par ailleurs Redis pour la démonstration (voir ADR-007).

## Décision

**D-02 est retenue : Docker.** Le projet est développé et exécuté dans un environnement Docker, avec une configuration de développement distincte d'une éventuelle configuration de démonstration.

L'inventaire détaillé des images, l'architecture réseau/volumes/healthchecks et les points restant à vérifier sont dans [`docs/12-docker-environment.md`](../12-docker-environment.md). Points structurants :

- **Image Hadoop de développement** : `nyc-mobility-hadoop:3.5.0` construite depuis `docker/hadoop/Dockerfile` sur la base `apache/hadoop:3.5.0` (JDK 17, configuration pseudo-distribuée `hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=128 MiB`, YARN local 4096 Mo / 2 vCores, `hadoop-streaming-3.5.0.jar` présent). Entrypoint : démarre `sshd`, **refuse de formater implicitement** un NameNode neuf (`ALLOW_NAMENODE_FORMAT=1` requis explicitement après diagnostic ; **garde approuvée par l'humain le 2026-12-25**), lance `start-dfs.sh`/`start-yarn.sh`, piège `SIGTERM`/`SIGINT` pour arrêter proprement YARN et HDFS ; `stop_grace_period: 30s`, `restart: unless-stopped`, `mem_limit: 8g`. Image reconstruite et validée le 2026-12-25 (`reports/evidence/mission001_docker_2026-12-25.txt`).
- **Convention projet** : images cibles `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-api:dev` ; conteneurs `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api` ; noms courts internes `hadoop`, `mongodb`, `redis`, `api` possibles dans le compose.
- **Persistance** : volumes Docker nommés `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log` (HDFS/YARN) et `mongo_data` (`/data/db`) montés et vérifiés par recréation complète le 2026-12-25 ; le volume historique `redis_data` est conservé intact mais non monté (Redis volatile). Procédure de sauvegarde/restauration dans `docs/12-docker-environment.md` §3.6 (sauvegarde tar lecture seule testée, restauration non exécutée).
- **Réseau** : réseau bridge interne dédié `nyc-mob-net` (DNS Docker vérifié le 2026-12-25) ; tous les ports (UI Hadoop 9870/9864/8088/8042, MongoDB 27017, Redis 6379) publiés sur `127.0.0.1` uniquement, aucune exposition publique.
- **MongoDB** : base locale `mongo:8.0` (MongoDB 8.0.38) ; image projet `nyc-mobility-mongodb:8.0` (tag) et conteneur `nyc-mobility-mongodb` vérifiés les 2026-12-23 et 2026-12-25 (ping, insert/read/delete, persistance, `mem_limit: 2g`, cache WiredTiger 1 Go).
- **Redis** : **obligatoire pour la démonstration (exigence du professeur)** et inclus dans la stack Docker comme service cache-aside (`nyc-mobility-redis`, image officielle `redis:8.8`, déployé et vérifié les 2026-12-23 et 2026-12-25), en **cache volatile sans persistance AOF/RDB** (`--save "" --appendonly no`, aucun volume monté, `mem_limit: 512m`). Il reste non critique pour la disponibilité des données (fallback MongoDB) ; fallback applicatif, TTL/invalidation/benchmark ouverts (D-10).
- **Contrôles de santé** : en place et vérifiés le 2026-12-25 pour Hadoop (requêtes HTTP légères JMX NameNode + REST YARN : NameNode actif, FSState Operational, DataNode vivant, RM STARTED, activeNodes ≥ 1), MongoDB (`mongosh ping`) et Redis (`redis-cli ping`) ; endpoint `/health` de l'API à implémenter avec l'API.
- **Développement vs démonstration** : configurations/overlays séparés ; la démonstration ne prétend pas à la tolérance aux pannes multi-nœuds (RF=1 sur mono-nœud).
- **Hadoop réellement nécessaire** : NameNode/DataNode HDFS, YARN, MapReduce/Streaming, JDK 17 pour compiler et exécuter le job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) ; pas de Hive/Spark/HBase.
- **Périmètre de données** : 2025 uniquement (D-01), 12 fichiers, 48 722 602 lignes ; 2022–2024 différé.

## Conséquences

- **Portée vérifiée** : la stack de développement `nyc-mobility-hadoop`, `nyc-mobility-mongodb` et `nyc-mobility-redis` a été construite le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (`reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`). Un job d'exemple Hadoop fourni (`wordcount` sur corpus temporaire) a réussi sur YARN comme test d'infrastructure uniquement ; la Mission 004 (2026-12-25) a en outre ingéré les 12 fichiers 2025 + lookup dans HDFS et exécuté avec succès le job pilote WordCount Java (`application_1798188482141_0008` `SUCCEEDED`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; les jobs Streaming analytiques et le pipeline analytique (étapes B–F) restent non exécutés ; ne pas étendre cette preuve au-delà de la stack de développement.
- Le dimensionnement HDFS (block size, réplication, nœuds) reste ouvert (D-04) ; la configuration de l'image est un point de départ de développement, pas une décision de production.
- Le job pilote WordCount Java est implémenté, compilé et exécuté le 2026-12-25 (Mission 004, `SUCCEEDED`, sortie observée archivée) ; aucun résultat analytique ne peut être déclaré avant exécution réelle des jobs.
- Les benchmarks devront préciser l'environnement Docker exact et ses limites mono-nœud.
- Les ports MongoDB/Redis ne doivent pas être exposés publiquement et les secrets restent hors Git.
- Redis est déployé et son infrastructure testée (write/read/expiration, indisponibilité sans impact Hadoop/MongoDB, volatilité après recréation) ; le cache-aside et le fallback applicatif avec l'API (tests miss/hit/TTL/fallback, benchmark) restent à implémenter et démontrer.
- Un éventuel basculement vers un cluster école nécessiterait une révision de cette ADR.

## Alternatives

- **Cluster fourni par l'école** : pourrait être retenu plus tard si un accès est confirmé, mais le choix actuel est Docker.
- **Installation locale native de Hadoop** : plus de maintenance, écartée.
- **Traitement local Python uniquement** : ne démontre pas HDFS/Hadoop, écarté pour la livraison finale (autorisé uniquement pour les calculs de référence de tests).

## Questions ouvertes

D-04 (dimensionnement), D-10 (fallback applicatif/TTL/invalidation/benchmark Redis), D-15 (authentification), D-03 (orchestration des jobs dans l'environnement).
