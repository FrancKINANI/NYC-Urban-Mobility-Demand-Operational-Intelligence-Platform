# ADR-003 — Organisation HDFS, persistance Docker et réplication

- **Status:** Proposed
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, convention de nommage projet)
- **Décisions liées :** D-01 (2025 uniquement, tranchée), D-02 (Docker retenu), D-04 (dimensionnement), D-13 (format d'échange)

## Contexte

Les fichiers bruts, intermédiaires, nettoyés, features, agrégats, quarantaine et métadonnées de run doivent être organisés dans HDFS. L'environnement d'exécution retenu est Docker (D-02), avec une image cible `nyc-mobility-hadoop:3.5.0` (nom cible à construire/taguer à partir de la base Hadoop 3.5.0 inspectée) configurée en pseudo-distribué mono-nœud (`fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=128 MiB`, répertoires sous `/home/ubuntu/.data/hadoop`). Aucun conteneur n'a encore été démarré ni testé.

Mesures du périmètre actif 2025 (D-01 tranchée) : **12 fichiers**, **0,83 GB compressés** (829 973 299 octets), **1,29 GB non compressés** (1 292 228 587 octets, chunks Parquet), **56,4–74,2 MiB par fichier** (59,2–77,8 Mo), **48 722 602 lignes** ; couches dérivées non mesurées. Contexte étendu différé 2022–2025 (48 fichiers, 2,77 GB compressés) : hors périmètre actif.

## Décision proposée

Adopter des zones logiques versionnées dans HDFS :

| Couche | Chemin proposé | Contenu | Format |
|---|---|---|---|
| Raw | `/data/nyc_mobility/raw/yellow_taxi/year=YYYY/month=MM/` | Fichiers TLC originaux immuables | Parquet |
| Reference | `/data/nyc_mobility/reference/taxi_zone_lookup/` | Lookup CSV | CSV versionné |
| Staging | `/data/nyc_mobility/staging/yellow_taxi/` | Schéma harmonisé, types normalisés | Parquet |
| Clean | `/data/nyc_mobility/clean/yellow_taxi/` | Lignes valides + features + flags | Parquet |
| Quarantine | `/data/nyc_mobility/quarantine/yellow_taxi/` | Lignes rejetées + motifs + provenance | Parquet ou JSONL (D-13) |
| Exchange | `/data/nyc_mobility/features/exchange/` | Lignes texte pour Hadoop Streaming (converties depuis Parquet) | JSONL/TSV (D-13) |
| Aggregates | `/data/nyc_mobility/aggregates/{dataset_version}/` | Agrégats par run | JSONL/TSV puis publication |
| Runs | `/data/nyc_mobility/runs/{run_id}/` | Manifest, paramètres, métriques | JSON |

Principes de persistance et de séparation :
- **Données vs métadonnées** : les couches de données restent dans HDFS ; les manifests, paramètres et métriques dans `runs/{run_id}/` et/ou `pipeline_runs` MongoDB.
- **Persistance Docker** : monter des volumes nommés sur les répertoires NameNode et DataNode de l'image (`/home/ubuntu/.data/hadoop/namenode`, `/home/ubuntu/.data/hadoop/datanode`) pour survivre à la recréation des conteneurs. Ces montages sont à mettre en œuvre et à vérifier (test de redémarrage).
- **Séparation des données et des métadonnées** : ne pas stocker les données analytiques dans MongoDB ni les manifests uniquement dans un volume non sauvegardé.
- **Stratégie de sauvegarde/reconstruction** : les sources brutes restent rejouables depuis TLC (URLs et hashes dans le manifest) ; les couches dérivées (`staging`, `clean`, `quarantine`, `exchange`, `aggregates`) peuvent être reconstruites depuis `raw` + code + configuration. Les volumes Docker de données HDFS doivent néanmoins être sauvegardés ou considérés comme reconstructibles ; la perte du NameNode sans sauvegarde nécessite un reformatage.
- **Immuabilité** : `raw/` n'est jamais modifié ; toute transformation écrit une nouvelle couche/version.

**Ne pas fixer** block size, replication factor ni nombre de nœuds avant l'inventaire des ressources Docker et l'analyse des volumes réels (D-04). Calculs indicatifs seulement (2025) :
- 128 MiB ou 256 MiB : **12 blocs** si chaque fichier mensuel est stocké séparément (chaque fichier < 128 MiB ; aucun > 128 MiB) ;
- 64 MiB : **20 blocs** (8 fichiers > 64 MiB) ;
- stockage brut seul : RF=2 → **1,66 GB** ; RF=3 → **2,49 GB** (hors couches dérivées et overhead).

La configuration de l'image (`RF=1`, `128 MiB`, mono-nœud) est une configuration de **développement** ; elle ne démontre pas une tolérance aux pannes et ne constitue pas la décision D-04.

## Justification

- Traçabilité et rejouabilité par couche.
- Cohérence avec un environnement Docker mono-nœud : persistance par volumes, limites explicites.
- Le volume brut reste modeste ; le coût réel dépend des couches dérivées, du format d'échange et de la réplication.
- Le faible nombre de fichiers (12 pour 2025) limite le problème des petits fichiers pour la couche brute.

## Conséquences

- Les chemins et conventions de nommage deviennent des contrats de données.
- Le dimensionnement définitif devra être refait après mesure des couches dérivées et des ressources Docker.
- La conversion Parquet→échange ajoute une couche de stockage à dimensions mesurer.
- Les formats de `quarantine/` et `features/exchange/` restent à confirmer (D-13).
- Un éventuel répertoire `validation/wordcount/` peut héberger le corpus texte et la sortie du job pilote WordCount Java (validation technique, hors couches analytiques).
- Une sauvegarde/restauration des volumes et un test de redémarrage sont requis avant toute démo.

## Alternatives

- Stocker toutes les couches en JSON/CSV : volumineux et moins efficace ; rejeté pour les couches analytiques, envisagé seulement pour l'échange Streaming.
- Un seul répertoire plat : perd la traçabilité et l'idempotence par run ; rejeté.
- Stockage local hors HDFS : ne démontre pas HDFS ; rejeté pour le pipeline cible.

## Questions ouvertes

D-04 (block size/RF/nœuds), D-13 (format d'échange et quarantaine), D-02 (vérification effective du déploiement Docker).
