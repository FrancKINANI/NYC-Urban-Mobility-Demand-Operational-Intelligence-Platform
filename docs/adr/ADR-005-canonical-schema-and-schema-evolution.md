# ADR-005 — Schéma canonique, évolution des schémas et traçabilité

- **Status:** Accepted (2026-12-29, Mission 008-A — D-05 rejet minimal/flags/sous-ensembles valides, D-06 `America/New_York` et fall-back fusionné, D-14 provenance `source_file + source_row_number` et hash candidat doublon) ; **règles implémentées et exécutées en Mission 009 (2026-12-29)** (`src/quality/policy.py`, `prepare_production.py`)
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, variante C active ; révisé le 2026-12-29 : D-05/D-06/D-14 retenues, Mission 008-A ; révisé le 2026-12-30 : audit global, Mission 010)
- **Décisions liées :** D-05 (qualité), D-06 (fuseau/DST), D-13 (lecture directe Parquet), D-14 (provenance/hash)

## Contexte

L'inspection des footers Parquet des 48 fichiers 2022–2025 a révélé 3 variantes (contexte étendu profilé les 2026-12-15/20). **Le périmètre de travail actif est 2025 uniquement (D-01) et ne contient qu'une seule variante, C** ; les variantes A et B concernent 2022–2024 différé et restent documentées pour une extension future :
- **Variante A** (2022-01 → 2023-01, 13 mois) : `airport_fee` minuscule, `VendorID`/`PULocationID`/`DOLocationID` int64, `passenger_count`/`RatecodeID` double, `store_and_fwd_flag` string, 19 colonnes.
- **Variante B** (2023-02 → 2024-12, 23 mois) : `Airport_fee` majuscule, IDs int32, `passenger_count`/`RatecodeID` int64, `store_and_fwd_flag` large_string, 19 colonnes.
- **Variante C** (2025-01 → 2025-12, 12 mois) : variante B + `cbd_congestion_fee`, 20 colonnes — **seule variante du périmètre actif**.

Sans schéma canonique, les jointures, agrégations et tests dépendraient du millésime. Par ailleurs, le schéma doit clarifier la différence entre enregistrement brut, harmonisé, valide, rejeté et feature calculée afin d'éviter les confusions de comptage.

## Décision

Définir un **schéma canonique versionné** unique (détail dans `docs/04-data-plan-and-contracts.md`) :

1. **Renommage et harmonisation** : `tpep_pickup_datetime` → `pickup_datetime`, `tpep_dropoff_datetime` → `dropoff_datetime`, `Airport_fee` → `airport_fee`, etc. ; caster les identifiants en `int32`, `passenger_count`/`RatecodeID` en `int32` nullable, normaliser `store_and_fwd_flag` en string, conserver `cbd_congestion_fee` nullable (null avant 2025).
2. **Champs nullable explicites** : `passenger_count` (nulls mesurés nombreux), champs financiers, `airport_fee`, `cbd_congestion_fee` ; les champs requis du MVP (timestamps, LocationID, distance pour performance) sont documentés.
3. **Identifiants géographiques** : `pickup_location_id` / `dropoff_location_id` entiers dans 1..265 ; **D-05** : zones invalides (hors plage ou manquantes selon la règle) rejetées, zones inconnues 264/265 conservées avec flag et exclues des métriques qui exigent une zone connue.
4. **Champs techniques** : `schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version`, `quality_flags`, `is_valid`, `quarantine_reasons` (quand applicable) ; **D-14 : provenance `source_file + source_row_number` ; hash = détection de candidats doublons seulement, aucune suppression automatique sans règle métier ; `trip_id`/features à définir à l'implémentation sans casser les contrats**. L'ingestion et la publication sont idempotentes.
5. **Séparation explicite des couches** :
   - **enregistrement brut** : ligne Parquet d'origine, inchangée dans `raw/` ;
   - **enregistrement harmonisé** : ligne convertie vers le schéma canonique, sans décision de validité ; peut contenir des anomalies ;
   - **enregistrement valide** : enregistrement harmonisé satisfaisant les règles bloquantes (`is_valid=true`) ; peut porter des flags non bloquants ;
   - **enregistrement rejeté/en quarantaine** : `is_valid=false`, jamais agrégé, écrit avec au moins un motif dans `quarantine/` ;
   - **feature calculée** : champ dérivé (heure, durée, vitesse, etc.) ajouté après harmonisation/validation et documenté comme tel.
6. **Provenance** : chaque enregistrement conserve le fichier source, la position de ligne, le `run_id` et la version du schéma ; les sorties d'agrégats conservent `run_id` et `dataset_version`.
7. **Lecture Hadoop (D-13)** : les jobs Java MapReduce lisent **directement les Parquet valides** de `clean/` (`ParquetInputFormat`/`parquet-hadoop 1.15.2`, validé par le PoC Mission 002 sur YARN/Hadoop 3.5.0) ; aucune conversion texte de production. Un éventuel flux `features/exchange/` TSV ne serait produit qu'en repli historique si Hadoop Streaming était imposé (escalade D-03).
8. **Évolution** : toute nouvelle variante TLC doit être détectée et provoquer un échec explicite ou un mapping documenté avec incrément de `schema_version`.

**Règles décidées le 2026-12-29 et implémentées en Mission 009 (2026-12-29) :**
- **D-05 — rejet minimal** : timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période. **Flags** (conservés, non rejetés) : durées très longues, distances/vitesses extrêmes, montants négatifs, valeurs nulles, zones inconnues. Chaque métrique utilise son propre sous-ensemble valide ; seuils configurables et justifiés par le profilage (aucun seuil inventé).
- **D-06 — fuseau métier `America/New_York`** : timestamps naïfs conservés tels quels ; buckets horaires en heure locale ; les deux occurrences de l'heure répétée d'hiver (fall-back) sont fusionnées dans le même bucket mural ; limite documentée, aucune reconstruction d'instant UTC exact.
- **D-14** : provenance `source_file + source_row_number` ; hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier ; ingestion et publication idempotentes.

## Justification

- Trois variantes sont une contrainte réelle mesurée sur 2022–2025 ; sur 2025 seul, une seule variante (C) est présente, mais le schéma canonique reste appliqué par robustesse et pour préparer l'extension différée.
- Un schéma canonique rend transformations, tests et requêtes indépendants du millésime.
- La séparation brut/harmonisé/valide/rejeté/feature rend la réconciliation `raw_rows = valid_rows + rejected_rows` vérifiable et évite les doubles comptages.
- Conserver les champs financiers et `cbd_congestion_fee` assure la traçabilité sans les intégrer aux KPI cœur.

## Conséquences

- Une étape d'harmonisation et des tests de schéma sont obligatoires.
- Toute ligne rejetée porte un motif et une provenance complète.
- `is_valid` et `quality_flags` doivent être cohérents entre qualité, lecture Parquet et contrats Hadoop.
- Les règles D-05/D-06/D-14 sont implémentées et exécutées en production depuis la Mission 009 (`src/quality/policy.py`, `prepare_production.py` : 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés) ; la limite DST (fall-back fusionné) doit être documentée dans les résultats et l'API.

## Alternatives

- Lire chaque millésime avec un schéma spécifique : complexifie les mappers et les tests.
- Convertir en texte brut sans typage : perd la validation de types et la lisibilité.
- Fusionner la conversion et la validation sans couches distinctes : rend la réconciliation et la reprise difficiles ; rejeté.

## Questions ouvertes

**Aucune décision ouverte D-05/D-06/D-13/D-14** (closes le 2026-12-29). Règles implémentées/testées/exécutées (Mission 009, T026–T028), seuils par défaut consignés dans `policy.py` et le manifeste de préparation (360 min / 100 mi / 100 mph / zones 1..265), quarantaine Parquet implémentée. Tests d'intégration HDFS automatisés (5 tests) et JUnit Java (37 tests) ajoutés le 2026-12-30 (compléments post-audit) ; restent les tests d'intégration MongoDB/Redis/API et d'orchestration.
