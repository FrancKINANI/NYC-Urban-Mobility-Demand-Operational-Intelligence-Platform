# Data Plan, schéma canonique et contrats de données

**Statut :** **décisions D-05, D-06, D-13 et D-14 closes le 2026-12-29 (Mission 008-A) et implémentées en production par la Mission 009 (2026-12-29)** : préparation B par lots exécutée sur les 48 722 602 lignes (staging/clean/quarantine HDFS, manifeste, réconciliation `raw = valid + rejected`), jobs Java MapReduce natifs Job A et Job B exécutés et réconciliés, publication MongoDB validée/idempotente. Les chiffres 2025 proviennent des mesures du 2026-12-15 (métadonnées) et du **profilage complet 2025 du 2026-12-22** (`docs/03-data-feasibility-report.md`, `reports/data-profile-2026-12-22.md`, `reports/evidence/`). L'architecture d'exécution du pipeline (étapes A–F, préparation par lots, publication MongoDB) est décrite dans [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) (Mission 003 ; étape A réalisée Mission 004 ; socle B Mission 005 ; **B de production, C et E réalisés Mission 009**, voir `docs/reviews/mission009-production-pipeline-report.md`) ; ce document reste la référence du plan de données et des contrats.

## 1. Source, périmètre et niveau de preuve

- **Source primaire :** NYC TLC Yellow Taxi Trip Records, fichiers mensuels **Parquet**.
- **Périmètre actif (D-01 tranchée) :** **2025 uniquement** — 2025-01 → 2025-12 (12 fichiers, **48 722 602 lignes**, **829 973 299 octets compressés / 0,83 GB**, 1 292 228 587 octets non compressés, variante **C**). **2022–2024 (36 fichiers) est différé**, hors périmètre de travail actuel.
- **Référentiel :** Taxi Zone Lookup CSV (265 lignes, IDs 1..265 contigus).
- **Principe :** les fichiers bruts sont immuables ; toute transformation produit une nouvelle couche avec version de run.

Distinction du niveau de preuve :
- **Disponibilité des fichiers** : 12/12 URL 2025 vérifiées HTTP 200 (mesure 2026-12-15 ; les 48 URL 2022–2025 avaient été vérifiées dans le même contrôle, les 36 hors 2025 étant différées).
- **Inspection des métadonnées** : footers Parquet des 12 fichiers 2025 (lignes, tailles, 1 variante : C) — mesure réelle.
- **Inspection d'échantillons (historique)** : 3 fichiers complets (2022-01, 2024-01, 2025-01) — vérification du 2026-12-15 ; les années 2022/2024 sont différées.
- **Profilage complet 2025** : **réalisé le 2026-12-22** sur les 12 fichiers (doublons, nulls financiers, distributions, quantiles, zones 264/265, DST) — `reports/data-profile-2026-12-22.md`. Le profilage étendu 2022–2025 du 2026-12-20 est conservé comme référence pour les années différées.
- **Règles de qualité décidées (D-05, 2026-12-29) et implémentées (Mission 009, 2026-12-29)** : rejet minimal + flags sur anomalies suspectes + sous-ensembles valides par métrique + seuils configurables justifiés par profilage ; `src/quality/policy.py` et `src/quality/prepare_production.py` les appliquent par lots bornés et écrivent staging/clean/quarantine HDFS.

Ne pas généraliser les observations des 3 échantillons ; seules les mesures du profilage 2025 font foi pour le périmètre actif.

## 2. Définitions des couches d'enregistrement

| Terme | Définition | Où elle vit |
|---|---|---|
| **Enregistrement brut** | Ligne telle que publiée par TLC, sans modification. | HDFS `raw/` (Parquet immuable) |
| **Enregistrement harmonisé** | Ligne convertie vers le schéma canonique (noms, types, champs absents, provenance), **avant** décision de validité ; peut contenir des anomalies. | HDFS `staging/` |
| **Enregistrement valide** | Enregistrement harmonisé satisfaisant toutes les règles bloquantes (`is_valid=true`) ; il peut porter des flags non bloquants. Seul cet ensemble entre dans les agrégats. | HDFS `clean/` et flux d'échange |
| **Enregistrement rejeté / en quarantaine** | Enregistrement harmonisé échouant à au moins une règle bloquante (`is_valid=false`), conservé avec motif et provenance ; jamais agrégé. | HDFS `quarantine/` |
| **Feature calculée** | Champ dérivé déterministe (ex. `duration_minutes`, `estimated_speed_mph`, `pickup_hour`), calculé après harmonisation et documenté comme dérivé. | `clean/` / échange |

Une ligne ne peut être classée que dans **une seule** catégorie finale : valide ou rejetée (les flags non bloquants s'ajoutent aux lignes valides).

## 3. Schéma canonique proposé

Le périmètre 2025 ne présente qu'une seule variante (C, 20 colonnes). Le schéma canonique reste néanmoins appliqué par robustesse et pour préparer une éventuelle extension à 2022–2024 (variantes A/B). Les types cibles ci-dessous sont une proposition ; **le socle B (Mission 005, 2026-12-28) implémente la variante C active 2025 vers `canonical_v1` (`src/quality/canonical.py`) : 20 champs canoniques nullables + 5 champs de provenance = 25 colonnes en staging (`staging_schema()`), sans filtrage ni décision de validité.** Le mapping des variantes A/B reste documenté pour l'extension différée et n'est pas implémenté.

| Champ source | Nom canonique | Type cible proposé | Requis MVP | Note d'harmonisation |
|---|---|---|---|---|
| `VendorID` | `vendor_id` | int32 nullable | Non | cast int32 |
| `tpep_pickup_datetime` | `pickup_datetime` | timestamp[us] | Oui | interprété comme heure locale NYC (D-06) |
| `tpep_dropoff_datetime` | `dropoff_datetime` | timestamp[us] | Oui | idem |
| `passenger_count` | `passenger_count` | int32 nullable | Non | nulls fréquents (mesurés sur 3 échantillons), ne pas bloquer |
| `trip_distance` | `trip_distance_mi` | double nullable | Oui pour performance | conserver valeur brute + flags |
| `RatecodeID` | `ratecode_id` | int32 nullable | Non | cast int32 |
| `store_and_fwd_flag` | `store_and_fwd_flag` | string nullable | Non | normaliser `string`/`large_string` |
| `PULocationID` | `pickup_location_id` | int32 | Oui | vérifier 1..265 ; zones 264/265 selon D-05 |
| `DOLocationID` | `dropoff_location_id` | int32 | Oui | idem |
| `payment_type` | `payment_type` | int32 nullable | Non | hors KPI cœur |
| `fare_amount` | `fare_amount` | double nullable | Non | hors KPI, conservé pour traçabilité |
| `extra` | `extra` | double nullable | Non | idem |
| `mta_tax` | `mta_tax` | double nullable | Non | idem |
| `tip_amount` | `tip_amount` | double nullable | Non | idem |
| `tolls_amount` | `tolls_amount` | double nullable | Non | idem |
| `improvement_surcharge` | `improvement_surcharge` | double nullable | Non | idem |
| `total_amount` | `total_amount` | double nullable | Non | idem |
| `congestion_surcharge` | `congestion_surcharge` | double nullable | Non | idem |
| `airport_fee` / `Airport_fee` | `airport_fee` | double nullable | Non | supprimer la casse `Airport_fee` ; présence/valeur à vérifier par millésime lors du profilage |
| `cbd_congestion_fee` (2025+) | `cbd_congestion_fee` | double nullable | Non | présent 2025 ; null pour les autres années ; hors KPI cœur |

### Champs techniques

| Champ | Rôle |
|---|---|
| `schema_version` | version du schéma canonique appliquée |
| `source_file` | chemin/URL logique du fichier d'origine |
| `source_row_number` | position dans le fichier source — **base 0** (index physique continu par fichier, à travers row groups et lots ; décision d'implémentation Mission 005) |
| `run_id` | identifiant du run d'ingestion/traitement |
| `dataset_version` | version du jeu de données |
| `trip_id` | identifiant technique déterministe si nécessaire — **D-14 décidée : provenance `source_file + source_row_number`, hash = détection de candidats doublons seulement, pas de suppression automatique** ; `trip_id` non ajouté au staging |
| `pickup_date`, `pickup_hour`, `pickup_dow`, `pickup_month` | features temporelles dérivées en **heure locale `America/New_York`** (D-06 décidée : timestamps naïfs conservés, fall-back fusionné dans le bucket mural, pas de reconstruction UTC exacte) — **non ajoutées au staging** |
| `duration_minutes` | `(dropoff_datetime - pickup_datetime)` en minutes |
| `estimated_speed_mph` | `trip_distance_mi / (duration_minutes / 60)` si `duration_minutes > 0` et `trip_distance_mi` définie et `> 0` |
| `quality_flags` | liste de codes de flags non bloquants |
| `is_valid` | booléen de validité bloquante |
| `quarantine_reasons` | motifs de rejet en quarantaine |

> **Socle B implémenté (Mission 005, 2026-12-28) :** le schéma staging effectif contient les 20 champs canoniques (tous nullables pour préserver les NULL bruts) + les 5 champs de provenance non nuls (`schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version`) ; `trip_id`, les features temporelles, `quality_flags`, `is_valid` et `quarantine_reasons` sont hors staging. Les schémas `clean_schema()` (staging + `quality_flags` + `is_valid`) et `quarantine_schema()` (staging + `quarantine_reasons` + `is_valid`) existent dans `src/quality/partition.py` à cette date (Mission 005) aucune classification de production n'avait été exécutée ; **règles D-05/D-06/D-14 implémentées et exécutées en Mission 009** (48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés ; staging/clean/quarantine HDFS).

## 4. Qualité, flags et quarantaine

**D-05 est décidée le 2026-12-29** : le rejet est **minimal** ; les anomalies suspectes sont conservées avec des **flags** ; chaque métrique utilise son propre sous-ensemble valide ; les seuils sont configurables et justifiés par le profilage. Mesures 2025 (12 fichiers, 48 722 602 lignes) : 2 235 incohérences dures (dropoff < pickup), **544 069** durées **égales à 0**, **1 402 958** distances **égales à 0** (2,8795 % ; **0** distance `NULL`, **0** distance négative ; 1 402 945 restent valides et sont flaggées `ZERO_DISTANCE` après rejet minimal), **371 657** lignes PU ou DO en zones 264/265, 27 846 lignes extrêmes (durée > 6 h ou distance > 100 mi ou vitesse > 100 mph), **29** pickups hors 2025, **214** pickups hors mois du fichier, **11 611 894** `passenger_count` NULL (égaux aux lignes `payment_type=0`), **2 848 620** fares négatifs, 1 doublon strict (2025-07) / 2 sur clé réduite. Détail dans `reports/data-profile-2026-12-22.md`. **Règles de production implémentées et exécutées le 2026-12-29 (Mission 009)** : `src/quality/policy.py` + `src/quality/prepare_production.py` ; résultats du run `run_20261229T181713Z_m009_b` : 48 722 602 lignes lues, 48 722 602 harmonisées, **48 720 153 valides**, **2 449 rejetées** (2 235 `DROPOFF_BEFORE_PICKUP`/+ `NEGATIVE_DURATION`, 214 `PICKUP_OUTSIDE_TARGET_PERIOD`), **13 710 295 lignes valides flaggées** ; 1 groupe doublon (2 lignes `DUPLICATE_CANDIDATE`, flaggées, non supprimées). Détail : `reports/evidence/mission009_preparation_manifest.json`.

### Règles de rejet minimal (décidées D-05)

| Code | Condition | Action décidée |
|---|---|---|
| `MISSING_PICKUP_TIMESTAMP` / `MISSING_DROPOFF_TIMESTAMP` | timestamp obligatoire absent ou invalide | quarantaine |
| `DROPOFF_BEFORE_PICKUP` | dropoff < pickup | quarantaine |
| `NEGATIVE_DURATION` | durée négative (incluse dans dropoff < pickup) | quarantaine |
| `NEGATIVE_DISTANCE` | distance < 0 | quarantaine |
| `MISSING_PICKUP_LOCATION` / `MISSING_DROPOFF_LOCATION` / `LOCATION_NOT_IN_LOOKUP` | zone absente ou hors 1..265 (zone invalide) | quarantaine |
| `PICKUP_OUTSIDE_TARGET_PERIOD` | pickup hors période analysée (2025 / mois attendu) | quarantaine |

### Flags non bloquants (décidés D-05) — anomalies suspectes conservées

| Code | Condition | Action décidée |
|---|---|---|
| `ZERO_DURATION` / `ZERO_DISTANCE` | `duration_minutes == 0` / `trip_distance_mi == 0` (**zéro strict, jamais `NULL`**) | conserver avec flag ; exclu du calcul de vitesse si durée ou distance nulle ; une distance négative est rejetée (`NEGATIVE_DISTANCE`), une distance `NULL` relève de `NULL_VALUE` |
| `EXTREME_DURATION` | durée très longue (seuil configurable, ex. > 6 h) | flag, seuil justifié par profilage |
| `EXTREME_DISTANCE` | distance extrême (seuil configurable, ex. > 100 mi) | flag, seuil justifié par profilage |
| `EXTREME_SPEED` | vitesse extrême (seuil configurable, ex. > 60/100 mph) | flag, seuil justifié par profilage |
| `UNKNOWN_ZONE_264` / `OUTSIDE_NYC_265` | LocationID 264/265 (zone inconnue / hors NYC) | conserver avec flag et catégorie dédiée |
| `NEGATIVE_AMOUNT` | montant négatif (ex. `fare_amount`, `total_amount`) | conserver avec flag, hors KPI cœur |
| `NULL_VALUE` | valeur nulle (ex. `passenger_count`, champs financiers) | conserver avec flag ; ne jamais confondre null et zéro |
| `DUPLICATE_CANDIDATE` | hash correspondant à un candidat doublon (D-14) | flag seulement ; **pas de suppression automatique sans règle métier** |

**Sous-ensembles valides par métrique (D-05/D-07)** : chaque métrique (durée, distance, vitesse, comptages) utilise son propre sous-ensemble valide ; les sommes et comptages publiés portent sur les lignes valides, et la vitesse n'est calculée que pour les trajets valides à distance et durée > 0 (`speed_valid_count`).

**Règle d'or :** aucune ligne n'est supprimée silencieusement. Chaque ligne rejetée est écrite en quarantaine avec fichier source, position, motifs et `run_id`. Les valeurs atypiques (ex. durée longue, vitesse élevée) doivent être distinguées des **erreurs certaines** (dropoff < pickup, timestamps manquants, identifiant hors référentiel) : un flag n'est pas une preuve d'erreur.

**Mécanique et production (Mission 005 puis Mission 009) :** `src/quality/partition.py` fournit `partition_batch(harmonized, blocking_masks=..., flag_masks=...)` où les masques booléens sont fournis par l'appelant ; `src/quality/policy.py` construit désormais les masques de production D-05/D-06/D-14 (seuils explicites dans le manifeste : durée > 360 min, distance > 100 mi, vitesse > 100 mph, zones 1..265). Chaque ligne est classée exactement une fois (valide ou rejetée avec au moins un motif), `flagged_rows` est un sous-ensemble de `valid_rows`, et l'invariant `raw_rows = valid_rows + rejected_rows` est vérifié à chaque lot (`ReconciliationError` sinon). Le run B de production 2025 a été exécuté avec succès le 2026-12-29 (`run_20261229T181713Z_m009_b`, 12 fichiers, réconciliation complète, 813,1 s, pic RSS 247,6 MiB) : voir `docs/reviews/mission009-production-pipeline-report.md`.

## 5. Traçabilité et conditions de réconciliation

Règle : `raw_rows = valid_rows + rejected_rows`.

Cette égalité est **vérifiable** si et seulement si :
1. le périmètre de fichiers (et donc `dataset_version`) est identique pour les trois comptages ;
2. chaque ligne brute produit **exactement une** ligne harmonisée, classée soit valide (`is_valid=true`), soit rejetée avec au moins un motif (pas de disparition, pas de duplication) ;
3. les lignes hors période cible (D-05 : rejet minimal → quarantaine avec motif dédié `PICKUP_OUTSIDE_TARGET_PERIOD`) sont rejetées avec un motif dédié, comptées et jamais ignorées silencieusement ;
4. les comptages sont effectués après toute étape susceptible de filtrer/dupliquer (filtrage période, déduplication éventuelle) et documentés par fichier et par run ;
5. les erreurs de lecture (fichier corrompu, schéma non reconnu) échouent explicitement ou sont comptées, pas masquées.

`flagged_rows` est un sous-ensemble de `valid_rows` ; il ne doit pas être ajouté à `valid_rows` dans l'égalité. Les agrégats publiés doivent être réconciliés séparément (`sum(count) = valid_rows` lorsque toutes les lignes valides sont agrégées).

## 6. Lecture directe Parquet (décision D-13)

**D-13 est décidée le 2026-12-29 et implémentée par la Mission 009** : la lecture est directe en **Java MapReduce natif** avec `ParquetInputFormat` sur les Parquet valides de `clean/` (Option A, `parquet-hadoop 1.15.2`, validée par le PoC Mission 002 sur YARN/Hadoop 3.5.0 ; jobs `jobs/analytics-mapreduce/` exécutés sur les 48 720 153 lignes valides). **Ne pas convertir systématiquement les 48,7 M de lignes en TSV/CSV/JSONL** ; le flux `features/exchange/` n'est pas produit dans le MVP. Les sorties analytiques sont structurées et documentées, compatibles avec la validation/publication Python ; **JSONL possible pour les agrégats intermédiaires si les contrats existants le prévoient**. La conversion Streaming de la Mission 002 (TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet sur 100 000 lignes) reste une étude historique, utile uniquement si une contrainte académique incompatible imposait Streaming (escalade D-03). Comparaison : `docs/13-processing-and-parquet-analysis.md`, `docs/reviews/parquet-hadoop-ingestion-study.md`.

## 7. Couches HDFS et contrats d'E/S

| Couche | Chemin proposé | Contenu | Format |
|---|---|---|---|
| Raw | `/data/nyc_mobility/raw/yellow_taxi/year=YYYY/month=MM/` | Fichiers TLC originaux | Parquet immuable |
| Reference | `/data/nyc_mobility/reference/taxi_zone_lookup/` | Lookup CSV | CSV versionné |
| Staging | `/data/nyc_mobility/staging/yellow_taxi/` | Schéma harmonisé | Parquet |
| Clean | `/data/nyc_mobility/clean/yellow_taxi/` | Lignes valides + features + flags | Parquet |
| Quarantine | `/data/nyc_mobility/quarantine/yellow_taxi/` | Lignes rejetées + motifs | Parquet recommandé (types et motifs conservés) ; format exact à confirmer, **indépendant de D-13** qui ne concerne que l'échange Streaming |
| Exchange | `/data/nyc_mobility/features/exchange/` | Non utilisé dans le MVP (lecture directe Parquet D-13) ; création vide conservée | Sans objet MVP |
| Aggregates | `/data/nyc_mobility/aggregates/{dataset_version}/` | Agrégats produits | Sorties structurées/documentées (JSONL possible) compatibles validation/publication Python |
| Runs | `/data/nyc_mobility/runs/{run_id}/` | Manifest, paramètres, métriques | JSON |

Partitionnement proposé : `year=YYYY/month=MM/` pour raw/staging/clean ; agrégats par `dataset_version` et éventuellement mois selon volume mesuré.

**État HDFS (2026-12-29, Mission 009 sur Lab B `/data/nyc_mobility`)** : `raw/` (12 Parquet 2025 + lookup, 829 973 299 o) et `reference/` ingérés dans Lab B (`run_20261229T180352Z_8489d2`) ; `staging/` (12 fichiers, 48 722 602 lignes, 1 061 908 833 o), `clean/` (12 fichiers, 48 720 153 lignes, 1 509 305 639 o) et `quarantine/` (12 fichiers, 2 449 lignes, 2 166 804 o) peuplés par `run_20261229T181713Z_m009_b` ; `aggregates/yellow_2025_v001/run_20261229T1842Z_m009_c/` contient Job A (`demand_hourly_zone` 1 430 167 clés, `performance_hourly_zone` 1 430 167 clés) et Job B (`od_flows` 4 349 888 clés), 1 857 189 355 o JSONL au total ; `runs/` contient les manifestes d'ingestion, de préparation et analytique. `features/exchange/` reste vide (D-13, non utilisé dans le MVP). Détail : `docs/reviews/mission009-production-pipeline-report.md`.

## 8. Contrats de sortie des agrégats

### 8.1 `demand_hourly_zone`

Grain **heure × zone de pickup** (D-07 décidée) : `hour_start` (ISO heure locale `America/New_York`, sans offset ; fall-back fusionné dans le bucket mural, D-06), `pickup_location_id` (int32), `pickup_count` (int64), `run_id`, `dataset_version`.

### 8.2 `performance_hourly_zone`

Grain **heure × zone de pickup** (D-07 décidée) : `hour_start`, `pickup_location_id`, `trip_count` (int64), `sum_duration_min` (double), `mean_duration_min` (double), `median_duration_min` (double nullable — **vaut `null` dans le MVP**, D-07), `sum_distance_mi`, `mean_distance_mi`, `speed_valid_count` (int64), `sum_speed_mph`, `mean_speed_mph`, `flagged_count` (int64), `run_id`, `dataset_version`.

> Les sommes et comptages sont publiés ; les moyennes d'une période plus longue se recalculent à partir des sommes et comptages (`sum / count`), jamais en moyennant des moyennes. `median_duration_min = null` dans le MVP (D-07) ; aucune approximation silencieuse.

### 8.3 `od_flows`

Grain **jour × origine × destination** (D-07 décidée) : `period_start`, `period_grain` (`day`), `pickup_location_id`, `dropoff_location_id`, `trip_count`, `run_id`, `dataset_version`.

### 8.4 `forecast_hourly_zone`

`target_hour`, `pickup_location_id`, `predicted_pickups` (double >= 0), `model_version`, `run_id`, `dataset_version`.

## 9. Profilage complet 2025 (réalisé) et suite

Le profilage complet 2025 a été exécuté le 2026-12-22 (DuckDB 2.0.1, aucun échantillonnage, script `scripts/profile_data.py`) : `reports/data-profile-2026-12-22.md` et `reports/evidence/data_profile_2026-12-22.json`. Il couvre par fichier et pour le corpus : tailles/répartition des lignes, schéma exact (variante C), nulls par colonne, min/max temporels et pickups hors mois/période, cardinalité et validité des LocationID (dont 264/265), doublons, distributions durées/distances/vitesses (quantiles), heures DST. Il a servi à fonder les décisions D-05, D-06 et D-14, **décidées le 2026-12-29** (seuils configurables justifiés par profilage). Depuis la Mission 005 (2026-12-28), le profilage incrémental par lots (`src/quality/profile.py`) couvre nulls, bornes et zones 264/265 sur échantillon borné (fixtures 12 lignes, échantillon HDFS 100 000 lignes) ; quantiles, distributions et doublons exacts restent fournis par le profilage DuckDB complet.

## 10. Versionnement et idempotence

- `dataset_version` : ensemble figé de fichiers source et référentiel (hash/tailles/URLs ou date de snapshot).
- `run_id` : identifie une exécution ; un même run ne modifie pas une version publiée.
- Écritures HDFS dans un répertoire temporaire puis renommage, ou écrasement contrôlé.
- Publications MongoDB par upsert idempotent sur la clé logique `(dataset_version, clé de grain)`.
- Un nouveau `dataset_version` invalide ou contourne les clés Redis par versionnement de clé.

## 11. Décisions liées et conditions résiduelles

Toutes les décisions D-01 à D-16 sont closes définitivement (2026-12-29, confirmées 2026-12-30 pour D-03/D-13, `10-open-decisions-and-risks.md`) : D-01/D-16 2025 uniquement ; D-05 rejet minimal/flags/sous-ensembles valides ; D-06 `America/New_York` et fall-back fusionné ; D-07 grains heure×zone / jour×OD et `median_duration_min=null` ; D-13 lecture directe Parquet Java ; D-14 provenance `source_file + source_row_number` et hash=candidat doublon. **Les règles D-05/D-06/D-14 sont implémentées, testées et exécutées en Mission 009** (`src/quality/policy.py`, `prepare_production.py` ; T026–T028 cochées) : 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés. Tests d'intégration HDFS automatisés et détection des doublons inter-partitions ajoutés le 2026-12-30 (compléments post-audit) ; aucune décision ouverte.
