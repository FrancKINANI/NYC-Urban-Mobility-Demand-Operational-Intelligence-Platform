# Data Plan, schéma canonique et contrats de données

**Statut :** les règles et formats marqués `TBD` restent ouverts (D-05, D-06, D-13, D-14). Les chiffres proviennent des mesures datées du 2026-12-15 (`docs/03-data-feasibility-report.md`, `reports/evidence/`).

## 1. Source, périmètre et niveau de preuve

- **Source primaire :** NYC TLC Yellow Taxi Trip Records, fichiers mensuels **Parquet**.
- **Période candidate :** 2022-01 → 2025-12 (48 fichiers, 167 858 646 lignes, 2,77 GB compressés). Période finale `TBD` (D-01).
- **Référentiel :** Taxi Zone Lookup CSV (265 lignes, IDs 1..265 contigus).
- **Principe :** les fichiers bruts sont immuables ; toute transformation produit une nouvelle couche avec version de run.

Distinction du niveau de preuve :
- **Disponibilité des fichiers** : 48/48 URL vérifiées HTTP 200 (mesure 2026-12-15).
- **Inspection des métadonnées** : footers Parquet des 48 fichiers (lignes, tailles, 3 variantes) — mesure réelle.
- **Inspection d'échantillons** : 3 fichiers complets (2022-01, 2024-01, 2025-01) — comptages qualité réels sur ces seuls fichiers.
- **Profilage complet** : **non réalisé** sur les 48 fichiers (doublons, nulls financiers, distributions complètes, zones 264/265).
- **Règles de qualité validées** : **aucune** — les règles ci-dessous sont candidates.

Ne pas généraliser les observations des 3 échantillons aux 48 fichiers.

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

Harmonisation des 3 variantes observées. Les types cibles sont une proposition à confirmer lors de l'implémentation.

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
| `source_row_number` | position dans le fichier source (base 0 ou 1 à documenter) |
| `run_id` | identifiant du run d'ingestion/traitement |
| `dataset_version` | version du jeu de données |
| `trip_id` | identifiant technique déterministe si nécessaire (stratégie D-14) |
| `pickup_date`, `pickup_hour`, `pickup_dow`, `pickup_month` | features temporelles dérivées (heure locale, D-06) |
| `duration_minutes` | `(dropoff_datetime - pickup_datetime)` en minutes |
| `estimated_speed_mph` | `trip_distance_mi / (duration_minutes / 60)` si `duration_minutes > 0` et `trip_distance_mi` définie et `> 0` |
| `quality_flags` | liste de codes de flags non bloquants |
| `is_valid` | booléen de validité bloquante |
| `quarantine_reasons` | motifs de rejet en quarantaine |

## 4. Qualité, flags et quarantaine

Les règles suivantes sont **candidates** ; aucun seuil n'est validé avant profilage complet (D-05). Les observations réelles sur les 3 échantillons incluent : durées négatives/nulles, durées > 6 h et > 24 h, distances nulles, vitesses > 60/100 mph, timestamps hors mois du fichier, dates anciennes (2002/2008), `passenger_count` null, `pickup_datetime`/`dropoff_datetime`/distance/LocationID sans nulls dans ces 3 fichiers.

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

Les sources sont Parquet ; Hadoop Streaming standard lit des lignes texte. Une **étape de conversion explicite** (Python/pyarrow) est donc nécessaire entre `clean/` et `features/exchange/`. Le format d'échange est ouvert (D-13) : JSON Lines, TSV ou hybride `clé\tvaleur_json`. Aucun format n'est imposé avant benchmark. Comparaison détaillée dans `docs/13-processing-and-parquet-analysis.md`. Les mappers ne lisent pas directement les fichiers Parquet.

## 7. Couches HDFS et contrats d'E/S

| Couche | Chemin proposé | Contenu | Format |
|---|---|---|---|
| Raw | `/data/nyc_mobility/raw/yellow_taxi/year=YYYY/month=MM/` | Fichiers TLC originaux | Parquet immuable |
| Reference | `/data/nyc_mobility/reference/taxi_zone_lookup/` | Lookup CSV | CSV versionné |
| Staging | `/data/nyc_mobility/staging/yellow_taxi/` | Schéma harmonisé | Parquet |
| Clean | `/data/nyc_mobility/clean/yellow_taxi/` | Lignes valides + features + flags | Parquet |
| Quarantine | `/data/nyc_mobility/quarantine/yellow_taxi/` | Lignes rejetées + motifs | Parquet/JSONL (D-13) |
| Exchange | `/data/nyc_mobility/features/exchange/` | Enregistrements texte Streaming | D-13 |
| Aggregates | `/data/nyc_mobility/aggregates/{dataset_version}/` | Agrégats produits | JSONL/TSV puis publication |
| Runs | `/data/nyc_mobility/runs/{run_id}/` | Manifest, paramètres, métriques | JSON |

Partitionnement proposé : `year=YYYY/month=MM/` pour raw/staging/clean ; agrégats par `dataset_version` et éventuellement mois selon volume mesuré.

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

## 9. Profilage complet à produire avant le développement

Pour chaque fichier et pour le corpus : tailles/répartition des lignes ; schéma exact comparé aux variantes A/B/C ; nulls par colonne ; min/max temporels et timestamps hors mois/période ; cardinalité et validité des LocationID (dont 264/265) ; doublons exacts et quasi-doublons (méthode documentée) ; distributions durées/distances/vitesses (quantiles, seuils candidats) ; rapport daté, versionné, avec commande reproductible. Ce profilage servira à figer D-05, D-06 et D-14.

## 10. Versionnement et idempotence

- `dataset_version` : ensemble figé de fichiers source et référentiel (hash/tailles/URLs ou date de snapshot).
- `run_id` : identifie une exécution ; un même run ne modifie pas une version publiée.
- Écritures HDFS dans un répertoire temporaire puis renommage, ou écrasement contrôlé.
- Publications MongoDB par upsert idempotent sur la clé logique `(dataset_version, clé de grain)`.
- Un nouveau `dataset_version` invalide ou contourne les clés Redis par versionnement de clé.

## 11. Questions ouvertes liées

Voir `10-open-decisions-and-risks.md` : D-01 période, D-05 seuils, D-06 fuseau/DST, D-07 grain/médiane, D-13 format d'échange, D-14 `trip_id`/doublons.
