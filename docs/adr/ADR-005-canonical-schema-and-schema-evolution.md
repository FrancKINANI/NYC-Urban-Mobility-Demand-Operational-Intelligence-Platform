# ADR-005 — Schéma canonique et évolution des schémas

- **Status:** Proposed
- **Date:** 2026-12-15
- **Décisions liées :** D-05, D-06, D-14

## Contexte

L'inspection des footers Parquet des 48 fichiers 2022–2025 a révélé 3 variantes :
- Variante A (2022-01 → 2023-01) : `airport_fee` minuscule, `VendorID`/`PULocationID`/`DOLocationID` int64, `passenger_count`/`RatecodeID` double, `store_and_fwd_flag` string.
- Variante B (2023-02 → 2024-12) : `Airport_fee` majuscule, IDs int32, `passenger_count`/`RatecodeID` int64, `store_and_fwd_flag` large_string.
- Variante C (2025-01 → 2025-12) : variante B + `cbd_congestion_fee`.

Sans schéma canonique, les jointures, agrégations et tests deviendraient dépendants du millésime.

## Décision proposée

Définir un schéma canonique unique dans `docs/04-data-plan-and-contracts.md` :
- renommer `Airport_fee` en `airport_fee`, `tpep_pickup_datetime` en `pickup_datetime`, etc. ;
- caster les identifiants en `int32` et `passenger_count`/`RatecodeID` en `int32` nullable ;
- normaliser `store_and_fwd_flag` en string ;
- conserver `cbd_congestion_fee` nullable (null avant 2025), hors KPI Demand-Performance ;
- ajouter les champs techniques `source_file`, `source_row_number`, `run_id`, `trip_id` (stratégie D-14), `quality_flags`, `is_valid` ;
- documenter la provenance et la version du schéma.

Les règles de validité/quarantaine et les seuils sont proposés dans `04-data-plan-and-contracts.md` et restent à figer après profilage complet (D-05). La politique temporelle/fuseau/DST reste ouverte (D-06).

## Justification

- Les 3 variantes sont une contrainte réelle, mesurée.
- Un schéma canonique rend les mappers, tests et requêtes MongoDB indépendants du millésime source.
- Conserver les champs financiers et `cbd_congestion_fee` permet la traçabilité sans les intégrer aux KPI cœur.

## Conséquences

- Une étape d'harmonisation et des tests de schéma sont obligatoires.
- Toute future variante TLC devra être détectée (échec explicite ou mapping documenté), pas ignorée.
- Les règles de qualité doivent distinguer flags bloquants et non bloquants.
- Le choix `trip_id`/déduplication et le fuseau restent à trancher.

## Alternatives

- Lire chaque millésime avec un schéma spécifique : complexifie les mappers et les tests.
- Convertir en texte brut sans typage : perd la validation de types et la lisibilité.

## Questions ouvertes

D-05 (seuils, zones 264/265), D-06 (fuseau/DST), D-14 (`trip_id`, doublons).
