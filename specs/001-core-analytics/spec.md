# Feature Specification: Core NYC Mobility Analytics (Demand-Performance)

**Feature Branch:** `001-core-analytics`

**Created:** 2026-12-15

**Status:** Draft révisé le 2026-12-28 — périmètre 2025 tranché (D-01), profilage 2025 exécuté, stack Docker de développement stabilisée et validée par 10 tests réels le 2026-12-25, étude et PoC de lecture Parquet Mission 002 réalisés (Option A Java native validée sur YARN/Hadoop 3.5.0 ; Option B mesurée sur 100 000 lignes ; recommandation soumise à validation humaine, sans décision D-03/D-13), architecture complète du pipeline Mission 003 formalisée (`docs/14-analytical-pipeline-architecture.md`, conception seule, recommandations soumises à validation), **Mission 004 : ingestion HDFS des 12 fichiers 2025 + lookup vérifiée (manifeste `SUCCEEDED`, idempotence, refus d'écrasement) et job pilote WordCount Java T019a compilé et exécuté sur YARN/HDFS (`SUCCEEDED`)**, **Mission 005 : socle B de préparation/qualité par lots sans règles de production (harmonisation variante C 25 colonnes, profilage, partition/réconciliation sur masques explicites, 18 tests unitaires, échantillon HDFS borné 100 000 lignes, 5 répertoires HDFS dérivés créés vides)** ; B de production et étapes C–F non implémentés ; décisions D-03/D-04/D-05/D-06/D-07/D-08/D-09/D-10/D-11/D-12/D-13/D-14/D-15 ouvertes

**Input:** Projet Big Data & NoSQL — exploiter NYC TLC Yellow Taxi **2025 uniquement** (12 fichiers, 48 722 602 lignes) pour analyser la demande observée et la performance des trajets, avec HDFS, Hadoop Streaming, MongoDB et Redis ; job pilote **WordCount Java** pour valider Java/YARN/HDFS.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Analyser la demande observée par zone et période (Priority: P1)

En tant qu'analyste mobilité, je veux ingérer les trajets Yellow Taxi, contrôler leur qualité et obtenir des volumes de pickups observés par zone et par heure afin d'identifier les zones et créneaux les plus actifs et leurs variations.

**Why this priority:** C'est le cœur du périmètre Demand-Performance et la base de la prévision. Sans agrégats de demande fiables, le reste n'a pas de valeur.

**Independent Test:** Sur un jeu de fixtures réduit, exécuter l'ingestion, la qualité et l'agrégation de demande ; vérifier que les comptages horaires par zone correspondent à un calcul manuel et que les lignes invalides sont en quarantaine avec motif.

**Acceptance Scenarios:**

1. **Given** un fichier TLC 2025 (variante C, 20 colonnes), **When** l'ingestion et l'harmonisation s'exécutent, **Then** les colonnes canoniques sont produites avec les types attendus et `airport_fee` normalisé (le mapping A/B reste défini pour l'extension différée 2022–2024).
2. **Given** un trajet valide avec `PULocationID=161` et pickup à `2025-01-01T08:15:00`, **When** le traitement de la demande observée (job/architecture retenus selon D-03) s'exécute, **Then** le compteur `(2025-01-01T08:00, 161)` est incrémenté de 1.
3. **Given** une ligne avec dropoff antérieur au pickup, **When** le contrôle qualité s'exécute, **Then** la ligne est mise en quarantaine avec le motif correspondant et n'entre dans aucun agrégat.
4. **Given** un run terminé, **When** je consulte les métadonnées, **Then** `run_id`, `dataset_version`, le nombre de lignes lues/valides/rejetées et la période des données sont disponibles.

---

### User Story 2 — Mesurer la performance opérationnelle des trajets (Priority: P1)

En tant qu'analyste mobilité, je veux calculer des durées, distances et vitesses estimées par zone et période, avec des flags d'anomalies, afin de repérer les zones/périodes atypiques sans confondre corrélation et cause.

**Why this priority:** Le second axe du périmètre Demand-Performance ; nécessaire pour interpréter les conditions de déplacement observées.

**Independent Test:** Sur un jeu de fixtures, exécuter le traitement de performance et la réduction ; vérifier `trip_count`, `sum_duration_min`, `mean_duration_min`, `sum_distance_mi`, `mean_distance_mi`, `speed_valid_count`, `sum_speed_mph`, `mean_speed_mph`, `flagged_count` contre un calcul de référence.

**Acceptance Scenarios:**

1. **Given** deux trajets valides dans la même zone/heure avec durées 10 et 20 min, **When** la réduction s'exécute, **Then** `trip_count=2`, `sum_duration_min=30`, `mean_duration_min=15`.
2. **Given** un trajet avec durée nulle, **When** la qualité s'exécute, **Then** il est traité selon la règle D-05 (quarantaine ou flag) et n'est pas utilisé pour calculer une vitesse.
3. **Given** un trajet avec vitesse > 100 mph, **When** la qualité s'exécute, **Then** un flag `EXTREME_SPEED` est posé selon le seuil retenu et le trajet reste traçable.
4. **Given** une période multi-heures, **When** l'API calcule une moyenne, **Then** elle utilise `sum / count` et non la moyenne des moyennes.

---

### User Story 3 — Explorer les flux OD et servir les analyses avec cache Redis (Priority: P2)

En tant qu'analyste ou responsable opérations, je veux consulter les flux origine-destination et des synthèses par période via une API/dashboard rapide, avec un cache Redis pour les requêtes répétées, afin d'explorer les données sans surcharger MongoDB.

**Why this priority:** Complète la lecture métier (flux OD) et démontre Redis, **exigé par le professeur pour la démonstration** et déployé via Docker. Redis reste un cache non critique pour la disponibilité du MVP (MongoDB est la source de vérité, fallback en cas de panne).

**Independent Test:** Sur des agrégats de fixtures publiés dans MongoDB, appeler deux fois le même endpoint avec les mêmes paramètres ; vérifier cache miss puis hit, TTL, clé distincte pour des paramètres différents et fallback si Redis est indisponible.

**Acceptance Scenarios:**

1. **Given** un couple origine-destination avec 3 trajets valides dans la même journée, **When** l'agrégation OD s'exécute, **Then** `od_flows` contient un document avec `trip_count=3`.
2. **Given** un endpoint analytique et des paramètres valides, **When** la première requête passe, **Then** la réponse provient de MongoDB avec `cached=false` et la clé Redis est remplie.
3. **Given** les mêmes paramètres dans le TTL, **When** la seconde requête passe, **Then** la réponse est servie par Redis avec `cached=true`.
4. **Given** Redis indisponible, **When** une requête arrive, **Then** l'API répond depuis MongoDB avec `cached=false` sans erreur 5xx.

---

### User Story 4 — Prévoir les pickups horaires observés par zone (Priority: P2)

En tant que responsable opérations, je veux visualiser une prévision du volume de pickups observés par zone et par heure, comparée à une baseline naïve, afin d'anticiper les périodes de forte activité observée.

**Why this priority:** Valeur ajoutée analytique, mais dépend d'agrégats de demande fiables et d'un historique suffisant ; ne doit pas précéder le pipeline de base.

**Independent Test:** Construire une série horaire par zone, évaluer la baseline et un modèle candidat sur un split chronologique, et vérifier MAE/RMSE sans leakage.

**Acceptance Scenarios:**

1. **Given** un historique horaire par zone, **When** le split est créé, **Then** toutes les dates d'entraînement précèdent les dates de validation, qui précèdent le test.
2. **Given** une baseline naïve et un modèle candidat, **When** l'évaluation s'exécute sur le même holdout, **Then** MAE et RMSE globales et par zone sont rapportées.
3. **Given** une prévision publiée, **When** je consulte `forecast_hourly_zone`, **Then** chaque document contient `target_hour`, `pickup_location_id`, `predicted_pickups`, `model_version`, `run_id` et `dataset_version`.
4. **Given** une zone à très faible volume, **When** les métriques sont calculées, **Then** le comportement (exclusion ou avertissement) est documenté et les métriques non définies (division par zéro) ne sont pas inventées.

---

### Edge Cases

- Fichier 2025 variante C (`Airport_fee`, `cbd_congestion_fee` présent) ; absence de `cbd_congestion_fee` et colonne `airport_fee` minuscule hors périmètre actif (2022–2024 différé).
- Fichier Parquet source non converti : Hadoop Streaming attend un flux texte, d'où l'étape explicite de conversion Parquet → format d'échange (FR-021) si Streaming est retenu ; l'étude Mission 002 (2026-12-25) a validé un PoC Java MapReduce natif lisant directement Parquet (sans échange texte), soumis à validation humaine (D-03/D-13).
- Ligne avec timestamp de pickup ou dropoff null / hors période cible (dates 2002/2008 observées).
- Durée nulle ou négative, distance nulle ou négative, vitesse extrême.
- LocationID absent du lookup ou égal à 264/265 (Unknown / Outside NYC).
- `passenger_count` null (nombreux cas observés).
- Groupe de clé vide ou sans trajets valides.
- Requête API avec dates inversées, plage trop large, zone inexistante, granularité invalide.
- Cache Redis indisponible ou clé expirée/TTL ; nouveau `dataset_version` publié.
- Prévision avec volumes nuls (MAPE indéfini) ou historique insuffisant.
- Données atypiques non supprimées silencieusement.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001:** Le système doit ingérer les fichiers TLC Yellow Taxi retenus (Parquet) et le Taxi Zone Lookup dans HDFS `raw/` / `reference/` sans modifier les originaux.
- **FR-002:** Le système doit harmoniser la variante C (2025) vers le schéma canonique documenté ; le mapping des variantes A/B reste défini pour l'extension différée 2022–2024.
- **FR-003:** Le système doit profiler les fichiers (lignes, nulls, bornes temporelles, zones, distributions) et produire un rapport versionné.
- **FR-004:** Le système doit appliquer des règles de qualité configurables, poser des flags non bloquants et écrire les lignes rejetées en quarantaine avec motif.
- **FR-005:** Le système doit journaliser pour chaque run : `run_id`, `dataset_version`, fichiers source, comptages lus/valides/flaggés/rejetés, paramètres et statut.
- **FR-006:** Le système doit calculer le volume de pickups observés par zone et heure (`demand_hourly_zone`).
- **FR-007:** Le système doit calculer les métriques de durée, distance et vitesse estimée par zone et heure (`performance_hourly_zone`) à partir de sommes et comptages.
- **FR-008:** Le système doit calculer les flux origine-destination par période (`od_flows`).
- **FR-009:** Le système doit exécuter les traitements distribués requis (demande observée par zone/heure, performance par zone/heure, flux OD) via Hadoop MapReduce/Streaming, selon une architecture de jobs et de transformations issue de l'analyse des clés, dépendances, volumes et contraintes (D-03), **sans nombre prédéfini de mappers, de jobs ou de reducers**.
- **FR-010:** Les transformations logiques et les sorties du/des reducer(s) doivent respecter des contrats de clé/valeur documentés et être déterministes (tolérance numérique documentée si nécessaire).
- **FR-011:** Le système doit publier les agrégats dans MongoDB de manière idempotente et versionnée (`run_id`, `dataset_version`).
- **FR-012:** Le système doit exposer une API validant et bornant les filtres (dates, zones, borough, granularité, pagination) et retournant une enveloppe avec métadonnées et avertissements.
- **FR-013:** Le système doit déployer Redis via Docker et implémenter un cache-aside versionné avec TTL configurable et fallback MongoDB. Redis est **obligatoire pour la démonstration exigée par le professeur** ; il n'est jamais source de vérité.
- **FR-014:** Le système doit mesurer hit/miss et latence cache vs MongoDB sur un workload répétable.
- **FR-015:** Le système doit construire une baseline naïve et évaluer un modèle candidat de prévision des pickups horaires par zone avec split chronologique et MAE/RMSE.
- **FR-016:** Le système doit publier les prévisions dans `forecast_hourly_zone` avec `model_version`.
- **FR-017:** Le dashboard doit proposer Overview, Demand, Performance, Forecast avec filtres et métadonnées de run/période.
- **FR-018:** L'API et le dashboard doivent afficher que les volumes représentent des courses enregistrées (demande observée), pas la demande non satisfaite.
- **FR-019:** Les seuils de qualité, la période et les choix d'infrastructure non tranchés doivent être configurables et documentés, sans valeurs cachées.
- **FR-020:** Le système doit conserver la traçabilité source → clean → agrégats → MongoDB (fichier source, ligne source, `run_id`, `dataset_version`, `schema_version`).
- **FR-021:** Le système doit convertir les enregistrements valides depuis Parquet vers un format d'échange texte compatible Hadoop Streaming (D-13), avec un comptage `exchange_rows` réconcilié et des tests de contrat ; les mappers ne lisent pas directement les fichiers Parquet. *(Si Hadoop Streaming est retenu ; l'étude Mission 002 du 2026-12-25 a validé un PoC Java MapReduce natif `ParquetInputFormat` sans échange texte, recommandé si les jobs passent en Java — alternative soumise à validation humaine, D-03/D-13 non tranchées.)*
- **FR-022:** Le système doit distinguer explicitement enregistrement brut, harmonisé, valide, rejeté/en quarantaine et feature calculée, et documenter les conditions de vérification de `raw_rows = valid_rows + rejected_rows`.
- **FR-023:** Le système doit fournir un job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, classe `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) exécuté sur un corpus texte HDFS pour valider Java/YARN/HDFS ; il reste distinct des agrégats Hadoop Streaming et ne produit aucune donnée analytique publiée.

### Non-Functional Requirements

- **NFR-001:** Pipeline rejouable et idempotent pour un même `run_id`/`dataset_version`.
- **NFR-002:** Aucun secret dans le contrôle de version ; MongoDB/Redis non exposés publiquement.
- **NFR-003:** Les agrégats doivent être réconciliés avec un calcul de référence sur échantillon.
- **NFR-004:** Redis est obligatoire pour la démonstration, mais une panne Redis ne doit pas rendre les données indisponibles (fallback MongoDB) : Redis n'est pas une dépendance de disponibilité du cœur applicatif.
- **NFR-005:** Les filtres API doivent être validés et bornés ; pas d'injection directe dans les requêtes.
- **NFR-006:** Les traitements doivent rester dans les ressources disponibles du cluster/environnement retenu ; les limites sont documentées.
- **NFR-007:** Les formats d'échange et sorties doivent être déterministes (ordre, format numérique).
- **NFR-008:** La documentation doit distinguer faits vérifiés, hypothèses et décisions ouvertes ; aucun outil ou environnement n'est présenté comme opérationnel sans test réel.
- **NFR-009:** L'architecture doit rester cohérente entre README, ADR, specs, contrats, diagrammes et registre des décisions ; Redis est un composant obligatoire de la démonstration (déployé via Docker, cache-aside mesuré), sans être requis pour la disponibilité des données.

### Key Entities

- **Trip record canonique** : trajet harmonisé avec champs techniques, features et flags qualité.
- **Run** : exécution identifiée par `run_id`, liée à un `dataset_version` et à des métriques.
- **Aggregate Demand / Performance / OD** : agrégats clé/valeur produits par Hadoop Streaming puis publiés dans MongoDB.
- **Job pilote WordCount Java** : validation technique Java/YARN/HDFS, hors agrégats analytiques.
- **Zone** : référentiel TLC `LocationID`, `Borough`, `Zone`, `service_zone`.
- **Forecast** : prévision par zone × heure avec `model_version`.
- **Cache entry** : réponse API sérialisée avec métadonnées et TTL.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001:** Les **12 fichiers 2025** sont profilés ; le rapport inclut lignes, nulls, bornes et variante de schéma (C).
- **SC-002:** `raw_rows = valid_rows + rejected_rows` est vérifié pour chaque run lorsque les conditions documentées sont réunies (même périmètre, classification unique de chaque ligne, politique explicite hors période, comptage de toute erreur de lecture).
- **SC-003:** 100 % des lignes rejetées en quarantaine portent un motif et une référence source.
- **SC-004:** Les agrégats Demand, Performance et OD sur fixtures correspondent exactement au calcul de référence.
- **SC-005:** La ré-exécution d'une publication MongoDB ne crée aucun doublon.
- **SC-006:** Redis étant déployé dans Docker, deux appels API identiques dans le TTL démontrent un miss puis un hit Redis, avec latences mesurées (critère obligatoire de démonstration).
- **SC-007:** La prévision est comparée à la baseline sur un holdout chronologique avec MAE/RMSE globales et par zone.
- **SC-008:** Le dashboard expose les 4 vues, les filtres, la période des données et l'avertissement « demande observée ».
- **SC-009:** Les transformations logiques retenues et la réduction ont des tests automatisés, des contrats respectés et une architecture de jobs décrite sans ambiguïté (sans nombre de mappers/reducers présupposé).
- **SC-010:** Toute décision ouverte restante est listée avec impact et échéance ; aucune affirmation d'outil non exécuté.
- **SC-011:** Le job pilote WordCount Java est compilé et exécuté via `hadoop jar` sur YARN/HDFS avec sortie observée journalisée, sans être confondu avec les agrégats analytiques.

## Assumptions & Dependencies

- Les **12 fichiers TLC 2025** sont disponibles (vérifiés le 2026-12-15) et profilés (2026-12-22) ; **D-01 est tranchée : 2025 uniquement**, 2022–2024 différé.
- L'environnement retenu est **Docker** (D-02) avec la convention projet `nyc-mobility-*` ; la stack de développement a été construite le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`) : `nyc-mobility-hadoop` (HDFS/YARN), `nyc-mobility-mongodb` et `nyc-mobility-redis` (cache volatile) sains, persistance HDFS/MongoDB vérifiée, Redis volatile attendu ; les 12 fichiers 2025 + lookup sont chargés et vérifiés dans HDFS et le job pilote WordCount Java est compilé et exécuté sur YARN/HDFS le 2026-12-25 (Mission 004, `reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`).
- La contrainte éventuelle du professeur sur les jobs/mappers/reducers sera clarifiée (D-03) sans être inventée.
- **Redis est obligatoire** pour la démonstration (exigence du professeur) et déployé via Docker (`redis:8.8`, conteneur `nyc-mobility-redis`, **cache volatile sans persistance AOF/RDB**, vérifié les 2026-12-23 et 2026-12-25 : `PONG`, `SET`/`GET`/expiration). Son fallback applicatif, son TTL, sa politique d'invalidation et le benchmark restent à implémenter/tester (D-10) ; il n'est pas requis pour la disponibilité du cœur applicatif.
- Les timestamps TLC sont traités comme heure locale NYC sous réserve de confirmation (D-06).
- Les sources Parquet nécessitent une conversion explicite vers un format d'échange texte pour Hadoop Streaming (D-13) ; l'alternative Java MapReduce natif (Option A) est validée par le PoC Mission 002 (2026-12-25) et recommandée si les jobs passent en Java, sans décision tranchée.
- Le périmètre de travail actif est **2025 uniquement** (12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C).

## Out of Scope

- Demande non satisfaite, disponibilité des taxis, optimisation de flotte.
- Streaming temps réel Kafka, trafic routier temps réel, GPS continu.
- Multi-villes, autres types de taxi (sauf extension validée).
- Détection de fraude, tarification dynamique, application mobile.

## Open Questions

Voir `docs/10-open-decisions-and-risks.md` : D-01 à D-16, notamment D-01 tranchée (2025 uniquement, 2022–2024 différé), D-02 Docker retenue, D-03 architecture des jobs, D-04 dimensionnement HDFS, D-05 seuils qualité, D-06 fuseau/DST, D-07 médiane/grain, D-08 index, D-09 framework API/UI, D-10 TTL/invalidation/benchmark Redis (Redis étant obligatoire en démonstration via Docker), D-11 modèle/horizon, D-12 référence, D-13 format d'échange, D-14 `trip_id`/déduplication, D-15 accès, D-16 extension 2026/autres taxis (hors périmètre).
