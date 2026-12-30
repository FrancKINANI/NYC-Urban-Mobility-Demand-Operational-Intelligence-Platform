> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 006-C — Correction et validation des healthchecks Hadoop workers

- **Statut** : **Mission 006-C validée** — les healthchecks worker1/worker2/worker3 sont corrigés de façon identique et la sonde corrigée a été validée statiquement puis dynamiquement sur A_lab (master + worker1).
- **Fenêtre d'exécution** : 2026-12-29 00:23 UTC → 00:29:50 UTC.
- **Périmètre respecté** : modification de `docker-compose.lab-multinode.yml` uniquement ; aucun démarrage de worker2/worker3 ni de B/C ; TLC restés arrêtés ; aucun benchmark, aucun job MapReduce supplémentaire ; aucun rebuild d'image ; aucun formatage NameNode ; aucune suppression de volume/réseau ; aucun commit/push.
- **État final** : A_lab arrêté proprement (`docker compose ... stop`, sans suppression), master et worker1 `Exited (0)`, OOM=false, volumes `lab_*` intacts, TLC arrêtés et inchangés.
- **Preuves** : [`reports/evidence/mission006c-worker-healthcheck-validation.txt`](../../reports/evidence/mission006c-worker-healthcheck-validation.txt).
- **Références** : [`mission006-alab-milestone-report.md`](mission006-alab-milestone-report.md), [`mission006b-preflight-and-stabilization.md`](mission006b-preflight-and-stabilization.md), [`mission005-multinode-hadoop-study.md`](mission005-multinode-hadoop-study.md).

---

## 1. Résumé pour revue

1. **Diagnostic confirmé** : le worker était fonctionnel (`DataNode` LIVE, `NodeManager` `RUNNING`), mais l'ancienne sonde cherchait `"ActorState":"RUNNING"` au premier niveau du JSON JMX. Hadoop 3.5.0 expose ce champ **échappé à l'intérieur de la chaîne `BPServiceActorInfo`**, d'où un faux négatif `unhealthy`.
2. **Correction** : parsing JSON robuste avec `jq -e` (déjà présent dans l'image, aucune dépendance ajoutée). La sonde décode `BPServiceActorInfo` via `fromjson`, exige un acteur `ActorState == "RUNNING"` dans le bean `DataNodeInfo`, puis exige strictement `nodeInfo.nodeHealthy == true` côté NodeManager. Toute erreur réseau/HTTP, réponse vide, JSON invalide ou état non sain fait échouer la sonde.
3. **Trois workers identiques** : worker1, worker2 et worker3 ont exactement la même commande rendue par Compose (SHA-256 identique). Les paramètres `interval 10s`, `timeout 10s`, `retries 12`, `start_period 60s` sont conservés ; healthcheck master, YARN et limites mémoire/CPU inchangés.
4. **Tests statiques** : 11/11 scénarios PASS dans l'image `nyc-mobility-hadoop-lab:3.5.0` sur serveur mock loopback, dont état `RUNNING`, état `CONNECTING`, réponses vides, JSON invalides, bean absent, NodeManager non sain et endpoints injoignables.
5. **Validation dynamique A_lab** : préflight GO (marge 6,36 GiB ≥ 2 GiB) ; master `healthy` en ~105 s, worker1 `healthy` en ~72 s après son démarrage ; aucune OOM ni seuil mémoire franchi.
6. **Vérifications indépendantes** : 1 DataNode `LIVE` (`worker1`), 1 NodeManager `RUNNING`, REST NodeManager `nodeHealthy=true`, `FSState=Operational`, `fsck /` HEALTHY (6 fichiers, 7 blocs, 0 manquant, 0 sous-répliqué), `clusterID` et `namespaceID` inchangés.
7. **Arrêt propre** : `stop` rc=0, master/worker1 `Exited (0)`, OOM=false, 6 volumes `lab_*` intacts, TLC intacts, `MemAvailable` final ≈ 9,64 GiB, aucun port labo en écoute.

---

## 2. Baseline Git et état initial du working tree

```text
HEAD initial : e5e08beb29586b31732c091036685a7877538ff4
               2026-12-29T00:18:56Z
               feat: add milestone report and validation evidence for Mission 006 A_lab
Historique :
  eea65a4c49273605811c02405142dbbd838d5975 | 2026-12-28T23:45:23Z
  4de218807b021a6729c8758c19d6e9d1fdc6b5a5 | 2026-12-28T23:37:20Z
Working tree au début de 006-C : propre (git status --short vide).
```

- Seul fichier de configuration modifié : `docker-compose.lab-multinode.yml`.
- Image labo conservée sans rebuild : `nyc-mobility-hadoop-lab:3.5.0`, ID `b8fa4d56c2f1`, 2.18 GB, créée le 2026-12-28 23:22:17Z.
- Fichiers inchangés : `docker/hadoop-multinode/` (YARN/HDFS/config), `docker-compose.dev.yml`.

---

## 3. Diagnostic exact du faux négatif

### 3.1 Ancienne commande

```sh
curl -fsS --max-time 3 'http://localhost:9864/jmx?qry=Hadoop:service=DataNode,name=DataNodeInfo' \
  | grep -Eq '"ActorState"[[:space:]]*:[[:space:]]*"RUNNING"' \
  && curl -fsS --max-time 3 'http://localhost:8042/ws/v1/node/info' \
  | grep -q '"nodeHealthy":true'
```

### 3.2 Réponse réelle Hadoop 3.5.0

Extrait de la réponse JMX réelle relevée pendant 006-C :

```json
{
  "beans": [{
    "name": "Hadoop:service=DataNode,name=DataNodeInfo",
    "DatanodeHostname": "worker1",
    "BPServiceActorInfo": "[{\"maxDataLength\":\"134217728\",\"LastHeartbeat\":\"2\",\"ActorState\":\"RUNNING\",\"NamenodeAddress\":\"master:9000\",\"BlockPoolID\":\"BP-641149703-172.19.0.2-1798500169630\",\"isSlownode\":\"false\",\"maxBlockReportSize\":\"75\",\"NamenodeHaState\":\"active\",\"LastHeartbeatResponseTime\":\"2\",\"LastBlockReport\":\"88\"}]",
    "ClusterId": "CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb"
  }]
}
```

`ActorState` n'est pas un champ de premier niveau : il est encodé dans la **chaîne JSON échappée** `BPServiceActorInfo`. L'ancien `grep` cherchait `"ActorState":"RUNNING"` non échappé, donc échouait systématiquement (rc=1) avant même d'atteindre la vérification `nodeHealthy`. Le NodeManager répondait bien `nodeHealthy: true` et le DataNode était LIVE : c'était un **faux négatif de sonde**, pas une panne de service.

### 3.3 Outils disponibles dans l'image

Vérifiés via un conteneur one-shot `--rm --network none` sur l'image existante :

| Outil | Présence | Version |
|---|---|---|
| `python3` | `/usr/bin/python3` | 3.12.3 |
| `jq` | `/usr/bin/jq` | 1.7 |
| `curl` | `/usr/bin/curl` | 8.5.0 |
| `grep` / `sed` / `awk` | présents | GNU grep 3.11 |
| `bash` / `sh` | présents | — |

Aucune dépendance système n'a été ajoutée : `jq` est déjà présent dans l'image.

---

## 4. Solution technique retenue et justification

### 4.1 Commande finale (identique worker1/worker2/worker3)

```sh
curl -fsS --max-time 3 'http://localhost:9864/jmx?qry=Hadoop:service=DataNode,name=DataNodeInfo' \
  | jq -e '[.beans[]? | select(.name == "Hadoop:service=DataNode,name=DataNodeInfo") | .BPServiceActorInfo | fromjson | .[]? | select(.ActorState == "RUNNING")] | length > 0' >/dev/null \
  && curl -fsS --max-time 3 'http://localhost:8042/ws/v1/node/info' \
  | jq -e '.nodeInfo.nodeHealthy == true' >/dev/null
```

Dans le Compose, la commande est écrite en bloc littéral YAML sous `CMD-SHELL` :

```yaml
    healthcheck:
      test:
        - CMD-SHELL
        - |
          curl -fsS --max-time 3 'http://localhost:9864/jmx?qry=Hadoop:service=DataNode,name=DataNodeInfo' | jq -e '[.beans[]? | select(.name == "Hadoop:service=DataNode,name=DataNodeInfo") | .BPServiceActorInfo | fromjson | .[]? | select(.ActorState == "RUNNING")] | length > 0' >/dev/null &&
          curl -fsS --max-time 3 'http://localhost:8042/ws/v1/node/info' | jq -e '.nodeInfo.nodeHealthy == true' >/dev/null
      interval: 10s
      timeout: 10s
      retries: 12
      start_period: 60s
```

### 4.2 Justification

- **Plus de regex sur du JSON échappé** : `jq` parse le JSON, puis `fromjson` décode `BPServiceActorInfo` et sélectionne le champ `ActorState` sur des objets réels.
- **DataNode** : le bean `DataNodeInfo` doit exister et contenir au moins un acteur `ActorState == "RUNNING"` ; bean absent, tableau vide ou état `CONNECTING` ⇒ échec.
- **NodeManager** : `nodeHealthy` doit être strictement le booléen JSON `true` (le test `is true` via `== true` rejette la chaîne `"true"`).
- **Échec par défaut** : `curl -fsS --max-time 3` échoue sur erreur HTTP/réseau ; une réponse vide ou un JSON invalide donne un code `jq -e` non nul (4 ou 5) ; aucun cas ne retourne 0 par défaut.
- **Pas de variables shell `$...`** : évite l'interpolation Compose. Une première ébauche utilisait `dn=$(curl ...)` et `printf '%s' "$dn"` ; `docker compose config` a émis `The "dn" variable is not set. Defaulting to a blank string.` et aurait vidé la commande. Elle a été remplacée par les pipelines directs, puis le rendu Compose a été vérifié sans warning ni `$`.
- **Dépendances** : uniquement `curl` et `jq`, déjà présents dans l'image ; aucun ajout système, aucun rebuild.
- **Paramètres conservés** : `interval 10s`, `timeout 10s`, `retries 12`, `start_period 60s` ; limites inchangées (master 1536m / 1.5 GiB / 1.0 CPU ; worker1 2048m / 2 GiB / 1.0 CPU). Healthcheck master non modifié.

---

## 5. Validation statique (Phase C)

### 5.1 Syntaxe et rendu Compose

- Chargement YAML via PyYAML : OK, services `master`, `worker1`, `worker2`, `worker3`.
- `docker compose --profile b --profile c -f docker-compose.lab-multinode.yml config -q` : rc=0, aucun warning, aucun conteneur démarré.
- Empreintes SHA-256 des commandes healthcheck rendues :

```text
worker1 sha256=1138598fce2a1339f6a02a7172f9cfbfd1a293098bb66c98751080793014f2c5
worker2 sha256=1138598fce2a1339f6a02a7172f9cfbfd1a293098bb66c98751080793014f2c5
worker3 sha256=1138598fce2a1339f6a02a7172f9cfbfd1a293098bb66c98751080793014f2c5
equality=true
```

- Comparaison avec HEAD : `master_hc_identical=True` ; pour worker1/2/3, seul `healthcheck` change, les paramètres `interval/timeout/retries/start_period` sont identiques.

### 5.2 Tests de la commande exacte dans l'image

Méthode : conteneur one-shot `docker run --rm --network none` sur `nyc-mobility-hadoop-lab:3.5.0`, serveur mock Python en loopback sur `127.0.0.1:9864` et `127.0.0.1:8042`, commande exacte rendue par Compose exécutée via `/bin/sh -c` (même shell que `CMD-SHELL`). Aucun volume monté, aucun réseau externe, image non modifiée.

| Scénario | Attendu | Code retour | Résultat |
|---|---|---|---|
| DataNode `RUNNING` + NM sain | 0 | 0 | PASS |
| DataNode `CONNECTING` | non nul | 1 | PASS |
| Réponse DataNode vide | non nul | 4 | PASS |
| JSON DataNode invalide | non nul | 5 | PASS |
| NM `nodeHealthy=false` | non nul | 1 | PASS |
| Réponse NM vide | non nul | 4 | PASS |
| JSON NM invalide | non nul | 5 | PASS |
| NM `nodeHealthy="true"` (chaîne) | non nul | 1 | PASS |
| Bean DataNode absent | non nul | 1 | PASS |
| `BPServiceActorInfo` JSON invalide | non nul | 5 | PASS |
| Endpoints injoignables | non nul | 4 | PASS |

Tous les cas négatifs échouent sans succès par défaut ; le cas positif est le seul à retourner 0.

---

## 6. Préflight dynamique A_lab (2026-12-29T00:25:00Z)

| Indicateur | Valeur observée | Seuil / commentaire |
|---|---|---|
| `clusterID` | `CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` | Conforme, inchangé |
| `namespaceID` | `1497113036` | Conforme |
| `MemAvailable` | 10 586 013 696 B ≈ **9,86 GiB** | Marge A_lab (3,50 GiB) ≈ **6,36 GiB ≥ 2 GiB** : GO |
| Swap `/dev/zram0` | ≈ 1,01 GiB utilisé | Stable |
| Pression mémoire | `some/full avg10 = 0.00` | Conforme |
| Charge | load 1.79 / 2.47 / 2.83 | Hôte chargé mais seuils non franchis |
| TLC | hadoop/redis/mongodb `Exited (0)` | Non redémarrés |
| B/C | worker2/worker3 absents | Non démarrés |
| Volumes `lab_*` | 6 volumes présents | Intacts |
| Ports labo | aucun | Conforme |
| Image | `b8fa4d56c2f1` | Inchangée |

---

## 7. Validation dynamique A_lab (Phase D)

### 7.1 Démarrage et santé

- Commande : `docker compose -f docker-compose.lab-multinode.yml up -d` (profil par défaut, master + worker1 uniquement).
- Début 00:25:17Z ; `compose up` rc=0 à 00:27:03Z.
- Master `StartedAt=00:25:18.454Z`, `healthy` observé à 00:27:03Z (**~105 s**).
- Worker1 `StartedAt=00:27:00.796Z` (après master healthy), `healthy` observé à 00:28:13Z (**~72 s**).
- `docker inspect` worker1 en marche : commande `CMD-SHELL` identique au rendu Compose, `Interval=10s`, `Timeout=10s`, `StartPeriod=60s`, `Retries=12`.
- Journal healthcheck worker1 : quelques échecs normaux pendant le démarrage (`exit=1`), un timeout curl isolé `exit=4` à 00:27:56Z sous charge hôte, puis **`exit=0` de 00:28:11Z à 00:29:43Z** ; statut Docker `healthy` pendant toute la phase de validation.

### 7.2 Mesures mémoire / CPU / charge

| Indicateur | Valeur observée |
|---|---|
| Échantillonnage | 34 échantillons, 00:25:17Z → 00:28:13Z (pas 5 s) |
| `MemAvailable` | 9,90 GiB → **minimum 8,99 GiB** (seuil 1 GiB très loin) |
| Swap zram | 1,01 GiB stable |
| PSI mémoire `some/full avg10` | max **0.00** |
| Charge `load1` | max **7.86** (charge hôte transitoire) |
| OOM master/worker | `false` sur tous les échantillons |
| Arrêt de sécurité | jamais déclenché (`safety_trigger=0`) |
| `docker stats` à 00:28:27Z | master 6.78 % CPU / 511.4 MiB / 1.5 GiB ; worker1 5.44 % CPU / 459.1 MiB / 2 GiB |
| Inspect limites | master 1610612736/1610612736 (1.5 GiB, sans swap), worker1 2147483648/2147483648 (2 GiB, sans swap), NanoCpus=1.0 |

### 7.3 Vérifications indépendantes HDFS / YARN

- **HDFS** : `hdfs dfsadmin -report` → `Live datanodes (1)` (`worker1`, `172.19.0.3:9866`), 0 dead, 7 blocs, 0 sous-répliqué, 0 manquant, 0 corrompu, 0 mal distribué.
- **Safe mode** : OFF.
- **fsck /** : `Status: HEALTHY`, 6 fichiers, 7 blocs, 7 minimaux (100 %), 0 sous-répliqué, 0 manquant, 0 corrompu, 0 réplica manquant, réplication moyenne 1.0.
- **YARN** : `yarn node -list -all` → 1 nœud, `worker1:40769`, `Node-State=RUNNING`, 0 conteneur en cours.
- **REST NodeManager** : `http://127.0.0.1:18042/ws/v1/node/info` → `nodeHealthy=true`, `id=worker1:40769`.
- **JMX DataNode** : `BPServiceActorInfo` décodé, `ActorState=RUNNING`, `NamenodeHaState=active`, `ClusterId` conforme ; commande de parsing `jq` sur réponse réelle rc=0.
- **JMX NameNode FSNamesystemState** : `FSState=Operational`, `NumLiveDataNodes=1`, `NumDeadDataNodes=0`, `UnderReplicatedBlocks=0`.
- **Ports** : uniquement loopback `19864`, `19870`, `18042`, `18088`.
- **Conteneurs** : master et worker1 `Up (healthy)` ; TLC `Exited (0)` non touchés ; worker2/3 absents.

### 7.4 `clusterID` avant / après

| Étape | clusterID | namespaceID | blockpoolID | cTime |
|---|---|---|---|---|
| Avant démarrage (arrêté) | `CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` | `1497113036` | `BP-641149703-172.19.0.2-1798500169630` | `1798500169729` |
| Pendant (master en marche) | identique | identique | identique | identique |
| Après arrêt final | identique | identique | identique | identique |

L'en-tête de commentaire du fichier `VERSION` a été réécrit à `#Tue Dec 29 00:26:46 UTC 2026` lors du checkpoint normal du NameNode au démarrage (`Save namespace ...`, `fsimage.ckpt_0000000000000000111`, `Finished loading FSImage`). Aucun formatage : `clusterID`, `namespaceID`, `blockpoolID`, `cTime` et `layoutVersion` sont inchangés, et aucune trace de `format` n'apparaît dans les logs.

---

## 8. Configuration Compose finale (extrait)

```yaml
  worker1:
    # ... (worker2/worker3 : mêmes blocs healthcheck et mêmes paramètres)
    healthcheck:
      test:
        - CMD-SHELL
        - |
          curl -fsS --max-time 3 'http://localhost:9864/jmx?qry=Hadoop:service=DataNode,name=DataNodeInfo' | jq -e '[.beans[]? | select(.name == "Hadoop:service=DataNode,name=DataNodeInfo") | .BPServiceActorInfo | fromjson | .[]? | select(.ActorState == "RUNNING")] | length > 0' >/dev/null &&
          curl -fsS --max-time 3 'http://localhost:8042/ws/v1/node/info' | jq -e '.nodeInfo.nodeHealthy == true' >/dev/null
      interval: 10s
      timeout: 10s
      retries: 12
      start_period: 60s
```

Le healthcheck `master` reste inchangé (NameNode `active` + RM `STARTED`, 2 `curl --max-time 3`, `start_period: 150s`). Les limites mémoire/CPU, volumes, ports et configuration YARN sont inchangés.

---

## 9. État final des volumes et conteneurs

| Élément | État final |
|---|---|
| `nyc-mobility-lab-master` | `Exited (0)`, OOM=false, arrêté à 00:29:50Z |
| `nyc-mobility-lab-worker1` | `Exited (0)`, OOM=false, arrêté à 00:29:47Z |
| 6 volumes `lab_*` | intacts (`lab_namenode` conservé, aucun formatage) |
| TLC hadoop/redis/mongodb | `Exited (0)`, inchangés, non redémarrés |
| `olist-postgres` | `Exited (0)`, inchangé |
| worker2/worker3 | absents (aucun conteneur créé) |
| Ports labo | aucun |
| `MemAvailable` final | 10 345 635 840 B ≈ **9,64 GiB** |
| Swap / PSI | ≈ 1,01 GiB / `some/full avg10=0.00` |
| Image labo | `nyc-mobility-hadoop-lab:3.5.0` / `b8fa4d56c2f1` inchangée |
| Git | `docker-compose.lab-multinode.yml` modifié + livrables documentaires non commités |

---

## 10. Critères d'acceptation

| # | Critère | Statut |
|---|---|---|
| 1 | Trois healthchecks workers corrigés de façon identique | ✅ (SHA-256 rendus identiques) |
| 2 | Commande exacte rendue par Compose testée | ✅ (mock image + config runtime worker1) |
| 3 | Cas positifs et négatifs du parsing validés | ✅ (11/11 PASS) |
| 4 | Master et worker1 atteignent `healthy` | ✅ (`healthy` observés en marche) |
| 5 | HDFS et YARN confirment indépendamment l'état sain | ✅ (DataNode LIVE, NM RUNNING, `FSState=Operational`, `fsck HEALTHY`) |
| 6 | Aucun OOM ni seuil de sécurité franchi | ✅ (`MemAvailable` min 8,99 GiB, PSI 0.00, OOM=false) |
| 7 | `clusterID` et `namespaceID` inchangés | ✅ |
| 8 | Volumes `lab_*` intacts | ✅ (6 volumes) |
| 9 | Conteneurs arrêtés proprement en fin de mission | ✅ (`Exited (0)`, OOM=false) |
| 10 | Aucune opération interdite exécutée | ✅ (aucun down -v, volume rm/prune, formatage, TLC, worker2/3, B/C, rebuild, benchmark, commit/push) |

---

## 11. Écarts, limites et risques résiduels

1. **worker2/worker3 non démarrés** : leurs healthchecks sont identiques à ceux de worker1 et validés statiquement dans l'image, mais aucune validation dynamique n'a été faite pour ces deux workers conformément aux interdictions (B/C). Le risque résiduel est faible puisque l'image, les ports internes et la commande sont identiques ; il sera levé lors d'une mission B/C autorisée.
2. **Portée de la sonde** : elle vérifie l'état exposé par DataNode (`ActorState == RUNNING`) et NodeManager (`nodeHealthy == true`). Elle ne remplace pas les contrôles fonctionnels complets (`fsck`, capacité disque, état des blocs), qui restent nécessaires avant/après les campagnes.
3. **Format Hadoop 3.5.0** : le décodage `fromjson` dépend du format actuel de `BPServiceActorInfo` ; une évolution future de Hadoop ferait échouer la sonde explicitement (échec visible, pas succès par défaut).
4. **Timeout sous charge** : un timeout `curl` isolé (`exit=4` à 00:27:56Z) est survenu pendant le démarrage sous forte charge hôte (load1 max 7.86) ; les retries ont rétabli `healthy`. Aucun impact fonctionnel.
5. **Aucune extension** : B, C et le redémarrage TLC restent hors autorisation ; A_lab est laissé arrêté en attente de revue. Le prochain préflight B devra remesurer la marge mémoire réelle avant tout démarrage.

---

## 12. Livrables et suite

- `docker-compose.lab-multinode.yml` : healthchecks worker1/worker2/worker3 corrigés (non commité).
- `reports/evidence/mission006c-worker-healthcheck-validation.txt` : preuves consolidées.
- `docs/reviews/mission006c-worker-healthcheck-report.md` : ce rapport.
- `docs/10-open-decisions-and-risks.md` : ligne factuelle ajoutée au journal §4 ; aucune décision D-01..D-16 modifiée.

**Prochaine étape** : revue de ce rapport avant toute extension. Ne pas démarrer B/C ni redémarrer TLC sans autorisation explicite.
