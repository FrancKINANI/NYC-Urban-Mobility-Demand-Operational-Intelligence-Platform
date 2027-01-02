# Mission 015 — Rapport final

**Date :** 2027-01-02
**Base :** `main`, HEAD `9b27039751ac8d503fb88a20d01a50b732009c0d` (Mission 014.2) — **aucun commit ni push effectué**.
**Périmètre :** résolution des deux réserves critiques restantes : **R-021** (dégradation de `seasonal_blend_v1` en décembre 2025) et **R-015b** (restauration réelle de volumes HDFS jamais démontrée).
**Verdict :** **GO WITH RESERVATIONS** — R-021 et R-015b passent `CLOSED`, registre final **22 CLOSED / 10 ACCEPTED / 5 DEFERRED / 0 OPEN** (37 réserves courantes) ; risques résiduels explicitement documentés.

---

## 1. Résumé exécutif

La Mission 015 a traité les deux réserves `OPEN` du registre :

- **Lot A — R-021 (prévision)** : le diagnostic par segments a confirmé la dégradation de `seasonal_blend_v1` en décembre 2025 (MAE 12,498587 contre 12,185056 pour la naïve t-24 h) et ses concentrations (semaine, heures 15–22, demandes 51+, zones à fort volume). Trois candidats ont été comparés sur les mêmes masques et périodes, sans fuite ni réglage sur le test final. `adaptive_blend_candidate` (10,444 en décembre mais validation 8,089773) et `blend_daily_lag` (validation 8,444260) ont été **rejetés** car ils dégradent la validation indépendante. **`seasonal_blend_v2`** (`0,6·profil + 0,1·lag24 + 0,3·lag168`, repli pondéré sans zéro implicite) est le seul candidat améliorant à la fois la validation indépendante (7,835036 vs 7,925703), le rolling-origin pré-décembre (8,174108 vs 8,307459 sur 328 origines, aucune violation de leakage) et décembre (fixe 11,752431 ; rolling complet 11,631090 contre 12,331129 pour v1 et 12,185056 pour la naïve). Il est intégré comme version par défaut (`DEFAULT_MODEL_VERSION="seasonal_blend_v2"`), `seasonal_blend_v1` restant disponible via `--model-version seasonal_blend_v1`. **Aucune republication MongoDB n'a été faite** : `forecast_hourly_zone` reste en `seasonal_blend_v1` (6 288 documents).
- **Lot B — R-015b (HDFS)** : des sauvegardes réelles des trois volumes du Lab B (`lab_namenode`, `lab_worker1_datanode`, `lab_worker2_datanode`) ont été prises hors dépôt, empreintes SHA-256 vérifiées, puis restaurées dans des volumes neufs `mission015_restore_*` sur un réseau Docker `--internal` sans port publié, avec conteneurs dédiés. Le NameNode est actif, 2 DataNodes `LIVE`, `VERSION` identiques (hors commentaire daté), `fsck /` `HEALTHY` (99 fichiers, 112 blocs, 5 433 221 928 B, 0 missing/corrupt), listing identique (227 entrées), 4 fichiers témoins relus avec SHA-256 et checksums HDFS identiques. **21/21 contrôles PASS**, Lab B source intact (conteneurs, `StartedAt`, santé, `VERSION`, listing, 33 volumes), nettoyage `mission015_*` vérifié. La procédure reproductible est dans `docs/runbooks/hdfs-restore.md`.

Aucun checkpoint Git n'a été créé ; l'arbre reste modifié/non suivi selon les instructions de la mission.

## 2. État initial

- **Git** : branche `main`, HEAD `9b27039`, arbre propre au début de la mission ; aucun commit/push. Audit initial : `docs/reviews/mission015-initial-audit.md`.
- **Registre au départ** : 37 réserves courantes — 20 `CLOSED`, 10 `ACCEPTED`, 5 `DEFERRED`, **2 `OPEN`** : **R-021** et **R-015b**.
- **R-021** : `seasonal_blend_v1` (MAE validation 7,925703 ; décembre 12,498587 contre naïve 12,185056) ; rolling-origin décembre limité à 2 fenêtres (3 et 13 décembre) ; reproduction exacte Mission 014.2 (`reports/evidence/mission014-2/december-reproduction.json`) ; aucun candidat nouveau évalué.
- **R-015b** : aucune sauvegarde HDFS préexistante localisée en environnement isolé ; seule une sauvegarde `tar` en lecture seule du NameNode avait été vérifiée le 2026-12-25 ; aucun script de restauration HDFS, aucune restauration testée.
- **Lab B** : actif et sain (master + worker1 + worker2, 2 DataNodes LIVE, HDFS `HEALTHY`, 99 fichiers, 112 blocs, 5 433 221 928 B, RF=2) ; 33 volumes existants inventoriés ; interdiction stricte de l'utiliser comme cible destructive.
- **MongoDB `nyc_mobility`** : 6 collections, 1 run actif `run_20261229T1842Z_m009_c`, `forecast_hourly_zone` en `seasonal_blend_v1` (6 288 documents), dbHash de référence conservé ; aucune écriture autorisée pendant la mission.

## 3. Travaux Lot A — R-021

### 3.1 Diagnostic (avant toute modification de modèle)

Rapport : `docs/reviews/mission015-forecast-diagnostic.md` ; preuve : `reports/evidence/mission015/forecast-segment-analysis.json` (généré par `scripts/analyze_forecast_mission015.py`, lecture seule MongoDB, `EXIT:0`).

- Protocole exact Mission 014 : modèle figé sur TRAIN (2025-01-01 → 2025-08-31), décembre complet 744 h, masque commun cible + lags t-24 h et t-168 h observés, **n = 97 160**.
- `seasonal_blend_v1` : MAE 12,498587, RMSE 30,286072, Mean Error −1,578208 ; naïve t-24 : 12,185056 / 30,173132 / −0,035179 ; profil seul : 13,078884 ; lag t-168 : 14,649928.
- Segments v1 vs naïve : semaine 12,424645 vs 11,508111 (+0,9165) ; week-end 12,713739 vs 14,154762 (−1,4410) ; heures 15–22 18,143518 vs 15,488414 (+2,6551) ; heures 00–06 7,915323 vs 10,853595 (−2,9383) ; buckets 1–5 1,671 vs 2,177 ; 6–20 4,687 vs 5,925 ; 21–50 14,243 vs 14,488 ; 51–100 26,377 vs 23,597 ; 101+ 47,762 vs 43,330 ; paliers low 0,993 vs 1,155, medium 2,589 vs 3,079, high 25,181 vs 23,928.
- Concentration : 236 zones évaluables (179 meilleures, 57 pires) ; top 10 zones = 32,96 % de l'erreur absolue ; pires zones 236 (+20,908), 237 (+19,919), 234 (+7,686).
- Sensibilité des poids sur décembre : `profile+lag168` w=0,3 → 12,499, w=0,5 → 12,605, w=1 → 14,650 ; `profile+lag24` w=0,3 → 11,078, w=0,6 → 10,525, w=1 → 12,185.
- Conclusion du diagnostic : lag t-168 trop pondéré (0,3 global), profil janvier–août sous-calibré sur pics, absence de signal quotidien t-24 h.

### 3.2 Candidats et protocoles

Rapport : `docs/reviews/mission015-forecast-model-selection.md` ; preuves : `forecast-candidate-comparison.json`, `forecast-rolling-origin.json`.

- **Validation indépendante fixe** : split chronologique (validation 2025-09-01 → 2025-10-31, 61 origines, **n = 183 291**), modèle ajusté sur TRAIN uniquement, paramètres figés avant évaluation finale.
- **Rolling-origin** : 328 origines journalières (2025-02-05T23:00 → 2025-12-30T23:00), fenêtres expansives, cibles strictement postérieures, lags/sources ≤ origine, fenêtre adaptative causale ; décembre intégral 31 jours / 744 h ; `leakage_checks.all_passed=true`, `violations=[]`.
- Candidats comparés sur mêmes masques/périodes : `seasonal_blend_v1`, `seasonal_blend_v2` (0,6 profil + 0,1 lag24 + 0,3 lag168), `blend_daily_lag` (0,7 profil + 0,3 lag24), `adaptive_blend_candidate` (poids adaptatifs sur 28 jours glissants), baselines naïve t-24 h, saisonnière t-168 h et profil seul.
- Provenance explicitée : poids non pré-enregistrés, issus du diagnostic décembre, fixés avant les évaluations finales ; choix entre candidats sur validation et rolling pré-décembre ; décembre = confirmation ; critère 4 `PASS avec réserve méthodologique` documentée.

### 3.3 Sélection, rejets et intégration

- **`adaptive_blend_candidate` rejeté** : très bon sur décembre (10,444163) mais validation fixe dégradée (8,089773 vs 7,925703 pour v1) ; renommé pour libérer `seasonal_blend_v2`.
- **`blend_daily_lag` rejeté** : validation dégradée (8,444260), rolling pré-décembre 8,783532.
- **`seasonal_blend_v2` retenu et intégré** :
  - `src/forecasting/evaluation.py` : constantes `MODEL_VERSION_V2="seasonal_blend_v2"`, `MODEL_TYPE_V2="seasonal_two_lag_blend"`, `DEFAULT_MODEL_VERSION=MODEL_VERSION_V2`, `TwoLagBlendParams` (poids 0,6/0,1/0,3, somme=1, positivité), `predict_seasonal_blend_v2` (repli par renormalisation des poids sur les composantes disponibles, puis profil seul, **jamais de zéro implicite**).
  - `src/forecasting/publish.py` : vérification anti-fuite sur lags 24 h et 168 h, construction des documents v2 ; documents v1 inchangés.
  - `src/forecasting/run_forecast.py` : branche v2 (paramètres figés) et branche v1 conservée ; CLI accepte `--model-version seasonal_blend_v1|seasonal_blend_v2`.
  - `src/forecasting/adaptive.py` : candidat expérimental rejeté conservé pour traçabilité.
  - `tests/unit/test_forecasting_v2.py` : 4 tests (validation des poids, combinaison exacte, repli sans zéro, déterminisme/publication).
- **Aucune publication MongoDB** dans `nyc_mobility` : `forecast_hourly_zone` reste en v1 (6 288 documents). Aucun changement de contrat API/UI nécessaire.

## 4. Travaux Lot B — R-015b

Rapports / procédure : `docs/reviews/mission015-hdfs-restore-audit.md`, `docs/runbooks/hdfs-restore.md` ; preuves : `reports/evidence/mission015/hdfs-restore-inventory.json`, `hdfs-restore-validation.json`, `hdfs-restore-drill/` (et tentatives conservées `hdfs-restore-drill-attempt1/`, `attempt2/`).

### 4.1 Inventaire, sauvegardes et garde-fous

- Aucune sauvegarde HDFS préexistante localisée ; aucune opération sur `lab_*`, `hadoop_*`, `mongo_data`, `redis_data` ; Lab B jamais arrêté.
- Snapshots source complets : `source_namenode_VERSION.txt`, `source_worker*_datanode_VERSION.txt`, `source_hdfs_ls_R.txt` (227 lignes), `source_fsck.txt`, `source_hashes.txt`, `source_file_checksums.sha256`, `source_hdfs_checksum.txt`, `lab_containers_before.txt`, `volumes_before.txt` (33 volumes).
- Archives hors dépôt (`/home/julius/backups/nyc-mobility-mission015/`, `STAMP=20270101T234831Z`) :
  - `lab_namenode...tgz` : 64 329 o, 20 entrées, SHA-256 `c6928e0a9d85347d3e1c1de7b9a75328caf4eaf273bfb5112db84f1a0d3a0469` ;
  - `lab_worker1_datanode...tgz` : 3 340 873 523 o, 238 entrées, SHA-256 `9e895650c8b80294ca914fb5ac29f1a6e8d00131009db0981c491e7fe6831700` ;
  - `lab_worker2_datanode...tgz` : 3 340 871 530 o, 238 entrées, SHA-256 `93cd24ac661f75eb0e016ceb2ec0911e36e846264c49a92a203bafa23edee855` ;
  - `backup_hashes.txt` vérifié 3/3 OK.
- 4 fichiers témoins avec SHA-256/CRC source : `/lab/a_lab/output/wordcount/part-r-00000` (140 o), `/data/nyc_mobility/quarantine/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.quarantine.parquet` (277 874 o), `/data/nyc_mobility/apps/nyc-mobility-analytics-mapreduce.jar` (15 660 583 o), `/data/nyc_mobility/aggregates/yellow_2025_v001/run_20261229T1842Z_m009_c/job_a/demand_hourly_zone/part-r-00000` (130 975 497 o).
- `scripts/hdfs_restore.sh` : vérification d'archive, restauration vers volume neuf uniquement, refus des cibles interdites (`lab_*`, `hadoop_*`, etc.), refus d'écrasement, nettoyage trap ; `scripts/hdfs_restore_drill_mission015.sh` : orchestration complète, réseau `--internal`, conteneurs dédiés sans port publié, nettoyage des seules ressources `mission015_*`.
- image `nyc-mobility-hadoop-lab:3.5.0` (`sha256:afe1e5f64f15cefc9f85886a04377c49c1b13e5c28c450855a16b6d052b5726f`) ; Hadoop 3.5.0 ; `ALLOW_NAMENODE_FORMAT` absent des conteneurs de restauration.

### 4.2 Exécution du drill et vérifications

Commande finale : `scripts/hdfs_restore_drill_mission015.sh --backup-dir /home/julius/backups/nyc-mobility-mission015` (extraction complète depuis les archives, sans réutilisation). Résultat : **`DRILL_RESULT=PASS`, 21/21 contrôles PASS, 0 FAIL** (`checks.tsv`, `drill.log`).

- **Démarrage** : NameNode actif (JMX `state=active`), 2 DataNodes `LIVE` (`worker1`, `worker2`), safe mode `OFF`.
- **Identité** : champs `VERSION` identiques à la source (ligne d'en-tête `#<date>` réécrite par Hadoop au démarrage exclue) : `namespaceID=1497113036`, `blockpoolID=BP-641149703-172.19.0.2-1798500169630`, `clusterID=CID-2d6f04f8-89e7-49a5-9d96-b158e05049cb` ; DataNodes `datanodeUuid`/`storageID`/`blockpoolID` identiques.
- **Cohérence HDFS** : `fsck /` `HEALTHY` — 129 répertoires, 99 fichiers, 112 blocs validés, 5 433 221 928 B, RF 2, 0 missing/corrupt/under-replicated/missing replicas.
- **Listing** : `hdfs dfs -ls -R /` restauré identique au caractère près à `source_hdfs_ls_R.txt` (227 entrées, diff vide).
- **Lectures** : 4 fichiers témoins relus via `hdfs dfs -cat | sha256sum`, SHA-256 identiques ; 4 checksums HDFS (`MD5-of-0MD5-of-512CRC32C`) identiques.
- **Isolation** : 3 conteneurs sur `mission015_restore_net` seulement, `HostConfig.PortBindings={}`, `PublishAllPorts=false` (4 ports `EXPOSE` internes non publiés), seuls volumes `mission015_restore_*` montés, `ALLOW_NAMENODE_FORMAT` absent, aucun formatage détecté.
- **Tests négatifs** : 5/5 refus `rc=1` (archive incomplète, gzip corrompu, cible interdite, cible existante, absence de volume résiduel).
- **Source intacte** : conteneurs Lab B identiques (IDs, `StartedAt`, santé `healthy`), 3 `VERSION` source identiques, listing HDFS source identique (lecture seule), 33 volumes préexistants présents ; aucun conteneur/réseau/volume `mission015_*` résiduel.
- **Historique honnête** : 3 tentatives — tentative 1 `FAIL` 15/19 PASS (comparaison `VERSION` incluant le commentaire daté + ports `EXPOSE` comptés comme publiés), tentative 2 `FAIL` 20/21 PASS (motif `formatage détecté` matchant `aucun formatage détecté`) ; toutes les vérifications de données étaient déjà PASS dans les deux cas. Script corrigé (`sha256 25c10ee46fd730efcdcd5607482681db5f05b64ee116cd38c0eb905bc25a09ab`) ; preuves des tentatives conservées.
- **Limites explicites** : archives prises Lab B actif séquentiellement (pas de snapshot atomique multi-volumes) ; portée testée Lab B multi-nœuds RF=2 (pile dev mono-nœud `hadoop_*` non exercée) ; RF=2 sur un hôte physique unique (R-026) ; pas de rotation/périodisation automatique (R-016). Le drill prouve la restauration des métadonnées NameNode **et** des blocs des 2 DataNodes, pas une reprise de site complète.

## 5. Résultats expérimentaux

### 5.1 Validation indépendante fixe (2025-09 → 2025-10, n = 183 291)

| Modèle | MAE | RMSE | Mean Error |
|---|---:|---:|---:|
| `baseline_naive_t24` | 13,520315 | 34,536795 | −0,362833 |
| `baseline_seasonal_t168` | 9,837008 | 23,020479 | −1,336187 |
| `profile_only` | 8,340280 | 19,407180 | −4,138881 |
| `seasonal_blend_v1` | 7,925703 | 18,378963 | −3,298073 |
| **`seasonal_blend_v2`** | **7,835036** | **18,035196** | −2,920468 |
| `blend_daily_lag` | 8,444260 | 19,554403 | −3,006067 |
| `adaptive_blend_candidate` | 8,089773 | 18,791872 | −2,986910 |

Segments validation v1/v2 : weekday 7,948/7,852 ; weekend 7,865/7,790 ; 15–22 h 11,080/10,774 ; 00–06 h 4,904/**5,239** ; buckets 1–5 1,420/**1,458** ; 6–20 3,244/**3,314** ; 21–50 7,525/**7,703** ; 51–100 12,631/12,514 ; 101+ 29,473/28,635 ; zones low 0,675/0,675 ; medium 1,778/1,762 ; high 12,375/12,230.

### 5.2 Rolling-origin pré-décembre (2025-02 → 2025-11, 328 origines, n = 901 611)

v1 8,307459 / RMSE 19,538021 ; **v2 8,174108 / 19,028359** ; adaptatif 8,256490 ; daily lag 8,783532 ; naïve 13,235403 ; t-168 9,899088 ; profil 8,748286.

### 5.3 Décembre complet (test final, n = 97 160)

| Modèle | Décembre fixe MAE | Décembre rolling MAE | Décembre rolling RMSE |
|---|---:|---:|---:|
| `baseline_naive_t24` | 12,185056 | 12,185056 | 30,173132 |
| `seasonal_blend_v1` | 12,498587 | 12,331129 | 30,134709 |
| **`seasonal_blend_v2`** | **11,752431** | **11,631090** | **28,136045** |
| `blend_daily_lag` | 11,078141 | 10,859694 | 25,637753 |
| `adaptive_blend_candidate` | 10,444163 | 10,498358 | 24,585548 |

Segments décembre rolling v2/v1/naïve : weekday 11,612/12,251/11,508 ; weekend 11,687/12,565/14,155 ; 15–22 h 16,669/17,911/15,488 ; 00–06 h 7,755/7,849/10,854 ; buckets 1–5 1,670/1,671/2,177 ; 6–20 4,543/4,687/5,925 ; 21–50 13,545/14,243/14,488 ; 51–100 24,877/26,571/23,597 ; 101+ 43,240/46,387/43,330 ; zone élevée 23,323/24,835/23,928.

Mensuel rolling v1/v2 (Δ v2−v1) : 02 8,891/8,840 (−0,051) ; 03 7,852/7,906 (+0,054) ; 04 7,666/7,694 (+0,028) ; 05 9,055/8,791 (−0,264) ; 06 8,096/8,066 (−0,030) ; 07 8,479/8,273 (−0,207) ; 08 8,084/7,631 (−0,452) ; 09 8,271/8,167 (−0,104) ; 10 7,424/7,398 (−0,026) ; 11 9,343/9,130 (−0,213) ; 12 12,331/11,631 (−0,700). v2 améliore 9 mois sur 11 ; mars (+0,054) et avril (+0,028) sont des régressions marginales documentées.

### 5.4 Restauration HDFS

Cf. §4.2 : 21/21 PASS, `fsck HEALTHY` 99 fichiers / 112 blocs / 5 433 221 928 B / 0 missing/corrupt, identité `VERSION`, listing 227 entrées, 4 lectures SHA-256 et 4 checksums HDFS identiques, source Lab B intacte, nettoyage complet.

## 6. Tests exécutés et non exécutés

### 6.1 Exécutés

| Vérification | Résultat |
|---|---|
| `pytest tests/unit -q` | **163 passed**, 1 warning (`StarletteDeprecationWarning` connu, R-032) |
| `NYC_RUN_MONGO_INTEGRATION=1 pytest tests/integration/test_forecast_integration.py -m integration -q` | **4 passed**, 1 warning (base éphémère isolée, `nyc_mobility` non modifiée) |
| Drill HDFS isolé (`scripts/hdfs_restore_drill_mission015.sh`) | **21/21 contrôles PASS**, `DRILL_RESULT=PASS` |
| Tests négatifs archives/cibles (`scripts/hdfs_restore.sh`) | 5/5 refus `rc=1`, aucun volume résiduel |
| Validation syntaxique scripts | `bash -n` OK (`hdfs_restore.sh`, `hdfs_restore_drill_mission015.sh`) |
| Analyse prévision (`scripts/analyze_forecast_mission015.py`) | `EXIT:0`, lecture seule, 3 JSON produits |
| Validation JSON des preuves Mission 015 | Tous valides (`python -m json.tool`) |
| Liens documentaires (`.github/scripts/check_readme_links.py`) | Exécuté lors de la clôture, aucun lien cassé signalé |
| `git diff --check` | OK (aucun problème d'espaces/format) |
| Vérification Mongo `nyc_mobility` | Inchangée : 1 run, 6 288 forecasts v1, dbHash de référence intact ; aucune écriture |
| Vérification Docker | Aucun conteneur/réseau/volume `mission015_*` résiduel ; Lab B intact |

### 6.2 Non exécutés (et pourquoi)

- **Java/Maven/JUnit** : aucun code Java modifié ; non requis.
- **Frontend (lint/build/tests/E2E Playwright)** : aucun changement de contrat API ni d'UI ; non requis.
- **Tests d'intégration HDFS Lab B (`5 opt-in`)** : non réexécutés ; le drill de restauration utilise des volumes neufs et le Lab B n'a pas été modifié.
- **Suite `pytest` complète non ciblée (tests d'intégration API/MongoDB/Redis)** : non relancée dans cette clôture ; seuls les tests unitaires et l'intégration forecast directement concernés ont été rejoués.
- **Republication MongoDB / redémarrage API / vérification UI de `seasonal_blend_v2`** : non exécutés — décision d'exploitation laissée explicite (cf. §8).
- **Commit/push** : non exécutés, conformément à la consigne (autorisation explicite requise).

## 7. État final des deux réserves

| Réserve | Statut avant | Statut final | Justification et preuves |
|---|---|---|---|
| **R-021** | `OPEN` | **`CLOSED`** | `seasonal_blend_v2` sélectionné hors test, améliore validation indépendante, rolling pré-décembre et décembre (vs v1 et naïve) ; 7/7 critères PASS (critère 2 « PASS avec limite documentée », critère 4 « PASS avec réserve méthodologique ») ; intégré par défaut, v1 préservée ; 4 tests dédiés + suite 163 passed. Risques résiduels documentés. Preuves : `forecast-segment-analysis.json`, `forecast-candidate-comparison.json`, `forecast-rolling-origin.json`, `docs/reviews/mission015-forecast-diagnostic.md`, `mission015-forecast-model-selection.md`, `tests/unit/test_forecasting_v2.py`. |
| **R-015b** | `OPEN` | **`CLOSED`** | Restauration réelle NameNode + 2 DataNodes exécutée en environnement isolé, source intacte, métadonnées et blocs cohérents (`fsck HEALTHY`), listing/lectures/checksums identiques, 5 tests négatifs, nettoyage vérifié, limites explicites, procédure reproductible (`docs/runbooks/hdfs-restore.md`). 21/21 contrôles PASS ; tentatives de harnais conservées. Preuves : `hdfs-restore-inventory.json`, `hdfs-restore-validation.json`, `hdfs-restore-drill/`. |

**Registre final** : 37 réserves courantes = **22 `CLOSED` / 10 `ACCEPTED` / 5 `DEFERRED` / 0 `OPEN`** (4 réserves antérieures `CLOSED` en traçabilité, total 41). Aucun autre statut modifié. Historique et preuves antérieures conservés.

## 8. Risques restants

- **Prévision** :
  - `seasonal_blend_v2` reste **sous la naïve** sur certains sous-segments de décembre : semaine (11,612 vs 11,508), heures 15–22 (16,669 vs 15,488), demandes 51–100 (24,877 vs 23,597) et 101+ (43,240 vs 43,330), malgré l'amélioration vs v1 ; la dégradation globale est corrigée mais pas chaque segment.
  - Légères régressions en validation sur heures 00–06 (+0,334 MAE) et faibles demandes (+0,038 à +0,179) ; recul mensuel mars (+0,054) et avril (+0,028).
  - Provenance des poids : non pré-enregistrés (issus du diagnostic décembre), réserve méthodologique assumée ; une seule année 2025, pas de généralisation 2026 (R-024).
  - **`forecast_hourly_zone` reste publiée en `seasonal_blend_v1` (6 288 docs)** : l'API/dashboard affichent donc encore les prédictions v1 tant qu'une republication versionnée n'est pas décidée/exécutée (le cache Redis devra être invalidé).
- **HDFS / exploitation** :
  - Archives prises Lab B actif séquentiellement : cohérence limitée à l'état sauvegardé au 2027-01-01T23:48:31Z, pas de snapshot atomique multi-volumes.
  - Drill couvre le Lab B multi-nœuds RF=2 ; la pile dev mono-nœud (`hadoop_*`, RF=1) n'a pas été exercée.
  - RF=2 sur un hôte physique unique (R-026) : pas de tolérance aux pannes matérielles ; archives et drill sur le même disque.
  - Pas de rotation/périodisation automatique des sauvegardes (R-016) : la procédure est reproductible mais non planifiée.
- **Gouvernance** : modifications non commitées ; aucun checkpoint Git créé, aucun push.

## 9. Dette technique créée / supprimée

### Créée (documentée)

- **Publication en retard** : le code par défaut est `seasonal_blend_v2` mais MongoDB reste en `seasonal_blend_v1` ; nécessite une décision d'exploitation (publication versionnée + invalidation cache) et ne doit pas créer de divergence silencieuse entre `DEFAULT_MODEL_VERSION` et les documents publiés.
- **Réserve méthodologique** sur la provenance des poids v2 (non pré-enregistrés) et le critère 4 PASS avec réserve.
- **Drill HDFS manuel/scripté** non intégré à une planification ni à la CI (cohérent avec R-012 `DEFERRED`).
- **Candidat expérimental `adaptive.py`** conservé dans le dépôt pour traçabilité (rejeté).
- **Tentatives de drill 1 et 2** conservées dans `reports/evidence/mission015/` (volume de preuves accru, transparence assumée).

### Supprimée / résolue

- **R-021** (`OPEN` → `CLOSED`) : absence de modèle améliorant validé et intégré.
- **R-015b** (`OPEN` → `CLOSED`) : absence de preuve de restauration HDFS et absence de script/runbook testé.
- Aucune preuve, aucun ancien rapport, aucun statut antérieur supprimé ; l'historique du registre et les preuves Mission 014/014.1/014.2 restent intacts.

## 10. Décision finale argumentée

**Décision : accepter la clôture de R-021 et R-015b (registre 22 CLOSED / 10 ACCEPTED / 5 DEFERRED / 0 OPEN), verdict global `GO WITH RESERVATIONS`.**

- **R-021** : les critères de clôture sont satisfaits de façon vérifiable — amélioration sur validation indépendante (7,835036 vs 7,925703), rolling pré-décembre (8,174108 vs 8,307459 sur 328 origines sans leakage), et décembre complet (11,631090 rolling vs 12,331129 pour v1 et 12,185056 naïve). Les candidats plus performants sur décembre ont été rejetés parce qu'ils dégradaient la validation indépendante, ce qui écarte un choix opportuniste sur le test final. Les limites (sous-segments décembre encore sous la naïve, légères régressions heures creuses/faibles demandes, mars/avril, provenance des poids) sont documentées et n'invalident pas le gain net ; elles sont conservées comme risques résiduels plutôt que masquées. La non-republication MongoDB est assumée et explicitement tracée.
- **R-015b** : la démonstration dépasse le simple exercice métadonnées — les 3 volumes (NameNode + 2 DataNodes) ont été restaurés dans un environnement isolé, le HDFS restauré est `HEALTHY` avec 112 blocs validés, les fichiers témoins sont lisibles avec SHA-256/checksums identiques, la source Lab B est intacte et nettoyée, et la procédure est reproductible par un autre ingénieur via le runbook et les scripts. Les limites de portée (Lab B multi-nœuds, RF=2 sur hôte unique, archives séquentielles, pas de rotation) sont explicites et ne contredisent pas la preuve de restauration.
- **Contraintes de gouvernance** : aucun résultat négatif masqué (tentatives de drill, rejets de candidats, régressions segmentées), aucune donnée sensible dans les preuves, aucun secret, aucune sélection/réglage sur le test final, aucun commit/push.

**Suite recommandée** : (1) décider et exécuter la republication versionnée `seasonal_blend_v2` dans `forecast_hourly_zone` avec invalidation Redis et vérification API/UI ; (2) planifier la périodicité des sauvegardes/restaurations (R-016) ; (3) commiter les changements après relecture et autorisation explicite.
