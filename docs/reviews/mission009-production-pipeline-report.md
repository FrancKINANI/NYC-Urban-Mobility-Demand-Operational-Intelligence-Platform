> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 009 — Pipeline de production et analytique Hadoop (Yellow Taxi 2025)

**Date :** 2026-12-29
**Statut :** **terminée — préparation B de production exécutée, Job A et Job B Java MapReduce natifs Parquet exécutés et réconciliés, première publication MongoDB validée et réexécutée sans doublon.** Travail commité dans `1c2828b` (`Add unit tests for analytics validation, MongoDB publication, and quality production policy`, 2026-12-29 20:00:37 UTC) et présent sur `origin/main`.
**Environnement :** Lab B permanent (`nyc-mobility-lab-master`, `nyc-mobility-lab-worker1`, `nyc-mobility-lab-worker2`, 2 DataNodes LIVE, 2 NodeManagers RUNNING), 1 master + 2 workers, hôte physique unique. Stack dev : seul `nyc-mobility-mongodb` a été démarré pour la publication ; `nyc-mobility-hadoop` et `nyc-mobility-redis` restent `Exited (0)`.
**Preuves :** [`reports/evidence/mission009_preparation_manifest.json`](../../reports/evidence/mission009_preparation_manifest.json), [`mission009_analytics_manifest.json`](../../reports/evidence/mission009_analytics_manifest.json), [`mission009_mongodb_publication_manifest.json`](../../reports/evidence/mission009_mongodb_publication_manifest.json), journaux `mission009_*.txt` dans `reports/evidence/`.
**Code :** `src/quality/policy.py`, `src/quality/prepare_production.py`, `src/analytics/{run_analytics,validate_outputs,publish_mongodb}.py`, `jobs/analytics-mapreduce/`, tests `tests/unit/test_quality_production_policy.py`, `tests/unit/test_analytics_validation.py`, `tests/unit/test_publish_mongodb.py`.
**Contrats :** inchangés (`specs/001-core-analytics/contracts/mapper-reducer-contracts.md`, `mongodb-collections.md`) ; seuls les chemins/format JSONL déjà prévus sont utilisés.

---

## 1. Objectif et garde-fous

Produire les premières données analytiques métier 2025 avec Hadoop sur le Lab B :

1. implémenter et exécuter la préparation B de production (règles D-05/D-06/D-14) par lots bornés, sans charger les 48,7 M de lignes en RAM ;
2. implémenter et exécuter Job A (Demande + Performance, clé `hour_start × pickup_location_id`) et Job B (OD, clé `period_grain × period_start × origin × destination`) en Java MapReduce natif lisant directement les Parquet `clean/` (D-03/D-13) ;
3. valider et réconcilier les sorties contre un calcul indépendant sur échantillon borné ;
4. publier les agrégats validés dans MongoDB de façon versionnée, idempotente, uniquement après validation (D-08).

Garde-fous respectés : périmètre Yellow Taxi 2025 inchangé ; aucune conversion texte de production ; ni Spark ni Hive ; pas de benchmark hors question technique ; volumes Lab B et identité NameNode intacts (`fsck /` HEALTHY, aucun `down -v`, aucun formatage) ; aucune modification des contrats métier. Le travail a été commité après rédaction dans `1c2828b` et est présent sur `origin/main`.

---

## 2. Audit ciblé — réutilisé, complété, ajouté

| État | Éléments |
|---|---|
| **Déjà implémenté / réutilisé** | Ingestion HDFS `src/ingestion/` (adaptateur `HdfsClient` étendu aux variables `NYC_HDFS_CONTAINER`/`NYC_WEBHDFS_URL` pour le Lab B) ; socle B `src/quality/{canonical,batches,partition,profile,hdfs_layout}.py` (harmonisation variante C 25 colonnes, lecture/écriture Parquet bornée, partition pilotée par masques, layout HDFS) ; Lab B permanent (2 DNs, 2 NMs, profils A/B) ; PoC Java Parquet et conventions de build Maven (`poc/parquet-hadoop/`). |
| **Complété pour la production** | Politique de qualité D-05/D-06/D-14 et features (`src/quality/policy.py`) ; CLI de préparation de production (`src/quality/prepare_production.py`) ; soumission/validation/réconciliation (`src/analytics/run_analytics.py`, `validate_outputs.py`) ; jobs Java `jobs/analytics-mapreduce/` (`JobA.java`, `JobB.java`, clés `HourZoneKey`/`DayOdKey`, agrégats `AdditiveStats`, `JsonUtil`) ; publication MongoDB (`src/analytics/publish_mongodb.py`). |
| **Corrigé pendant la mission** | `run_analytics.py` et `validate_outputs.py` utilisaient le WebHDFS dev (`127.0.0.1:9870`) alors que le Lab B expose `127.0.0.1:19870` ; défauts Lab B ajoutés (surchargés par `NYC_WEBHDFS_URL`). `publish_mongodb.py` : validation stricte des manifestes, refus d'écrasement d'une version active par un autre `run_id`, comptages par version/run. |
| **Réellement restant (hors Mission 009)** | API FastAPI, dashboard React/TypeScript/Recharts, cache Redis applicatif avec fallback/benchmark, prévision D-11, collection `forecast_hourly_zone`, vérification académique D-03. `explain("executionStats")` a été exécuté sur 8 requêtes représentatives (IXSCAN) ; il restera à le rejouer sur les requêtes réelles de l'API une fois celle-ci implémentée. |

Tests unitaires : **34 passed** (`test_quality_production_policy.py`, `test_analytics_validation.py`, `test_publish_mongodb.py` + tests Mission 005 inchangés) ; validation de bout en bout sur fixtures (10 lignes valides, 4 flaggées, 9 clés Job A, 10 clés OD) avant le run réel.

---

## 3. Préparation B de production (D-05/D-06/D-14)

### 3.1 Règles et paramètres consignés au manifeste

- **Rejet minimal** : timestamps pickup/dropoff manquants, `dropoff < pickup`, durée ou distance négative, zone pickup/dropoff absente ou hors 1..265, pickup hors année 2025 ou hors mois du fichier (`PICKUP_OUTSIDE_TARGET_PERIOD`).
- **Flags non bloquants** : `ZERO_DURATION`, `ZERO_DISTANCE`, `EXTREME_DURATION` (> 360 min), `EXTREME_DISTANCE` (> 100 mi), `EXTREME_SPEED` (> 100 mph), `UNKNOWN_ZONE_264`, `OUTSIDE_NYC_265`, `NEGATIVE_AMOUNT`, `NULL_VALUE`, `DUPLICATE_CANDIDATE`.
- **Features** : `duration_minutes`, `estimated_speed_mph` (si durée > 0 et distance > 0), `pickup_hour`, `pickup_date`, `pickup_dow` (0=lundi..6=dimanche), `pickup_month` — timestamps naïfs heure locale `America/New_York`, fall-back fusionné dans le bucket mural (D-06), aucune reconstruction UTC.
- **Doublons (D-14)** : hash déterministe 128 bits des 20 champs canoniques, calculé en 2 passes bornées avec 32 buckets disque ; flag uniquement, aucune suppression.

### 3.2 Run réel

Run : `run_20261229T181713Z_m009_b` (`dataset_version=yellow_2025_v001`, `quality_policy_version=quality_policy_d05_d06_d14_v1`), source HDFS Lab B `/data/nyc_mobility/raw/yellow_taxi/year=2025` (12 fichiers, 829 973 299 o, SHA-256 vérifiés contre le manifeste d'ingestion Lab B `run_20261229T180352Z_8489d2`). Lots de 65 536 lignes.

| Comptage | Valeur |
|---|---:|
| Fichiers lus | 12 |
| `raw_rows` | 48 722 602 |
| `staged_rows` | 48 722 602 |
| `valid_rows` (clean) | **48 720 153** |
| `rejected_rows` (quarantine) | **2 449** |
| `flagged_rows` (sous-ensemble valide) | **13 710 295** |

| Motif de rejet | Lignes |
|---|---:|
| `DROPOFF_BEFORE_PICKUP` | 2 235 |
| `NEGATIVE_DURATION` | 2 235 (mêmes lignes) |
| `PICKUP_OUTSIDE_TARGET_PERIOD` | 214 |
| autres motifs | 0 |

| Flag (lignes valides) | Lignes |
|---|---:|
| `ZERO_DURATION` | 544 069 |
| `ZERO_DISTANCE` | 1 402 945 |
| `EXTREME_DURATION` | 14 915 |
| `EXTREME_DISTANCE` | 2 870 |
| `EXTREME_SPEED` | 12 241 |
| `UNKNOWN_ZONE_264` | 148 893 |
| `OUTSIDE_NYC_265` | 223 314 |
| `NEGATIVE_AMOUNT` | 2 853 498 |
| `NULL_VALUE` | 11 610 722 |
| `DUPLICATE_CANDIDATE` | 2 |

Doublons : 1 groupe de hash, 2 lignes candidates (toutes sources), toutes deux valides et flaggées ; aucune suppression.

### 3.3 Réconciliation et publication HDFS

Tous les invariants sont vrais dans le manifeste : `raw_rows == valid_rows + rejected_rows`, `raw_rows == staged_rows`, `clean_rows == valid_rows`, `quarantine_rows == rejected_rows`, `flagged_rows <= valid_rows`, `expected_total_rows_match` (48 722 602), comptage doublons cohérent.

| Couche | Fichiers | Lignes | Taille HDFS |
|---|---:|---:|---:|
| `staging/yellow_taxi/year=2025` | 12 | 48 722 602 | 1 061 908 833 o |
| `clean/yellow_taxi/year=2025` | 12 | 48 720 153 | 1 509 305 639 o |
| `quarantine/yellow_taxi/year=2025` | 12 | 2 449 | 2 166 804 o |

Écriture dans un répertoire temporaire HDFS puis renommage vers les couches cibles ; 36 fichiers vérifiés. Manifeste persisté dans `/data/nyc_mobility/runs/run_20261229T181713Z_m009_b/preparation_manifest.json`.

**Ressources observées :** durée totale **813,1 s** ; téléchargement HDFS 167,2 s ; classification 356,3 s ; passe hash 111,4 s + réduction 35,0 s ; publication 98,1 s (docker cp 15,6 s, `hdfs put` 60,4 s, `hdfs mv` 22,1 s) ; pic RSS processus Python **247,6 MiB** ; aucun lot > 65 536 lignes ; 32 buckets disque bornés pour le hash. Les JVM HDFS de transfert CLI ne sont pas comptées dans ce RSS.

---

## 4. Jobs C — Java MapReduce natif Parquet

### 4.1 Implémentation

`jobs/analytics-mapreduce/` (Java 17, `parquet-hadoop 1.15.2`, `hadoop-client 3.5.0` fourni), jar `nyc-mobility-analytics-mapreduce.jar` SHA-256 `a5c0a86491b25de88ad484240cc5ebcdb8861f5af94b8b289502df860ba9bbb0`.

- **Job A — Demande + Performance** : projection de 7 colonnes (`pickup_datetime`, `pickup_location_id`, `duration_minutes`, `trip_distance_mi`, `estimated_speed_mph`, `quality_flags`, `is_valid`) ; mapper émet 1 enregistrement additif par trajet valide ; combiner additif ; 1 reducer logique par clé `HourZoneKey(hour_start, pickup_location_id)` ; le reducer vérifie qu'aucune ligne `is_valid=false` n'est lue, calcule les moyennes `sum/count` et écrit deux documents JSONL par clé via `MultipleOutputs` (`demand_hourly_zone`, `performance_hourly_zone`), `median_duration_min=null` (D-07).
- **Job B — OD** : projection de 4 colonnes (`pickup_datetime`, `pickup_location_id`, `dropoff_location_id`, `is_valid`) ; clé `DayOdKey(day_start, origin, destination)`, grain `day` ; sortie JSONL `od_flows`.
- Les deux jobs lisent directement `clean/` (D-13, aucune conversion texte), vérifient defensivement la conformité des lignes (types, zones 1..265, `is_valid=true`) et échouent explicitement sinon.

### 4.2 Exécution YARN

Run : `run_20261229T1842Z_m009_c` ; entrée `/data/nyc_mobility/clean/yellow_taxi/year=2025` ; sortie neuve `/data/nyc_mobility/aggregates/yellow_2025_v001/run_20261229T1842Z_m009_c/` ; `mapreduce.job.reduces=2` (choix d'exécution non figé par contrat).

| Élément | Job A | Job B |
|---|---|---|
| Application YARN | `application_1798566101940_0001` | `application_1798566101940_0002` |
| État final | `SUCCEEDED` | `SUCCEEDED` |
| Durée client (mur) | **496,0 s** | **342,4 s** |
| Durée YARN (`elapsedTime`) | 479,7 s | 319,3 s |
| Splits / maps lancées | 12 / 12 | 12 / 12 |
| Reduces lancées | 2 | 2 |
| Lignes lues (`Map input records`) | 48 720 153 | 48 720 153 |
| Lignes émises (`ROWS_EMITTED`) | 48 720 153 | 48 720 153 |
| Combiner entrées / sorties | 50 952 702 / 3 662 716 | 51 257 724 / 7 465 690 |
| Groupes/clés réduits | **1 430 167** | **4 349 888** |
| `Reduce input records` | 1 430 167 | 4 928 119 |
| `Reduce input groups` | 1 430 167 | 4 349 888 |
| `Bytes Read` (MapReduce) | 807 746 745 o | 329 487 492 o |
| Parquet `bytesread` | 804 935 565 o | 326 676 312 o |
| Pic mémoire physique map / reduce | 467,9 MB / 292,9 MB | 460,9 MB / 330,8 MB |
| CPU cumulé tâches (`CPU time`) | 500 390 ms | 417 970 ms |
| `vcoreSeconds` / `memorySeconds` YARN | 2 126 / 757 946 | 1 453 / 519 515 |
| Compteurs métier | `FLAGGED_ROWS=13 710 295`, `SPEED_VALID_ROWS=46 788 678` | — |
| Tâches échouées / tuées | 0 / 0 | 0 / 0 |

Note : `Reduce output records=0` dans les compteurs globaux car les sorties passent par `MultipleOutputs` ; les fichiers réels sont dans les répertoires nommés. Des fichiers `part-r-0000*` vides à la racine du job sont normaux avec `MultipleOutputs`.

### 4.3 Sorties HDFS

| Sortie | Fichiers `part-*` | Clés / lignes | Taille |
|---|---:|---:|---:|
| `job_a/demand_hourly_zone` | 2 | 1 430 167 | 261 849 840 o |
| `job_a/performance_hourly_zone` | 2 | 1 430 167 | 597 148 931 o |
| `job_b/od_flows` | 2 | 4 349 888 | 998 190 584 o |
| **Total JSONL** | 6 | 5 780 055 clés (3 collections) | **1 857 189 355 o** (~1,86 GB) |

**Ressources conteneurs observées** (`docker stats` toutes les 5 s, valeurs ponctuelles non garanties comme maxima) : Job A — pics master 927,3 MiB, worker1 1 402,9 MiB, worker2 1 652,7 MiB ; CPU max ~106 % par conteneur (limite 1 CPU, mesure hôte instantanée) ; `MemAvailable` hôte min **5,15 GiB**. Job B — pics master 947,0 MiB, worker1 1 421,3 MiB, worker2 1 709,1 MiB ; `MemAvailable` min **5,42 GiB**. Préflight initial `MemAvailable=7,194 GiB` (zone BORDERLINE 6,5–7,5 GiB), réévaluation explicite consignée : préparation B réussie avec RSS 247,6 MiB, jobs bornés AM 256 Mo + maps/reduces 384 Mo, marge > 5 GiB, PSI mémoire 0.00, aucune charge parallèle. Aucun OOM conteneur, aucun échec de tâche.

---

## 5. Validation et réconciliation (D)

Validation en flux (sans set global en RAM) des JSONL HDFS :

- marqueur `_SUCCESS` présent pour Job A et Job B ;
- schéma strict de chaque document (champs exacts du contrat, types, `timezone`, `run_id`, `dataset_version`), `median_duration_min=null`, valeurs non négatives ;
- clés strictement croissantes dans chaque partition ; fichiers demand/performance appariés ; `pickup_count == trip_count` pour chaque clé ;
- **réconciliation complète** : `sum(demand.pickup_count) = sum(performance.trip_count) = sum(od_flows.trip_count) = 48 720 153 = valid_rows` ; `sum(flagged_count) = 13 710 295 = flagged_rows` ; `demand_keys = performance_keys = 1 430 167` ; `od_keys = 4 349 888` ;
- **contrôle indépendant Python/PyArrow** relisant `clean/` par lots sur un échantillon borné :
  - mois `2025-01` : **96 989 clés**, **3 475 080 lignes** recalculées ; écarts max absolus sommes : durée `3,33e-7`, distance `2,33e-10`, vitesse `5,00e-7` ; moyennes : ≤ `5,00e-7` ;
  - jours OD `2025-01-01`, `2025-01-15`, `2025-01-31` : **28 385 clés**, **349 112 lignes** recalculées ; comptages identiques.
- **Tolérances flottantes documentées** (non bit à bit) : sommes `1e-6 abs + 1e-9 rel` ; moyennes `2e-6 abs + 1e-9 rel` (sorties Java sérialisées en `%.6f`, ordre d'addition différent). Toutes les vérifications sont PASS.

Durée validation en flux : **205,8 s** ; contrôle indépendant : **8,0 s** ; durée totale runner (préflight, copie jar, 2 jobs, validation, manifeste) : **1 068,5 s** (~17,8 min). Manifeste persisté dans `/data/nyc_mobility/runs/run_20261229T1842Z_m009_c/analytics_manifest.json`.

---

## 6. Publication MongoDB (E)

`src/analytics/publish_mongodb.py` refuse tout manifeste non `SUCCEEDED` ou non réconcilié avant la moindre écriture. Ordre appliqué : contrôle des manifestes → vérification qu'aucun autre `run_id` n'est déjà `SUCCEEDED` pour `dataset_version` → index D-08 → `pipeline_runs` `RUNNING` → `zones` → stream des JSONL HDFS validés et upsert `ReplaceOne` par `_id` logique stable → vérification des comptages par collection et par version → `pipeline_runs` `SUCCEEDED`. En cas d'échec, le run est marqué `FAILED`.

- Base : `nyc_mobility` (MongoDB 8.0, `nyc-mobility-mongodb`, port `127.0.0.1:27017` uniquement).
- `_id` logiques : `dataset_version|YYYY-MM-DDTHH:MM|pickup_location_id` (demand/performance), `dataset_version|day|YYYY-MM-DD|origin|destination` (od), `location_id` (zones), `run_id` (pipeline_runs), conformes aux exemples des contrats (`docs/06`).
- Champs publiés : strictement ceux émis par les jobs (`dataset_version`, `run_id`, `hour_start`/`period_start`, `timezone`, `pickup_location_id`, `pickup_count`/métriques, `dropoff_location_id`, `period_grain`, `trip_count`) ; aucun champ inventé, pas de `borough` (jointure référentiel non demandée dans les agrégats Hadoop), `median_duration_min=null`.

| Collection | Attendus | Écrits | Vérifiés (run/version) |
|---|---:|---:|---:|
| `demand_hourly_zone` | 1 430 167 | 1 430 167 | 1 430 167 |
| `performance_hourly_zone` | 1 430 167 | 1 430 167 | 1 430 167 |
| `od_flows` | 4 349 888 | 4 349 888 | 4 349 888 |
| `zones` | 265 | 265 | 265 |
| `pipeline_runs` | 1 | 1 | 1 (`SUCCEEDED`) |

- Durée de la première publication : **827,3 s** (~13,8 min), lots de 2 000 documents ; aucun doublon (unique + `_id`). Index créés : uniques `demand/performance (dataset_version, pickup_location_id, hour_start)`, unique `od_flows (dataset_version, period_grain, period_start, pickup_location_id, dropoff_location_id)`, non uniques `demand/performance (dataset_version, hour_start)`, `pipeline_runs (status, started_at)`, `zones (borough)`. La collection `forecast_hourly_zone` et son index ne sont pas créés prématurément (prévision non implémentée).
- **Réexécution idempotente** : second lancement de `publish_mongodb.py` sur le même `run_id` et le même `dataset_version` le **2026-12-29 de 19:12:08Z à 19:21:08Z (540,4 s)** ; manifeste `reports/evidence/mission009_mongodb_publication_rerun_manifest.json` (`SUCCEEDED`, erreurs 0). Comptages après réexécution : `demand_hourly_zone` 1 430 167, `performance_hourly_zone` 1 430 167, `od_flows` 4 349 888, `zones` 265, `unique_id_ok=true`, `version_rows == expected`, `pipeline_runs` contient toujours un seul document pour `yellow_2025_v001` ; aucun doublon créé.
- `explain("executionStats")` : exécuté sur 8 requêtes représentatives du contrat API (`reports/evidence/mission009_mongodb_explain.json`) : toutes utilisent un **`IXSCAN`** avec `totalKeysExamined == totalDocsExamined == nReturned` (aucun `COLLSCAN`, aucun document examiné en excès), temps 0–33 ms. Couverture : `demand_hourly_zone` par zone+période (index `dataset_version,pickup_location_id,hour_start`) et toutes zones par heure (index `dataset_version,hour_start`) ; idem `performance_hourly_zone` ; `od_flows` par jour (index unique complet) et par paire OD ; dernier run `SUCCEEDED` (`status_1_started_at_-1`, `LIMIT`) ; `zones` par `borough`. Les requêtes réelles de l'API restent à valider avec l'API (non implémentée dans cette mission).

Limites de cette première publication : un seul flux batch séquentiel, pas de reprise partielle transactionnelle (le re-run réécrit par upsert les mêmes `_id`), pas d'écrasement d'une version active par un autre `run_id` (nouveau `dataset_version` requis), pas de publication vers d'autres bases, pas encore d'API/lecture servie.

---

## 7. Mesures demandées — synthèse

| Mesure | Préparation B | Job A | Job B |
|---|---|---|---|
| Dataset version | `yellow_2025_v001` | `yellow_2025_v001` | `yellow_2025_v001` |
| Run ID | `run_20261229T181713Z_m009_b` | `run_20261229T1842Z_m009_c` | `run_20261229T1842Z_m009_c` |
| Lignes lues | 48 722 602 | 48 720 153 | 48 720 153 |
| Lignes valides | 48 720 153 | 48 720 153 | 48 720 153 |
| Lignes rejetées | 2 449 | 0 `is_valid=false` lue | 0 `is_valid=false` lue |
| Lignes flaggées | 13 710 295 | 13 710 295 (`flagged_count` somme) | — |
| Durée de l'étape | 813,1 s | 496,0 s (client) / 479,7 s YARN | 342,4 s (client) / 319,3 s YARN |
| Maps / reducers réels | — | 12 maps / 2 reduces | 12 maps / 2 reduces |
| Volume lu | 829 973 299 o (raw) | 807 746 745 o (MapReduce) ; Parquet 804 935 565 o | 329 487 492 o (MapReduce) ; Parquet 326 676 312 o |
| Volume écrit | 2 573 381 276 o (3 couches) | 859,0 MB (2 collections JSONL) | 998,2 MB (JSONL) |
| Mémoire / CPU | pic RSS Python 247,6 MiB | pics conteneurs 927–1 653 MiB ; CPU cumulé 500 390 ms ; `memorySeconds` 757 946 | pics conteneurs 947–1 709 MiB ; CPU cumulé 417 970 ms ; `memorySeconds` 519 515 |
| Réconciliation | `raw=valid+rejected` vraie | `sum=48 720 153`, flagged=13 710 295 | `sum=48 720 153` |
| Statut final | `SUCCEEDED` | `SUCCEEDED` | `SUCCEEDED` |

Publication : 827,3 s, 1 430 167 + 1 430 167 + 4 349 888 = **7 210 222 documents analytiques** + 265 zones + 1 run `pipeline_runs`.

---

## 8. Anomalies, limites et points de vigilance

- **Hôte physique unique** : les 2 DataNodes/NodeManagers sont des conteneurs du même hôte (4 vCPU, 15,5 GiB RAM) ; RF=2 et distribution logiques, pas de tolérance aux pannes physique ni HA.
- **Préflight BORDERLINE** : 7,194 GiB au départ des jobs (< 7,5 GiB cible GO, > 6,5 GiB) ; réévaluation explicite documentée ; `MemAvailable` observé jusqu'à 5,15 GiB pendant Job A et 5,42 GiB pendant Job B, sans OOM ni échec de tâche. Ne pas lancer deux jobs lourds en parallèle.
- **Mesures mémoire conteneurs** : échantillonnage `docker stats` toutes les 5 s → pics observés, pas un maximum garanti ; le pourcentage CPU instantané peut dépasser 100 % sur un conteneur limité à 1 CPU.
- **Port WebHDFS** : le Lab B expose 19870 ; les scripts `run_analytics.py` et `validate_outputs.py` utilisent ce défaut Lab B (surchargeable via `NYC_WEBHDFS_URL`). Sans cela, le premier lancement a échoué avant tout job (`Connection refused` sur 9870) ; corrigé.
- **`median_duration_min=null`** (D-07) : non calculée, non vérifiable par valeurs.
- **Contrôle indépendant** : Python/PyArrow recalcule un mois + 3 jours OD (borné), pas les 48,7 M lignes ; la validation complète porte sur la forme, l'unicité/tri et la réconciliation des sorties.
- **MongoDB** : démarrage de `nyc-mobility-mongodb` uniquement pour la publication ; `nyc-mobility-hadoop` et `nyc-mobility-redis` restent arrêtés ; base `nyc_mobility` créée, volumes Lab B intacts ; MongoDB limité à 2 GiB (mémoire conteneur observée ~1,3 GiB pendant la publication).
- **Dernier run actif** : `pipeline_runs` contient un seul run `SUCCEEDED` pour `yellow_2025_v001` ; la sélection du run actif par l'API (dernier `SUCCEEDED`) reste à implémenter.
- **Condition académique D-03** toujours non vérifiée : ne pas l'inventer ; escalader si Hadoop Streaming était imposé.

---

## 9. Livrables et documentation

- Code : `src/quality/policy.py`, `src/quality/prepare_production.py`, `src/analytics/{__init__,run_analytics,validate_outputs,publish_mongodb}.py`, `jobs/analytics-mapreduce/`, tests `tests/unit/test_quality_production_policy.py`, `test_analytics_validation.py`, `test_publish_mongodb.py` ; `src/quality/README.md`, `src/analytics/README.md`.
- Preuves : `reports/evidence/mission009_preparation_manifest.json`, `mission009_analytics_manifest.json`, `mission009_mongodb_publication_manifest.json`, `mission009_mongodb_publication_rerun_manifest.json`, `mission009_mongodb_explain.json`, `mission009_ingestion_manifest_lab_b.json`, `mission009_fixture_validation.json`, journaux `mission009_*.txt`.
- Documentation mise à jour : `docs/04`, `docs/14`, `docs/10`, `docs/README`, `README`, `reports/README`, `docs/15`, `docs/01`, `docs/03`, `docs/05`, `docs/07`, `docs/08`, `docs/09`, `docs/cahier-des-charges.md`, `src/quality/README.md`, `src/analytics/README.md`, `specs/001-core-analytics/contracts/mapper-reducer-contracts.md`, ADR-004/005/README.
- **Commit** : travail commité dans `1c2828b` (2026-12-29 20:00:37 UTC) et poussé sur `origin/main` (vérifié par `git ls-remote origin refs/heads/main` = `1c2828b`). La mise à jour documentaire des tâches T026–T029/T031–T044 et des statuts post-commit reste locale au moment de la rédaction de cette section.

---

## 10. Éléments restant à faire (MongoDB, API, dashboard)

1. **MongoDB / D-08** : rejouer `explain("executionStats")` sur les requêtes réelles de l'API/dashboard (overview, séries demande/performance par zone, top flux OD, dernier run réussi) et consigner les plans (les 8 requêtes représentatives sont déjà validées en IXSCAN, voir §6) ; créer la collection/index `forecast_hourly_zone` lors de la prévision ; définir la sélection du run actif (`status=SUCCEEDED`, tri `started_at`) et la gestion d'un nouveau `dataset_version` ; éventuellement ajouter l'enrichissement `borough` via `zones` au niveau API (pas dans les agrégats).
2. **API FastAPI (D-09/D-12/D-15)** : lire MongoDB (jamais HDFS/Hadoop dans une requête), exposer métadonnées/enveloppe, règle de variation (période précédente, référence nulle → `null`, référence < 20 → pourcentage masqué), endpoints zones/demand/performance/od/overview/forecast, validation/bornage des filtres, local sans auth sur `127.0.0.1`, aucun endpoint de lancement de jobs.
3. **Redis (D-10)** : cache-aside TTL initial 300 s, clés avec `dataset_version` + `run_id` actif + endpoint + paramètres normalisés, fallback MongoDB si Redis indisponible, démarrage `nyc-mobility-redis` (volatile) et benchmark réel hit/miss/latence avec l'API.
4. **Prévision (D-11)** : séries horaires par zone depuis `demand_hourly_zone` validé, baselines naïve t-24 h et saisonnière t-168 h, split chronologique sans fuite, évaluation MAE/RMSE, publication `forecast_hourly_zone` avec `model_version`.
5. **Dashboard (D-09)** : React/TypeScript + Recharts (Streamlit exclu), pages Overview/Demand/Performance/Forecast, filtres, métadonnées, avertissements (demande observée vs non satisfaite, DST, médiane `null`), consommation API uniquement.
6. **Tests E2E et démonstration** : parcours complet, idempotence publication, scénarios Redis indisponible, `explain` documenté, mise à jour PDF du cahier des charges, revue finale des décisions.

---

## 11. Verdict

La Mission 009 atteint son objectif : les 48 722 602 lignes Yellow Taxi 2025 ont été lues par lots bornés, classées en 48 720 153 lignes valides et 2 449 rejets motivés, agrégées par Hadoop MapReduce natif Parquet en 1 430 167 clés heure×zone et 4 349 888 clés OD, entièrement réconciliées (`sum = valid_rows = 48 720 153`, `flagged = 13 710 295`), contrôlées indépendamment sur échantillon Python/PyArrow, puis publiées dans MongoDB de façon validée et idempotente. Les résultats métier fiables sont disponibles dans HDFS et dans MongoDB ; l'API, le cache, le dashboard et la prévision restent la suite logique.
