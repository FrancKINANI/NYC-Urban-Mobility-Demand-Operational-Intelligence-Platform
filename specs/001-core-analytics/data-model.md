# Data Model — Core NYC Mobility Analytics

**Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025 ; révisé le 2026-12-28 : socle B staging 25 colonnes ; révisé le 2026-12-29 : décisions D-05/D-06/D-07/D-13/D-14 retenues, Mission 008-A, puis règles implémentées/exécutées Mission 009 ; révisé le 2026-12-30 : audit global Mission 010)
**Statut :** **aligné sur les décisions D-05/D-06/D-07/D-13/D-14 closes définitivement** et **implémenté/exécuté pour l'étape B en Mission 009** (`src/quality/policy.py`, `src/quality/prepare_production.py` : 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés ; staging/clean/quarantine Parquet publiés en HDFS). Périmètre actif : **Yellow Taxi 2025 uniquement** (D-01/D-16), 12 fichiers, 48 722 602 lignes, variante C ; 2022–2024, 2026 et autres types de taxi hors MVP. Le schéma staging effectif (`src/quality/canonical.py`) contient les 20 champs canoniques nullables + 5 champs de provenance non nuls (`schema_version`, `source_file`, `source_row_number` base 0, `run_id`, `dataset_version`) = 25 colonnes ; `trip_id` (D-14) et les features temporelles (D-06) sont **exclus du staging** et calculés dans `clean/` ; `clean_schema()`/`production_clean_schema()` et `quarantine_schema()` existent ; les index MongoDB sont créés (collection `forecast_hourly_zone` différée avec la prévision).

## 0. Couches d'enregistrement et provenance

- **Brut** : ligne Parquet d'origine dans `raw/`, immuable.
- **Harmonisé** : ligne convertie au schéma canonique dans `staging/`, sans décision de validité.
- **Valide** : harmonisé satisfaisant les règles bloquantes (`is_valid=true`), seul agrégé.
- **Rejeté/quarantaine** : `is_valid=false`, au moins un motif, jamais agrégé.
- **Feature calculée** : champ dérivé déterministe (durée, vitesse, heure), documenté comme tel.
- Chaque enregistrement conserve `source_file`, `source_row_number`, `run_id`, `schema_version` ; les agrégats conservent `run_id` et `dataset_version`.
- **D-13/D-03 (2026-12-29, closes définitivement le 2026-12-30)** : les jobs Java MapReduce lisent **directement les Parquet valides** de `clean/` via `ParquetInputFormat` (Option A, validée par le PoC Mission 002 du 2026-12-25 et exécutée en Mission 009) ; aucune conversion texte de production. Un flux texte `features/exchange/` reste un repli historique documenté, non retenu et non requis. La préparation Python/PyArrow par lots et la séparation B/C (`clean/` unique entrée des jobs) sont implémentées ; `median_duration_min = null` dans le MVP (D-07).
- Le job pilote **WordCount Java** ne consomme pas ce modèle de trajet : il lit un corpus texte HDFS et produit des comptages de mots, hors agrégats analytiques.

## 1. Entité Trip canonique

Champs issus des fichiers TLC après harmonisation :

| Champ | Type | Contrainte / note |
|---|---|---|
| `trip_id` | string | identifiant technique déterministe si défini à l'implémentation (D-14 : provenance `source_file + source_row_number`, hash = détection de candidats doublons seulement, aucune suppression automatique sans règle métier ; **hors staging** actuel) |
| `source_file` | string | fichier TLC d'origine |
| `source_row_number` | int64 | position dans le fichier source — **base 0**, index physique continu (implémentation Mission 005) |
| `run_id` | string | run d'ingestion |
| `schema_version` | string | version du schéma canonique |
| `dataset_version` | string | version du dataset figé |
| `pickup_datetime` | timestamp[us] | requis ; timestamp naïf conservé tel quel, heure locale NYC `America/New_York` (D-06 ; fall-back fusionné dans le bucket mural, pas de reconstruction UTC exacte) |
| `dropoff_datetime` | timestamp[us] | requis |
| `pickup_location_id` | int32 | requis ; 1..265 |
| `dropoff_location_id` | int32 | requis ; 1..265 |
| `trip_distance_mi` | double | requis pour performance ; >= 0 |
| `duration_minutes` | double | dérivé : `(dropoff - pickup)` en minutes |
| `estimated_speed_mph` | double nullable | dérivé si `duration_minutes > 0` et `trip_distance_mi` définie et `> 0` |
| `pickup_hour` | timestamp | bucket horaire mural dérivé en heure locale `America/New_York`, deux occurrences fall-back fusionnées (D-06) — **hors staging** |
| `pickup_date` | date | dérivé en heure locale (D-06) — **hors staging** |
| `pickup_dow` | int8 | 0..6 (convention à documenter) — **hors staging** (D-06) |
| `pickup_month` | int8 | 1..12 — **hors staging** (D-06) |
| `passenger_count` | int32 nullable | non requis |
| `vendor_id` | int32 nullable | harmonisé |
| `ratecode_id` | int32 nullable | harmonisé |
| `store_and_fwd_flag` | string nullable | harmonisé |
| `payment_type` | int32 nullable | hors KPI cœur |
| `fare_amount` | double nullable | hors KPI cœur |
| `extra` | double nullable | hors KPI cœur |
| `mta_tax` | double nullable | hors KPI cœur |
| `tip_amount` | double nullable | hors KPI cœur |
| `tolls_amount` | double nullable | hors KPI cœur |
| `improvement_surcharge` | double nullable | hors KPI cœur |
| `total_amount` | double nullable | hors KPI cœur |
| `congestion_surcharge` | double nullable | hors KPI cœur |
| `airport_fee` | double nullable | `Airport_fee` harmonisé |
| `cbd_congestion_fee` | double nullable | 2025+ ; null sinon ; hors KPI cœur |
| `quality_flags` | list<string> | codes de flags (voir docs/04) |
| `is_valid` | bool | règles bloquantes |

## 2. Relation Trip → Agrégats

```mermaid
erDiagram
    TRIP_RECORD }o--|| ZONE : pickup_location_id
    TRIP_RECORD }o--|| ZONE : dropoff_location_id
    TRIP_RECORD }o--o{ DEMAND_HOURLY_ZONE : aggregates_to
    TRIP_RECORD }o--o{ PERFORMANCE_HOURLY_ZONE : aggregates_to
    TRIP_RECORD }o--o{ OD_FLOWS : aggregates_to
    PIPELINE_RUN ||--o{ TRIP_RECORD : processes
    PIPELINE_RUN ||--o{ DEMAND_HOURLY_ZONE : produces
    PIPELINE_RUN ||--o{ PERFORMANCE_HOURLY_ZONE : produces
    PIPELINE_RUN ||--o{ OD_FLOWS : produces
    PIPELINE_RUN ||--o{ FORECAST_HOURLY_ZONE : produces
```

## 3. Agrégats

### 3.1 `DemandAggregate`
- Clé : `(hour_start, pickup_location_id)`
- Champs : `pickup_count`, `run_id`, `dataset_version`
- Source : trajets `is_valid=true`.

### 3.2 `PerformanceAggregate`
- Clé : `(hour_start, pickup_location_id)`
- Champs : `trip_count`, `sum_duration_min`, `mean_duration_min`, `median_duration_min` (**`null` dans le MVP**, D-07), `sum_distance_mi`, `mean_distance_mi`, `speed_valid_count`, `sum_speed_mph`, `mean_speed_mph`, `flagged_count`, `run_id`, `dataset_version`.
- Le nombre de jobs/mappers/reducers produisant ces agrégats n'est pas figé dans le modèle (D-03) ; ces champs sont des contrats de sortie logiques.
- Invariants :
  - `mean_duration_min = sum_duration_min / trip_count` (si `trip_count > 0`) ;
  - `mean_distance_mi = sum_distance_mi / trip_count` ;
  - `mean_speed_mph = sum_speed_mph / speed_valid_count` (si `speed_valid_count > 0`) ;
  - pas de moyenne de moyennes lors d'un rollup.

### 3.3 `OdFlowAggregate`
- Clé : `(period_start, period_grain, pickup_location_id, dropoff_location_id)`
- Champs : `trip_count`, `run_id`, `dataset_version`.
- `period_grain` retenu : `day` (D-07).

### 3.4 `ForecastRecord`
- Clé : `(model_version, target_hour, pickup_location_id)`
- Champs : `predicted_pickups`, `run_id`, `dataset_version`, métadonnées d'entraînement dans le run.
- Contrainte : `predicted_pickups >= 0` ; l'horizon et les zones couvertes sont documentés par le run.

## 4. Entités de service (MongoDB / Redis)

- `PipelineRun` : `run_id`, `dataset_version`, dates, statut, comptages, version code, config hash.
- `Zone` : `location_id`, `borough`, `zone`, `service_zone`.
- `CacheEntry` : clé `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` (run actif, D-10) + valeur JSON (`cached_at`, `dataset_version`, `run_id`, `payload`), **TTL initial 300 s**, fallback MongoDB. Redis est obligatoire en démonstration (déployé via Docker), dérivé/volatil/non critique et jamais source de vérité.

Les schémas documentaires détaillés et les index candidats sont dans `docs/06-data-schemas-and-api.md` et `contracts/mongodb-collections.md`.

## 5. Règles de validation du modèle

- Toute ligne `is_valid=false` n'entre dans aucun agrégat et possède au moins un motif de quarantaine.
- `raw_rows = valid_rows + rejected_rows` est vérifié sous les conditions documentées (même périmètre, classification unique, politique explicite hors période, comptage de toute erreur de lecture) ; `flagged_rows` est inclus dans `valid_rows`.
- **D-07** : `median_duration_min = null` dans le MVP (jamais d'approximation silencieuse) ; les moyennes se dérivent de sommes et comptages (`sum/count`, jamais moyenne de moyennes).
- Toute agrégation doit pouvoir être recalculée depuis les trajets valides (réconciliation sur échantillon).
- Les champs `run_id` et `dataset_version` sont obligatoires dans chaque document analytique.
- **D-05** : rejet minimal (timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période) ; anomalies suspectes conservées avec flags (durées très longues, distances/vitesses extrêmes, montants négatifs, valeurs nulles, zones inconnues) ; chaque métrique a son propre sous-ensemble valide ; seuils configurables justifiés par profilage. Zones invalides rejetées ; 264/265 conservées avec flag et exclues des métriques exigeant une zone connue.
- **D-06** : fuseau métier `America/New_York`, timestamps naïfs conservés, buckets horaires en heure locale, deux occurrences fall-back fusionnées dans le même bucket mural, aucune reconstruction d'instant UTC exact.
- **D-14** : provenance `source_file + source_row_number` ; hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier ; ingestion et publication idempotentes.
