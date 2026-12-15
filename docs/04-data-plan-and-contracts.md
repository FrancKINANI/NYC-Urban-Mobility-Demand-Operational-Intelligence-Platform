# Data Plan, schéma canonique et contrats de données

## 1. Source et période

- **Source primaire :** NYC TLC Yellow Taxi Trip Records, Parquet mensuel.
- **Période proposée :** 2022-01 → 2025-12 (48 fichiers, vérifiés disponibles). Période finale `TBD` (D-01).
- **Référentiel :** Taxi Zone Lookup CSV (265 zones, IDs 1..265).
- **Principe :** les fichiers bruts sont immuables ; toute transformation produit une nouvelle couche avec version de run.

## 2. Schéma canonique proposé

Le schéma canonique harmonise les 3 variantes observées (voir `03-data-feasibility-report.md`). Les types cibles sont une proposition à confirmer lors de l'implémentation.

| Champ source | Nom canonique | Type cible proposé | Requis MVP | Note d'harmonisation |
|---|---|---|---|---|
| `VendorID` | `vendor_id` | int32 nullable | Non | cast int32 |
| `tpep_pickup_datetime` | `pickup_datetime` | timestamp[us] | Oui | interprété comme heure locale NYC (D-06) |
| `tpep_dropoff_datetime` | `dropoff_datetime` | timestamp[us] | Oui | idem |
| `passenger_count` | `passenger_count` | int32 nullable | Non | nulls fréquents, ne pas bloquer |
| `trip_distance` | `trip_distance_mi` | double nullable | Oui pour performance | conserver la valeur brute et les flags |
| `RatecodeID` | `ratecode_id` | int32 nullable | Non | cast int32 |
| `store_and_fwd_flag` | `store_and_fwd_flag` | string nullable | Non | normaliser `string`/`large_string` |
| `PULocationID` | `pickup_location_id` | int32 | Oui | vérifier dans 1..265 ; zones 264/265 à statuer |
| `DOLocationID` | `dropoff_location_id` | int32 | Oui | idem |
| `payment_type` | `payment_type` | int32 nullable | Non | hors KPI cœur |
| `fare_amount` | `fare_amount` | double nullable | Non | hors KPI Demand-Performance ; conservé pour traçabilité |
| `extra` | `extra` | double nullable | Non | idem |
| `mta_tax` | `mta_tax` | double nullable | Non | idem |
| `tip_amount` | `tip_amount` | double nullable | Non | idem |
| `tolls_amount` | `tolls_amount` | double nullable | Non | idem |
| `improvement_surcharge` | `improvement_surcharge` | double nullable | Non | idem |
| `total_amount` | `total_amount` | double nullable | Non | idem |
| `congestion_surcharge` | `congestion_surcharge` | double nullable | Non | idem |
| `airport_fee` / `Airport_fee` | `airport_fee` | double nullable | Non | supprimer la casse `Airport_fee` ; absent/null selon millésime ? à vérifier |
| `cbd_congestion_fee` (2025+) | `cbd_congestion_fee` | double nullable | Non | présent seulement 2025 ; null pour les autres années |

### Champs techniques proposés (ajoutés par le pipeline)

| Champ | Rôle |
|---|---|
| `source_file` | chemin/URL logique du fichier d'origine |
| `source_row_number` | position de la ligne dans le fichier source (à partir de 0 ou 1, documenté) |
| `run_id` | identifiant du run d'ingestion/traitement |
| `trip_id` | identifiant technique déterministe si nécessaire (stratégie D-14) |
| `pickup_date`, `pickup_hour`, `pickup_dow`, `pickup_month` | features temporelles dérivées (heure locale) |
| `duration_minutes` | `(dropoff_datetime - pickup_datetime)` en minutes |
| `estimated_speed_mph` | `trip_distance_mi / (duration_minutes / 60)` si durée > 0 |
| `quality_flags` | liste de codes de flags (voir §4) |
| `is_valid` | booléen de validité bloquante (règles D-05) |
| `quarantine_reasons` | motifs de rejet si la ligne est mise en quarantaine |

## 3. Règles de qualité proposées

Les règles ci-dessous sont **proposées** ; les seuils numériques seront fixés après profilage complet et documentés dans la configuration du run (D-05).

### Règles bloquantes candidates

| Code | Condition | Action proposée |
|---|---|---|
| `MISSING_PICKUP_TIMESTAMP` | pickup absent | quarantaine |
| `MISSING_DROPOFF_TIMESTAMP` | dropoff absent | quarantaine |
| `DROPOFF_BEFORE_PICKUP` | dropoff < pickup | quarantaine |
| `ZERO_DURATION` | dropoff == pickup | quarantaine ou flag bloquant selon décision D-05 |
| `MISSING_PICKUP_LOCATION` / `MISSING_DROPOFF_LOCATION` | LocationID absent | quarantaine |
| `LOCATION_NOT_IN_LOOKUP` | LocationID hors 1..265 | quarantaine |
| `NEGATIVE_DISTANCE` | distance < 0 | quarantaine |

### Flags non bloquants candidats

| Code | Condition | Action proposée |
|---|---|---|
| `TIMESTAMP_OUTSIDE_TARGET_PERIOD` | timestamp hors période analysée | exclure du run ou quarantaine dédiée selon stratégie D-05 |
| `ZERO_DISTANCE` | distance == 0 | flag ; exclu du calcul de vitesse |
| `EXTREME_DURATION` | durée > seuil (ex. > 6 h ou > 24 h) | flag puis analyse de distribution |
| `EXTREME_DISTANCE` | distance > seuil (ex. > 100 mi) | flag |
| `EXTREME_SPEED` | vitesse > seuil (ex. > 60/100 mph) | flag |
| `UNKNOWN_ZONE_264` / `OUTSIDE_NYC_265` | LocationID 264/265 | flag et catégorie dédiée |
| `NULL_PASSENGER_COUNT` | passenger_count null | flag non bloquant |
| `NULL_FINANCIAL_FIELD` | montant null | flag non bloquant, hors KPI cœur |
| `DUPLICATE_CANDIDATE` | doublon potentiel (stratégie à définir) | flag après analyse |

**Règle d'or :** aucune ligne n'est supprimée silencieusement. Chaque ligne rejetée est écrite en quarantaine avec son fichier source, sa position et ses motifs.

## 4. Articulation validité / flags

- **`is_valid = true`** : la ligne satisfait les règles bloquantes et entre dans les agrégats. Elle peut porter des flags non bloquants.
- **`is_valid = false`** : la ligne est en quarantaine et n'entre pas dans les agrégats ; elle est comptée dans `rejected_rows`.
- Les agrégats distinguent : `raw_rows`, `valid_rows`, `flagged_rows`, `rejected_rows`.
- Les KPI de performance (durée, distance, vitesse) précisent sur quels sous-ensembles ils sont calculés.

## 5. Couches HDFS et contrats d'E/S

| Couche | Chemin proposé | Contenu | Format proposé | Notes |
|---|---|---|---|---|
| Raw | `/data/nyc_mobility/raw/yellow_taxi/year=YYYY/month=MM/` | Fichiers TLC originaux | Parquet | Immuable, un fichier par mois |
| Reference | `/data/nyc_mobility/reference/taxi_zone_lookup/` | Lookup CSV | CSV | Versionné par date de téléchargement |
| Staging | `/data/nyc_mobility/staging/yellow_taxi/` | Schéma harmonisé, types normalisés | Parquet | Pas de suppression de lignes |
| Clean | `/data/nyc_mobility/clean/yellow_taxi/` | Lignes validées + features + flags | Parquet | Uniquement `is_valid=true` ou partition valide/flag explicite |
| Quarantine | `/data/nyc_mobility/quarantine/yellow_taxi/` | Lignes rejetées + motifs | Parquet/JSONL (D-13) | Traçabilité obligatoire |
| Exchange | `/data/nyc_mobility/features/exchange/` | Enregistrements texte pour Hadoop Streaming | JSON Lines ou TSV (D-13) | Contrat explicite documenté |
| Aggregates | `/data/nyc_mobility/aggregates/{dataset_version}/` | Sorties réduire : demand, performance, OD | JSONL/TSV puis conversion | Clé/valeur documentée |
| Runs | `/data/nyc_mobility/runs/{run_id}/` | Manifest, paramètres, métriques | JSON | Observabilité |

### Partitionnement proposé

- `year=YYYY/month=MM/` pour les couches raw/staging/clean, aligné sur les fichiers source.
- Les agrégats peuvent être partitionnés par `dataset_version` et éventuellement par mois ; la stratégie finale dépend du volume mesuré.
- Ne pas figer le format d'échange Hadoop Streaming avant benchmark (D-13) ; JSON Lines facilite l'évolution du schéma, TSV réduit le volume.

## 6. Contrats de sortie des agrégats

### 6.1 `demand_hourly_zone`

| Champ | Type | Description |
|---|---|---|
| `hour_start` | timestamp / string ISO | début de l'heure (fuseau documenté) |
| `pickup_location_id` | int32 | zone de départ |
| `pickup_count` | int64 | nombre de trajets valides |
| `run_id`, `dataset_version` | string | traçabilité |

### 6.2 `performance_hourly_zone`

| Champ | Type | Description |
|---|---|---|
| `hour_start` | timestamp / string ISO | début de l'heure |
| `pickup_location_id` | int32 | zone de départ |
| `trip_count` | int64 | nombre de trajets valides contribuant |
| `sum_duration_min` | double | somme des durées |
| `mean_duration_min` | double | moyenne des durées |
| `median_duration_min` | double nullable | médiane exacte si calculée (D-07) |
| `sum_distance_mi` | double | somme des distances |
| `mean_distance_mi` | double | moyenne des distances |
| `speed_valid_count` | int64 | trajets avec vitesse calculable |
| `sum_speed_mph` | double | somme des vitesses |
| `mean_speed_mph` | double | moyenne des vitesses |
| `flagged_count` | int64 | trajets valides mais flaggés |
| `run_id`, `dataset_version` | string | traçabilité |

> Les moyennes d'une période plus longue se recalculent à partir des sommes et comptages (`sum / count`), pas en moyennant des moyennes. La médiane exacte sur plusieurs heures ne se déduit pas des seules sommes (D-07).

### 6.3 `od_flows`

| Champ | Type | Description |
|---|---|---|
| `period_start` | timestamp / string ISO | début de période |
| `period_grain` | string | `day` proposé par défaut (D-07) |
| `pickup_location_id` | int32 | origine |
| `dropoff_location_id` | int32 | destination |
| `trip_count` | int64 | nombre de trajets |
| `run_id`, `dataset_version` | string | traçabilité |

### 6.4 `forecast_hourly_zone`

| Champ | Type | Description |
|---|---|---|
| `target_hour` | timestamp / string ISO | heure cible prévue |
| `pickup_location_id` | int32 | zone |
| `predicted_pickups` | double | volume prévu de pickups observés |
| `model_version` | string | version du modèle |
| `run_id`, `dataset_version` | string | traçabilité |

## 7. Profilage complet à produire avant le développement

Pour chaque fichier et pour le corpus :
- taille compressée, non compressée, nombre de lignes, groupes de lignes ;
- schéma exact et comparaison aux variantes A/B/C ;
- nulls par colonne ;
- min/max des timestamps, timestamps hors mois/période ;
- cardinalité et validité des LocationID ;
- doublons exacts et quasi-doublons (méthode documentée) ;
- distribution des durées, distances, vitesses (quantiles, seuils candidats) ;
- comptage des zones 264/265 ;
- rapport daté, versionné, avec code/commande de production.

## 8. Versionnement et idempotence

- `dataset_version` : identifie un ensemble figé de fichiers source et du référentiel (ex. hash des tailles/URLs ou date de snapshot).
- `run_id` : identifie une exécution ; un même run ne doit pas modifier une version publiée.
- Les écritures HDFS sont faites dans un répertoire temporaire puis renommées, ou avec une convention d'écrasement contrôlée.
- Les publications MongoDB sont faites par upsert idempotent avec contrainte logique sur `(dataset_version, clé de grain)`.
- Un nouveau `dataset_version` invalide ou contourne les clés Redis par versionnement de clé.

## 9. Questions ouvertes liées

Voir `10-open-decisions-and-risks.md` : D-01 période, D-05 seuils, D-06 fuseau/DST, D-07 grain performance/médiane, D-13 format d'échange, D-14 `trip_id`.
