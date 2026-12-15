# Quickstart — Core NYC Mobility Analytics

**Statut :** squelette de démarrage futur. Le pipeline n'est **pas encore implémenté** ; aucune commande ci-dessous n'a été exécutée en tant que pipeline. Ne pas inventer de commandes non testées.

## 1. État actuel vérifié (2026-12-15)

- Dépôt documentaire finalisé + Spec Kit CLI 1.1.0 initialisé (fichiers `.specify/`/`.opencode/` ignorés par Git).
- Faisabilité des données TLC 2022–2025 vérifiée sur métadonnées (48/48 fichiers, 167 858 646 lignes, 2,77 GB compressés) et 3 fichiers complets seulement ; profilage complet **non fait**.
- Aucun code de pipeline, aucune API, aucun dashboard, aucun modèle.
- **Docker retenu (D-02)** ; images locales inspectées : `tp-hadoop:3.5.0` (Hadoop 3.5.0 pseudo-distribué), `mongo:8.0`/`tp04-mongodb:8.0`, `python:3.14-slim`, `ubuntu:24.04`. **Aucune image Redis locale** au 2026-12-15 : Redis est obligatoire en démonstration et l'image officielle sera tirée dans Docker. **Aucun conteneur projet démarré/testé**.
- Données locales non versionnées dans `data/raw/yellow_taxi/` (48 fichiers mensuels complets 2022–2025, total 2 773 818 293 octets, aucun fichier `.part`) et `data/reference/taxi_zone_lookup.csv`. Ces fichiers locaux ne constituent pas une preuve de profilage complet.

## 2. Décisions à trancher avant de démarrer

1. D-01 : période finale (2022–2025 ou sous-période).
2. D-03 : architecture des jobs/mappers/reducers (analyse faite ; clarification du professeur et profilage requis, aucun nombre figé).
3. D-05/D-06 : seuils qualité, zones 264/265 et politique temporelle/DST.
4. D-13 : format d'échange Parquet → Hadoop Streaming (benchmark).
5. D-09 : framework API/dashboard ; D-10 : TTL/invalidation/tag d'image/benchmark Redis (Redis étant obligatoire en démonstration via Docker) ; D-11 : prévision.
6. D-04 : dimensionnement HDFS après inventaire des ressources Docker.

## 3. Prérequis futurs (à installer selon D-02)

- Docker (CLI/daemon déjà présents) + Docker Compose pour définir la stack ; réseau, volumes et healthchecks à écrire (`docs/12-docker-environment.md`).
- Python (version fixée par le projet) + `pyarrow`, driver MongoDB, client Redis, `pytest`.
- Image Redis officielle à tirer via Docker (absente localement au 2026-12-15) ; service obligatoire dans le compose de démonstration.
- Hadoop/HDFS + Hadoop Streaming fournis par `tp-hadoop:3.5.0` (jar Streaming présent).

## 4. Étapes futures (à implémenter)

1. **Phase 0 — Déploiement et profilage :** écrire le compose (incluant Redis), tirer l'image Redis officielle, démarrer réellement Hadoop/MongoDB/Redis, vérifier persistance/healthchecks avec sorties observées ; exécuter le profilage complet et produire `reports/data-profile-<date>.md` ; benchmarker le format d'échange.
2. **Phase 1 — Ingestion/qualité/conversion :** charger `raw/` et `reference/` dans HDFS ; harmoniser vers le schéma canonique ; appliquer qualité/quarantaine ; vérifier `raw_rows = valid_rows + rejected_rows` ; produire features et **conversion Parquet → échange texte**.
3. **Phase 2 — Hadoop MapReduce/Streaming :** exécuter les transformations retenues (Demande, Performance, OD) et la réduction selon l'architecture D-03 ; réconcilier les comptages.
4. **Phase 3 — MongoDB :** créer collections/index ; publier les agrégats par upsert idempotent versionné.
5. **Phase 4 — API + cache Redis (obligatoire en démonstration) :** lancer l'API et Redis, vérifier validation des filtres, fallback ; vérifier miss/hit, TTL, invalidation et mesurer les latences.
6. **Phase 5 — Prévision :** construire et examiner les séries, baseline naïve, split chronologique, modèle candidat après baseline, MAE/RMSE.
7. **Phase 6 — Dashboard :** lancer l'UI (framework D-09) et vérifier les 4 vues + avertissements.
8. **Phase 7 — Validation :** exécuter tests et checklist `docs/09-testing-and-validation-criteria.md`.

## 5. Vérifications de faisabilité déjà réalisées

Les mesures sont reproductibles à partir de :
- la page officielle TLC : https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page ;
- des URL `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_YYYY-MM.parquet` ;
- du lookup `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv` ;
- des preuves archivées : `reports/evidence/tlc_yellow_2022_2025_metadata.json` et `reports/evidence/sample_quality_3_months.json` ;
- de l'inventaire Docker local (voir `docs/12-docker-environment.md`).

> Les commandes exactes d'installation et d'exécution du pipeline seront ajoutées ici lors de l'implémentation, avec les versions réellement utilisées et leurs sorties observées. Ne pas inventer de commande non testée.
