# Mission 015 — Audit initial (Phase 0)

**Date :** 2027-01-01  
**Base :** `main`, HEAD `9b27039751ac8d503fb88a20d01a50b732009c0d`, arbre de travail propre (aucun commit ni push ne sera effectué).  
**Objet :** état réel du système avant modification, critères exacts de clôture de R-021 et R-015b, risques, dépendances, fichiers concernés.  
**Nature :** lecture seule ; aucune opération sur les volumes ni sur les données n'a été exécutée pendant cet audit.

---

## 1. État Git et périmètre vérifié

| Élément | Observation |
|---|---|
| Branche | `main` (synchronisée avec `origin/main` au moment de l'audit) |
| HEAD | `9b27039 feat: add script for exact reproduction of December forecast (Mission 014)` |
| Modifications locales | aucune (arbre propre) |
| Commits/push | interdits par la mission ; aucun effectué |
| Mission précédente | Mission 014.2 terminée et publiée ; rapport `docs/reviews/mission014-2-final-report.md` |

**Registre consolidé au départ :** 37 réserves courantes — 20 `CLOSED`, 10 `ACCEPTED`, 5 `DEFERRED`, 2 `OPEN` (**R-015b**, **R-021**). Source : `docs/reviews/technical-debt-and-reservations-register.md` §1.

---

## 2. R-021 — Forecasting : état réel

### 2.1 Résultats confirmés (référence Mission 014.2)

Preuve : `reports/evidence/mission014-2/december-reproduction.json` (script `scripts/reproduce_forecast_december.py`, lecture seule MongoDB). Split TEST 2025-11-01 → 2025-12-31 restreint à décembre (744 h), masque commun cible observée + lags t-24 h et t-168 h observés, n = 97 160.

| Modèle | MAE | RMSE | Mean Error |
|---|---:|---:|---:|
| Baseline naïve t-24 h | **12,185056** | 30,173132 | −0,035179 |
| Baseline saisonnière t-168 h | 14,649928 | 36,540783 | +1,660611 |
| Profil seul | 13,078884 | 31,595850 | −2,966274 |
| `seasonal_blend_v1` | 12,498587 | 30,286072 | −1,578208 |

Dégradation du blend vs naïve t-24 : **+0,313531 MAE (+2,573 %)**. Concentrée sur : semaine (+0,916534), heures 15–22 (max +4,417 à 18 h), buckets 51–100 (+2,780) et 101+ (+4,431), palier élevé (+1,252) ; favorable sur week-end (−1,441), 1–50 pickups, faibles/moyens volumes ; 179 zones meilleures vs naïve, 57 pires sur 236.

### 2.2 Implémentation réelle

| Fichier | Rôle | Points d'attention |
|---|---|---|
| `src/forecasting/series.py` | série `(zones, heures)` depuis `demand_hourly_zone`, `NaN` pour cellules absentes | couverture 1 430 167 docs, 262 zones, 8 759 h |
| `src/forecasting/evaluation.py` | splits TRAIN (01/01–31/08) / VALIDATION (01/09–31/10) / TEST (01/11–31/12), baselines, `fit_seasonal_profile`, `predict_candidate`, `select_hyperparameters` (grille sur validation uniquement), `leakage_checks` | `ModelParams` par défaut `alpha 2.0/2.0`, mais paramètres figés réels : `alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`, `lag_hours=168` ; blend = `(1−w)·profil + w·lag t-168`, repli profil si lag absent ; **poids fixe 0,3 global** |
| `src/forecasting/rolling_origin.py` | 32 origines (05/02 → 15/12, pas 10 j), fenêtres expansives, `FROZEN_PARAMS` | fenêtres de décembre : **2 seulement** (origines 02/12 et 12/12 → cibles 03/12 et 13/12) ; couverture partielle du mois |
| `src/forecasting/run_forecast.py` | orchestration, sélection validation, évaluation test, publication | modèle publié `seasonal_blend_v1`, origine 2025-10-31T23:00 |
| `src/forecasting/publish.py` | écriture `forecast_hourly_zone` (6 288 docs) | à ne pas altérer sans validation |
| `scripts/reproduce_forecast_december.py` | reproduction figée décembre | référence pour toute nouvelle évaluation |
| `scripts/evaluate_forecast_rolling_origin.py` | rolling-origin figé sur données MongoDB | réutilisable pour un protocole étendu |
| `reports/evidence/mission014/forecast-evaluation.json` | référence historique Mission 014 | doit rester intacte |
| `reports/evidence/mission014-1/forecast-rolling-origin.json` | rolling-origin 32 fenêtres | référence historique |
| `tests/unit/test_forecasting.py`, `tests/unit/test_forecasting_rolling.py`, `tests/integration/test_forecast_integration.py` | tests modèle/API/intégration | à mettre à jour si un nouveau modèle est intégré |

### 2.3 Questions ouvertes à trancher par le diagnostic (Lot A)

Le registre indique plusieurs explications possibles non départagées :

1. **poids fixe du lag t-168** (`weekly_lag_weight=0.3`) identique pour toutes zones/heures/jours : sur les heures de pointe de semaine et les jours de forte demande, le lag hebdomadaire peut tirer la prévision vers bas et amplifier la sous-prédiction (Mean Error 101+ : −17,944 contre −8,185 pour la naïve) ;
2. **profil lissé** : les alphas `1.0` donnent un poids important à la moyenne zone×heure ; sur zones à fort volume, le profil peut sous-représenter les pointes ;
3. **saisonnalité** : le profil est ajusté sur janvier–août ; décembre (fêtes, régimes atypiques) peut différer fortement ;
4. **changement de régime** : pas de récence (pas de pondération exponentielle ni de recalage sur les observations récentes) ;
5. **concentration** : quelques zones à fort volume (236, 237…) portent une part importante de l'erreur ;
6. **disponibilité historique** : le masque commun exige t-168 observé, ce qui peut sélectionner des cellules particulières.

### 2.4 Critères de clôture R-021 (extraits de la mission et du registre)

Un candidat ne remplace `seasonal_blend_v1` que si **tous** :

1. amélioration sur données de **validation indépendantes** (pas le test final) ;
2. pas de régression importante sur les segments critiques (semaine, heures 15–22, volumes élevés, zones à fort volume) ;
3. évaluation sur **plusieurs fenêtres temporelles** (rolling-origin dense, couvrant décembre intégralement) ;
4. **aucun leakage** (séparation chronologique, lags strictement antérieurs, aucun réglage sur test) ;
5. performances **reproductibles** ;
6. coût de calcul et complexité raisonnables ;
7. comportement sur heures sans observation conforme au contrat (absence ≠ zéro, `NaN`, jamais assimilé à zéro).

Une amélioration sur décembre seul ne suffit pas. Si aucun candidat ne satisfait ces conditions : conserver le modèle actuel et documenter une stratégie de repli. Statuts possibles : `CLOSED` (modèle/stratégie démontré), `ACCEPTED` (limitation comprise et acceptée avec risque documenté), `OPEN` (non résolu), `DEFERRED` (données insuffisantes). **Ne pas fermer R-021 si la dégradation est seulement expliquée mais non traitée.**

### 2.5 Risques et contraintes Lot A

- **Risque de sur-ajustement à décembre** : tout choix doit être fait sur validation (septembre–octobre) ou rolling-origin antérieur à décembre ; le test décembre ne sert qu'à confirmer.
- **Risque de leakage** : ne pas utiliser les observations futures pour construire une décision par zone/heure ; toute règle conditionnelle doit être figée à partir du train/validation.
- **Comparaisons sur le même masque** : tout candidat doit être comparé sur le masque commun identique (cible + lags t-24 et t-168 observés) ; un candidat qui utiliserait d'autres features (ex. moyenne récente) doit être évalué sur les mêmes cellules, ce qui peut réduire n uniquement si une feature manque — documenter.
- **Ne pas casser la publication** : `forecast_hourly_zone` et l'API/dashboard sont liés à `seasonal_blend_v1` ; une intégration exige tests unitaires/intégration et compatibilité de `model_version`.
- **Données** : 2025 uniquement, une seule année ; décembre contient des jours fériés (Noël, 25/12) atypiques.

---

## 3. R-015b — HDFS : état réel

### 3.1 Ce qui existe (audit en lecture seule du 2027-01-01)

**Conteneurs Docker actifs :**

| Conteneur | Image | État | Rôle |
|---|---|---|---|
| `nyc-mobility-hadoop` | `nyc-mobility-hadoop:3.5.0` | `Created` (arrêté) | stack dev mono-hôte, volumes `hadoop_*` |
| `nyc-mobility-lab-master` | `nyc-mobility-hadoop-lab:3.5.0` | Up 5 h (healthy) | Lab B NameNode + RM, volume `lab_namenode` |
| `nyc-mobility-lab-worker1` | `nyc-mobility-hadoop-lab:3.5.0` | Up 5 h (healthy) | Lab B DataNode + NM, volume `lab_worker1_datanode` |
| `nyc-mobility-lab-worker2` | `nyc-mobility-hadoop-lab:3.5.0` | Up 5 h (healthy) | Lab B DataNode + NM, volume `lab_worker2_datanode` |
| `nyc-mobility-mongodb` | `nyc-mobility-mongodb:8.0` | Up 2 j | MongoDB `nyc_mobility` |
| `nyc-mobility-redis` | `redis:8.8` | Up 20 h | Redis |

**Volumes HDFS existants :** `hadoop_namenode`, `hadoop_datanode`, `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log` ; Lab B : `lab_namenode`, `lab_worker1_datanode`, `lab_worker2_datanode`, `lab_worker*_yarn_*`, `lab_logs_*`.

**Lab B — état HDFS observé (lecture seule) :**
- `hdfs dfsadmin -report` : 2 DataNodes LIVE, capacité 472,91 GB, DFS Used 10,20 GB, 0 bloc sous-répliqué/corrompu/manquant ;
- `hdfs fsck /` : `HEALTHY`, 0 missing replicas ;
- arborescence : `/data`, `/lab`, `/tmp` ; 79 fichiers / 65 répertoires / 5 282 862 461 octets au dernier contrôle (2027-01-01) ;
- **identités :** `lab_namenode` `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` ; les deux volumes DataNode portent le même `clusterID`, le même `namespaceID` et le même `blockpoolID` ; ~5,2 GB chacun.

**Sauvegardes disponibles :**
- **aucune archive `tar` présente dans le dépôt** (aucun répertoire `backups/`, aucun `.tar.gz`) ;
- la sauvegarde `tar` du NameNode évoquée en Mission 014.2 (vérifiée par `tar tzf` le 2026-12-25) n'est **pas versionnée** et n'est pas localisée dans le dépôt ;
- **aucune sauvegarde DataNode n'existe** à ce jour ; la politique `docs/12` §3.6.1 prévoit NameNode **et** DataNode ensemble ;
- aucun script de restauration HDFS n'existe dans `scripts/`.

**Procédure et configuration existantes :**
- `docs/12` §3.6/§3.6.1 : procédure `tar` conteneurs arrêtés + exemple `docker run … tar xzf` vers un volume vide ;
- `docker/hadoop/entrypoint.sh` : garde `ALLOW_NAMENODE_FORMAT` (refus de formatage automatique), démarrage `start-dfs.sh` + `start-yarn.sh` ;
- `docker/hadoop-multinode/entrypoint.sh` : rôles `master`/`worker`, `format_namenode`, `start_daemons` ;
- `docker/hadoop/Dockerfile` + `docker/hadoop-multinode/Dockerfile` : image `hadoop 3.5.0` durcie ;
- config `docker/hadoop/conf/` : `fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, NameNode dir `/home/ubuntu/.data/hadoop/namenode`, DataNode dir `/home/ubuntu/.data/hadoop/datanode`.

### 3.2 Ce qui manque pour clôturer

1. **aucune restauration réelle** de métadonnées NameNode dans un environnement isolé ;
2. **aucune restauration réelle** de blocs DataNode ;
3. aucune preuve de démarrage d'un NameNode restauré, de reconnaissance DataNode, `fsck`, `ls`, lectures, checksums identiques ;
4. aucune procédure reproductible testée (y compris cas de sauvegarde invalide/incomplète) ;
5. aucun inventaire avec empreintes cryptographiques, versions Hadoop, config, résultats.

### 3.3 Critères de clôture R-015b

`CLOSED` uniquement si :

- restauration **réelle exécutée** sur une cible isolée (métadonnées NameNode **et** blocs DataNode) ;
- environnement source **inchangé** (preuve avant/après : identités `VERSION`, comptages, `fsck`, checksums des volumes/archives) ;
- métadonnées cohérentes (`VERSION`, `namespaceID`, `clusterID`, `fsck`) ;
- fichiers attendus accessibles (`ls`, comptages) ;
- lectures vérifiées (contenu lu et checksums comparés à la référence source lorsque disponible) ;
- limites de récupération des DataNodes explicitement traitées (si seules les métadonnées sont restaurées, rester `OPEN` ou redéfinir précisément le périmètre avec justification) ;
- procédure reproductible et preuves conservées (`hdfs-restore-audit.md`, `hdfs-restore.md`, `hdfs-restore-validation.json`, `hdfs-restore-inventory.json`).

### 3.4 Risques et contraintes Lot B

- **Interdiction absolue** de toucher aux volumes source (`lab_*`, `hadoop_*`, `mongo_data`, `redis_data`) : uniquement des montages `:ro` pour copie/lecture et des volumes neufs dédiés à l'exercice.
- **Ne pas arrêter ni redémarrer le Lab B** ni la stack dev ; le Lab B fournit la référence source pour les comparaisons.
- **Cohérence de sauvegarde** : prendre les copies `tar` NameNode + DataNode ensemble en lecture seule, sur un cluster au repos (aucun job en cours) ; vérifier que le cluster est stable avant de copier et que l'état du Lab B n'a pas changé après (identités, comptages, `fsck`).
- **Ne pas confondre métadonnées et blocs** : la restauration NameNode seule ne prouve pas la récupération des données ; l'exercice doit restaurer au moins un DataNode et démontrer la lecture effective des fichiers.
- **Isolation réseau** : l'environnement de restauration doit utiliser un réseau Docker dédié (ex. `nyc-mob-restore-net`) et des volumes nommés `restore_test_*`, sans ports publiés sur l'hôte ni collision de noms.
- **Abandon propre** : en cas d'échec, supprimer uniquement les conteneurs/volumes `restore_test_*` créés par l'exercice ; ne jamais supprimer une ressource d'origine non identifiée.
- **Version Hadoop** : les images locales `nyc-mobility-hadoop:3.5.0` et `nyc-mobility-hadoop-lab:3.5.0` sont disponibles ; l'image dev mono-conteneur simplifie l'isolation (NameNode + DataNode dans le même conteneur) ; les configs diffèrent (`fs.defaultFS` localhost vs lab) — la restauration doit utiliser une configuration compatible avec les identités restaurées.
- **Nettoyage** : les volumes `restore_test_*`, archives temporaires et logs créés pendant l'exercice seront supprimés après conservation des preuves JSON ; les archives de sauvegarde réellement créées seront conservées conformément à la politique (hors dépôt) ou documentées.

---

## 4. Fichiers concernés par la Mission 015

**Lot A (forecasting) :**
- `scripts/` : nouveau script d'analyse/évaluation (ex. `analyze_forecast_candidates.py`) ; réutilisation de `reproduce_forecast_december.py` et `evaluate_forecast_rolling_origin.py` ;
- `src/forecasting/evaluation.py` (candidats, si intégré), `rolling_origin.py` (extensions), `run_forecast.py` / `publish.py` (intégration éventuelle), `src/schemas/api.py`, `src/services/analytics_service.py` si contrat modifié ;
- `tests/unit/test_forecasting*.py`, `tests/integration/test_forecast_integration.py` ;
- preuves : `reports/evidence/mission015/forecast-segment-analysis.json`, `forecast-candidate-comparison.json`, `forecast-rolling-origin.json` ;
- rapports : `docs/reviews/mission015-forecast-diagnostic.md`, `mission015-forecast-model-selection.md`.

**Lot B (HDFS) :**
- nouveau script `scripts/hdfs_restore_drill.sh` (ou équivalent Python) ;
- preuves : `reports/evidence/mission015/hdfs-restore-validation.json`, `hdfs-restore-inventory.json` ;
- rapports : `docs/reviews/mission015-hdfs-restore-audit.md`, `docs/runbooks/hdfs-restore.md`.

**Gouvernance :**
- `docs/reviews/technical-debt-and-reservations-register.md` ;
- `docs/10-open-decisions-and-risks.md`, `docs/12-docker-environment.md`, `docs/09-testing-and-validation-criteria.md`, READMEs si nécessaire ;
- `docs/reviews/mission015-final-report.md`.

---

## 5. Dépendances et prérequis d'exécution

| Prérequis | État |
|---|---|
| MongoDB `nyc_mobility` accessible (lecture seule) pour le Lot A | Up (conteneur healthy, 127.0.0.1:27017) |
| `.venv/bin/python` avec numpy/pymongo | présent |
| Docker daemon | présent |
| Lab B actif pour référence HDFS | Up (3 conteneurs healthy) |
| Image `ubuntu:24.04` pour conteneurs utilitaires lecture seule | présente (utilisée déjà) |
| Image `nyc-mobility-hadoop:3.5.0` pour l'environnement de restauration | présente |
| Script de liens `check_readme_links.py`, `pytest` | présents |

**Aucune modification de données, de modèle, de volume ou de société n'a été effectuée pendant cet audit.** La suite de la mission est organisée en deux lots indépendants, avec critères de clôture stricts et décision fondée uniquement sur les preuves produites.
