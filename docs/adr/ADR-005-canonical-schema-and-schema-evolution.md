# ADR-005 — Schéma canonique, évolution des schémas et traçabilité

- **Status:** Proposed
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, variante C active)
- **Décisions liées :** D-05 (qualité), D-06 (fuseau/DST), D-13 (échange), D-14 (`trip_id`)

## Contexte

L'inspection des footers Parquet des 48 fichiers 2022–2025 a révélé 3 variantes (contexte étendu profilé les 2026-12-15/20). **Le périmètre de travail actif est 2025 uniquement (D-01) et ne contient qu'une seule variante, C** ; les variantes A et B concernent 2022–2024 différé et restent documentées pour une extension future :
- **Variante A** (2022-01 → 2023-01, 13 mois) : `airport_fee` minuscule, `VendorID`/`PULocationID`/`DOLocationID` int64, `passenger_count`/`RatecodeID` double, `store_and_fwd_flag` string, 19 colonnes.
- **Variante B** (2023-02 → 2024-12, 23 mois) : `Airport_fee` majuscule, IDs int32, `passenger_count`/`RatecodeID` int64, `store_and_fwd_flag` large_string, 19 colonnes.
- **Variante C** (2025-01 → 2025-12, 12 mois) : variante B + `cbd_congestion_fee`, 20 colonnes — **seule variante du périmètre actif**.

Sans schéma canonique, les jointures, agrégations et tests dépendraient du millésime. Par ailleurs, le schéma doit clarifier la différence entre enregistrement brut, harmonisé, valide, rejeté et feature calculée afin d'éviter les confusions de comptage.

## Décision proposée

Définir un **schéma canonique versionné** unique (détail dans `docs/04-data-plan-and-contracts.md`) :

1. **Renommage et harmonisation** : `tpep_pickup_datetime` → `pickup_datetime`, `tpep_dropoff_datetime` → `dropoff_datetime`, `Airport_fee` → `airport_fee`, etc. ; caster les identifiants en `int32`, `passenger_count`/`RatecodeID` en `int32` nullable, normaliser `store_and_fwd_flag` en string, conserver `cbd_congestion_fee` nullable (null avant 2025).
2. **Champs nullable explicites** : `passenger_count` (nulls mesurés nombreux), champs financiers, `airport_fee`, `cbd_congestion_fee` ; les champs requis du MVP (timestamps, LocationID, distance pour performance) sont documentés.
3. **Identifiants géographiques** : `pickup_location_id` / `dropoff_location_id` entiers dans 1..265, avec politique explicite pour les zones 264 (Unknown) et 265 (Outside of NYC) selon D-05.
4. **Champs techniques** : `schema_version`, `source_file`, `source_row_number`, `run_id`, `trip_id` (stratégie D-14), `dataset_version`, `quality_flags`, `is_valid`, `quarantine_reasons` (quand applicable).
5. **Séparation explicite des couches** :
   - **enregistrement brut** : ligne Parquet d'origine, inchangée dans `raw/` ;
   - **enregistrement harmonisé** : ligne convertie vers le schéma canonique, sans décision de validité ; peut contenir des anomalies ;
   - **enregistrement valide** : enregistrement harmonisé satisfaisant les règles bloquantes (`is_valid=true`) ; peut porter des flags non bloquants ;
   - **enregistrement rejeté/en quarantaine** : `is_valid=false`, jamais agrégé, écrit avec au moins un motif dans `quarantine/` ;
   - **feature calculée** : champ dérivé (heure, durée, vitesse, etc.) ajouté après harmonisation/validation et documenté comme tel.
6. **Provenance** : chaque enregistrement conserve le fichier source, la position de ligne, le `run_id` et la version du schéma ; les sorties d'agrégats conservent `run_id` et `dataset_version`.
7. **Échange Hadoop** : si Hadoop Streaming est retenu, les enregistrements envoyés aux mappers sont des enregistrements valides sérialisés dans le format d'échange retenu (D-13), pas des lignes Parquet lues directement. L'alternative Java MapReduce natif (Option A, `ParquetInputFormat`/`parquet-hadoop 1.15.2`, validée par le PoC Mission 002 le 2026-12-25 sur YARN/Hadoop 3.5.0) lirait directement les Parquet valides sans échange texte ; son adoption éventuelle modifierait ce point 7 et nécessite une validation humaine (D-03/D-13 ouvertes).
8. **Évolution** : toute nouvelle variante TLC doit être détectée et provoquer un échec explicite ou un mapping documenté avec incrément de `schema_version`.

Les règles de validité/quarantaine, les seuils et la politique temporelle restent à figer après exploitation du profilage complet 2025 du 2026-12-22 (D-05/D-06). La stratégie `trip_id`/déduplication reste ouverte (D-14).

## Justification

- Trois variantes sont une contrainte réelle mesurée sur 2022–2025 ; sur 2025 seul, une seule variante (C) est présente, mais le schéma canonique reste appliqué par robustesse et pour préparer l'extension différée.
- Un schéma canonique rend transformations, tests et requêtes indépendants du millésime.
- La séparation brut/harmonisé/valide/rejeté/feature rend la réconciliation `raw_rows = valid_rows + rejected_rows` vérifiable et évite les doubles comptages.
- Conserver les champs financiers et `cbd_congestion_fee` assure la traçabilité sans les intégrer aux KPI cœur.

## Conséquences

- Une étape d'harmonisation et des tests de schéma sont obligatoires.
- Toute ligne rejetée porte un motif et une provenance complète.
- `is_valid` et `quality_flags` doivent être cohérents entre qualité, conversion et contrats Hadoop.
- Le fuseau/DST et `trip_id`/déduplication restent à trancher avant les features.

## Alternatives

- Lire chaque millésime avec un schéma spécifique : complexifie les mappers et les tests.
- Convertir en texte brut sans typage : perd la validation de types et la lisibilité.
- Fusionner la conversion et la validation sans couches distinctes : rend la réconciliation et la reprise difficiles ; rejeté.

## Questions ouvertes

D-05 (seuils, zones 264/265), D-06 (fuseau/DST), D-13 (format d'échange), D-14 (`trip_id`, doublons).
