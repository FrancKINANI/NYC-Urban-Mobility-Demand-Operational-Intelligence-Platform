> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 001 — Audit, stabilisation et validation de l'infrastructure Docker

**Date du rapport :** 2026-12-25 (audit initial et diagnostic phase A commencés le 2026-12-24 ; stabilisation et tests réels exécutés le 2026-12-25)
**Projet :** NYC Urban Mobility — Demand & Operational Intelligence Platform (périmètre actif 2025 uniquement)
**Périmètre :** infrastructure Docker de développement `docker-compose.dev.yml` / `docker/hadoop/` (HDFS, YARN, MongoDB, Redis) ; **aucun** traitement des 48 722 602 lignes 2025, aucune API/dashboard/analyse métier, aucun choix de mappers/reducers.
**Statut global :** **Mission réussie pour l'infrastructure de développement** — 3 services opérationnels et validés par 10 tests réels, persistance HDFS/MongoDB vérifiée, redémarrage reproductible, cause racine de l'arrêt Hadoop établie avec preuves, volumes existants préservés. Aucun échec bloquant ; points non testables/restants explicités au §10.
**Décisions humaines du 2026-12-25 :** Redis sans persistance **approuvé** ; garde `ALLOW_NAMENODE_FORMAT=1` **approuvée** ; override systemd `TimeoutStopSec>=60s` **à examiner** — procédure de démarrage/arrêt complète examinée en lecture seule (`docs/12-docker-environment.md` §3.8, `reports/evidence/mission001_host_start_stop_analysis_2026-12-25.txt`), aucune modification système appliquée.
**Preuves d'exécution :** `reports/evidence/mission001_docker_2026-12-25.txt` (commandes, sorties, statuts) ; extraits de diagnostic Phase A (journal, timeout systemd, volumes, NameNode, sauvegarde) : `reports/evidence/mission001_phaseA_2026-12-24.txt` ; examen démarrage/arrêt hôte (lecture seule, 2026-12-25) : `reports/evidence/mission001_host_start_stop_analysis_2026-12-25.txt` ; preuves antérieures conservées : `reports/evidence/docker_stack_2026-12-23.txt`.
**Documentation technique mise à jour :** `docs/12-docker-environment.md`, `docs/10-open-decisions-and-risks.md`, `docs/09-testing-and-validation-criteria.md`, `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, `docs/07-implementation-plan.md`, `docs/08-roadmap.md`, `docs/11-glossary.md`, `docs/01-project-charter.md`, `docs/03-data-feasibility-report.md`, `README.md`, `docs/README.md`, `docs/adr/ADR-003`, `ADR-006`, `ADR-007`, `ADR-009`, `docs/adr/README.md`, `specs/001-core-analytics/` (`spec`, `plan`, `research`, `quickstart`, `tasks`, contrat Redis), `diagrams/README.md`, `diagrams/docker-deployment.svg`.
**Aucun commit ni push Git effectué** (modifications locales non commitées, en attente d'autorisation).

---

## 1. Résumé exécutif

- **Diagnostic avant modification** : l'arrêt `Exited (255)` de `nyc-mobility-hadoop` le 2026-12-23 n'était **pas** un crash Hadoop ni une corruption du NameNode. Il résulte d'un **reboot de l'hôte** (22:06:19 UTC) pendant lequel `docker.service` a été tué par systemd après 5 s (`TimeoutStopUSec=5s`) car l'ancien conteneur Hadoop (entrypoint `exec sleep infinity`) ne gérait pas `SIGTERM` et ne s'arrêtait pas dans le délai. Redis et MongoDB sont sortis proprement (code 0), le volume NameNode est resté intact et aucun formatage n'a eu lieu.
- **Stabilisations appliquées** : entrypoint Hadoop avec piège `SIGTERM` et arrêt propre YARN/HDFS, garde de non-formatage du NameNode (`ALLOW_NAMENODE_FORMAT=1` requis explicitement), `restart: unless-stopped` sur les 3 services, `stop_grace_period: 30s`, healthcheck Hadoop léger vérifiant à la fois HDFS **et** YARN (JMX + REST, ~0,2 s), limites mémoire (8 Gi/2 Gi/512 Mi), cache WiredTiger MongoDB limité à 1 Go, **Redis cache volatile sans persistance** (`--save "" --appendonly no`, `redis_data` conservé intact mais non monté).
- **Validation réelle** : 10 tests exécutés avec données temporaires uniquement (HDFS, job YARN `wordcount` fourni par Hadoop, MongoDB, Redis, DNS/TCP inter-conteneurs, persistance après `down`/`up --force-recreate`, Redis arrêté, logs/healthchecks/ressources). **Tous OK** au niveau infrastructure ; 2 points explicitement non testables/restants : repli applicatif Redis (API absente) et restauration de volume.
- **Volumes** : les 7 volumes existants (`hadoop_namenode`, `hadoop_datanode`, `hadoop_logs`, `hadoop_yarn_local`, `hadoop_yarn_log`, `mongo_data`, `redis_data`) sont présents et intacts ; aucune commande destructive (`down -v`, `volume rm`, `rmi` projet) exécutée ; le NameNode n'a jamais été reformaté (`VERSION` identique avant/après, SHA-256 `2d2a09d8…`).
- **Décisions humaines du 2026-12-25** : Redis sans persistance **approuvé** ; garde `ALLOW_NAMENODE_FORMAT=1` **approuvée** ; override systemd `TimeoutStopSec>=60s` **à examiner** — procédure complète de démarrage/arrêt analysée en lecture seule (`docs/12-docker-environment.md` §3.8, `reports/evidence/mission001_host_start_stop_analysis_2026-12-25.txt`), **non appliqué** ; restent ouverts : authentification D-15, paramètres Redis D-10, confirmation de `restart: unless-stopped`. Voir §10.

---

## 2. Périmètre, documents lus et méthode

**Documents de référence lus** : `docs/05-architecture.md`, `docs/07-implementation-plan.md`, `docs/10-open-decisions-and-risks.md`, `docs/12-docker-environment.md`, `docs/adr/ADR-007-redis-cache.md`, `docs/adr/ADR-009-execution-environment-and-orchestration.md`, `specs/001-core-analytics/` (spec, plan, tasks, quickstart, research, contrats), `README.md`, preuves `reports/evidence/docker_stack_2026-12-23.txt`.

**Méthode** :
1. **Phase A — audit sans modification** : inspection de `git status`, conteneurs (`docker ps -a`, `inspect`), images, volumes, réseaux, logs conteneurs, `journalctl` (reboot/arrêt Docker du 2026-12-23 et 2026-12-24), entrypoint réellement embarqué dans l'ancienne image (`docker run --rm --entrypoint cat …`), configuration `docker-compose.dev.yml` / `docker/hadoop/*`, ressources hôte.
2. **Phase B — stabilisation ciblée** : corrections justifiées uniquement, sans toucher aux volumes ni au NameNode ; reconstruction de l'image `nyc-mobility-hadoop:3.5.0` (nouvel ID `8622e2a78cbc…`), mise à jour du compose et de l'entrypoint.
3. **Phase C — tests réels** : script reproductible exécutant 10 tests, sorties archivées dans `reports/evidence/mission001_docker_2026-12-25.txt`. L'exécution a été interrompue une fois par un redémarrage de l'outil pendant le Test 8 (juste après le `SET` Redis) ; la reprise est explicitement notée dans le fichier de preuves et tous les tests ont été complétés. Les données de test étaient identifiées (`HDFS /tmp/mission001-2026-12-25`, base MongoDB `nyc_mobility_infra_check`, clés Redis `nyc:mobility:mission001:*`) puis supprimées ; aucune donnée métier existante n'a été touchée (HDFS était vide, aucune base métier créée).
4. **Phase D — documentation** : mise à jour des docs techniques et création du présent rapport.

**Contraintes respectées** : pas de nouvelle technologie, pas de surdimensionnement, périmètre 2025 non traité, aucun choix de mappers/reducers, aucun commit/push.

---

## 3. État initial et diagnostic (Phase A)

### 3.1 État observé avant toute modification (2026-12-24 22:40 UTC)

| Élément | État observé |
|---|---|
| `nyc-mobility-hadoop` (image `nyc-mobility-hadoop:3.5.0`, ancien ID `01ca52ca9d33…`) | `Exited (255)` ; `StartedAt=2026-12-23T21:24:09Z`, `FinishedAt=2026-12-23T22:09:27Z` ; `OOMKilled=false`, `RestartCount=0`, `RestartPolicy=no`, `StopTimeout` non défini |
| `nyc-mobility-mongodb` | `Exited (0)` depuis `2026-12-23T22:06:19Z`, `RestartPolicy=no` |
| `nyc-mobility-redis` | `Exited (0)` depuis `2026-12-23T22:06:19Z`, `RestartPolicy=no` |
| Volumes | 7 volumes présents : `hadoop_namenode` (VERSION présent, `clusterID=CID-369a8b9a-…`, `cTime=1797956506034`), `hadoop_datanode`, `hadoop_logs`, `hadoop_yarn_local`, `hadoop_yarn_log`, `mongo_data`, `redis_data` ; aucun formatage à venir |
| Réseau | `nyc-mob-net` |
| Configuration | `docker-compose.dev.yml` : ports loopback, Redis `--appendonly yes --save 60 1` + volume `redis_data` monté, pas de `mem_limit`, pas de `restart`, pas de `stop_grace_period`, healthcheck Hadoop `hdfs dfsadmin … && hdfs dfs -ls /` timeout 25 s (HDFS seul) ; entrypoint Hadoop : formatage automatique si `VERSION` absent, `exec "$@"` sans piège de signal |

### 3.2 Preuves de la cause racine de l'arrêt Hadoop (code 255)

1. **Reboot de l'hôte** (journal systemd du 2026-12-23) :
   - `22:06:19` : `reboot requested from client PID 157103 ('systemctl')` → `The system will reboot now!` ; `dockerd` reçoit `Processing signal 'terminated'` ; `Stopping Docker Application Container Engine...`
   - `22:06:24` : `docker.service: State 'stop-sigterm' timed out. Killing.` ; `Killing process 5467 (dockerd) with signal SIGKILL` ; `Failed with result 'timeout'`.
   - La machine redémarre à `22:06:58` ; `dockerd` redémarre à `22:09:26` → d'où `FinishedAt=22:09:27` pour le conteneur Hadoop, marqué `Exited (255)`.
2. **`TimeoutStopUSec=5s`** confirmé sur `docker.service` (`systemctl show docker -p TimeoutStopUSec`).
3. **Ancienne image** : contenu de `/usr/local/bin/entrypoint.sh` dans l'image `01ca52ca9d33…` : se termine par `exec "$@"` (command `sleep infinity`), **aucun trap SIGTERM/SIGINT**, aucun arrêt YARN/HDFS.
4. **Comportement différencié** : MongoDB et Redis gèrent SIGTERM et sortent avec code 0 à `22:06:19` ; Hadoop, PID 1 sans gestion du signal, reste vivant ; Docker attend son arrêt (10 s par défaut), systemd tue `dockerd` à 5 s ; le conteneur est perdu/forcé et enregistré `Exited (255)` au redémarrage du daemon.
5. **Volumes intacts** : `hadoop_namenode/current/VERSION` présent et lisible, `cTime` inchangé, aucun nouveau formatage ; `OOMKilled=false`.
6. **Preuve de reproduction** : un second reboot hôte le 2026-12-24 à `22:48:45` a reproduit exactement le même timeout (`docker.service` tué à `22:48:50`) ; avec l'entrypoint corrigé, les logs conteneur montrent `>>> Signal d'arrêt reçu : arrêt de YARN et HDFS`, et la stack est remontée automatiquement au boot du 2026-12-25 08:35 (`restart: unless-stopped`).
7. **Élément distinct corrigé le 2026-12-23** (ne pas confondre avec le code 255) : le tout premier démarrage Hadoop échouait avec `ERROR: Unable to write in /home/ubuntu/.data/hadoop/logs. Aborting.` (volume `hadoop_logs` possédé par root + création de répertoires par `/bin/sh` sans brace expansion) ; corrigé par entrypoint bash + chown dans l'image. Le redémarrage suivant avait fonctionné ; le code 255 du 23 au soir est bien le reboot.

**Conclusion diagnostique :** arrêt 255 = arrêt brutal du daemon Docker lors d'un reboot hôte, aggravé par l'absence de gestion de SIGTERM dans l'ancien conteneur Hadoop et par `TimeoutStopUSec=5s` ; **pas** un crash applicatif Hadoop, **pas** une corruption NameNode, **pas** un OOM.

Extraits reconsultés en lecture seule et archivés : `reports/evidence/mission001_phaseA_2026-12-24.txt` (journal des 2026-12-23 et 2026-12-24, `TimeoutStopUSec=5s`, volumes, hash `VERSION`, sauvegarde tar, configuration finale).

### 3.3 Problèmes identifiés lors de l'audit

| Problème | Gravité | Preuve / constat | Traitement en Phase B |
|---|---|---|---|
| Conteneur Hadoop PID 1 sans piège SIGTERM (arrêt non propre, `Exited 255` au reboot) | Élevée | Ancien entrypoint `exec "$@"` ; journal reboot | Entrypoint avec `trap cleanup TERM INT` → `stop-yarn.sh`/`stop-dfs.sh` ; `stop_grace_period: 30s` |
| Aucune politique de redémarrage | Élevée | `RestartPolicy=no` ; stack restée arrêtée après reboot | `restart: unless-stopped` sur les 3 services (remontée observée au boot) |
| `docker.service` hôte `TimeoutStopUSec=5s` < arrêt Hadoop (~26–28 s) | Moyenne (résiduelle) | `systemctl show` ; `compose down` mesuré 26–28 s | Atténué (signal géré + restart policy) ; override systemd **recommandé non appliqué** (décision humaine) |
| Formatage automatique du NameNode si `VERSION` absent | Élevée (risque de perte) | Ancien entrypoint : `hdfs namenode -format` sans garde | Garde : refus explicite sauf `ALLOW_NAMENODE_FORMAT=1` |
| Persistance Redis non justifiée (cache dérivable, MongoDB source de vérité) + volume `redis_data` monté | Moyenne | Contrat/ADR Redis : jamais source de vérité ; mission : persistance seulement si justifiée | Redis `--save "" --appendonly no`, montage retiré, `redis_data` conservé intact non monté ; volatilité testée |
| Healthcheck Hadoop lourd (JVM `hdfs` 9–24 s), timeout 25 s presque atteint au démarrage, ne vérifie pas YARN | Moyenne | `docker inspect` health logs (11,8 s–24,4 s) ; `time hdfs dfsadmin` 9,4 s | Healthcheck HTTP léger JMX + REST YARN (~0,15–0,3 s) vérifiant HDFS actif/safe mode/DataNode + RM/NodeManager |
| Pas de limites mémoire / cache MongoDB non borné | Moyenne | Compose sans `mem_limit` ; YARN 4 Gi | `mem_limit` 8g/2g/512m ; MongoDB `--wiredTigerCacheSizeGB 1` ; total 10,5 Gi < 15,5 Gi |
| Documentation affirmant la persistance Redis et le formatage automatique | Faible/Moyenne | docs/12, ADR-007, contrat redis | Corrigée (§5) |
| Ports exposés ? | Faible | Tous liés à `127.0.0.1` (9870/9864/8088/8042/27017/6379) | Conservés sur loopback uniquement (diagnostic local) ; pas d'exposition publique |
| Absence d'auth MongoDB/Redis | Faible en local, décision ouverte | Images officielles sans auth dans le compose local | Non modifié (D-15 ouvert) ; documenté ; loopback uniquement |
| Absence de sauvegarde/restauration documentée | Moyenne | Aucune section auparavant | Procédure ajoutée dans `docs/12` ; sauvegarde tar NameNode testée en lecture ; restauration non testée |

---

## 4. Architecture retenue

- **Hadoop pseudo-distribué mono-conteneur** (`nyc-mobility-hadoop:3.5.0`, base `apache/hadoop:3.5.0`, JDK 17) : 1 NameNode + 1 DataNode + SecondaryNameNode + ResourceManager + NodeManager dans **un** conteneur. Ce n'est **pas** un cluster multi-nœuds ; RF=1 ; aucune tolérance aux pannes multi-nœuds. Choix conservé car adapté à la démonstration locale 2025 et conforme à ADR-009/D-04 (non tranchée).
- **MongoDB 8.0.38** : source de vérité analytique (`nyc-mobility-mongodb:8.0` = tag `mongo:8.0`), volume `mongo_data`.
- **Redis 8.8.6** : cache-asside obligatoire en démonstration (`redis:8.8`, `nyc-mobility-redis`), **volatile**, non critique pour la disponibilité des données.
- **Réseau dédié** `nyc-mob-net` ; communication interne par DNS Docker (`hadoop`, `mongodb`, `redis`) ; ports publiés seulement sur `127.0.0.1`.
- **Ressources** : hôte 4 vCPU / 15,5 GiB ; limites 8 Gi (Hadoop), 2 Gi (MongoDB), 512 Mi (Redis) ; YARN 4096 Mo / 2 vCores ; `dfs.blocksize=128 MiB`, `dfs.replication=1`.
- **Volumes** : 7 volumes nommés existants **préservés** ; Redis ne monte plus `redis_data` (conservé intact) ; NameNode non reformaté.

---

## 5. Modifications réalisées (fichiers et justifications)

| Fichier | Modification | Justification |
|---|---|---|
| `docker/hadoop/entrypoint.sh` | `trap cleanup TERM INT` → arrêt propre `stop-yarn.sh` puis `stop-dfs.sh`, puis arrêt du processus enfant ; formatage NameNode interdit par défaut sauf `ALLOW_NAMENODE_FORMAT=1` ; création de répertoires bash inchangée | Corrige la cause directe du non-arrêt propre au reboot ; empêche tout formatage silencieux du NameNode |
| `docker-compose.dev.yml` | `restart: unless-stopped` (3 services) ; `stop_grace_period: 30s` + `mem_limit: 8g` (Hadoop) ; `mem_limit: 2g` + `command: mongod --wiredTigerCacheSizeGB 1` (MongoDB) ; `mem_limit: 512m` + `command: redis-server --save "" --appendonly no`, montage `redis_data` retiré (volume déclaré conservé) ; healthcheck Hadoop léger JMX + REST YARN (`timeout 10s`) ; ports loopback conservés ; volumes existants déclarés inchangés | Redémarrage fiable, arrêt propre laissant le temps aux démons, ressources bornées sans surdimensionnement, Redis conforme à son rôle de cache volatile, healthcheck rapide couvrant HDFS+YARN |
| `docker/hadoop/Dockerfile` | Non modifié dans Mission 001 | Inchangé ; image reconstruite pour embarquer le nouvel entrypoint (`docker compose build hadoop`, `network: host`) ; nouvel ID `8622e2a78cbc…` |
| `docker/hadoop/conf/*` | Non modifiés | Configuration HDFS/YARN existante validée (RF=1, block 128 MiB, YARN 4 Gi/2 vCores, `mapreduce.framework.name=yarn`), pas de changement d'architecture |
| `docs/12-docker-environment.md` | Réécriture/mise à jour complète : exploitation, ports, volumes, env, diagnostic 255, sauvegarde/restauration, résultats 10 tests, limites | Documentation technique à jour et honnête |
| `docs/10-open-decisions-and-risks.md` | Journal 2026-12-25, statuts D-02/D-10/risques, « ce qui n'a pas été fait » | Registre central cohérent |
| `README.md`, `docs/README.md`, `docs/01-project-charter.md`, `docs/03-data-feasibility-report.md`, `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, `docs/07-implementation-plan.md`, `docs/08-roadmap.md`, `docs/09-testing-and-validation-criteria.md`, `docs/11-glossary.md` | Mise à jour des références de validation au 2026-12-25, Redis volatile, limites ; statuts V-08/V-11/V-12/V-13 et section 3bis | Cohérence documentaire |
| `docs/adr/ADR-003-hdfs-layout-and-replication.md`, `docs/adr/ADR-006-mongodb-analytical-store.md`, `docs/adr/ADR-007-redis-cache.md`, `docs/adr/ADR-009-execution-environment-and-orchestration.md`, `docs/adr/README.md`, `specs/001-core-analytics/` (`spec.md`, `plan.md`, `research.md`, `quickstart.md`, `tasks.md`, `contracts/redis-cache.md`) | Correction persistance Redis → volatile ; entrypoint garde NameNode ; validations 2026-12-25 ; maintien T019a non fait ; suppression des prérequis périmés « à tirer/à écrire » | Éviter toute contradiction avec l'implémentation testée ; décisions ouvertes inchangées |
| `diagrams/docker-deployment.svg`, `diagrams/README.md` | Mise à jour mentions 2026-12-25 / Redis volatile / persistance HDFS-MongoDB / healthchecks / volumes | Cohérence des diagrammes |
| `docs/12-docker-environment.md` §3.8, `reports/evidence/mission001_host_start_stop_analysis_2026-12-25.txt`, `docs/10-open-decisions-and-risks.md`, ADR-007/ADR-009/ADR-003, `docs/adr/README.md`, contrat Redis, présent rapport §10 | Enregistrement des décisions humaines du 2026-12-25 (Redis volatil approuvé, garde NameNode approuvée, override systemd à examiner) et de l'examen lecture seule du démarrage/arrêt hôte ; aucune modification système | Traçabilité des décisions et préparation de la décision sur `TimeoutStopSec` sans toucher à la configuration hôte |

**Ce qui n'a pas été fait volontairement** : aucune donnée 2025 chargée/traitée ; aucun job WordCount Java (T019a) ; aucun choix D-03/D-04/D-05..D-15 ; aucun `docker compose down -v` ; aucune suppression de volume/image/conteneur projet ; aucun reformatage NameNode ; aucun commit/push.

---

## 6. Configuration finale

- **Commandes** : démarrer `docker compose -f docker-compose.dev.yml up -d` ; état `docker compose -f docker-compose.dev.yml ps` ; arrêt sans destruction `docker compose -f docker-compose.dev.yml down` ; recréation à volumes constants `up -d --force-recreate` ; rebuild Hadoop `docker compose -f docker-compose.dev.yml build hadoop`. Détails et commandes de sauvegarde/restauration : `docs/12-docker-environment.md` §3.5–3.6.
- **Ports** : `127.0.0.1:9870` (NameNode UI), `:9864` (DataNode UI), `:8088` (YARN RM UI), `:8042` (NodeManager UI), `:27017` (MongoDB), `:6379` (Redis). Aucune exposition publique.
- **Variables** : `AUTO_START_HADOOP=1` (défaut) ; `ALLOW_NAMENODE_FORMAT` non défini (0 par défaut) ; variables Hadoop internes définies dans l'image ; aucun secret dans Git.
- **Volumes** : `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log`, `mongo_data` montés ; `redis_data` présent non monté ; tous créés le 2026-12-22 et préservés.
- **Healthchecks** : voir `docs/12` §3.3 (Hadoop JMX/REST YARN, MongoDB `ping`, Redis `redis-cli ping`).
- **Dockerfile Hadoop** : inchangé ; build avec `network: host` (nécessaire pour `apt` sur cette machine, DNS Docker par défaut défaillant).

---

## 7. Résultats des 10 tests réels (2026-12-25)

Preuves complètes : `reports/evidence/mission001_docker_2026-12-25.txt`. Tous les tests ont utilisé uniquement des données temporaires, supprimées ensuite.

| # | Test | Commande principale (résumé) | Sortie/observation clé | Statut |
|---|---|---|---|---|
| 1 | Démarrage / arrêt / redémarrage | `docker compose -f docker-compose.dev.yml down` puis `up -d` ; attente healthy | `down` exit 0 en **26 s** ; `up -d` + 3 `healthy` en **81 s** ; 0 occurrence de formatage NameNode dans les logs | **OK** |
| 2 | Santé / healthchecks | `docker inspect`, `hdfs dfsadmin -safemode get`, `hdfs dfsadmin -report`, `yarn node -list`, REST RM, `mongosh ping`, `redis-cli ping`, `docker port` | 3 × `running healthy`, `RestartCount=0` ; `Safe mode is OFF`, 1 DataNode live, 124,97 GB restants ; YARN `Total Nodes:1`, `activeNodes=1`, 4096 MB / 2 vCores ; Mongo `1`, Redis `PONG` ; ports tous `127.0.0.1` | **OK** |
| 3 | HDFS mkdir/put/read/rm | `hdfs dfs -mkdir -p /tmp/mission001-2026-12-25/hdfs`, `-put`, `-cat`, `-rm -r` | fichier créé, relu (`nyc mobility mission 001` / `line2`), supprimé (`No such file or directory` après `-rm`) | **OK** |
| 4 | YARN RM dispo, NM présent, job test | `yarn node -list` ; `hadoop jar /opt/hadoop/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.5.0.jar wordcount <in> <out>` ; `yarn application -status` | NM `RUNNING` ; `application_1798188112946_0001` `Final-State : SUCCEEDED` ; sortie `001 1`, `hadoop 1`, `hello 2`, `mission 1`, `world 1` | **OK** |
| 5 | MongoDB insert/read/delete | `mongosh` sur base temporaire `nyc_mobility_infra_check` | `count_before=0` ; `insertOne` acknowledged ; `findOne` relu ; `deletedCount=1` ; `count_after_delete=0` ; base supprimée | **OK** |
| 6 | Redis write/read/expiration | `redis-cli SET/GET/EXPIRE/TTL/EXISTS/CONFIG GET` | `OK`, `value-temp`, `EXPIRE 2`, TTL 2, après 3 s `EXISTS=0` ; `appendonly no`, `save` vide | **OK** |
| 7 | Communication inter-conteneurs / DNS Docker | `docker network inspect nyc-mob-net` ; DNS/TCP depuis Hadoop ; `docker run --rm --network nyc-mob-net mongo:8.0 mongosh --host mongodb` ; conteneur temporaire `redis-cli -h redis` | `mongodb -> 172.18.0.4:27017 OK`, `redis -> 172.18.0.2:6379 OK`, `hadoop -> 172.18.0.3:9870 OK` ; `mongo_intercontainer_ping=1` ; `PONG` | **OK** |
| 8 | Persistance après arrêt/recréation | écriture fichier HDFS + doc Mongo + clé Redis ; `down` puis `up -d --force-recreate` ; vérifications ; hash VERSION ; nettoyage | IDs conteneurs changés ; `down` **28 s**, `up --force-recreate` + healthy **87 s** ; HDFS `mission001-persist-check` relu ; doc MongoDB retrouvé ; Redis `EXISTS=0` (volatile attendu) ; SHA-256 `VERSION` identique (`2d2a09d8…`), 0 formatage ; données temporaires supprimées (HDFS `/tmp` nettoyé, base supprimée, clé supprimée) | **OK** (Redis volatile attendu) |
| 9 | Redis indisponible | `docker stop nyc-mobility-redis` ; vérifier Hadoop/Mongo ; `docker compose up -d redis` | Hadoop et MongoDB restent `running healthy` ; Mongo `ping=1` ; HDFS `Safe mode OFF` + YARN `activeNodes=1` ; Redis redémarré `healthy` en **6 s**, `PONG` | **OK (infra)** ; repli applicatif **non testable** (API non implémentée) |
| 10 | Logs + healthchecks + ressources | `docker compose ps`, `docker inspect`, `docker logs`, recherche FATAL/ERROR dans `hadoop_logs`, `docker stats`, `free -h`, `df -h`, `hdfs fsck /` | 3 `healthy`, `RestartCount=0` ; aucun FATAL/ERROR dans les logs Hadoop ; `hdfs fsck /` → `HEALTHY` ; stats : Hadoop 1,32 GiB/8 GiB, MongoDB 100,5 MiB/2 GiB, Redis 5,8 MiB/512 MiB ; `/home` 125 GB libres | **OK** |

**Notes d'honnêteté** : (a) l'exécution initiale du script de test a été interrompue par un redémarrage de l'outil pendant le Test 8, reprise à partir de l'état existant et notée dans les preuves ; (b) le test YARN utilise l'exemple `wordcount` fourni par Hadoop comme test d'infrastructure — il **ne remplace pas** le job pilote WordCount Java T019a (ni un choix de mappers/reducers) ; (c) le Test 9 ne prouve que la non-dépendance infrastructurelle (MongoDB/Hadoop restent opérationnels sans Redis), pas le fallback applicatif qui n'existe pas encore ; (d) le Test 8 confirme la persistance HDFS/MongoDB et la **non-persistance Redis voulue** (changement documenté, voir §10).

---

## 8. Persistance, sauvegarde et restauration

- **Persistance vérifiée** : HDFS (fichier relu après recréation complète des conteneurs), MongoDB (document relu), NameNode non reformaté (`VERSION` SHA-256 identique), volumes nommés préservés lors de `down`/`up` sans `-v`.
- **Redis** : volatil par conception ; aucune clé attendue après recréation ; le volume historique `redis_data` reste présent mais n'est plus monté (aucune perte de données critiques, MongoDB étant la source de vérité).
- **Sauvegarde documentée** : procédure tar en lecture seule via conteneur temporaire `ubuntu:24.04`, stack arrêtée ; sauvegarder ensemble `hadoop_namenode` + `hadoop_datanode` + `mongo_data` ; `redis_data` non nécessaire. Exécutée le 2026-12-25 pour `hadoop_namenode` (archive `/tmp/opencode/mission001-backups/hadoop_namenode_2026-12-25.tgz`, SHA-256 `d703ca4b…`, `tar tzf` vérifie `current/VERSION`, `fsimage`, `edits`) ; archive temporaire hors dépôt.
- **Restauration** : procédure écrite dans `docs/12-docker-environment.md` §3.6 (arrêt, remplacement du contenu d'un volume vide, redémarrage) ; **non exécutée/testée** dans la mission pour ne pas risquer les volumes existants. Alternative `mongodump`/`mongorestore` mentionnée, non exécutée.

---

## 9. Ressources, limites et problèmes restants

- **Ressources** : 4 vCPU / 15,5 GiB hôte ; limites cumulées 10,5 Gi (8 Gi Hadoop, 2 Gi MongoDB, 512 Mi Redis) ; usage observé au repos ~1,3 GiB Hadoop, ~100 MiB MongoDB, ~5,8 MiB Redis ; YARN 4096 MB / 2 vCores ; `/home` 125 GB libres. Pendant les tests, charge hôte élevée (load ~10–12) ; démarrage complet 79–84 s, arrêt 26–28 s, Redis seul ~6 s. Ce dimensionnement est volontairement sobre et devra être réévalué après mesure des couches dérivées (D-04).
- **Limites structurelles** : cluster pseudo-distribué mono-conteneur, RF=1, pas de tolérance aux pannes multi-nœuds ; une seule machine hôte ; pas de configuration de démonstration séparée ; pas d'auth MongoDB/Redis en local (D-15) ; Redis sans persistance (voulu).
- **Problème résiduel majeur** : `docker.service` conserve `TimeoutStopUSec=5s` alors que l'arrêt propre Hadoop dure ~26–28 s. Au reboot de l'hôte, systemd peut encore tuer `dockerd` avant la fin de l'arrêt ; les données restent cohérentes au redémarrage (vérifié), `restart: unless-stopped` remonte la stack, mais l'arrêt propre n'est pas garanti tant qu'un override systemd (`TimeoutStopSec>=60s`) n'est pas appliqué — hors dépôt, nécessite sudo/validation.
- **Non testé / non implémenté** : fallback applicatif Redis (API/code absents) ; restauration de volume ; job pilote WordCount Java T019a ; données 2025 dans HDFS ; benchmarks/couches dérivées ; D-10 (TTL/invalidation/benchmark) ; D-15 (auth) ; D-04 (dimensionnement) ; API/dashboard ; compose démo.
- **Documentation** : `docs/cahier-des-charges.md` et `.pdf` non régénérés (tous deux datés 2026-12-22 ; script de génération `/tmp/opencode/build_cahier.py` absent et aucun outil de conversion Markdown/PDF disponible dans l'environnement) ; à mettre à jour lors d'une prochaine passe. Les fichiers modifiés et nouveaux ne sont pas commités.

---

## 10. Recommandations et décisions nécessitant une validation humaine

### 10.1 Distinction explicite des statuts

- **Implémenté** : compose stabilisé (`restart`, `stop_grace_period`, `mem_limit`, commandes MongoDB/Redis, healthcheck HDFS+YARN, Redis volatile sans montage), entrypoint avec piège SIGTERM et garde `ALLOW_NAMENODE_FORMAT`, image Hadoop reconstruite, documentation technique et rapport.
- **Testé OK** : 10 tests réels du 2026-12-25 (démarrage, santé, HDFS, YARN job d'exemple, MongoDB, Redis + expiration, inter-conteneurs, persistance recréation, Redis indisponible infra, logs/healthchecks/ressources) ; `hdfs fsck /` HEALTHY ; `docker compose config --quiet` ; sauvegarde tar NameNode en lecture seule.
- **Échoué** : aucun échec bloquant.
- **Non testable / non exécuté** : repli applicatif Redis (pas d'API), restauration de volume, T019a WordCount Java, traitement 2025.
- **Reste à faire** : T019a WordCount Java ; chargement 2025 HDFS et mesures D-04 ; implémentation API + cache Redis avec fallback et tests D-10 ; politique/auth D-15 ; compose démo ; régénération cahier des charges/PDF ; sauvegarde périodique ; override systemd si validé.

### 10.2 Décisions à valider par l'humain

1. **Redis sans persistance AOF/RDB et `redis_data` non monté** (conserve le volume existant intact) : **approuvé par l'humain le 2026-12-25** — un cache dérivable de MongoDB ne doit pas être sauvegardé comme donnée métier. Maintenu en l'état.
2. **Garde `ALLOW_NAMENODE_FORMAT=1`** : **approuvée par l'humain le 2026-12-25** — le formatage du NameNode reste explicitement interdit par défaut ; une installation neuve devra définir cette variable après diagnostic. Maintenue en l'état.
3. **Override systemd `docker.service` `TimeoutStopSec>=60s`** : **à examiner (décision humaine du 2026-12-25), non appliqué**. Examen complet en lecture seule réalisé (`docs/12-docker-environment.md` §3.8, `reports/evidence/mission001_host_start_stop_analysis_2026-12-25.txt`) : le délai de 5 s vient du global `/etc/systemd/system.conf.d/10-faster-shutdown.conf` (`DefaultTimeoutStopSec=5s`) ; fenêtre dockerd = `max(shutdown-timeout 15 s, StopTimeout 30 s + 5 s)` = 35 s ; un drop-in `TimeoutStopSec=60s` laisse ~25 s de marge, avec impact d'arrêt hôte +~25–30 s, test reboot contrôlé et rollback documentés. Aucune modification système effectuée.
4. **Politique de redémarrage `unless-stopped`** : observée fonctionnelle après reboot (remontée automatique du 2026-12-25) ; confirmation explicite qu'elle convient au poste de travail non encore donnée.
5. **Authentification MongoDB/Redis (D-15)** et paramètres Redis (TTL/invalidation/benchmark, D-10) : restent ouverts, à trancher avant API/démonstration.
6. **Commit/push Git** : modifications locales en attente ; ne rien commiter/pousser sans autorisation.

---

### Annexe — Fichiers modifiés / créés dans la mission (état local, non commité)

- Modifiés (25 fichiers suivis ; certains portaient déjà des modifications de la passe documentaire antérieure) : `README.md`, `diagrams/README.md`, `diagrams/docker-deployment.svg`, `docs/01-project-charter.md`, `docs/03-data-feasibility-report.md`, `docs/05-architecture.md`, `docs/06-data-schemas-and-api.md`, `docs/07-implementation-plan.md`, `docs/08-roadmap.md`, `docs/09-testing-and-validation-criteria.md`, `docs/10-open-decisions-and-risks.md`, `docs/11-glossary.md`, `docs/12-docker-environment.md`, `docs/README.md`, `docs/adr/ADR-003-hdfs-layout-and-replication.md`, `docs/adr/ADR-006-mongodb-analytical-store.md`, `docs/adr/ADR-007-redis-cache.md`, `docs/adr/ADR-009-execution-environment-and-orchestration.md`, `docs/adr/README.md`, `specs/001-core-analytics/contracts/redis-cache.md`, `specs/001-core-analytics/plan.md`, `specs/001-core-analytics/quickstart.md`, `specs/001-core-analytics/research.md`, `specs/001-core-analytics/spec.md`, `specs/001-core-analytics/tasks.md`.
- Nouveaux (non suivis) : `docker-compose.dev.yml`, `docker/hadoop/Dockerfile`, `docker/hadoop/entrypoint.sh`, `docker/hadoop/conf/*`, `reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt`, `reports/evidence/mission001_phaseA_2026-12-24.txt`, `reports/evidence/mission001_host_start_stop_analysis_2026-12-25.txt`, `docs/reviews/audit-infrastructure-docker-2026-12-25.md`.
