# Project Charter — NYC Urban Mobility Demand & Operational Intelligence

## 1. Identification

- **Nom :** NYC Urban Mobility Demand & Operational Intelligence Platform
- **Cours :** Big Data et Bases de Données NoSQL
- **Domaine :** transport et mobilité urbaine
- **Ville :** New York City
- **Source primaire :** NYC Taxi & Limousine Commission (TLC), Yellow Taxi Trip Records
- **Source officielle :** https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- **Statut :** cadrage, conception et pipeline analytique de production — infrastructure Docker (Mission 001), ingération HDFS 2025 et WordCount (Mission 004), socle B (Mission 005), Lab B permanent double profil HDFS (Mission 008-B), puis **préparation B de production, jobs Java MapReduce natifs Parquet Job A/Job B, validation/réconciliation et première publication MongoDB (Mission 009, 2026-12-29)** exécutés sur les 48 722 602 lignes 2025 (48 720 153 valides, 2 449 rejetés ; 1 430 167 clés heure×zone ; 4 349 888 clés OD ; base `nyc_mobility`) ; **décisions D-01 à D-16 closes définitivement (Mission 010, 2026-12-30), sans condition académique externe** ; audit global sécurité/code/dépendances/CI/docs réalisé (`docs/reviews/mission010-global-audit-report.md`) ; **API FastAPI lecture seule (Mission 011, 2026-12-30)** et **cache-aside Redis D-10 avec fallback et benchmark réel (Mission 012, 2026-12-31)** implémentés et testés ; 9 `explain("executionStats")` IXSCAN revalidés sur requêtes API réelles (`reports/evidence/mission011_mongodb_explain.json`) ; **dashboard React/TypeScript/Recharts 5 vues (Mission 013) et prévision horaire 24 h par zone D-11 avec publication `forecast_hourly_zone` (6 288 documents rétrospectifs 2025), endpoint `forecast` et vue Forecast (Mission 014, 2026-12-31)** implémentés et testés ; rapport `docs/reviews/mission014-forecasting-report.md` ; restent hors périmètre les tests E2E complets en CI, la charge concurrente et l'orchestration YARN/WebHDFS ; migration Kiri (URL publique de démo) à venir (`docs/17-migration-kiri-demonstration-publique.md`)

## 2. Contexte

Les trajets de taxis jaunes enregistrés forment un historique volumineux avec des informations temporelles, géographiques et opérationnelles. L'exploitation de ces données permet d'étudier les variations de l'activité observée et les caractéristiques des déplacements.

Le défi n'est pas uniquement de stocker les fichiers : il faut construire un pipeline reproductible qui contrôle la qualité, harmonise les schémas, transforme les données, calcule des agrégats distribués, conserve des résultats interrogeables et sert les analyses avec des temps de réponse raisonnables.

## 3. Problématique

Comment exploiter les données historiques des trajets Yellow Taxi de New York pour comprendre les dynamiques spatio-temporelles de la **demande observée**, identifier les variations de performance des trajets et anticiper le volume de départs par zone et par heure, tout en restant honnête sur ce que ces données ne mesurent pas ?

## 4. Objectif général

Concevoir une plateforme Big Data qui transforme les enregistrements bruts de trajets en indicateurs fiables, agrégats analytiques et prévisions destinés à soutenir la compréhension et la planification opérationnelle.

## 5. Objectifs spécifiques

1. Mesurer les volumes de trajets par heure, jour, mois, zone de départ et zone d'arrivée.
2. Identifier les profils temporels et géographiques récurrents.
3. Mesurer les durées, distances et vitesses estimées des trajets.
4. Détecter et documenter les enregistrements invalides ou atypiques.
5. Construire une prévision de référence du nombre de départs par zone et par heure.
6. Exposer les résultats dans un dashboard interactif.
7. Démontrer le rôle de HDFS, Hadoop MapReduce Java natif (lecture directe Parquet, D-03/D-13), MongoDB et Redis (dont un job pilote **WordCount Java** validant Java/YARN/HDFS).

## 6. Décisions métier soutenues

- Repérer les zones et périodes présentant des volumes de départs historiquement élevés.
- Repérer les périodes dont le volume observé ou prévu augmente par rapport à une référence.
- Identifier les zones/périodes dont les durées de trajet sont atypiques.
- Comparer les flux origine-destination les plus fréquents.
- Orienter une investigation opérationnelle ou une planification de capacité.

La plateforme ne déplace pas de véhicules et ne calcule pas l'allocation optimale d'une flotte : les données initiales ne décrivent ni la disponibilité des véhicules ni la demande non satisfaite.

## 7. Périmètre fonctionnel

### Inclus (MVP — Demand-Performance)

- Yellow Taxi uniquement ; ville de New York.
- Périmètre de travail acté (D-01, 2026-12-22 ; confirmé D-16, 2026-12-29) : **Yellow Taxi 2025 uniquement** — 12 fichiers mensuels `yellow_tripdata_2025-01` → `2025-12`, **48 722 602 lignes**, **829 973 299 octets compressés (0,83 GB)**, variante de schéma **C** unique. **2022–2024 (36 fichiers), 2026 et les autres types de taxi sont hors MVP**, non rouverts sans justification explicite.
- Ingestion des fichiers TLC en Parquet.
- Profilage, nettoyage, validation et enrichissement par Taxi Zone Lookup.
- Features temporelles et de trajet.
- Traitements Hadoop **Java MapReduce natif lisant directement Parquet** (D-03/D-13, Option A retenue le 2026-12-29, PoC Mission 002 validé sur YARN/Hadoop 3.5.0) : **Job A Demande+Performance** clé `(hour_start, pickup_location_id)` et **Job B OD** clé `(period_grain, period_start, origin, destination)` ; dimensionnement mesuré (12 maps / 2 reduces par job en Mission 009 ; block size ≠ splits ≠ reducers) ; aucune conversion texte de production des 48,7 M lignes. **D-03/D-13 closes définitivement (Mission 010)** sur critères techniques. **D-04** : deux configurations explicites (métier/dev blocksize 128 MiB + RF selon environnement ; labo B 1 MiB/RF=2 petit corpus synthétique).
- Job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, classe `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) pour valider Java/YARN/HDFS ; **implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (Mission 004, T019a)**, sans rôle analytique, distinct des jobs Java analytiques.
- Qualité et temporalité (D-05/D-06/D-14) : rejet minimal (timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période), anomalies suspectes conservées avec flags et sous-ensembles valides par métrique, seuils configurables justifiés par profilage ; fuseau métier `America/New_York`, timestamps naïfs conservés, buckets horaires locaux, deux occurrences fall-back fusionnées dans le même bucket mural ; provenance `source_file + source_row_number`, hash = détection de candidats doublons seulement, ingestion/publication idempotentes.
- Agrégats (D-07/D-08) : Demande et Performance heure × zone de pickup ; OD jour × origine × destination ; publication des sommes et comptages (moyennes = sommes/comptages, jamais moyenne de moyennes ; `median_duration_min = null` dans le MVP) dans les six collections `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`.
- Exposition (D-09/D-10/D-12/D-15) : API **FastAPI**, dashboard **React/TypeScript + Recharts** (Streamlit exclu), cache-aside Redis (TTL initial 300 s, clés versionnées avec `run_id` actif, MongoDB source de vérité, fallback MongoDB), variation par rapport à la période précédente de même durée (référence nulle → `null`, volume de référence < 20 pickups → pourcentage masqué), MVP local sans auth sur `127.0.0.1` (MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs/admin).
- Persistance des agrégats dans MongoDB.
- Cache Redis de requêtes analytiques répétées.
- Dashboard : Overview, Demand, Performance, Forecast.
- Évaluation du modèle avec séparation temporelle.

### Hors périmètre initial

- Demande non satisfaite / personnes n'ayant pas trouvé de taxi.
- Position et disponibilité des taxis inoccupés.
- Données de trafic routier temps réel.
- GPS continu des véhicules.
- Optimisation mathématique de la flotte.
- Comparaison multi-villes ou multi-types de taxi (Green, FHV, HVFHV).
- Détection de fraude, tarification dynamique, application mobile.
- Streaming temps réel Kafka (sauf extension validée).

## 8. Utilisateurs cibles

- **Analyste mobilité / data analyst :** explore les tendances et compare les zones.
- **Responsable opérations :** consulte les périodes et zones prioritaires.
- **Enseignant / jury :** évalue l'architecture distribuée, la qualité des traitements et la démonstration.

## 9. Critères de succès

- Les données brutes et traitées sont traçables (`run_id`, `dataset_version`, fichiers source).
- Les règles de qualité sont explicites, mesurées et les rejets conservés avec motif (D-05) ; la provenance `source_file + source_row_number` est conservée (D-14).
- Les traitements sont reproductibles et idempotents autant que possible.
- Les traitements Hadoop retenus (Java MapReduce natif Parquet, Job A/B, D-03/D-13) ont des responsabilités documentées, des contrats d'entrée/sortie testés et une architecture justifiée, sans nombre prédéfini de mappers/reducers.
- Les agrégats sont réconciliés avec des calculs de référence sur échantillon.
- Les requêtes MongoDB répondent aux besoins du dashboard.
- Redis est déployé via Docker et démontré comme exigé par le professeur (cache-aside, TTL initial 300 s, clé avec `run_id` actif, hit/miss, invalidation, fallback MongoDB, latences mesurées avec l'API réelle), dérivé/volatil/non critique et jamais source de vérité.
- Les prévisions horaires par zone à 24 h (D-11) sont comparées aux baselines naïve (même heure jour précédent, t-24 h) et saisonnière (même heure semaine précédente, t-168 h) sur une évaluation chronologique sans fuite (MAE/RMSE) ; un modèle plus complexe n'est retenu que s'il est justifié.
- Le dashboard présente des indicateurs définis, la période des données et la version du run.
- Les limites et hypothèses sont présentées honnêtement.

## 10. Hypothèses et risques

- Les fichiers TLC peuvent contenir des erreurs, valeurs manquantes et timestamps hors période. Sur 2025 seul, une seule variante de schéma (C, 20 colonnes) est présente ; les variantes A/B relevées sur 2022–2024 (différé) restent documentées pour une extension future (voir `03-data-feasibility-report.md`).
- Les données de trajets ne représentent que les trajets enregistrés et ne mesurent pas la demande non satisfaite.
- Les performances locales d'un pseudo-cluster ne démontrent pas à elles seules un passage à l'échelle en production.
- L'environnement Docker est retenu (D-02 tranchée) et la **stack de développement a été construite, démarrée et vérifiée le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25** (Mission 001) : `nyc-mobility-hadoop:3.5.0` (HDFS/YARN), `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` (image officielle `redis:8.8`, **cache volatile sans persistance**) sains ; persistance HDFS/MongoDB vérifiée après `down`/`up --force-recreate` sans `-v`, NameNode non reformaté (preuves : `reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt` ; rapport : `docs/reviews/audit-infrastructure-docker-2026-12-25.md`). `nyc-mobility-api:dev` reste future. Redis est obligatoire en démonstration ; la configuration est mono-nœud (RF=1), le dimensionnement D-04 et le nombre de nœuds restent à confirmer.
- **D-03/D-13 closes définitivement (Mission 010)** sur critères techniques et exécution réelle ; aucune validation externe n'est requise. Toute contrainte externe incompatible notifiée ferait l'objet d'une nouvelle décision documentée, sans invalider l'état technique.
- Le job pilote WordCount Java est implémenté, compilé et exécuté (Mission 004, `application_1798188482141_0008` `SUCCEEDED`) ; il ne remplace pas les jobs Java analytiques (Job A/B).
- Le socle B (`src/quality/`) a été complété en Mission 009 (2026-12-29) par les règles de production D-05/D-06/D-14 (`src/quality/policy.py`, `prepare_production.py`), exécutées sur les 12 fichiers : staging/clean/quarantine HDFS, 48 722 602 lus, 48 720 153 valides, 2 449 rejetés. Après les compléments post-audit Mission 010 (2026-12-30) : 87 tests unitaires Python, 37 tests JUnit Java et 5 tests d'intégration HDFS exécutés contre le Lab B.
- **Décisions validées ≠ fonctionnalités livrées** : la Mission 009 a livré les couches dérivées, les jobs Java analytiques, la publication MongoDB (réexécution idempotente vérifiée) et `explain("executionStats")` sur 8 requêtes représentatives (IXSCAN) ; la Mission 011 a livré l'API FastAPI lecture seule et revalidé `explain` sur 9 requêtes API réelles ; la Mission 012 a livré le cache-aside Redis D-10, le fallback MongoDB, les tests Redis réels isolés et le benchmark réel ; les Missions 013–014 ont livré le dashboard React/TypeScript/Recharts (5 vues) et la prévision horaire 24 h par zone D-11 (publication `forecast_hourly_zone` 6 288 documents rétrospectifs 2025, endpoint `forecast`, vue Forecast avec mention 2025≠2026) ; restent les tests E2E complets en CI, la charge concurrente et l'orchestration YARN/WebHDFS ; aucune démonstration d'outil non exécuté.

## 11. Parties prenantes et responsabilités

Le porteur du projet **décide et documente** les choix techniques et architecturaux (D-01 à D-16, ADR, registre des décisions) ; aucune décision n'est soumise à l'approbation du professeur. Celui-ci fixe le cadre pédagogique et le barème, le jury évalue le livrable.

| Rôle | Responsabilité | Contribution |
|---|---|---|
| Étudiant / porteur projet | Conception, implémentation, démonstration | Décide et justifie les choix techniques (D-01 à D-16), seuils, architecture, documentation |
| Professeur / encadrant | Barème, cadre pédagogique | Attendus pédagogiques et livrables ; ne valide pas les décisions techniques, documentées et justifiées dans le dépôt |
| Jury | Évaluation | Cohérence architecture, qualité, honnêteté des résultats |

Voir `10-open-decisions-and-risks.md` pour le registre complet : **D-01 à D-16 closes définitivement (Mission 010, 2026-12-30)**, et uniquement des conditions résiduelles d'implémentation/mesure (prévision, dashboard, tests dashboard/e2e, charge concurrente, orchestration).
