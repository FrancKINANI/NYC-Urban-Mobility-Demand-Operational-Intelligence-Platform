# Quickstart — Core NYC Mobility Analytics

**Statut :** squelette de démarrage futur. Le pipeline n'est **pas encore implémenté** ; aucune commande ci-dessous n'a été exécutée en tant que pipeline.

## 1. État actuel vérifié (2026-12-15)

- Dépôt documentaire + Spec Kit CLI 1.1.0 initialisé.
- Faisabilité des données TLC 2022–2025 vérifiée (48/48 fichiers, 167 858 646 lignes, 2,77 GB compressés).
- Aucun code de pipeline, aucune API, aucun dashboard, aucun modèle.
- Hadoop/HDFS/mongosh/redis-cli absents du PATH de la machine inspectée ; Docker présent.

## 2. Décisions à trancher avant de démarrer

1. D-01 : période finale (2022–2025 ou sous-période).
2. D-02 : environnement d'exécution (cluster école ou Docker).
3. D-03 : orchestration 3 mappers + reducer validée avec le professeur.
4. D-05/D-06 : seuils qualité et politique temporelle.
5. D-09 : framework API/dashboard ; D-10 : TTL Redis ; D-11 : prévision.

## 3. Prérequis futurs (à installer selon D-02)

- Python (version fixée par le projet) + `pyarrow`, driver MongoDB, client Redis, `pytest`.
- Hadoop/HDFS + Hadoop Streaming (cluster ou conteneurs).
- MongoDB et Redis (sans exposition publique des ports).
- Spec Kit CLI déjà présent (`specify 1.1.0`).

## 4. Étapes futures (à implémenter)

1. **Phase 0 — Profilage :** exécuter le profilage complet de la période retenue et produire `reports/data-profile-<date>.md`.
2. **Phase 1 — Ingestion :** charger `raw/` et `reference/` dans HDFS ; harmoniser vers le schéma canonique ; appliquer qualité/quarantaine ; produire les features et l'échange Streaming.
3. **Phase 2 — Hadoop Streaming :** exécuter les mappers Demand/Performance/OD et la réduction selon le mode retenu ; réconcilier les comptages.
4. **Phase 3 — MongoDB :** créer collections/index ; publier les agrégats par upsert idempotent.
5. **Phase 4 — API + Redis :** lancer l'API, vérifier validation des filtres, cache miss/hit, TTL, fallback ; mesurer les latences.
6. **Phase 5 — Prévision :** construire les séries, baseline, modèle candidat, split chronologique, MAE/RMSE.
7. **Phase 6 — Dashboard :** lancer l'UI et vérifier les 4 vues + avertissements.
8. **Phase 7 — Validation :** exécuter tests et checklist `docs/09-testing-and-validation-criteria.md`.

## 5. Vérifications de faisabilité déjà réalisées

Les mesures sont reproductibles à partir de :
- la page officielle TLC : https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page ;
- des URL `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_YYYY-MM.parquet` ;
- du lookup `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv` ;
- des preuves archivées : `reports/evidence/tlc_yellow_2022_2025_metadata.json` et `reports/evidence/sample_quality_3_months.json`.

> Les commandes exactes d'installation et d'exécution du pipeline seront ajoutées ici lors de l'implémentation, avec les versions réellement utilisées. Ne pas inventer de commande non testée.
