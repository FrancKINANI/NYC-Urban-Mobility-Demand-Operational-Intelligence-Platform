# Contracts — Core NYC Mobility Analytics

Contrats proposés, à valider avec les décisions ouvertes D-03, D-07, D-08, D-10 (TTL/invalidation/benchmark), D-13. Le rôle et le déploiement Docker de Redis sont actés (obligatoire en démonstration).

| Fichier | Objet |
|---|---|
| `mapper-reducer-contracts.md` | Entrées/sorties des transformations logiques (Demande, Performance, OD) et de la réduction, format d'échange texte, invariants ; ne fixe aucun nombre de mappers/jobs/reducers |
| `mongodb-collections.md` | Collections, champs obligatoires, clés logiques, index candidats |
| `redis-cache.md` | Pattern de clé, valeur, TTL, invalidation, fallback, métriques |
| `api.md` | Endpoints, validation, enveloppe de réponse, erreurs |

Les schémas détaillés et exemples JSON sont dans `docs/06-data-schemas-and-api.md`. En cas de divergence, corriger les deux documents dans le même changement.

Rappels : si Hadoop Streaming est retenu, les mappers reçoivent un flux texte converti depuis Parquet (pas de lecture Parquet directe) ; l'Option A Java MapReduce natif (lecture directe Parquet, validée par le PoC Mission 002 du 2026-12-25 sur YARN/Hadoop 3.5.0) est une alternative soumise à validation humaine (D-03/D-13 ouvertes, rapport `../../../docs/reviews/parquet-hadoop-ingestion-study.md`) ; MongoDB est la source de vérité de service ; Redis est obligatoire pour la démonstration (via Docker, cache-aside ciblé) mais non critique pour la disponibilité des données et jamais la source de vérité. Périmètre actif : **2025 uniquement** (D-01).

Le job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, entrée = corpus texte HDFS) n'est pas un contrat de transformation analytique : il ne produit ni `demand_hourly_zone`, ni `performance_hourly_zone`, ni `od_flows`, et n'est pas couvert par `mapper-reducer-contracts.md`. Sa sortie (`mot\toccurrences`) est une preuve technique de Java/YARN/HDFS.
