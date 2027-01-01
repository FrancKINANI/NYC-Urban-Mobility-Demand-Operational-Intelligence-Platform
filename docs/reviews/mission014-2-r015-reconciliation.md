# Mission 014.2 — Lot A : réconciliation R-015 (restauration MongoDB / HDFS)

**Date :** 2027-01-01  
**Base de départ :** `main` HEAD `993985a`  
**Nature :** audit documentaire et des preuves existantes, sans écriture de données, sans démarrage du Lab B, sans opération sur les volumes.  
**Rapport lié :** [`technical-debt-and-reservations-register.md`](technical-debt-and-reservations-register.md)

---

## 1. Constat initial

La réserve **R-015** était enregistrée comme `CLOSED` avec la formulation :

> « Restauration MongoDB réelle […] ; restauration de volumes HDFS toujours non testée. »

Ce statut mélangeait deux capacités distinctes :

1. la **restauration MongoDB**, démontrée par une preuve réelle ;
2. la **restauration HDFS**, documentée mais jamais exécutée.

La Mission 014.2 sépare donc R-015 en **R-015a** et **R-015b**.

---

## 2. A1 — MongoDB : preuves existantes (R-015a)

Source unique vérifiée : `reports/evidence/mission014-1/reliability-scenarios.json`, scénario `R-015/R-016`, produit par `scripts/verify_reliability.py`.

| Élément | Valeur observée dans la preuve |
|---|---|
| Base source | `nyc_mobility` |
| Base cible temporaire | `nyc_mobility_restore_test_00f0d593` |
| Archive | `132 011 982` octets (125,9 MB), `mongodump --gzip --archive` à chaud |
| Durée dump | `23,803 s` |
| Durée restauration | `133,122 s` (`mongorestore`) |
| Collections restaurées | `demand_hourly_zone` 1 430 167 ; `performance_hourly_zone` 1 430 167 ; `od_flows` 4 349 888 ; `forecast_hourly_zone` 6 288 ; `zones` 265 ; `pipeline_runs` 1 |
| Comptages identiques | `counts_match = true` |
| `dbHash` identiques | `dbhash_match = true` (6/6 collections) |
| Index identiques | `indexes_match = true` (6/6 collections, noms vérifiés) |
| Source inchangée | `source_unchanged_counts = true`, `source_unchanged_dbhash = true` |
| Nettoyage | `restore_db_dropped = true`, `archive_removed = true` |
| Verdict du scénario | `PASS` |

`dbHash` par collection (source et cible identiques) : `demand_hourly_zone` `3005950b56b6fddb6788c9e5be3fbc64`, `forecast_hourly_zone` `bdda316ea6f7f88dfdd963839b12a6d6`, `od_flows` `ecf654e901d7d32b65449e52fa47af2e`, `performance_hourly_zone` `9f850df7536a459cdcc2f0388df5549a`, `pipeline_runs` `5563c32b95d5bcea7bdfeae93638011d`, `zones` `342028f12bbf13b1889a3931219bda72`.

**Conclusion A1 :** les preuves sont suffisantes et ciblent une restauration isolée, sans modification de la source. **R-015a reste `CLOSED`**, sans réexécution inutile de la restauration.

---

## 3. A2 — HDFS : état réel des procédures et preuves (R-015b)

Audit en lecture seule de `docs/12-docker-environment.md` §3.2, §3.6, §3.6.1 et §5, et recherche des scripts de restauration dans `scripts/`.

### 3.1 Ce qui existe

- Volumes HDFS nommés et persistants : `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log` ; volumes Lab B `lab_*` distincts.
- Procédure de sauvegarde documentée : conteneurs arrêtés, `tar` en lecture seule des volumes `hadoop_namenode` et `hadoop_datanode` **ensemble**, vérification `sha256sum`, stockage hors dépôt.
- Procédure de restauration documentée (exemple `docker run … tar xzf …`) mais explicitement signalée comme **sensible, à valider, non exécutée**.
- Une seule sauvegarde HDFS a été testée le 2026-12-25 : archive `tar` du volume `hadoop_namenode` en lecture seule, contrôle `tar tzf` (`current/VERSION`, `fsimage`, `edits`). Aucune restauration n'a été lancée.
- Aucun script dédié de restauration HDFS n'existe dans `scripts/` ; seuls `mongodump`/`mongorestore` sont automatisés dans `scripts/verify_reliability.py`.

### 3.2 Ce qui n'existe pas (preuve négative)

- Aucune archive HDFS restaurée dans un volume temporaire ou un cluster isolé.
- Aucune vérification post-restauration HDFS (identité NameNode `VERSION`/`namespaceID`/`clusterID`, `fsck`, comptages de fichiers/blocs, lecture de fichiers, `hdfs dfs -ls`).
- Aucune preuve de restauration conjointe NameNode + DataNode.
- La procédure existe donc uniquement à l'état de **documentation**, ce qui ne constitue pas une démonstration.

### 3.3 Garde-fous respectés pendant la Mission 014.2

- Aucun démarrage du Lab B (`docker-compose.lab-multinode.yml` non lancé).
- Aucune suppression, réinitialisation, recréation ou reformatage de volume.
- Aucun accès en écriture aux volumes HDFS ou MongoDB.
- Aucun test de restauration n'a été simulé ; **aucune preuve n'est inventée**.

---

## 4. Décision de registre

| ID | Ancien statut | Nouveau statut | Justification | Preuve | Critère de fermeture |
|---|---|---|---|---|---|
| R-015a | R-015 `CLOSED` (mélange MongoDB/HDFS) | **CLOSED** | Restauration MongoDB réelle, isolée, vérifiée (`counts`/`dbHash`/index) et source intacte | `reports/evidence/mission014-1/reliability-scenarios.json` (scénario `R-015/R-016`) | Déjà satisfait |
| R-015b | R-015 `CLOSED` (implicite) | **OPEN** | Restauration de volumes HDFS non démontrée ; seule la sauvegarde `tar` en lecture seule a été vérifiée. Risque : capacité de reprise HDFS non prouvée en cas de sinistre du NameNode/DataNode | `docs/12-docker-environment.md` §3.6/§3.6.1 ; absence de preuve dans `reports/evidence/` | Restauration réelle de `hadoop_namenode` + `hadoop_datanode` (ou volumes `lab_*`) dans une cible temporaire isolée, sans toucher aux volumes source, avec vérifications `VERSION`/`fsck`/fichiers/blocs et nettoyage de la cible |

**Impact conservé :** la sauvegarde HDFS est possible et documentée, mais une restauration réelle reste à démontrer. Cette limite est desormais visible (`OPEN`) et ne peut plus être masquée par la clôture MongoDB. La condition de reprise implique un environnement temporaire et une validation préalable ; le Lab B n'est pas démarré dans le cadre de cette mission.

---

## 5. Verdict du lot A

- **R-015a : CLOSED** (preuves suffisantes, conservées telles quelles).
- **R-015b : OPEN** (limite explicitement conservée, preuve manquante identifiée).
- Aucune modification de données, aucun volume touché, aucun test de restauration simulé.
