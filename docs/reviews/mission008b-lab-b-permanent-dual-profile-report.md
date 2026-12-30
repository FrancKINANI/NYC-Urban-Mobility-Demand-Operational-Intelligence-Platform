> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 008-B — Lab B permanent et double profil HDFS (métier 128 MiB / expérimental 1 MiB)

**Date :** 2026-12-29
**Statut :** **terminée — Lab B permanent validé et laissé healthy** ; double profil opérationnel ; volumes et identité NameNode conservés ; aucun commit/push.
**Preuves :** [`reports/evidence/mission008b-lab-b-validation.txt`](../../reports/evidence/mission008b-lab-b-validation.txt) (journaux complets des phases A–E)
**Référence :** [`docs/15-lab-b-reference-and-experimentation.md`](../15-lab-b-reference-and-experimentation.md)
**Documents mis à jour :** `docs/15` (nouveau), `docs/12`, `docs/10`, `docs/07`, `docs/14`, `docs/01`, `docs/03`, `docs/05`, `docs/08`, `docs/cahier-des-charges.md`, `docs/README.md`, `README.md`, `reports/README.md`, ADR-003/ADR-009, configuration `docker/hadoop-multinode/conf/{hdfs-site.xml,mapred-site.xml}`.

## 1. Objectif et garde-fous

Faire du cluster Lab B (1 master + 2 workers) l'environnement Hadoop permanent et l'environnement de comparaison, avec un **profil A métier par défaut (blocs 128 MiB, RF=2, Parquet TLC natif)** et un **profil B expérimental surchargeable par fichier (1 MiB, RF=2, corpus synthétique)**, sans toucher aux volumes ni reformater le NameNode.

Garde-fous respectés : aucun `down -v`, aucun `docker volume rm`, aucun formatage, aucun worker3/Lab C, aucun benchmark TLC complet, aucune modification du code métier, aucune modification de la stack TLC (`nyc-mobility-hadoop`, MongoDB, Redis restés `Exited (0)`), aucun commit/push.

## 2. Préflight (2026-12-29T17:22:40Z)

- Hôte : `MemAvailable=9 572 148 kB` (~9,13 GiB ≥ 7,5 GiB → **GO**), `MemTotal=16 233 672 kB`, zram 0 utilisé, PSI mémoire `some/full 0.00`, load ~3,34, disque `/home` 121 GiB libres, aucun OOM noyau depuis boot.
- 0 conteneur en marche ; 0 port labo en écoute ; 10 volumes `lab_*` présents ; image labo `nyc-mobility-hadoop-lab:3.5.0` (`b8fa4d56c2f1`) ; NameNode `VERSION` intact (`namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb`, `cTime=1798500169729`, `layoutVersion=-67`).
- Arbre propre, HEAD `e667130`.

## 3. Modifications appliquées

1. `docker/hadoop-multinode/conf/hdfs-site.xml` : `dfs.blocksize` passe de `1048576` à **`134217728`** (128 MiB, profil A par défaut) ; `dfs.replication=2` inchangé ; commentaire renvoyant à `docs/15`.
2. `docker/hadoop-multinode/conf/mapred-site.xml` : `mapreduce.input.fileinputformat.split.maxsize` passe de `1048576` à **`134217728`** ; `split.minsize=1048576` inchangé pour conserver des splits de 1 MiB sur les fichiers à blocs de 1 MiB.
3. Reconstruction de l'image labo (`docker compose -f docker-compose.lab-multinode.yml build master`) et recréation des conteneurs (`up -d --no-build`), **volumes conservés**. Valeurs effectives vérifiées dans le conteneur : `dfs.blocksize=134217728`, `dfs.replication=2`, `split.minsize=1048576`, `split.maxsize=134217728`.

Aucune autre modification d'infrastructure (limites mémoire/CPU, ports, topologie, image de dev, données TLC) n'a été faite.

## 4. Démarrage et services

- `docker compose --profile b -f docker-compose.lab-multinode.yml up -d --no-build` : rc=0 ; 3 conteneurs `healthy` en **104 s** depuis le lancement (master healthy à 58 s, workers healthy ~44 s après leur démarrage, qui attend le master healthy) ; limites effectives master 1536 MiB/1 CPU, workers 2048 MiB/1 CPU.
- NameNode `active`, safemode OFF, `FSState=Operational` ; **2 DataNodes LIVE**, 0 dead ; **2 NodeManagers RUNNING** (worker1, worker2) ; RM `activeNodes=2`, `availableMB=2048` ; `hdfs fsck /` HEALTHY.
- État HDFS initial : 12 fichiers / 15 blocs historiques (Mission 008, synthétiques 1 MiB, RF=2 après conversion explicite antérieure) vérifiés intacts, non convertis automatiquement ; 1 DataNode = 15 blocs, 7,81 MB utilisés chacun, capacité ~236 GB par DN.

## 5. Validation du double profil HDFS

| Test | Fichier | Taille | Blocs observés (`fsck`) | Blocksize (`stat %o`) | RF observé | SHA-256 local = HDFS | `fsck` |
|---|---|---|---|---|---|---|---|
| Profil A (défaut) | `/lab/profile_a_validation/input/synthetic_130mib_lines.txt` | 136 314 867 o (130 MiB, multi-lignes) | 2 × `len=134217728` + `2097139` | 134 217 728 | 2 (`Live_repl=2` sur worker1 et worker2) | `658047b8…` identique | HEALTHY |
| Profil B (surcharge `-D dfs.blocksize=1048576`) | `/lab/profile_b_validation/input/synthetic_4mib_pb.txt` | 4 194 304 o (4 MiB) | 4 × `len=1048576` | 1 048 576 | 2 (`Live_repl=2` sur les 2 DNs) | `405e5050…` identique | HEALTHY |

- Les fichiers historiques restent en blocs de 1 MiB (`synthetic_3mib.txt` : 3 × 1 MiB ; `synthetic_4mib.txt` : 4 × ~1 MiB ; RF=2), ce qui confirme qu'un changement de `dfs.blocksize` ne reconvertit pas les fichiers existants.
- Distribution des blocs : les répliques des nouveaux blocs sont présentes sur worker1 et worker2 (voir `fsck` dans les preuves).

## 6. Job pilote WordCount Java (T019a)

- Jar : `poc/wordcount/target/nyc-mobility-wordcount.jar`, SHA-256 `b1f402e1…`, copié dans `/tmp` du master pour la validation.
- **Profil B (4 MiB, 4 blocs de 1 MiB)** : `job_1798565041191_0002` **SUCCEEDED** ; 4 splits → 4 maps data-local + 1 reduce ; `Map input records=1` (fichier d'une seule ligne), `Map output records=860370`, `Combine output records=9`, `Reduce input groups=9`, sortie 101 o exacte ; comparaison avec comptage local indépendant : `B_MATCH_OK`. Compteur `Killed map tasks=1` / `Launched map tasks=5` = tentative spéculative tuée, 0 échec.
- **Profil A (130 MiB, 2 blocs de 128 MiB + queue)** : `job_1798565041191_0003` **SUCCEEDED** ; `number of splits:1` (Hadoop `SPLIT_SLOP=1,1` : 130 MiB / 128 MiB = 1,016 < 1,1 → une seule map) + 1 reduce ; `Map input records=3495253`, `Map output records=27962024`, `Reduce output records=8`, sortie 103 o exacte ; comparaison avec comptage local : `A_LINES_MATCH_OK`. Durée observée : soumission 17:37:15 → succès 17:38:40 UTC ; compteurs `Total time spent by all maps=43 676 ms`, reduce `12 092 ms`, `Peak Map Physical memory=392 392 704 o`, `Peak Reduce Physical memory=193 703 936 o`, `HDFS bytes read=136 315 008`, écrits `103 o`.
- **Incident de fixture corrigé (à noter)** : un premier fichier de test profil A de 130 MiB était constitué d'**une seule ligne sans saut de ligne** ; WordCount (TextInputFormat) a lu la ligne entière en un record et échoué (`Java heap space`, 3 tentatives, `job_…_0001 FAILED`). Cause = fixture, pas le cluster ; le fichier a été remplacé (par notre mission) par un corpus multi-lignes et le job a réussi. Aucun ajustement mémoire n'a été nécessaire.
- Un premier lancement du job A après essai avorté a aussi rencontré `FileAlreadyExistsException` (répertoire de sortie vide laissé par le job échoué) ; sortie supprimée (`-skipTrash` sur notre propre répertoire de test) puis job relancé avec succès.

## 7. Redémarrage contrôlé et persistance

- `docker compose --profile b -f docker-compose.lab-multinode.yml stop` : rc=0, 3 conteneurs `Exited (0)`, **10 volumes `lab_*` toujours présents**, `MemAvailable=9 226 488 kB` après arrêt (9 296 408 kB avant redémarrage → **GO** ≥ 7,5 GiB).
- `up -d --no-build` : rc=0, 3 conteneurs `healthy` en 92 s, `OOMKilled=false`, `RestartCount=0` ; 2 DNs LIVE, 2 NMs RUNNING, `FSState` Operational, safemode OFF.
- **Identité NameNode identique** : `VERSION` avant = après (`sha256 ca206e0743700db104a152e3c8598a85cb4d896a8fc9625ea62d1222e6d56920`, `namespaceID`/`blockpoolID`/`clusterID`/`cTime` inchangés).
- **SHA-256 identiques avant/après** pour les 6 fichiers testés (historiques `synthetic_3mib.txt`, `synthetic_4mib.txt` ; profil A/B et leurs sorties WordCount).
- `fsck /` final : 27 fichiers, 32 blocs, 100 % minimalement répliqués, replication moyenne 2.0, 0 bloc manquant/corrompu/sous-répliqué, HEALTHY ; `BlocksTotal=32`.
- Aucun OOM noyau ni conteneur (`OOMKilled=false`), swap/zram 0 utilisé.

## 8. Anomalies et points de vigilance

- **`MemAvailable` pendant le job A** : préflight GO (9,13 GiB) et pré-redémarrage GO (8,87 GiB) ; pendant le job de 130 MiB, la valeur observée a fluctué entre ~6,7 et 7,8 GB en kB (page cache du fichier de 130 MiB et activité hôte), sans swap ni OOM ; après le job et le redémarrage, `MemAvailable=8 004 536 kB` (~7,63 GiB). À surveiller avant toute charge lourde : refaire le préflight Mission 007 avant chaque nouveau job et ne pas lancer de charge parallèle.
- **Split slop Hadoop** : 130 MiB pour des blocs de 128 MiB a donné 1 split ; toute validation multi-maps en profil A doit dépasser ~141 MiB ou utiliser plusieurs fichiers.
- **`mapred job -history` indisponible** (constat Mission 008 non modifié) ; Preuves YARN via logs `hadoop jar`/compteurs et REST RM. Aucun HistoryServer ajouté.
- **`docker stats`** : le pourcentage CPU peut dépasser 100 % ponctuellement sur un conteneur limité à 1 CPU (mesure hôte multi-cœurs instantanée) ; ne pas l'interpréter comme une violation de limite.

## 9. Documentation et état final

- Nouvelle référence [`docs/15-lab-b-reference-and-experimentation.md`](../15-lab-b-reference-and-experimentation.md) : topologie, ressources, limites matérielles, double profil A/B, paramètres HDFS, métriques comparatives, méthodologie (baseline, une variable à la fois, répétitions, résultats fonctionnels identiques, limites), commandes d'exploitation.
- Mises à jour : `docs/12` (Lab B permanent, renvoi `docs/15`), `docs/10` (D-04 complétée par la politique RF et le double profil ; journal 008-B), `docs/07` (état 008-B, prochaine priorité données réelles/B de production/C), `docs/14` (Lab B, métriques/méthodologie), `README`/`docs/README`/`reports/README`, ADR-003/ADR-009 (conditions RF documentées).
- **État final laissé** : 3 conteneurs Lab B `running healthy` (environnement permanent), 10 volumes `lab_*`, TLC/`olist-postgres` inchangés `Exited (0)`, 0 nouvelle décision ouverte. Prochaine priorité : données réelles et agrégations métier (règles B de production D-05/D-06/D-14 puis jobs C Java MapReduce Parquet), pas de nouvelle expérimentation d'infrastructure non indispensable.
