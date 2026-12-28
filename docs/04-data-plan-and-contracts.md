# Data Plan, schéma canonique et contrats de données

**Statut :** les règles et formats marqués `TBD` restent ouverts (D-05, D-06, D-13, D-14). Les chiffres 2025 proviennent des mesures du 2026-12-15 (métadonnées) et du **profilage complet 2025 du 2026-12-22** (`docs/03-data-feasibility-report.md`, `reports/data-profile-2026-12-22.md`, `reports/evidence/`). L'architecture d'exécution du pipeline (étapes A–F, préparation par lots, publication MongoDB, formats proposés) est décrite dans [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md) (Mission 003, conception ; étape A réalisée Mission 004 ; **socle B par lots réalisé Mission 005 sans règles de production ni écriture HDFS dérivée**, voir `src/quality/README.md` et `docs/reviews/mission005-batch-quality-report.md`) ; ce document reste la référence du plan de données et des contrats.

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
- **Règles de qualité validées** : **aucune** — les règles ci-dessous sont candidates.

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
| `trip_id` | identifiant technique déterministe si nécessaire (stratégie D-14 — **non ajouté au staging**, D-14 ouverte) |
| `pickup_date`, `pickup_hour`, `pickup_dow`, `pickup_month` | features temporelles dérivées (heure locale, D-06 — **non ajoutées au staging**, D-06 ouverte) |
| `duration_minutes` | `(dropoff_datetime - pickup_datetime)` en minutes |
| `estimated_speed_mph` | `trip_distance_mi / (duration_minutes / 60)` si `duration_minutes > 0` et `trip_distance_mi` définie et `> 0` |
| `quality_flags` | liste de codes de flags non bloquants |
| `is_valid` | booléen de validité bloquante |
| `quarantine_reasons` | motifs de rejet en quarantaine |

> **Socle B implémenté (Mission 005, 2026-12-28) :** le schéma staging effectif contient les 20 champs canoniques (tous nullables pour préserver les NULL bruts) + les 5 champs de provenance non nuls (`schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version`) ; `trip_id`, les features temporelles, `quality_flags`, `is_valid` et `quarantine_reasons` sont hors staging. Les schémas `clean_schema()` (staging + `quality_flags` + `is_valid`) et `quarantine_schema()` (staging + `quarantine_reasons` + `is_valid`) existent dans `src/quality/partition.py` mais aucune classification de production n'a été exécutée (D-05/D-06/D-14 ouvertes).

## 4. Qualité, flags et quarantaine

Les règles suivantes sont **candidates** ; aucun seuil n'est validé malgré le profilage 2025 disponible (D-05). Mesures 2025 (12 fichiers, 48 722 602 lignes) à prendre en compte : 2 235 incohérences dures (dropoff < pickup), **544 069** durées nulles, **1 402 958** distances nulles, **371 657** lignes PU ou DO en zones 264/265, 27 846 lignes extrêmes (durée > 6 h ou distance > 100 mi ou vitesse > 100 mph), **29** pickups hors 2025, **214** pickups hors mois du fichier, **11 611 894** `passenger_count` NULL (égaux aux lignes `payment_type=0`), **2 848 620** fares négatifs, 1 doublon strict (2025-07) / 2 sur clé réduite. Détail dans `reports/data-profile-2026-12-22.md`.

### Règles bloquantes candidates

| Code | Condition | Action proposée |
|---|---|---|
| `MISSING_PICKUP_TIMESTAMP` | pickup absent | quarantaine |
| `MISSING_DROPOFF_TIMESTAMP` | dropoff absent | quarantaine |
| `DROPOFF_BEFORE_PICKUP` | dropoff < pickup | quarantaine |
| `ZERO_DURATION` | dropoff == pickup | quarantaine ou flag bloquant selon D-05 |
| `MISSING_PICKUP_LOCATION` / `MISSING_DROPOFF_LOCATION` | LocationID absent | quarantaine |
| `LOCATION_NOT_IN_LOOKUP` | LocationID hors 1..265 | quarantaine |
| `NEGATIVE_DISTANCE` | distance < 0 | quarantaine |

### Flags non bloquants candidats

| Code | Condition | Action proposée |
|---|---|---|
| `TIMESTAMP_OUTSIDE_TARGET_PERIOD` | timestamp hors période analysée | exclure du run ou quarantaine dédiée selon D-05 |
| `ZERO_DISTANCE` | distance == 0 | flag ; exclu du calcul de vitesse |
| `EXTREME_DURATION` | durée > seuil (ex. > 6 h ou > 24 h) | flag puis analyse de distribution |
| `EXTREME_DISTANCE` | distance > seuil (ex. > 100 mi) | flag |
| `EXTREME_SPEED` | vitesse > seuil (ex. > 60/100 mph) | flag |
| `UNKNOWN_ZONE_264` / `OUTSIDE_NYC_265` | LocationID 264/265 | flag et catégorie dédiée |
| `NULL_PASSENGER_COUNT` | passenger_count null | flag non bloquant |
| `NULL_FINANCIAL_FIELD` | montant null | flag non bloquant, hors KPI cœur |
| `DUPLICATE_CANDIDATE` | doublon potentiel (stratégie à définir) | flag après analyse |

**Règle d'or :** aucune ligne n'est supprimée silencieusement. Chaque ligne rejetée est écrite en quarantaine avec fichier source, position, motifs et `run_id`. Les valeurs atypiques (ex. durée longue, vitesse élevée) doivent être distinguées des **erreurs certaines** (dropoff < pickup, timestamps manquants, identifiant hors référentiel) : un flag n'est pas une preuve d'erreur.

**Mécanique disponible (Mission 005, 2026-12-28) :** `src/quality/partition.py` fournit `partition_batch(harmonized, blocking_masks=..., flag_masks=...)` où les masques booléens sont **fournis par l'appelant** (aucune règle par défaut) ; chaque ligne est classée exactement une fois (valide ou rejetée avec au moins un motif), `flagged_rows` est un sous-ensemble de `valid_rows`, et l'invariant `raw_rows = valid_rows + rejected_rows` est vérifié à chaque lot (`ReconciliationError` sinon). Seuls des tests sur fixtures avec des codes synthétiques `TEST_ONLY_*` l'ont exercée ; aucune règle D-05/D-06/D-14 n'est implémentée et aucun traitement B de production n'a été lancé.

## 5. Traçabilité et conditions de réconciliation

Règle : `raw_rows = valid_rows + rejected_rows`.

Cette égalité est **vérifiable** si et seulement si :
1. le périmètre de fichiers (et donc `dataset_version`) est identique pour les trois comptages ;
2. chaque ligne brute produit **exactement une** ligne harmonisée, classée soit valide (`is_valid=true`), soit rejetée avec au moins un motif (pas de disparition, pas de duplication) ;
3. les lignes hors période cible (dont le traitement dépend de D-05) sont soit rejetées avec un motif dédié, soit comptées dans un compteur séparé explicite, et non ignorées silencieusement ;
4. les comptages sont effectués après toute étape susceptible de filtrer/dupliquer (filtrage période, déduplication éventuelle) et documentés par fichier et par run ;
5. les erreurs de lecture (fichier corrompu, schéma non reconnu) échouent explicitement ou sont comptées, pas masquées.

`flagged_rows` est un sous-ensemble de `valid_rows` ; il ne doit pas être ajouté à `valid_rows` dans l'égalité. Les agrégats publiés doivent être réconciliés séparément (`sum(count) = valid_rows` lorsque toutes les lignes valides sont agrégées).

## 6. Parquet → Hadoop Streaming

Les sources sont Parquet ; Hadoop Streaming standard lit des lignes texte. **Si Hadoop Streaming Python est retenu**, une **étape de conversion explicite** (Python/pyarrow) est nécessaire entre `clean/` et `features/exchange/`. Le format d'échange est ouvert (D-13) : JSON Lines, TSV ou hybride `clé\tvaleur_json` ; la Mission 002 (2026-12-25) a mesuré sur 100 000 lignes TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet et recommande TSV si cette voie est retenue, sans trancher. **Alternative évaluée** : l'Option A (Java MapReduce natif `ParquetInputFormat`, `parquet-hadoop 1.15.2`) a été validée par un PoC sur YARN/Hadoop 3.5.0 et lit directement les Parquet sans échange texte ; elle est recommandée si les jobs passent en Java, sous réserve de validation humaine (décisions D-03/D-13 ouvertes). Comparaison détaillée : `docs/13-processing-and-parquet-analysis.md` et `docs/reviews/parquet-hadoop-ingestion-study.md`. Les mappers Streaming Python ne lisent pas directement les fichiers Parquet.

## 7. Couches HDFS et contrats d'E/S

| Couche | Chemin proposé | Contenu | Format |
|---|---|---|---|
| Raw | `/data/nyc_mobility/raw/yellow_taxi/year=YYYY/month=MM/` | Fichiers TLC originaux | Parquet immuable |
| Reference | `/data/nyc_mobility/reference/taxi_zone_lookup/` | Lookup CSV | CSV versionné |
| Staging | `/data/nyc_mobility/staging/yellow_taxi/` | Schéma harmonisé | Parquet |
| Clean | `/data/nyc_mobility/clean/yellow_taxi/` | Lignes valides + features + flags | Parquet |
| Quarantine | `/data/nyc_mobility/quarantine/yellow_taxi/` | Lignes rejetées + motifs | Parquet recommandé (types et motifs conservés) ; format exact à confirmer, **indépendant de D-13** qui ne concerne que l'échange Streaming |
| Exchange | `/data/nyc_mobility/features/exchange/` | Enregistrements texte Streaming (si Option B retenue ; inutile si Option A Java native) | D-13 |
| Aggregates | `/data/nyc_mobility/aggregates/{dataset_version}/` | Agrégats produits | JSONL/TSV puis publication |
| Runs | `/data/nyc_mobility/runs/{run_id}/` | Manifest, paramètres, métriques | JSON |

Partitionnement proposé : `year=YYYY/month=MM/` pour raw/staging/clean ; agrégats par `dataset_version` et éventuellement mois selon volume mesuré.

**État HDFS (2026-12-28) :** les dossiers `staging/yellow_taxi`, `clean/yellow_taxi`, `quarantine/yellow_taxi`, `features/exchange` et `aggregates` existent et sont **vides** (créés par `src/quality/hdfs_layout.py`, Mission 005) ; `raw/`, `reference/`, `runs/` et `validation/` sont inchangés depuis la Mission 004. Aucune écriture de production dans les couches dérivées.

## 8. Contrats de sortie des agrégats

### 8.1 `demand_hourly_zone`

`hour_start` (ISO, fuseau documenté), `pickup_location_id` (int32), `pickup_count` (int64), `run_id`, `dataset_version`.

### 8.2 `performance_hourly_zone`

`hour_start`, `pickup_location_id`, `trip_count` (int64), `sum_duration_min` (double), `mean_duration_min` (double), `median_duration_min` (double nullable — exact seulement), `sum_distance_mi`, `mean_distance_mi`, `speed_valid_count` (int64), `sum_speed_mph`, `mean_speed_mph`, `flagged_count` (int64), `run_id`, `dataset_version`.

> Les moyennes d'une période plus longue se recalculent à partir des sommes et comptages (`sum / count`), jamais en moyennant des moyennes. La médiane exacte multi-heures ne se déduit pas des seules sommes (D-07) ; `median_duration_min` reste `null` si non calculée exactement.

### 8.3 `od_flows`

`period_start`, `period_grain` (`day` proposé, D-07), `pickup_location_id`, `dropoff_location_id`, `trip_count`, `run_id`, `dataset_version`.

### 8.4 `forecast_hourly_zone`

`target_hour`, `pickup_location_id`, `predicted_pickups` (double >= 0), `model_version`, `run_id`, `dataset_version`.

## 9. Profilage complet 2025 (réalisé) et suite

Le profilage complet 2025 a été exécuté le 2026-12-22 (DuckDB 2.0.1, aucun échantillonnage, script `scripts/profile_data.py`) : `reports/data-profile-2026-12-22.md` et `reports/evidence/data_profile_2026-12-22.json`. Il couvre par fichier et pour le corpus : tailles/répartition des lignes, schéma exact (variante C), nulls par colonne, min/max temporels et pickups hors mois/période, cardinalité et validité des LocationID (dont 264/265), doublons, distributions durées/distances/vitesses (quantiles), heures DST. Il servira à figer D-05, D-06 et D-14, **encore ouvertes**. Depuis la Mission 005 (2026-12-28), le profilage incrémental par lots (`src/quality/profile.py`) couvre nulls, bornes et zones 264/265 sur échantillon borné (fixtures 12 lignes, échantillon HDFS 100 000 lignes) ; quantiles, distributions et doublons exacts restent fournis par le profilage DuckDB complet.

## 10. Versionnement et idempotence

- `dataset_version` : ensemble figé de fichiers source et référentiel (hash/tailles/URLs ou date de snapshot).
- `run_id` : identifie une exécution ; un même run ne modifie pas une version publiée.
- Écritures HDFS dans un répertoire temporaire puis renommage, ou écrasement contrôlé.
- Publications MongoDB par upsert idempotent sur la clé logique `(dataset_version, clé de grain)`.
- Un nouveau `dataset_version` invalide ou contourne les clés Redis par versionnement de clé.

## 11. Questions ouvertes liées

Voir `10-open-decisions-and-risks.md` : D-01 tranchée (2025 uniquement), D-05 seuils, D-06 fuseau/DST, D-07 grain/médiane, D-13 format d'échange, D-14 `trip_id`/doublons.
