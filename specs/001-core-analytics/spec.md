# Feature Specification: Core NYC Mobility Analytics (Demand-Performance)

**Feature Branch:** `001-core-analytics`

**Created:** 2026-12-15

**Status:** Spécification alignée le 2026-12-30 (Mission 010) — **décisions D-01 à D-16 closes définitivement** sur critères techniques (`docs/10-open-decisions-and-risks.md`) ; aucune condition académique externe ne conditionne ces décisions. **Implémenté et exécuté en Mission 009 (2026-12-29, Lab B)** : étape A ingestion HDFS 2025, étape B de production (règles D-05/D-06/D-14, 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés), étape C Java MapReduce natif Parquet (Job A Demande+Performance, Job B OD), étape D validation/publication MongoDB (1 430 167 demand, 1 430 167 performance, 4 349 888 od_flows, 265 zones, 8 `explain` IXSCAN). **Implémenté/testé en Missions 011–012 (2026-12-30/31)** : API FastAPI lecture seule (7 endpoints GET, D-12, erreurs, `explain` revalidé sur 9 requêtes API réelles), cache-aside Redis D-10 (TTL 300 s, clés `dataset_version`+`run_id`, fallback MongoDB, entrée corrompue récupérée, 21 tests unitaires + 6 intégrations Redis réelles isolées, benchmark réel `reports/evidence/mission012-redis-benchmark.json`). **Implémenté/testé en Missions 013–014 (2026-12-31)** : dashboard React/TypeScript/Recharts 5 vues (D-09) et prévision D-11 (séries, baselines, modèle `seasonal_blend_v1`, évaluation sans fuite, publication `forecast_hourly_zone` 6 288 docs, endpoint `/api/v1/analytics/forecast`, vue Forecast) ; rapport `docs/reviews/mission014-forecasting-report.md`. **Restent** : tests E2E complets en CI, charge concurrente et orchestration YARN/WebHDFS (JUnit 37, intégrations HDFS 5, MongoDB/API 11, Redis 6 et forecast 3 faits). Faits antérieurs conservés : périmètre Yellow Taxi 2025 (D-01/D-16), profilage 2025, stack Docker de développement validée (Mission 001), PoC lecture Parquet Option A et mesures Option B (Mission 002), architecture A–F Mission 003, ingestion HDFS 2025 + WordCount Java (Mission 004), socle B par lots (Mission 005), Lab B permanent (Mission 008-B). **Décisions structurantes** : D-03/D-13 Option A Java MapReduce natif Parquet (Job A clé `(hour_start, pickup_location_id)`, Job B OD clé `(period_grain, period_start, origin, destination)`, pas de conversion texte de production, dimensionnement mesuré 12 maps / 2 reduces par job) ; D-04 deux configurations explicites ; D-05/D-06/D-14 rejet minimal/flags, `America/New_York` avec fall-back fusionné, provenance `source_file + source_row_number` + hash candidat doublon ; D-07 grains heure×zone/jour×OD et `median_duration_min=null` ; D-08 six collections, index ciblés validés par `explain("executionStats")` (dont `forecast_hourly_zone` publiée en Mission 014) ; D-09 FastAPI + React/TypeScript + Recharts (Streamlit exclu) ; D-10 cache-aside Redis TTL initial 300 s, clé `run_id` actif, fallback MongoDB ; D-11 prévision 24 h, baselines naïve t-24 h et saisonnière t-168 h ; D-12 variation période précédente, référence nulle → `null`, référence < 20 pickups → pourcentage masqué ; D-15 MVP local sans auth sur `127.0.0.1`. Décision ≠ fonctionnalité : étapes A–F, API FastAPI, cache Redis, prévision et dashboard sont implémentés/testés ; restent E2E complets en CI, charge et orchestration YARN/WebHDFS ; migration Kiri à venir.

**Input:** Projet Big Data & NoSQL — exploiter NYC TLC Yellow Taxi **2025 uniquement** (12 fichiers, 48 722 602 lignes) pour analyser la demande observée et la performance des trajets, avec HDFS, Hadoop MapReduce Java natif Parquet, MongoDB et Redis ; job pilote **WordCount Java** pour valider Java/YARN/HDFS.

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
- **D-13** : les jobs Java lisent directement les Parquet valides (`ParquetInputFormat`), sans conversion texte de production ; la conversion Parquet → échange (FR-021) n'est qu'un repli historique documenté, non retenu et non requis.
- Ligne avec timestamp de pickup ou dropoff null / hors période cible (dates 2002/2008 observées).
- Durée nulle ou négative, distance nulle ou négative, vitesse extrême.
- LocationID absent du lookup ou égal à 264/265 (Unknown / Outside NYC).
- `passenger_count` null (nombreux cas observés).
- Groupe de clé vide ou sans trajets valides.
- Requête API avec dates inversées, plage trop large, zone inexistante, granularité invalide.
- Cache Redis indisponible ou clé expirée/TTL (300 s initial, D-10) ; nouveau `dataset_version` ou nouveau `run_id` actif publié ; fallback MongoDB.
- Prévision avec volumes nuls (MAPE indéfini) ou historique insuffisant.
- Données atypiques non supprimées silencieusement.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001:** Le système doit ingérer les fichiers TLC Yellow Taxi retenus (Parquet) et le Taxi Zone Lookup dans HDFS `raw/` / `reference/` sans modifier les originaux.
- **FR-002:** Le système doit harmoniser la variante C (2025) vers le schéma canonique documenté ; le mapping des variantes A/B reste défini pour l'extension différée 2022–2024.
- **FR-003:** Le système doit profiler les fichiers (lignes, nulls, bornes temporelles, zones, distributions) et produire un rapport versionné.
- **FR-004:** Le système doit appliquer les règles de qualité D-05 (rejet minimal : timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période ; flags conservés : durées très longues, distances/vitesses extrêmes, montants négatifs, valeurs nulles, zones inconnues ; sous-ensembles valides par métrique ; seuils configurables justifiés par profilage) et écrire les lignes rejetées en quarantaine avec motif.
- **FR-005:** Le système doit journaliser pour chaque run : `run_id`, `dataset_version`, fichiers source, comptages lus/valides/flaggés/rejetés, paramètres et statut ; provenance `source_file + source_row_number` (D-14).
- **FR-006:** Le système doit calculer le volume de pickups observés par zone et heure (`demand_hourly_zone`).
- **FR-007:** Le système doit calculer les métriques de durée, distance et vitesse estimée par zone et heure (`performance_hourly_zone`) à partir de sommes et comptages.
- **FR-008:** Le système doit calculer les flux origine-destination au grain jour × origine × destination (`od_flows`, D-07).
- **FR-009:** Le système doit exécuter les traitements distribués requis (Demande+Performance heure × zone de pickup, OD jour × origine × destination) via **Java MapReduce natif lisant directement Parquet** (D-03/D-13 : Job A Demande+Performance clé `(hour_start, pickup_location_id)`, Job B OD clé `(period_grain, period_start, origin, destination)`), **sans nombre prédéfini de mappers, de jobs ou de reducers** (dimensionnement mesuré : 12 maps / 2 reduces par job en Mission 009).
- **FR-010:** Les transformations logiques et les sorties du/des reducer(s) doivent respecter des contrats de clé/valeur documentés et être déterministes (tolérance numérique documentée si nécessaire).
- **FR-011:** Le système doit publier les agrégats dans MongoDB de manière idempotente et versionnée (`run_id`, `dataset_version`).
- **FR-012:** Le système doit exposer une API validant et bornant les filtres (dates, zones, borough, granularité, pagination) et retournant une enveloppe avec métadonnées et avertissements.
- **FR-013:** Le système doit déployer Redis via Docker et implémenter un cache-aside **D-10** : clés `dataset_version` + `run_id` actif + endpoint + paramètres normalisés, **TTL initial 300 s** configurable, MongoDB source de vérité, **fallback MongoDB**. Redis est **obligatoire pour la démonstration exigée par le professeur**, dérivé/volatil/non critique, jamais source de vérité.
- **FR-014:** Le système doit mesurer hit/miss et latence cache vs MongoDB sur un workload répétable avec l'API et des requêtes réelles (D-10 ; **réalisé en Mission 012** : `reports/evidence/mission012-redis-benchmark.json`).
- **FR-015:** Le système doit construire les séries horaires par zone, inspecter trous/saisonnalités, comparer les **baselines naïve (même heure jour précédent, t-24 h) et saisonnière (même heure semaine précédente, t-168 h)** pour une **prévision horaire par zone à 24 h** (D-11), avec évaluation chronologique sans fuite et MAE/RMSE ; un modèle plus complexe seulement s'il est justifié.
- **FR-016:** Le système doit publier les prévisions dans `forecast_hourly_zone` avec `model_version`.
- **FR-017:** Le dashboard **React/TypeScript + Recharts (D-09, Streamlit exclu)** doit proposer Overview, Demand, Performance, Forecast avec filtres et métadonnées de run/période ; l'API est **FastAPI** ; sécurité locale D-15 (`127.0.0.1`, sans auth, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin).
- **FR-018:** L'API et le dashboard doivent afficher que les volumes représentent des courses enregistrées (demande observée), pas la demande non satisfaite.
- **FR-019:** Les seuils de qualité (D-05), la politique temporelle (D-06) et les paramètres restants (bornes API, RF) doivent être configurables et documentés, sans valeurs cachées ni seuils inventés.
- **FR-020:** Le système doit conserver la traçabilité source → clean → agrégats → MongoDB (fichier source, ligne source, `run_id`, `dataset_version`, `schema_version` ; D-14 : `source_file + source_row_number`, hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier).
- **FR-021:** **D-13** : les jobs Java lisent **directement les Parquet valides** de `clean/` via `ParquetInputFormat` ; aucune conversion systématique des 48,7 M lignes en TSV/CSV/JSONL ; sorties analytiques structurées/documentées compatibles validation/publication Python (JSONL possible pour agrégats intermédiaires si contrats existants). La conversion `exchange_rows` n'est requise que pour le repli historique Streaming, non retenu.
- **FR-022:** Le système doit distinguer explicitement enregistrement brut, harmonisé, valide, rejeté/en quarantaine et feature calculée, et documenter les conditions de vérification de `raw_rows = valid_rows + rejected_rows`.
- **FR-023:** Le système doit fournir un job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, classe `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) exécuté sur un corpus texte HDFS pour valider Java/YARN/HDFS ; il reste distinct des agrégats Java MapReduce et ne produit aucune donnée analytique publiée.
- **FR-024:** Le système doit appliquer la règle de variation **D-12** : période précédente de même durée ; référence nulle → variation `null` ; volume de référence < 20 pickups → pourcentage masqué, valeurs absolues conservées (seuil 20 = règle initiale d'affichage).

### Non-Functional Requirements

- **NFR-001:** Pipeline rejouable et idempotent pour un même `run_id`/`dataset_version`.
- **NFR-002:** Aucun secret dans le contrôle de version ; MongoDB/Redis non exposés publiquement.
- **NFR-003:** Les agrégats doivent être réconciliés avec un calcul de référence sur échantillon.
- **NFR-004:** Redis est obligatoire pour la démonstration, mais une panne Redis ne doit pas rendre les données indisponibles (fallback MongoDB) : Redis n'est pas une dépendance de disponibilité du cœur applicatif.
- **NFR-005:** Les filtres API doivent être validés et bornés ; pas d'injection directe dans les requêtes.
- **NFR-006:** Les traitements doivent rester dans les ressources disponibles du cluster/environnement retenu ; les limites sont documentées.
- **NFR-007:** Les formats d'échange et sorties doivent être déterministes (ordre, format numérique).
- **NFR-008:** La documentation doit distinguer faits vérifiés, hypothèses, décisions closes et conditions résiduelles ; aucun outil ou environnement n'est présenté comme opérationnel sans test réel ; décision approuvée ≠ fonctionnalité implémentée.
- **NFR-009:** L'architecture doit rester cohérente entre README, ADR, specs, contrats, diagrammes et registre des décisions ; Redis est un composant obligatoire de la démonstration (déployé via Docker, cache-aside mesuré), sans être requis pour la disponibilité des données.

### Key Entities

- **Trip record canonique** : trajet harmonisé avec champs techniques, features et flags qualité.
- **Run** : exécution identifiée par `run_id`, liée à un `dataset_version` et à des métriques.
- **Aggregate Demand / Performance / OD** : agrégats produits par les jobs Java MapReduce natifs Parquet (Job A Demande+Performance, Job B OD) puis publiés dans MongoDB.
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
- **SC-008:** Le dashboard expose les 5 vues (Overview, Demand Intelligence, Operational Performance, OD Flows, Forecast), les filtres, la période des données et l'avertissement « demande observée » ; la vue Forecast affiche la mention obligatoire 2025 ≠ 2026.
- **SC-009:** Les transformations logiques retenues et la réduction ont des tests automatisés, des contrats respectés et une architecture de jobs décrite sans ambiguïté (sans nombre de mappers/reducers présupposé).
- **SC-010:** Toute condition résiduelle d'implémentation/mesure est listée avec impact et échéance ; aucune affirmation d'outil non exécuté ; aucune décision n'est présentée comme implémentée.
- **SC-011:** Le job pilote WordCount Java est compilé et exécuté via `hadoop jar` sur YARN/HDFS avec sortie observée journalisée, sans être confondu avec les agrégats analytiques.

## Assumptions & Dependencies

- Les **12 fichiers TLC 2025** sont disponibles (vérifiés le 2026-12-15) et profilés (2026-12-22) ; **D-01 est tranchée : 2025 uniquement**, 2022–2024 différé.
- L'environnement retenu est **Docker** (D-02) avec la convention projet `nyc-mobility-*` ; la stack de développement a été construite le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`) : `nyc-mobility-hadoop` (HDFS/YARN), `nyc-mobility-mongodb` et `nyc-mobility-redis` (cache volatile) sains, persistance HDFS/MongoDB vérifiée, Redis volatile attendu ; les 12 fichiers 2025 + lookup sont chargés et vérifiés dans HDFS et le job pilote WordCount Java est compilé et exécuté sur YARN/HDFS le 2026-12-25 (Mission 004, `reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`).
- **Clôture technique D-03/D-13 (Mission 010, 2026-12-30)** : décisions closes définitivement sur critères techniques et exécution réelle Mission 009 ; aucune validation externe requise, T008 close. Toute contrainte externe incompatible notifiée ferait l'objet d'une nouvelle décision documentée.
- **Redis est obligatoire** pour la démonstration (exigence du professeur) et déployé via Docker (`redis:8.8`, conteneur `nyc-mobility-redis`, **cache volatile sans persistance AOF/RDB**, vérifié les 2026-12-23 et 2026-12-25 : `PONG`, `SET`/`GET`/expiration). **D-10** : cache-aside, TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB ; **implémentation, tests Redis réels et benchmark avec l'API réelle réalisés en Mission 012** (`src/cache/`, `reports/evidence/mission012-redis-benchmark.json`).
- **D-06** : fuseau métier `America/New_York` ; timestamps naïfs conservés ; buckets horaires en heure locale ; les deux occurrences de l'heure répétée d'hiver sont fusionnées dans le même bucket mural ; limite documentée, aucune reconstruction d'instant UTC exact.
- **D-03/D-13** : Option A Java MapReduce natif lisant directement Parquet retenue et exécutée (pas de conversion texte de production) ; **D-04** : configuration métier/dev (blocksize 128 MiB, RF selon environnement) distincte du profil B expérimental du Lab B (1 MiB par surcharge explicite, RF=2, corpus synthétique) ; block size ≠ splits ≠ reducers.
- Le périmètre de travail actif est **Yellow Taxi 2025 uniquement** (12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C ; D-01/D-16) ; 2022–2024, 2026 et autres types de taxi hors MVP.

## Out of Scope

- Demande non satisfaite, disponibilité des taxis, optimisation de flotte.
- Streaming temps réel Kafka, trafic routier temps réel, GPS continu.
- Multi-villes, autres types de taxi (sauf extension validée).
- Détection de fraude, tarification dynamique, application mobile.

## Conditions résiduelles (décisions closes, Mission 010)

Voir `docs/10-open-decisions-and-risks.md` : **D-01 à D-16 sont closes définitivement** et **T008 est close** (clôture technique, sans validation externe). Réalisé en Mission 009 : règles D-05/D-06/D-14 implémentées/testées/exécutées (T026–T028), politique RF et mesures D-04, index créés et 8 `explain("executionStats")` en `IXSCAN` (D-08, revalidation sur requêtes API réelles à faire), publication MongoDB idempotente. Conditions résiduelles d'implémentation : dashboard React/TypeScript/Recharts (D-09), prévision et baselines t-24 h/t-168 h (D-11), tests dashboard/e2e, charge concurrente et orchestration (T029/T035/T040/T043 partielles) ; API FastAPI, règle D-12 côté API, cache Redis/fallback/benchmark réel, tests JUnit Java, intégrations HDFS, MongoDB/API et Redis réels faits (Missions 011–012). Aucune de ces conditions ne rouvre une décision.
