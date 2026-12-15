# ADR-003 — Organisation HDFS, block size et réplication

- **Status:** Proposed
- **Date:** 2026-12-15
- **Décisions liées :** D-02, D-04

## Contexte

Les fichiers bruts, intermédiaires, nettoyés, features, agrégats et quarantaine doivent être organisés dans HDFS. Le dimensionnement dépend du volume mesuré et de l'environnement pédagogique. Les mesures du 2026-12-15 donnent : 48 fichiers, 2,77 GB compressés, 4,49 GB non compressés (chunks Parquet), 38,1–77,8 Mo par fichier.

## Décision proposée

Adopter des zones logiques versionnées :
- `raw/` : fichiers TLC originaux immuables ;
- `reference/` : Taxi Zone Lookup ;
- `staging/` : schéma harmonisé ;
- `clean/` : lignes valides + features + flags ;
- `quarantine/` : lignes rejetées avec motifs ;
- `features/exchange/` : format texte pour Hadoop Streaming ;
- `aggregates/` : agrégats finaux par `dataset_version` ;
- `runs/{run_id}/` : manifest et métriques.

Ne pas fixer block size, replication factor ni nombre de nœuds avant inventaire du cluster et validation de la période. Les calculs indicatifs sont :
- À 128 MiB ou 256 MiB : 48 blocs si chaque fichier mensuel est stocké séparément (chaque fichier < 128 MiB).
- À 64 MiB : 56 blocs (8 fichiers > 64 MiB).
- Stockage brut : RF=2 → 5,55 GB ; RF=3 → 8,32 GB ; hors couches dérivées et overhead.

## Justification

- Traçabilité et rejouabilité par couche.
- Les fichiers bruts ne doivent jamais être modifiés.
- Les mesures montrent que la couche brute reste modeste ; le coût réel dépend surtout des couches dérivées et de la réplication.
- Le nombre de fichiers (48) est faible, donc le problème des petits fichiers reste limité.

## Conséquences

- Les chemins et conventions de nommage deviennent des contrats de données.
- Le dimensionnement définitif devra être refait après mesure des couches dérivées.
- Un cluster mono-machine ne démontre pas une tolérance aux pannes multi-nœuds.
- Les formats de `quarantine/` et `features/exchange/` restent à confirmer (D-13).

## Alternatives

- Stocker toutes les couches en JSON/CSV : volumineux et moins efficace ; rejeté pour les couches analytiques, envisagé seulement pour l'échange Streaming.
- Un seul répertoire plat : perd la traçabilité et l'idempotence par run ; rejeté.

## Questions ouvertes

D-02 (cluster vs Docker), D-04 (block size/RF/nœuds), D-13 (format d'échange).
