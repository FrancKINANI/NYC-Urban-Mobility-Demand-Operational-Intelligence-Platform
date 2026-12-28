# Project Charter — NYC Urban Mobility Demand & Operational Intelligence

## 1. Identification

- **Nom :** NYC Urban Mobility Demand & Operational Intelligence Platform
- **Cours :** Big Data et Bases de Données NoSQL
- **Domaine :** transport et mobilité urbaine
- **Ville :** New York City
- **Source primaire :** NYC Taxi & Limousine Commission (TLC), Yellow Taxi Trip Records
- **Source officielle :** https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- **Statut :** cadrage et conception — infrastructure Docker, ingestion HDFS 2025, job pilote WordCount Java et socle B de préparation/qualité par lots réalisés (Missions 001/004/005, 2026-12-25 et 2026-12-28) ; règles qualité de production, agrégats, API et dashboard non implémentés ; Docker retenu (D-02), période 2025 actée (D-01), seuils à valider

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
7. Démontrer le rôle de HDFS, Hadoop MapReduce/Streaming, MongoDB et Redis (dont un job pilote **WordCount Java** validant Java/YARN/HDFS).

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
- Périmètre de travail acté (D-01, 2026-12-22) : **2025 uniquement** — 12 fichiers mensuels `yellow_tripdata_2025-01` → `2025-12`, **48 722 602 lignes**, **829 973 299 octets compressés (0,83 GB)**, variante de schéma **C** unique. **2022–2024 (36 fichiers) est différé**.
- Ingestion des fichiers TLC en Parquet.
- Profilage, nettoyage, validation et enrichissement par Taxi Zone Lookup.
- Features temporelles et de trajet.
- Traitements Hadoop MapReduce/Streaming conçus à partir de l'analyse des transformations, clés et dépendances (D-03), sans nombre prédéfini de mappers, de jobs ou de reducers ; si Hadoop Streaming est retenu, conversion explicite Parquet → format d'échange texte (D-13), sinon alternative Java MapReduce natif lisant Parquet (Option A, PoC Mission 002 validé sur YARN/Hadoop 3.5.0 le 2026-12-25, non adoptée — D-03/D-13 ouvertes).
- Job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, classe `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) pour valider Java/YARN/HDFS ; **implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (Mission 004, T019a)**, sans rôle analytique.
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
- Les règles de qualité sont explicites, mesurées et les rejets conservés avec motif.
- Les traitements sont reproductibles et idempotents autant que possible.
- Les traitements Hadoop retenus ont des responsabilités documentées, des contrats d'entrée/sortie testés et une architecture justifiée (analyse D-03, sans nombre prédéfini).
- Les agrégats sont réconciliés avec des calculs de référence sur échantillon.
- Les requêtes MongoDB répondent aux besoins du dashboard.
- Redis est déployé via Docker et démontré comme exigé par le professeur (cache-aside, hit/miss, TTL/invalidation documentés, latences mesurées), sans être requis pour la disponibilité des données.
- Les prévisions sont comparées à une baseline naïve sur un jeu de test chronologique (MAE/RMSE).
- Le dashboard présente des indicateurs définis, la période des données et la version du run.
- Les limites et hypothèses sont présentées honnêtement.

## 10. Hypothèses et risques

- Les fichiers TLC peuvent contenir des erreurs, valeurs manquantes et timestamps hors période. Sur 2025 seul, une seule variante de schéma (C, 20 colonnes) est présente ; les variantes A/B relevées sur 2022–2024 (différé) restent documentées pour une extension future (voir `03-data-feasibility-report.md`).
- Les données de trajets ne représentent que les trajets enregistrés et ne mesurent pas la demande non satisfaite.
- Les performances locales d'un pseudo-cluster ne démontrent pas à elles seules un passage à l'échelle en production.
- L'environnement Docker est retenu (D-02 tranchée) et la **stack de développement a été construite, démarrée et vérifiée le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25** (Mission 001) : `nyc-mobility-hadoop:3.5.0` (HDFS/YARN), `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` (image officielle `redis:8.8`, **cache volatile sans persistance**) sains ; persistance HDFS/MongoDB vérifiée après `down`/`up --force-recreate` sans `-v`, NameNode non reformaté (preuves : `reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt` ; rapport : `docs/reviews/audit-infrastructure-docker-2026-12-25.md`). `nyc-mobility-api:dev` reste future. Redis est obligatoire en démonstration ; la configuration est mono-nœud (RF=1), le dimensionnement D-04 et le nombre de nœuds restent à confirmer.
- Le calendrier exact et les livrables du professeur restent à confirmer ; la contrainte éventuelle sur jobs/mappers/reducers (D-03) reste à clarifier.
- Le job pilote WordCount Java est implémenté, compilé et exécuté (Mission 004, `application_1798188482141_0008` `SUCCEEDED`) ; il ne remplace pas les agrégats Hadoop Streaming.
- Le socle B de préparation/qualité par lots (`src/quality/`) est implémenté et testé sur fixtures et un échantillon HDFS borné de 100 000 lignes (Mission 005, 2026-12-28 : 18 tests unitaires, harmonisation variante C 25 colonnes, réconciliation mécanique, 5 répertoires HDFS dérivés créés et vides) ; il n'applique aucune règle qualité de production (D-05/D-06/D-14 ouvertes) et n'écrit pas dans `staging/`, `clean/` ou `quarantine/` HDFS.

## 11. Parties prenantes et validation

| Rôle | Responsabilité | Décisions à valider |
|---|---|---|
| Étudiant / porteur projet | Conception, implémentation, démonstration | Choix techniques, seuils, documentation |
| Professeur / encadrant | Barème, exigences Hadoop | Contrainte éventuelle sur jobs/mappers/reducers (sans nombre inventé), livrables |
| Jury | Évaluation | Cohérence architecture, qualité, honnêteté des résultats |

Voir `10-open-decisions-and-risks.md` pour la liste exhaustive des décisions ouvertes.
