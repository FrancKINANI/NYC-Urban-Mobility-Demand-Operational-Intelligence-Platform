# ADR-003 — Organisation HDFS, persistance Docker et réplication

- **Status:** Accepted (2026-12-29, Mission 008-A — D-04 deux configurations explicites, D-13 lecture directe Parquet ; **complétée le 2026-12-29, Mission 008-B** : Lab B permanent validé, politique RF documentée — RF=1 stack dev mono-nœud, RF=2 Lab B à 2 DataNodes ; profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB par surcharge explicite par fichier/RF=2 ; 10 volumes `lab_*` et identité NameNode conservés, persistance vérifiée ; référence `docs/15-lab-b-reference-and-experimentation.md`, preuves `reports/evidence/mission008b-lab-b-validation.txt`) ; complétée le 2026-12-30, Mission 010 : D-04/D-13 closes définitivement, mesures des couches dérivées réalisées en Mission 009 (staging 1,06 GB, clean 1,51 GB, quarantine 2,17 MB, agrégats JSONL 1,86 GB), format de quarantaine Parquet confirmé par l'implémentation
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, convention de nommage projet ; révisé le 2026-12-25 : volumes en place et vérifiés, garde de non-formatage du NameNode, sauvegarde documentée ; révisé le 2026-12-29 : D-04/D-13 retenues, Mission 008-A ; révisé le 2026-12-29 : politique RF et double profil Lab B, Mission 008-B ; révisé le 2026-12-30 : audit global et clôture technique, Mission 010)
- **Décisions liées :** D-01 (2025 uniquement, tranchée ; D-16), D-02 (Docker Compose retenu), D-04 (deux configurations explicites), D-13 (lecture directe Parquet, pas de conversion de production)

## Contexte

Les fichiers bruts, intermédiaires, nettoyés, features, agrégats, quarantaine et métadonnées de run doivent être organisés dans HDFS. L'environnement d'exécution retenu est Docker (D-02), avec l'image projet `nyc-mobility-hadoop:3.5.0` (construite depuis `docker/hadoop/Dockerfile` sur la base `apache/hadoop:3.5.0`) configurée en pseudo-distribué mono-nœud (`fs.defaultFS=hdfs://localhost:9000`, `dfs.replication=1`, `dfs.blocksize=128 MiB`, répertoires sous `/home/ubuntu/.data/hadoop`). La stack de développement a été construite, démarrée et vérifiée le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (HDFS `hdfs://localhost:9000`, RF=1, block 128 MiB, persistance vérifiée après recréation sans reformatage du NameNode ; `reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`). Les 12 fichiers Parquet 2025 + Taxi Zone Lookup sont chargés et vérifiés dans HDFS depuis le 2026-12-25 (Mission 004 : `raw/`, `reference/`, `runs/`, `validation/wordcount/` ; `reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`).

Mesures du périmètre actif 2025 (D-01 tranchée) : **12 fichiers**, **0,83 GB compressés** (829 973 299 octets), **1,29 GB non compressés** (1 292 228 587 octets, chunks Parquet), **56,4–74,2 MiB par fichier** (59,2–77,8 Mo), **48 722 602 lignes** ; couches dérivées mesurées en Mission 009 (staging 1,06 GB, clean 1,51 GB, quarantine 2,17 MB, agrégats JSONL 1,86 GB). Contexte étendu différé 2022–2025 (48 fichiers, 2,77 GB compressés) : hors périmètre actif.

## Décision

**D-04 et D-13 retenues le 2026-12-29.** Adopter des zones logiques versionnées dans HDFS :

| Couche | Chemin proposé | Contenu | Format |
|---|---|---|---|
| Raw | `/data/nyc_mobility/raw/yellow_taxi/year=YYYY/month=MM/` | Fichiers TLC originaux immuables | Parquet |
| Reference | `/data/nyc_mobility/reference/taxi_zone_lookup/` | Lookup CSV | CSV versionné |
| Staging | `/data/nyc_mobility/staging/yellow_taxi/` | Schéma harmonisé, types normalisés | Parquet |
| Clean | `/data/nyc_mobility/clean/yellow_taxi/` | Lignes valides + features + flags | Parquet |
| Quarantine | `/data/nyc_mobility/quarantine/yellow_taxi/` | Lignes rejetées + motifs + provenance | Parquet recommandé (JSONL possible ; format non figé par D-13, qui porte sur l'échange Streaming) |
| Exchange | `/data/nyc_mobility/features/exchange/` | **Non utilisé dans le MVP** (lecture directe Parquet, D-13) ; TSV seulement en repli historique si Hadoop Streaming était imposé | Non produit en production |
| Aggregates | `/data/nyc_mobility/aggregates/{dataset_version}/{run_id}/<collection>/` | Agrégats par run | Sorties structurées/documentées compatibles validation/publication Python (JSONL possible, D-13) |
| Runs | `/data/nyc_mobility/runs/{run_id}/` | Manifest, paramètres, métriques | JSON |

Principes de persistance et de séparation :
- **Données vs métadonnées** : les couches de données restent dans HDFS ; les manifests, paramètres et métriques dans `runs/{run_id}/` et/ou `pipeline_runs` MongoDB.
- **Persistance Docker** : volumes nommés `hadoop_namenode` et `hadoop_datanode` montés sur `/home/ubuntu/.data/hadoop/namenode` et `/home/ubuntu/.data/hadoop/datanode` (ainsi que `hadoop_yarn_local`, `hadoop_logs`, `hadoop_yarn_log`). En place et vérifiés par test de recréation complète le 2026-12-25 ; le NameNode n'est jamais formaté implicitement (`ALLOW_NAMENODE_FORMAT=1` requis explicitement pour une installation neuve ; garde approuvée par l'humain le 2026-12-25) et `namenode/current/VERSION` est resté identique (SHA-256) après recréation.
- **Séparation des données et des métadonnées** : ne pas stocker les données analytiques dans MongoDB ni les manifests uniquement dans un volume non sauvegardé.
- **Stratégie de sauvegarde/reconstruction** : les sources brutes restent rejouables depuis TLC (URLs et hashes dans le manifest) ; les couches dérivées (`staging`, `clean`, `quarantine`, `exchange`, `aggregates`) peuvent être reconstruites depuis `raw` + code + configuration. Procédure de sauvegarde/restauration des volumes documentée dans `docs/12-docker-environment.md` §3.6 ; sauvegarde tar en lecture seule de `hadoop_namenode` vérifiée le 2026-12-25, restauration non exécutée. La perte du NameNode sans sauvegarde nécessite un reformatage.
- **Immuabilité** : `raw/` n'est jamais modifié ; toute transformation écrit une nouvelle couche/version.

**D-04 (2026-12-29) : deux configurations explicites, à ne pas confondre.**
- **Configuration métier/dev** : `dfs.blocksize=128 MiB`, facteur de réplication adapté à l'environnement selon une politique documentée (RF=1 sur l'hôte unique de développement ; toute valeur supérieure exigerait des DataNodes réels). Sur les 12 fichiers 2025 (chacun < 128 MiB), 128 MiB donne **12 blocs** indicatifs si chaque fichier est stocké séparément.
- **Configuration labo B permanente (Mission 008-B)** : `dfs.blocksize=128 MiB`, RF=2 sur 2 DataNodes par défaut (profil A métier) ; **profil B expérimental** `dfs.blocksize=1 MiB` uniquement par surcharge explicite par fichier (`-D dfs.blocksize=1048576`), réservé à un petit corpus synthétique ; il ne remplace pas la configuration métier.
- **Distinctions** : block size ≠ input splits ≠ nombre de mappers/reducers. Le nombre de mappers dépend des splits (et de la configuration Parquet), pas directement du block size ; reducers fixés par mesure.
- **Stockage indicatif** (2025, brut seul) : RF=2 → **1,66 GB** ; RF=3 → **2,49 GB** (hors couches dérivées et overhead).
- Une seule machine ne démontre **pas** une tolérance aux pannes physiques ; ne pas la présenter comme telle. Les couches dérivées ont été mesurées en Mission 009 sur le Lab B.

## Justification

- Traçabilité et rejouabilité par couche.
- Cohérence avec un environnement Docker mono-nœud : persistance par volumes, limites explicites.
- Le volume brut reste modeste ; le coût réel dépend des couches dérivées, du format d'échange et de la réplication.
- Le faible nombre de fichiers (12 pour 2025) limite le problème des petits fichiers pour la couche brute.

## Conséquences

- Les chemins et conventions de nommage deviennent des contrats de données.
- Les mesures des couches dérivées complètes sont réalisées (Mission 009) et la politique RF par environnement est documentée dans `docs/15-lab-b-reference-and-experimentation.md`.
- **D-13 (2026-12-29) : pas de conversion Parquet→texte de production** ; la lecture directe Parquet en Java MapReduce supprime la couche `exchange/`. L'étude historique Mission 002 a mesuré sur 100 000 lignes un texte 6,03× (CSV), 6,10× (TSV) ou 23,31× (JSONL) le Parquet ; elle ne vaut que pour le repli Streaming.
- Le format de `quarantine/` est précisé par l'implémentation Mission 009 : **Parquet** avec schéma de quarantaine et motifs (`src/quality/prepare_production.py`) ; celui de `features/exchange/` n'est plus requis dans le MVP.
- Un éventuel répertoire `validation/wordcount/` peut héberger le corpus texte et la sortie du job pilote WordCount Java (validation technique, hors couches analytiques).
- Une sauvegarde/restauration des volumes et un test de redémarrage sont requis avant toute démo.

## Alternatives

- Stocker toutes les couches en JSON/CSV : volumineux et moins efficace ; rejeté pour les couches analytiques, envisagé seulement pour l'échange Streaming.
- Un seul répertoire plat : perd la traçabilité et l'idempotence par run ; rejeté.
- Stockage local hors HDFS : ne démontre pas HDFS ; rejeté pour le pipeline cible.

## Questions ouvertes

**Aucune décision ouverte D-04/D-13/D-02** (closes le 2026-12-29, D-04/D-13 confirmées définitivement le 2026-12-30, Mission 010). Politique RF documentée (`docs/15`), mesures des couches dérivées réalisées (Mission 009), format de quarantaine Parquet implémenté. Aucune condition académique ne conditionne ces décisions ; toute contrainte externe incompatible notifiée ferait l'objet d'une nouvelle décision documentée.
