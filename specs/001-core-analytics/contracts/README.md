# Contracts — Core NYC Mobility Analytics

Contrats **alignés sur les décisions D-01 à D-16 closes définitivement (Mission 010, 2026-12-30)** : D-03/D-13 Java MapReduce natif Parquet, D-07 grains et `median_duration_min=null`, D-08 six collections/index/`explain`, D-09 FastAPI + React/TypeScript/Recharts, D-10 cache-aside TTL 300 s/clé `run_id` actif/fallback, D-15 sécurité locale. **Implémenté/exécuté en Mission 009** : contrats de sortie Job A/Job B et publication MongoDB (1 430 167 demand/performance, 4 349 888 od_flows, 265 zones, 8 `explain` IXSCAN). **Implémenté/testé en Mission 011** : API FastAPI lecture seule (`api.md`), `explain` revalidé sur 9 requêtes API réelles ; **Mission 012** : cache-aside Redis D-10 (`redis-cache.md`) avec fallback MongoDB et benchmark réel. **Restent à implémenter** : prévision et dashboard. Les bornes de pagination/plage API sont résolues (`docs/06` §3.3, `src/api/README.md`). Aucune condition académique externe.

| Fichier | Objet |
|---|---|
| `mapper-reducer-contracts.md` | Entrées/sorties des transformations logiques (Demande, Performance, OD) et de la réduction, lecture directe Parquet (D-13), invariants ; ne fixe aucun nombre de mappers/jobs/reducers |
| `mongodb-collections.md` | Six collections (D-08), champs obligatoires, clés logiques, index créés et validés par `explain("executionStats")` (8 `IXSCAN` Mission 009 ; 9 requêtes API revalidées Mission 011 ; collection prévision différée) |
| `redis-cache.md` | Pattern de clé avec `run_id` actif, valeur, TTL initial 300 s, invalidation, fallback, métriques (D-10) — implémenté, testé et benchmarké Mission 012 |
| `api.md` | Endpoints, validation, enveloppe de réponse, variation D-12, erreurs, sécurité locale D-15 — API implémentée Mission 011, cache Redis Mission 012 |

Les schémas détaillés et exemples JSON sont dans `docs/06-data-schemas-and-api.md`. En cas de divergence, corriger les deux documents dans le même changement.

Rappels : **D-03/D-13 (2026-12-29)** retiennent l'Option A **Java MapReduce natif lisant directement les Parquet valides** (`ParquetInputFormat`/`parquet-hadoop 1.15.2`, validé par le PoC Mission 002 du 2026-12-25 sur YARN/Hadoop 3.5.0) ; aucune conversion texte de production, JSONL possible pour les agrégats intermédiaires si les contrats existants le prévoient. Un flux texte converti ne serait utilisé qu'en repli historique documenté, non retenu (D-03/D-13 closes définitivement en Mission 010). MongoDB est la source de vérité de service ; Redis (D-10) est un cache dérivé/volatil/non critique pour la disponibilité, obligatoire pour la démonstration via Docker (cache-aside, TTL initial 300 s, fallback MongoDB). Périmètre actif : **Yellow Taxi 2025 uniquement** (D-01/D-16).

Le job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, entrée = corpus texte HDFS) n'est pas un contrat de transformation analytique : il ne produit ni `demand_hourly_zone`, ni `performance_hourly_zone`, ni `od_flows`, et n'est pas couvert par `mapper-reducer-contracts.md`. Sa sortie (`mot\toccurrences`) est une preuve technique de Java/YARN/HDFS.
