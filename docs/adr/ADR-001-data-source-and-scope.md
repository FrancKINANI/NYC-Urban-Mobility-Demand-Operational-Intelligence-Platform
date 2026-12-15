# ADR-001 — Source, périmètre et période des données

- **Status:** Proposed
- **Date:** 2026-12-15
- **Décision liée :** D-01

## Contexte

Le projet doit exploiter un dataset volumineux, public, documenté et pertinent pour l'analyse de mobilité urbaine. Le cours impose HDFS, Hadoop MapReduce, MongoDB et Redis, avec un périmètre Demand-Performance.

## Décision proposée

Utiliser **NYC TLC Yellow Taxi Trip Records** comme source primaire, pour la seule ville de New York. Retenir comme hypothèse de travail la période **2022-01 → 2025-12** (48 fichiers mensuels Parquet), vérifiée disponible le 2026-12-15 : 48/48 fichiers HTTP 200, 167 858 646 lignes, 2,77 GB compressés. La période finale reste à confirmer (D-01) selon le temps, le cluster et le barème.

## Justification

- Source publique officielle, schéma documenté, publication mensuelle en Parquet.
- Données spatio-temporelles exploitables : timestamps de pickup/dropoff, `PULocationID`/`DOLocationID`, distance, durée.
- Volume mesuré compatible avec un projet pédagogique Hadoop, sous réserve de l'environnement d'exécution.
- Le périmètre mono-ville et mono-type de taxi limite la complexité tout en gardant un volume significatif.

## Conséquences

- Trois variantes de schéma doivent être harmonisées (`airport_fee`/`Airport_fee`, types entiers, `cbd_congestion_fee` 2025+).
- Le périmètre ne représente pas tous les modes de mobilité (pas Green/FHV/HVFHV).
- Les trajets observés ne mesurent pas la demande non satisfaite (ADR-002).
- Les données TLC sont déclaratives et TLC ne garantit pas leur exactitude.
- Les fichiers 2026 et les autres types de taxi restent hors périmètre sauf extension validée (D-16).

## Alternatives

- Green Taxi / FHV / HVFHV : plus large mais schémas et volumes hétérogènes ; hors MVP.
- Plusieurs villes : comparaison intéressante mais coûteuse en intégration ; hors périmètre.
- Période plus courte (ex. 2024–2025) : moins de volume et de schémas, mais moins de recul saisonnier ; à arbitrer avec D-01.

## Questions ouvertes

D-01 (période finale), D-16 (extension 2026 / autres taxis). L'environnement est tranché séparément (D-02 : Docker, ADR-009).
