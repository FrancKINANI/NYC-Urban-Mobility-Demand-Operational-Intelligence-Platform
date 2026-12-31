# ADR-009 — Environnement d'exécution Docker et orchestration

- **Status:** Accepted (2026-12-15 choix Docker ; **complétée le 2026-12-29, Mission 008-A — D-02 Docker Compose, D-04 deux configurations, D-09 FastAPI + React/TypeScript/Recharts, D-15 MVP local sans auth sur `127.0.0.1`** ; **complétée le 2026-12-29, Mission 008-B — Lab B permanent double profil HDFS 128 MiB métier/1 MiB expérimental, 1 master + 2 workers, 10 volumes `lab_*` conservés, validations HDFS/YARN/WordCount/redémarrage ; référence `docs/15`**) — stack de développement auditée, stabilisée et validée le 2026-12-25 ; garde `ALLOW_NAMENODE_FORMAT=1` approuvée par l'humain le 2026-12-25 ; override systemd `TimeoutStopSec>=60s` à examiner (analyse `docs/12` §3.8, non appliqué) ; API FastAPI et cache Redis implémentés/testés (Missions 011–012), dashboard à implémenter
- **Date:** 2026-12-15 (révisé le 2026-12-22 : convention de nommage projet, WordCount Java, périmètre 2025 ; révisé le 2026-12-25 : Mission 001 — stack stabilisée et validée par 10 tests réels ; révisé le 2026-12-29 : D-02/D-04/D-09/D-15 retenues, Mission 008-A ; révisé le 2026-12-29 : Lab B permanent et double profil, Mission 008-B ; révisé le 2026-12-30 : audit global, Mission 010)
- **Décisions liées :** D-01/D-16 (2025 uniquement), D-02 (environnement), D-04 (dimensionnement HDFS), D-09 (API/dashboard), D-15 (sécurité)

## Contexte

Le projet doit démontrer HDFS, Hadoop MapReduce, MongoDB et Redis, et valider Java/YARN/HDFS via un job pilote **WordCount Java**. **D-03/D-13 (2026-12-29, closes définitivement le 2026-12-30, Mission 010)** retiennent Java MapReduce natif lisant Parquet, sans dépendance à une validation externe. L'inspection du 2026-12-15 a montré :
- Hadoop/HDFS/Java/mongosh/redis-cli absents du PATH de la machine ;
- Docker CLI/daemon 29.10.1 présents et répondant ;
- bases locales : Hadoop 3.5.0 configurée pseudo-distribuée (base de l'image projet), `apache/hadoop:3.5.0`, `mongo:8.0` (MongoDB 8.0.38), `python:3.14-slim`, `ubuntu:24.04`, `redis:8.8` ; images projet `nyc-mobility-hadoop:3.5.0` construite et `nyc-mobility-mongodb:8.0` taguée ;
- Redis `redis:8.8` présent localement et déployé ;
- ~125 GB libres sur `/home` au 2026-12-25.

Le choix de l'environnement était ouvert dans la version précédente de cette ADR. Le professeur impose par ailleurs Redis pour la démonstration (voir ADR-007).

## Décision

**D-02 est retenue : Docker Compose** pour le développement et l'exécution locale, avec une configuration de développement distincte d'une éventuelle configuration de démonstration. **D-04 (2026-12-29)** distingue deux configurations explicites : métier/dev (blocksize 128 MiB, RF adapté à l'environnement) et labo B (blocksize 1 MiB, RF=2, petit corpus synthétique).

L'inventaire détaillé des images, l'architecture réseau/volumes/healthchecks et les points restant à vérifier sont dans [`docs/12-docker-environment.md`](../12-docker-environment.md). Points structurants :

- **Image Hadoop de développement** : `nyc-mobility-hadoop:3.5.0` construite depuis `docker/hadoop/Dockerfile` sur la base `apache/hadoop:3.5.0` (JDK 17, configuration pseudo-distribuée `hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=128 MiB`, YARN local 4096 Mo / 2 vCores, `hadoop-streaming-3.5.0.jar` présent). Entrypoint : démarre `sshd`, **refuse de formater implicitement** un NameNode neuf (`ALLOW_NAMENODE_FORMAT=1` requis explicitement après diagnostic ; **garde approuvée par l'humain le 2026-12-25**), lance `start-dfs.sh`/`start-yarn.sh`, piège `SIGTERM`/`SIGINT` pour arrêter proprement YARN et HDFS ; `stop_grace_period: 30s`, `restart: unless-stopped`, `mem_limit: 8g`. Image reconstruite et validée le 2026-12-25 (`reports/evidence/mission001_docker_2026-12-25.txt`).
- **Convention projet** : images cibles `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-api:dev` ; conteneurs `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api` ; noms courts internes `hadoop`, `mongodb`, `redis`, `api` possibles dans le compose.
- **Persistance** : volumes Docker nommés `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log` (HDFS/YARN) et `mongo_data` (`/data/db`) montés et vérifiés par recréation complète le 2026-12-25 ; le volume historique `redis_data` est conservé intact mais non monté (Redis volatile). Procédure de sauvegarde/restauration dans `docs/12-docker-environment.md` §3.6 (sauvegarde tar lecture seule testée, restauration non exécutée).
- **Réseau** : réseau bridge interne dédié `nyc-mob-net` (DNS Docker vérifié le 2026-12-25) ; tous les ports (UI Hadoop 9870/9864/8088/8042, MongoDB 27017, Redis 6379) publiés sur `127.0.0.1` uniquement, aucune exposition publique.
- **MongoDB** : base locale `mongo:8.0` (MongoDB 8.0.38) ; image projet `nyc-mobility-mongodb:8.0` (tag) et conteneur `nyc-mobility-mongodb` vérifiés les 2026-12-23 et 2026-12-25 (ping, insert/read/delete, persistance, `mem_limit: 2g`, cache WiredTiger 1 Go).
- **Redis** : **obligatoire pour la démonstration (exigence du professeur)** et inclus dans la stack Docker comme service cache-aside (`nyc-mobility-redis`, image officielle `redis:8.8`, déployé et vérifié les 2026-12-23 et 2026-12-25), en **cache volatile sans persistance AOF/RDB** (`--save "" --appendonly no`, aucun volume monté, `mem_limit: 512m`). Il reste dérivé, volatil et non critique pour la disponibilité des données (MongoDB source de vérité, fallback MongoDB) ; **D-10** : TTL initial 300 s, clés avec `run_id` actif ; **cache, fallback et benchmark réel implémentés/testés en Mission 012 (2026-12-31)** (`src/cache/`, `reports/evidence/mission012-redis-benchmark.json`).
- **Contrôles de santé** : en place et vérifiés le 2026-12-25 pour Hadoop (requêtes HTTP légères JMX NameNode + REST YARN : NameNode actif, FSState Operational, DataNode vivant, RM STARTED, activeNodes ≥ 1), MongoDB (`mongosh ping`) et Redis (`redis-cli ping`) ; endpoint `/health` de l'API implémenté (Mission 011) avec statut Redis `ok`/`unavailable` (Mission 012).
- **Développement vs démonstration** : configurations/overlays séparés ; la démonstration ne prétend pas à la tolérance aux pannes multi-nœuds (RF=1 sur mono-nœud).
- **Hadoop réellement nécessaire** : NameNode/DataNode HDFS, YARN, MapReduce Java, JDK 17 pour compiler le job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) et les jobs analytiques Java (Job A/Job B, implémentés et exécutés en Mission 009) ; pas de Hive/Spark/HBase.
- **Périmètre de données** : Yellow Taxi 2025 uniquement (D-01/D-16), 12 fichiers, 48 722 602 lignes ; 2022–2024, 2026 et autres types de taxi hors MVP.
- **Service (D-09/D-15)** : API **FastAPI**, dashboard **React/TypeScript + Recharts** (Streamlit exclu) ; **MVP local sans authentification**, API/frontend sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin ; à revoir avant tout déploiement partagé/public.

## Conséquences

- **Portée vérifiée** : la stack de développement `nyc-mobility-hadoop`, `nyc-mobility-mongodb` et `nyc-mobility-redis` a été construite le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (`reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`). Un job d'exemple Hadoop fourni (`wordcount` sur corpus temporaire) a réussi sur YARN comme test d'infrastructure uniquement ; la Mission 004 (2026-12-25) a en outre ingéré les 12 fichiers 2025 + lookup dans HDFS et exécuté avec succès le job pilote WordCount Java (`application_1798188482141_0008` `SUCCEEDED`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; avant la Mission 009, les jobs Streaming analytiques et le pipeline analytique (étapes B–F) n'avaient pas été exécutés ; la Mission 009 a implémenté et exécuté la préparation B de production, les jobs Job A/Job B et la publication MongoDB (étapes B, C, D, E) ; la Mission 011 (API FastAPI lecture seule) et la Mission 012 (cache Redis avec fallback et benchmark réel) ont implémenté et testé l'API et le cache ; le dashboard et la prévision restent à implémenter.
- **D-04 (2026-12-29)** : configuration métier/dev (blocksize 128 MiB, RF adapté à l'environnement selon politique documentée) distincte du labo B (1 MiB, RF=2, corpus synthétique) ; block size ≠ splits ≠ reducers ; pas de tolérance aux pannes physiques sur un seul hôte. La politique RF est documentée (`docs/15`) et les couches dérivées ont été mesurées en Mission 009 (staging 1,06 GB, clean 1,51 GB, quarantine 2,17 MB, agrégats JSONL 1,86 GB).
- Le job pilote WordCount Java est implémenté, compilé et exécuté le 2026-12-25 (Mission 004, `SUCCEEDED`, sortie observée archivée) ; aucun résultat analytique ne peut être déclaré avant exécution réelle des jobs.
- Les benchmarks devront préciser l'environnement Docker exact et ses limites mono-nœud.
- Les ports MongoDB/Redis ne doivent pas être exposés publiquement et les secrets restent hors Git.
- Redis est déployé et son infrastructure testée (write/read/expiration, indisponibilité sans impact Hadoop/MongoDB, volatilité après recréation) ; **D-10** fixe cache-aside, TTL initial 300 s, clé avec `run_id` actif et fallback MongoDB ; les tests miss/hit/TTL/fallback et le benchmark avec l'API sont implémentés, testés sur Redis réel et démontrés en Mission 012 (2026-12-31).
- Un éventuel basculement vers un cluster école nécessiterait une révision de cette ADR.

## Alternatives

- **Cluster fourni par l'école** : pourrait être retenu plus tard si un accès est confirmé, mais le choix actuel est Docker.
- **Installation locale native de Hadoop** : plus de maintenance, écartée.
- **Traitement local Python uniquement** : ne démontre pas HDFS/Hadoop, écarté pour la livraison finale (autorisé uniquement pour les calculs de référence de tests).

## Questions ouvertes

**Aucune décision ouverte D-02/D-04/D-09/D-10/D-15** (closes le 2026-12-29 ; D-03/D-13 confirmées définitivement le 2026-12-30, Mission 010). Conditions résiduelles : override systemd à examiner (décision humaine), implémentation API/dashboard/cache avec benchmark réel, application de la sécurité locale D-15 ; aucune condition académique bloquante.
