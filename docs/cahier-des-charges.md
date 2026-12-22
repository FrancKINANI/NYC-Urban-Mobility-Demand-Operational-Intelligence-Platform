<div class="cover">
  <div class="cover-kicker">Projet académique — Big Data et Bases de Données NoSQL</div>
  <h1 class="cover-title">NYC Urban Mobility<br>Demand &amp; Operational Intelligence System</h1>
  <div class="cover-subtitle">Cahier des charges — conception, exigences et architecture cible</div>
  <div class="cover-line"></div>
  <table class="cover-meta">
    <tr><td>Version</td><td>1.2 — mise à jour le 22 décembre 2026 (périmètre 2025, profilage 2025, WordCount Java)</td></tr>
    <tr><td>Statut</td><td>Documentation de cadrage et de conception finalisée ; pipeline non implémenté</td></tr>
    <tr><td>Environnement retenu</td><td>Docker (D-02) — convention projet <code>nyc-mobility-*</code> ; stack décrite, non encore testée en exécution</td></tr>
    <tr><td>Périmètre</td><td>NYC TLC Yellow Taxi — Demand-Performance — 2025 uniquement (12 fichiers, 48 722 602 lignes) ; 2022–2024 différé</td></tr>
    <tr><td>Dépôt</td><td>github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform</td></tr>
  </table>
  <div class="cover-note">Document de référence pour la validation du projet et le démarrage de l'implémentation. Les faits mesurés, les hypothèses et les décisions encore ouvertes y sont distingués explicitement.</div>
</div>

<!-- TOC -->

# 1. Résumé exécutif

Le projet **NYC Urban Mobility Demand & Operational Intelligence System** vise à concevoir une plateforme Big Data batch exploitant les historiques de courses **NYC TLC Yellow Taxi** pour analyser la **demande observée** (courses enregistrées) et la **performance des trajets** à New York, puis exposer des agrégats analytiques et des prévisions dans un tableau de bord.

La plateforme cible s'articule autour de quatre briques technologiques demandées par le cours :

- **HDFS** pour le stockage distribué des couches brutes, harmonisées, valides, en quarantaine, features et agrégats ;
- **Hadoop MapReduce / Hadoop Streaming** pour les agrégations distribuées (demande observée, performance des trajets, flux origine-destination), complété par un **job pilote WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) validant Java/YARN/HDFS ;
- **MongoDB** comme base NoSQL documentaire de service pour les agrégats analytiques versionnés ;
- **Redis** comme cache-aside **obligatoire pour la démonstration** (exigence du professeur) et déployé via Docker, jamais source de vérité ; son TTL/invalidation et son bénéfice mesuré restent à documenter.

Le périmètre de travail est acté **2025 uniquement** (décision D-01, 2026-12-22) : **12 fichiers Parquet**, **48 722 602 lignes**, **829 973 299 octets compressés (0,83 GB)** et **1 292 228 587 octets non compressés (1,29 GB)**, avec une seule variante de schéma (**C**, 20 colonnes). Le **profilage complet 2025** a été exécuté le 2026-12-22 (`reports/data-profile-2026-12-22.md`, preuves JSON associées), sans échantillonnage ; **2022–2024 (36 fichiers) est différé**, le profilage étendu 2022–2025 du 2026-12-20 étant conservé comme référence. L'environnement d'exécution retenu est **Docker** (décision D-02), avec la convention de nommage projet `nyc-mobility-*` (noms cibles non encore construits/tagués) et des bases locales Hadoop 3.5.0 et MongoDB 8.0 inspectées. Aucun conteneur de la stack projet n'a toutefois été démarré ni testé à ce stade, et le job pilote WordCount Java n'est ni implémenté, ni compilé, ni exécuté. L'architecture finale des jobs Hadoop (D-03), le format d'échange texte entre Parquet et Hadoop Streaming (D-13) et plusieurs règles qualité restent ouverts.

> **Limite structurante.** Les données TLC décrivent des trajets effectivement enregistrés. Elles ne mesurent ni la demande non satisfaite, ni la disponibilité des taxis. Tous les KPI et toutes les prévisions portent donc sur la **demande observée**, jamais sur la demande réelle ou latente.

| Élément | État au 22 décembre 2026 |
|---|---|
| Cadrage, architecture, ADR, spécifications Spec Kit, contrats, diagrammes | **Finalisés** (version documentaire de référence, révisée le 2026-12-22) |
| Périmètre des données | **Acté : 2025 uniquement** (D-01, ADR-001 Accepted) ; 12 fichiers, 48 722 602 lignes ; 2022–2024 différé |
| Faisabilité des données | **Vérifiée** sur métadonnées des 12 fichiers 2025 et 3 fichiers complets (dont 2025-01) |
| Profilage complet 2025 | **Fait** le 2026-12-22 (V-02) — `reports/data-profile-2026-12-22.md` ; profil étendu 2022–2025 du 2026-12-20 conservé (différé) |
| Environnement Docker | **Retenu** (D-02) ; bases locales inspectées ; noms cibles `nyc-mobility-*` à construire/taguer ; stack **non testée** |
| Job pilote WordCount Java | **Conçu** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) ; **non implémenté, non compilé, non exécuté** |
| Pipeline, jobs Hadoop, MongoDB, API, dashboard, prévision | **Non implémentés** |
| Redis | **Obligatoire en démonstration** (exigence du professeur) ; aucune image locale trouvée au 2026-12-15, image officielle à tirer via Docker ; TTL/invalidation/benchmark à définir |

# 2. Contexte, problématique et limites

## 2.1 Contexte

Les taxis jaunes de New York produisent un historique volumineux, mensuel et ouvert, contenant des informations temporelles, géographiques et opérationnelles sur les trajets. Exploiter ces données ne consiste pas seulement à les stocker : il faut construire une chaîne reproductible capable de contrôler la qualité, d'harmoniser des schémas évolutifs, de calculer des agrégats distribués et de servir des analyses compréhensibles.

## 2.2 Problématique

Comment exploiter les enregistrements historiques des trajets Yellow Taxi pour :

1. caractériser les dynamiques spatio-temporelles de la **demande observée** ;
2. mesurer les durées, distances et vitesses estimées des trajets enregistrés ;
3. anticiper le volume horaire de départs observés par zone ;
4. rester honnête sur ce que ces données **ne mesurent pas** ?

## 2.3 Demande observée, demande réelle et non satisfaite

| Notion | Définition | Mesurable avec TLC Yellow Taxi ? |
|---|---|---|
| **Demande observée** | Courses enregistrées et terminées dans les fichiers TLC — proxy de l'activité taxi jaune. | **Oui** : comptage des trajets valides par zone et par heure. |
| **Demande réelle / latente** | Intentions de déplacement qui auraient choisi le taxi jaune. | **Non** : nécessiterait enquêtes, applications ou données de trafic. |
| **Demande non satisfaite** | Personnes n'ayant pas trouvé de taxi ou ayant renoncé. | **Non** : aucun champ TLC ne mesure les tentatives non abouties. |
| **Offre / disponibilité** | Nombre et position des taxis inoccupés. | **Non** : les fichiers décrivent les trajets effectués. |

Conséquences contractuelles : les KPI sont nommés **pickups observés / observed trips** ; une baisse de volume ne peut pas être attribuée causalement à la demande, à l'offre ou à un événement ; une vitesse faible n'est pas une preuve de congestion ; l'API et le dashboard affichent un avertissement d'interprétation.

# 3. Objectifs et utilisateurs

## 3.1 Objectif général

Concevoir une plateforme Big Data qui transforme les enregistrements bruts de trajets en indicateurs fiables, agrégats analytiques et prévisions destinés à la compréhension et à la planification opérationnelle.

## 3.2 Objectifs spécifiques

1. Mesurer les volumes de trajets par heure, jour, mois, zone de départ et zone d'arrivée.
2. Identifier les profils temporels et géographiques récurrents.
3. Mesurer durées, distances et vitesses estimées des trajets enregistrés.
4. Détecter, documenter et conserver les enregistrements invalides ou atypiques.
5. Construire une prévision de référence des départs horaires observés par zone, comparée à une baseline naïve.
6. Exposer les résultats dans un dashboard interactif.
7. Démontrer le rôle et l'apport de HDFS, Hadoop MapReduce/Streaming, MongoDB et Redis dans une architecture cohérente, et valider la chaîne Java/YARN/HDFS avec un job pilote WordCount Java.

## 3.3 Utilisateurs cibles et décisions soutenues

| Utilisateur | Usage attendu |
|---|---|
| Analyste mobilité / data analyst | Explorer les tendances, comparer zones et périodes, consulter les flux OD. |
| Responsable opérations | Repérer les zones et créneaux à forte activité observée ou en variation. |
| Enseignant / jury | Évaluer l'architecture distribuée, la qualité des traitements, la traçabilité et l'honnêteté des résultats. |

Décisions métier soutenues : repérer les zones et périodes historiquement actives ; signaler une hausse du volume observé ou prévu par rapport à une référence ; identifier les durées atypiques ; comparer les flux origine-destination ; orienter une investigation ou une planification de capacité. La plateforme **ne déplace pas de véhicules** et ne calcule pas d'allocation optimale de flotte.

# 4. Périmètre du projet

| Inclus dans le MVP Demand-Performance | Hors périmètre initial |
|---|---|
| Yellow Taxi uniquement, ville de New York | Green Taxi, FHV, HVFHV, autres villes |
| **Périmètre 2025 uniquement** (12 fichiers, 48 722 602 lignes, variante C) — D-01 tranchée ; 2022–2024 différé | Extension 2026 (D-16) ; 2022–2024 différé |
| Ingestion Parquet brute immuable + Taxi Zone Lookup | Streaming temps réel Kafka |
| Profilage 2025, harmonisation du schéma (variante C active ; mapping A/B pour extension différée), qualité, quarantaine motivée | Détection de fraude, tarification dynamique |
| Features temporelles et de trajet | GPS continu, trafic routier temps réel |
| Conversion explicite Parquet → format d'échange texte (D-13) | Demande non satisfaite, disponibilité des taxis |
| Traitements Hadoop MapReduce/Streaming selon architecture D-03 + job pilote WordCount Java (validation Java/YARN/HDFS) | Optimisation mathématique de flotte |
| Agrégats MongoDB versionnés et idempotents | Application mobile |
| API de lecture analytique et dashboard 4 vues | Modèle de prévision imposé a priori |
| Cache Redis obligatoire en démonstration, déployé via Docker, ciblé sur lectures répétées | Redis comme dépendance obligatoire de toutes les requêtes ou source de vérité |
| Baseline naïve + modèle candidat de prévision évalué | |

# 5. Données et faisabilité

## 5.1 Sources officielles

- **Yellow Taxi Trip Records** : fichiers mensuels Parquet sur le CDN officiel TLC — `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_YYYY-MM.parquet`.
- **Taxi Zone Lookup** : `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv`.
- **Documentation TLC** : `https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page`.

Les données brutes sont téléchargées localement dans `data/` et **ne sont jamais versionnées dans Git**.

## 5.2 Disponibilité, volume et variantes de schéma

Vérification réalisée le 15 décembre 2026 (HTTP HEAD + lecture des footers Parquet, preuves dans `reports/evidence/`). Le **périmètre actif est 2025 uniquement** (D-01 tranchée le 2026-12-22) :

| Périmètre | Fichiers | Lignes (footers Parquet) | Taille compressée | Non compressé (chunks) | Variante de schéma |
|---|---:|---:|---:|---:|---|
| **2025 (actif)** | **12 / 12** | **48 722 602** | **829 973 299 B (0,83 GB)** | **1 292 228 587 B (1,29 GB)** | **C** (20 colonnes) |
| 2022–2024 (différé) | 36 / 36 | 119 136 044 | 1 943 844 994 B (1,94 GB) | 3 202 036 904 B (3,20 GB) | A, B |
| Contexte étendu (référence) | 48 / 48 | 167 858 646 | 2 773 818 293 B (2,77 GB) | 4 494 265 491 B (4,49 GB) | A, B, C |

Mesures 2025 : taille par fichier de **56,4 à 74,2 MiB** (59,2 à 77,8 Mo) ; **8 fichiers dépassent 64 MiB**, aucun ne dépasse 128 MiB ; ratio non compressé/compressé ≈ 1,56.

| Variante | Mois | Colonnes | Différences principales | Périmètre |
|---|---|---:|---|---|
| **A** | 2022-01 → 2023-01 (13 mois) | 19 | `airport_fee` en minuscules ; types int64/double/string | Différé |
| **B** | 2023-02 → 2024-12 (23 mois) | 19 | `Airport_fee` avec majuscule ; types int32/int64/large_string | Différé |
| **C** | 2025-01 → 2025-12 (12 mois) | 20 | Variante B + colonne `cbd_congestion_fee` | **Actif (seule variante 2025)** |

Conséquence : un **schéma canonique versionné** et une étape d'harmonisation restent appliqués par robustesse et pour préparer une extension future à 2022–2024 (ADR-005). `cbd_congestion_fee` est conservée pour traçabilité mais n'entre pas dans les KPI Demand-Performance du MVP.

## 5.3 Référentiel des zones

Le Taxi Zone Lookup contient **265 lignes** (`LocationID` de 1 à 265 contiguë), colonnes `LocationID`, `Borough`, `Zone`, `service_zone`. Trois cas particuliers doivent être traités explicitement : `1` (Newark Airport / EWR), `264` (Unknown / N/A) et `265` (Outside of NYC / N/A).

## 5.4 Qualité observée sur trois fichiers complets

Seuls les fichiers **2022-01, 2024-01 et 2025-01** ont été inspectés intégralement à ce stade. Les comptages suivants sont des mesures réelles, non généralisées aux 45 autres fichiers.

| Métrique | 2022-01 | 2024-01 | 2025-01 |
|---|---:|---:|---:|
| Lignes | 2 463 931 | 2 964 624 | 3 475 226 |
| Nulls `passenger_count` | 71 503 | 140 162 | 540 149 |
| Durée négative / nulle | 2 / 30 001 | 8 / 35 113 | 6 / 40 105 |
| Durée > 6 h / > 24 h | 2 676 / 14 | 1 772 / 16 | 1 203 / 20 |
| Distance nulle | 29 373 | 60 371 | 90 893 |
| Pickup hors du mois du fichier | 52 | 18 | 22 |
| Vitesse > 60 / > 100 mph | 948 / 445 | 381 / 121 | 594 / 263 |

Aucun null n'a été observé sur pickup/dropoff/distance/LocationID dans ces trois fichiers ; les LocationID observés restent dans 1..265. Les anomalies temporelles (dates 2002/2008, timestamps hors mois) et les valeurs extrêmes sont réelles et justifient flags et quarantaine motivée.

Le **profilage complet 2025** du 2026-12-22 (12 fichiers, 48 722 602 lignes) mesure notamment : **2 235** incohérences dures (`dropoff < pickup`), **544 069** durées nulles, **1 402 958** distances nulles, **371 657** lignes avec PU ou DO en zone 264/265 (PU 103 043, DO 324 266), **27 846** lignes extrêmes (durée > 6 h ou distance > 100 mi ou vitesse > 100 mph), 14 916 durées > 6 h, 352 durées > 24 h, 12 242 vitesses > 100 mph, **29** pickups hors 2025, **214** pickups hors mois du fichier, **11 611 894** `passenger_count` NULL (égaux aux lignes `payment_type=0`), **2 848 620** fares négatifs, **973 721** `total_amount` négatifs, **1 doublon strict** (2025-07 ; 2 sur clé réduite) et **11 687** pickups dans l'heure DST fall-back de novembre (0 spring-forward). Quantiles 2025 : durée médiane 13,48 min / p99 70,85 ; distance 1,85 mi / p99 19,55 ; vitesse 9,49 mph / p99 34,45. **Aucun seuil de rejet n'est encore validé** : ces mesures éclairent D-05, D-06 et D-14 sans les trancher.

## 5.5 Limites de preuve et état local

- Le corpus complet présent localement dans `data/raw/yellow_taxi/` couvre 2022–2025 (48 fichiers, ignorés par Git) et le lookup est dans `data/reference/` ; **seuls les 12 fichiers 2025** constituent le périmètre actif, les 36 fichiers 2022–2024 étant différés.
- Le **profilage complet 2025** (doublons, nulls financiers, distributions, quantiles, zones 264/265, DST) a été exécuté le 2026-12-22 : `reports/data-profile-2026-12-22.md` et `reports/evidence/data_profile_2026-12-22.json` (V-02, script `scripts/profile_data.py`, DuckDB 2.0.1, 178,2 s) ; il porte sur les 12 fichiers 2025, hors pipeline Hadoop. Le profilage étendu 2022–2025 du 2026-12-20 est conservé pour les années différées.
- Aucun pipeline complet n'a été exécuté ; le job pilote WordCount Java n'est ni implémenté, ni compilé, ni exécuté ; aucun résultat d'agrégation ou de prévision n'existe à ce stade.

# 6. Exigences fonctionnelles

Les exigences ci-dessous constituent le contrat fonctionnel du système. Elles sont détaillées dans `specs/001-core-analytics/spec.md` et ses contrats.

| Réf. | Exigence fonctionnelle |
|---|---|
| **FR-001** | Ingérer les fichiers TLC Yellow Taxi retenus (Parquet) et le Taxi Zone Lookup dans HDFS `raw/` et `reference/` sans modifier les originaux. |
| **FR-002** | Harmoniser la variante C (2025, active) vers le schéma canonique documenté et versionné ; le mapping des variantes A/B reste défini pour l'extension différée 2022–2024. |
| **FR-003** | Profiler les fichiers (lignes, nulls, bornes temporelles, zones, distributions) et produire un rapport versionné. |
| **FR-004** | Appliquer des règles de qualité configurables, poser des flags non bloquants et écrire toute ligne rejetée en quarantaine avec motif et provenance. |
| **FR-005** | Journaliser pour chaque run `run_id`, `dataset_version`, `schema_version`, fichiers source, comptages lus/harmonisés/valides/flaggés/rejetés, paramètres et statut. |
| **FR-006** | Calculer le volume de pickups observés par zone et heure (`demand_hourly_zone`). |
| **FR-007** | Calculer durées, distances et vitesses estimées par zone et heure (`performance_hourly_zone`) à partir de sommes et comptages. |
| **FR-008** | Calculer les flux origine-destination par période (`od_flows`). |
| **FR-009** | Exécuter les traitements distribués (demande, performance, OD) via Hadoop MapReduce/Streaming, selon une architecture issue de l'analyse des clés, volumes et contraintes (D-03), sans nombre prédéfini de mappers, jobs ou reducers. |
| **FR-010** | Respecter des contrats de clé/valeur documentés et produire des sorties déterministes (tolérance numérique documentée si nécessaire). |
| **FR-011** | Publier les agrégats dans MongoDB de manière idempotente et versionnée (`run_id`, `dataset_version`). |
| **FR-012** | Exposer une API validant et bornant les filtres (dates, zones, borough, granularité, pagination), avec enveloppe de métadonnées et avertissements. |
| **FR-013** | Déployer Redis via Docker et implémenter un cache-aside versionné, avec TTL configurable et fallback MongoDB ; Redis est obligatoire pour la démonstration exigée par le professeur et jamais source de vérité. |
| **FR-014** | Mesurer hit/miss et latence cache vs MongoDB sur un workload répétable. |
| **FR-015** | Construire une baseline naïve et évaluer un modèle candidat de prévision des pickups horaires par zone avec split chronologique et MAE/RMSE. |
| **FR-016** | Publier les prévisions dans `forecast_hourly_zone` avec `model_version`. |
| **FR-017** | Proposer un dashboard avec les vues Overview, Demand, Performance, Forecast, filtres et métadonnées de run/période. |
| **FR-018** | Afficher dans l'API et le dashboard que les volumes représentent des courses enregistrées (demande observée), pas la demande non satisfaite. |
| **FR-019** | Rendre configurables et documentés la période, les seuils de qualité et les choix d'infrastructure non tranchés, sans valeur cachée. |
| **FR-020** | Conserver la traçabilité source → clean → agrégats → MongoDB (fichier source, ligne source, `run_id`, `dataset_version`, `schema_version`). |
| **FR-021** | Convertir les enregistrements valides de Parquet vers un format d'échange texte compatible Hadoop Streaming (D-13), avec comptage `exchange_rows` et tests de contrat ; les mappers ne lisent pas directement Parquet. |
| **FR-022** | Distinguer explicitement brut, harmonisé, valide, rejeté/quarantaine et feature calculée ; documenter les conditions de vérification de `raw_rows = valid_rows + rejected_rows`. |
| **FR-023** | Fournir un job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, classe `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) exécuté sur un corpus texte HDFS pour valider Java/YARN/HDFS ; distinct des agrégats Hadoop Streaming, il ne produit aucune donnée analytique publiée. |

# 7. Exigences non fonctionnelles

| Réf. | Exigence non fonctionnelle |
|---|---|
| **NFR-001** | Pipeline rejouable et idempotent pour un même `run_id` / `dataset_version`. |
| **NFR-002** | Aucun secret versionné ; MongoDB et Redis non exposés publiquement ; ports UI liés à loopback en développement. |
| **NFR-003** | Agrégats réconciliés avec un calcul de référence sur échantillon. |
| **NFR-004** | Redis est obligatoire pour la démonstration, mais une panne Redis ne rend jamais les données indisponibles (fallback MongoDB) ni ne bloque le cœur applicatif. |
| **NFR-005** | Filtres API validés et bornés ; aucune interpolation directe dans les requêtes. |
| **NFR-006** | Traitements contenus dans les ressources de l'environnement retenu ; limites documentées. |
| **NFR-007** | Formats d'échange et sorties déterministes (ordre, format numérique). |
| **NFR-008** | Distinguer faits vérifiés, hypothèses et décisions ouvertes ; ne présenter aucun outil ou environnement comme opérationnel sans test réel. |
| **NFR-009** | Architecture cohérente entre README, ADR, specs, contrats, diagrammes et registre ; Redis est obligatoire pour la démonstration (via Docker, cache-aside mesuré), sans être requis pour la disponibilité des données. |

# 8. Architecture et choix techniques

## 8.1 Vue d'ensemble

L'architecture est une chaîne batch reproductible : ingestion et contrôle qualité côté Python, stockage distribué HDFS, agrégations Hadoop MapReduce/Streaming, persistance analytique MongoDB, API REST et dashboard, plus un job pilote **WordCount Java** pour valider Java/YARN/HDFS. Redis est déployé dans Docker et s'insère comme cache-aside obligatoire pour la démonstration (exigence du professeur), sur des lectures analytiques répétées, sans être critique pour la disponibilité des données. Le périmètre actif est **2025 uniquement** (12 fichiers, 48,7 M lignes, variante C).

![Architecture logique cible](../diagrams/architecture.svg)

*Figure 1 — Architecture logique cible (conception proposée, non implémentée).*

## 8.2 Environnement d'exécution Docker (D-02)

**Décision retenue : Docker** pour le développement et l'exécution. Inventaire réel des bases locales effectué le 15 décembre 2026 ; **convention projet** : images cibles `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-api:dev` (et image officielle Redis à tirer `redis:<tag à figer>`), conteneurs/services `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api`. **Ces tags `nyc-mobility-*` sont des noms cibles non encore construits/tagués/testés.**

| Base / image locale inspectée | État | Informations observées |
|---|---|---|
| Hadoop 3.5.0 configurée pseudo-distribuée (base de l'image cible `nyc-mobility-hadoop:3.5.0`) | Présente | Hadoop 3.5.0, JDK 17, `hdfs://localhost:9000`, RF=1, block 128 MiB, YARN local, `hadoop-streaming-3.5.0.jar` présent |
| `apache/hadoop:3.5.0` | Présente | Image amont Hadoop 3.5.0, non pseudo-distribuée prête à l'emploi |
| `mongo:8.0` (base de l'image cible `nyc-mobility-mongodb:8.0`) | Présente | MongoDB 8.0.38 |
| `python:3.14-slim` | Présente | Base Python 3.14 slim (`pyarrow` non vérifié) |
| `ubuntu:24.04` | Présente | Base Ubuntu |
| Redis | **Absente localement** | Aucune image `redis:*` locale au 2026-12-15 ; **obligatoire en démonstration** (exigence du professeur), image officielle à tirer via Docker (tag à confirmer, D-10) ; conteneur cible `nyc-mobility-redis` |

L'architecture Docker envisagée comprend un réseau bridge dédié, des volumes nommés pour le NameNode/DataNode HDFS et `/data/db` MongoDB, un service `nyc-mobility-redis` (image officielle à tirer), des healthchecks à définir, et une séparation entre configuration de développement et de démonstration. Composants Hadoop strictement nécessaires : HDFS, YARN, MapReduce/Streaming et JDK 17 pour compiler/exécuter le job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`, `hadoop jar ... org.nycmobility.WordCount <input> <output>`) ; pas de Hive, Spark ni HBase.

> **Limite importante.** Aucun conteneur de la stack projet n'a été démarré ni testé, et le job pilote WordCount Java n'est ni compilé, ni exécuté. L'environnement est **documenté, pas opérationnel vérifié**. Le mono-nœud Docker (RF=1) ne démontre pas la tolérance aux pannes multi-nœuds.

![Déploiement Docker envisagé](../diagrams/docker-deployment.svg)

*Figure 2 — Déploiement Docker envisagé : bases locales inspectées, noms cibles `nyc-mobility-*`, volumes, WordCount Java et composants à confirmer.*

## 8.3 Stockage HDFS

HDFS conserve les couches suivantes, dans un chemin racine proposé `/data/nyc_mobility/` :

| Couche | Contenu | Format |
|---|---|---|
| `raw/` | Fichiers TLC originaux, immuables | Parquet |
| `reference/` | Taxi Zone Lookup versionné | CSV |
| `staging/` | Lignes harmonisées vers le schéma canonique, avant décision de validité | Parquet |
| `clean/` | Lignes valides + flags + features | Parquet |
| `quarantine/` | Lignes rejetées avec motif et provenance | Parquet/JSONL (D-13) |
| `features/exchange/` | Enregistrements texte destinés à Hadoop Streaming | Format d'échange ouvert (D-13) |
| `aggregates/` | Agrégats produits par `dataset_version` | JSONL/TSV |
| `runs/{run_id}/` | Manifest, paramètres, métriques, statut | JSON |
| `validation/wordcount/` | Corpus texte et sortie du job pilote WordCount Java (validation technique, hors couches analytiques) | Texte |

Le partitionnement proposé est `year=YYYY/month=MM/` pour raw/staging/clean. Le dimensionnement (block size, réplication, nœuds) reste ouvert (D-04) jusqu'à l'inventaire des ressources Docker et la mesure des couches dérivées ; la configuration de l'image (`RF=1`, 128 MiB) est un point de départ de développement. Pour 2025 : 12 blocs si chaque fichier mensuel est stocké séparément à 128 MiB (7 si concaténé), 20 blocs à 64 MiB ; stockage brut seul RF=2 ≈ 1,66 GB, RF=3 ≈ 2,49 GB (hors couches dérivées).

## 8.4 Parquet, Hadoop MapReduce / Streaming et architecture des jobs

**Contrainte technique clarifiée.** Hadoop Streaming standard consomme un flux de lignes texte ; il ne lit pas directement des fichiers Parquet. Une **étape de conversion explicite Parquet → format d'échange texte** est donc nécessaire entre `clean/` et Hadoop Streaming. Le format d'échange (JSON Lines, TSV ou hybride) reste ouvert (D-13) et sera choisi par benchmark sur taille, temps de parsing et déterminisme. Les lignes invalides ne sont jamais envoyées aux mappers ; leur trace reste en quarantaine.

**D-03 ouverte : aucun nombre de mappers, de reducers ou de jobs n'est figé a priori.** La conception distingue la fonction logique de mapping, la classe mapper, la tâche mapper, le job MapReduce, la fonction logique de réduction et la tâche reducer. Les responsabilités analytiques à couvrir sont :

1. **Demande observée** : comptage des pickups par clé `(hour_start, pickup_location_id)`.
2. **Performance** : compteurs et sommes additives par `(hour_start, pickup_location_id)` (durée, distance, vitesse valide, flags) ; moyennes dérivées après réduction ; jamais de moyenne de moyennes.
3. **Flux OD** : comptage par `(period_grain, period_start, origine, destination)`.

**Architecture candidate issue de l'analyse** (à confirmer après profilage, benchmark et clarification éventuelle avec le professeur) :

- **Hors Hadoop (Python)** : profilage, harmonisation, qualité/quarantaine, features, conversion Parquet → échange texte, manifest de run.
- **Job candidat A** : Demande + Performance sur la clé commune `(hour_start, pickup_location_id)`, opérations additives, combiner possible ; moyennes calculées après réduction.
- **Job candidat B** : flux OD sur une clé séparée à plus forte cardinalité ; grain journalier proposé (D-07).
- **Option composite** : si une contrainte pédagogique l'exige, un job unique à clés préfixées (`D|`, `P|`, `O|`) sans modifier les contrats logiques.

Les options jobs indépendants, jobs chaînés, clés préfixées, map-only, combiner et partitionnement/skew ont été évaluées dans `docs/13-processing-and-parquet-analysis.md` et ADR-004. **La médiane n'est pas additive** : elle est soit omise explicitement (`median_duration_min: null`), soit calculée par une méthode exacte dédiée ; aucune approximation silencieuse n'est autorisée. Les sommes de flottants n'étant pas strictement associatives, une tolérance de réconciliation ou une représentation déterministe est documentée.

**Job pilote WordCount Java (validation Java/YARN/HDFS).** En complément des agrégats Streaming, un job MapReduce classique écrit en Java (`org.nycmobility.WordCount`, API `org.apache.hadoop.mapreduce`, JDK 17), packagé en `nyc-mobility-wordcount.jar`, consomme un corpus texte HDFS et écrit des paires `mot\toccurrences` dans un répertoire HDFS de validation. Commande prévue : `hadoop jar nyc-mobility-wordcount.jar org.nycmobility.WordCount <input_hdfs> <output_hdfs>`. Il ne consomme pas le flux d'échange Parquet, ne produit ni `demand_hourly_zone`, ni `performance_hourly_zone`, ni `od_flows`, n'est pas publié dans MongoDB et ne tranche pas D-03. **Statut : non implémenté, non compilé, non exécuté.**

![Traitement Hadoop candidat](../diagrams/hadoop-processing.svg)

*Figure 3 — Architecture candidate des traitements Hadoop (2025) et job pilote WordCount Java séparé ; D-03 et D-13 restent ouvertes.*

## 8.5 Persistance analytique MongoDB

MongoDB est la **source de vérité de service** pour les agrégats analytiques, et non un entrepôt des lignes brutes. Collections proposées :

| Collection | Grain / rôle |
|---|---|
| `pipeline_runs` | Manifest et métriques de chaque run (`run_id`, comptages, statut). |
| `zones` | Référentiel des 265 zones TLC. |
| `demand_hourly_zone` | Pickups observés par `(hour_start, pickup_location_id)`. |
| `performance_hourly_zone` | Durées, distances, vitesses et compteurs de flags par `(hour_start, pickup_location_id)`. |
| `od_flows` | Flux origine-destination par période (`day` proposé). |
| `forecast_hourly_zone` | Prévisions par `(model_version, target_hour, pickup_location_id)`. |

Chaque document analytique porte `run_id` et `dataset_version`. La publication est idempotente par **upsert** sur une clé logique versionnée. Les index candidats (filtre version/zone/période, unicité des grains) seront validés par `explain` sur les requêtes réelles (D-08).

![Modèle documentaire MongoDB](../diagrams/mongodb-collections.svg)

*Figure 4 — Modèle documentaire MongoDB proposé.*

## 8.6 API, cache Redis obligatoire en démonstration et dashboard

- **API backend** : valide et borne les filtres (dates, zones, borough, granularité, pagination), réalise les agrégations légères à partir des sommes et comptages, lit MongoDB et le cache Redis. Framework ouvert (D-09).
- **Enveloppe de réponse** : `dataset_version`, `run_id`, `generated_at`, `cached`, `timezone`, `data_period`, `warnings` ; erreurs structurées 400/404/503.
- **Redis** : **obligatoire pour la démonstration** (exigence du professeur, service Docker) et cache-aside ciblé sur des lectures répétées et coûteuses ; clés versionnées `nyc-mob:{dataset_version}:{endpoint}:{paramètres_normalisés}` ; TTL configurable (D-10) ; fallback MongoDB si Redis est indisponible ; jamais source de vérité. Les tests hit/miss/TTL/invalidation/fallback et le benchmark de latence sont obligatoires ; les résultats sont rapportés honnêtement même si le bénéfice est faible.
- **Dashboard** : consomme exclusivement l'API ; 4 vues cibles — Overview, Demand Intelligence, Operational Performance, Forecast & Decision Support — avec filtres, période des données, version du run et avertissement « demande observée ». Framework ouvert (D-09), l'apprentissage du frontend étant un objectif explicite.

Endpoints API proposés : `/health`, `/api/v1/meta/runs`, `/api/v1/zones`, `/api/v1/analytics/overview`, `/api/v1/analytics/demand`, `/api/v1/analytics/performance`, `/api/v1/analytics/od-flows`, `/api/v1/analytics/forecast`.

![Séquence cache-aside Redis](../diagrams/cache-aside-sequence.svg)

*Figure 5 — Séquence cache-aside Redis (démonstration obligatoire, service déployé via Docker).*

## 8.7 Flux de données du pipeline

![Flux de données du pipeline](../diagrams/dataflow.svg)

*Figure 6 — Flux de données (périmètre 2025) : des sources TLC jusqu'à l'API, au dashboard et à la prévision ; job pilote WordCount Java hors agrégats.*

# 9. Modèle de données, contrats et traçabilité

## 9.1 Définitions contractuelles des couches

| Terme | Définition | Emplacement |
|---|---|---|
| **Enregistrement brut** | Ligne telle que publiée par TLC, sans modification. | HDFS `raw/` |
| **Enregistrement harmonisé** | Ligne convertie vers le schéma canonique (noms, types, provenance), avant décision de validité ; peut contenir des anomalies. | HDFS `staging/` |
| **Enregistrement valide** | Enregistrement harmonisé satisfaisant toutes les règles bloquantes (`is_valid=true`) ; peut porter des flags non bloquants. Seul cet ensemble entre dans les agrégats. | HDFS `clean/` et échange |
| **Enregistrement rejeté / quarantaine** | Enregistrement échouant à au moins une règle bloquante, conservé avec motif et provenance ; jamais agrégé. | HDFS `quarantine/` |
| **Feature calculée** | Champ dérivé déterministe (`duration_minutes`, `estimated_speed_mph`, `pickup_hour`, etc.) calculé après harmonisation. | `clean/` et échange |

Une ligne brute est classée **exactement une fois** en valide ou rejetée ; `flagged_rows` est un sous-ensemble de `valid_rows` et ne s'y ajoute pas.

## 9.2 Schéma canonique et champs techniques

Le schéma canonique harmonise les variantes A/B/C (seule la **variante C** est active sur 2025 ; A/B sont documentées pour l'extension différée) : `vendor_id`, `pickup_datetime`, `dropoff_datetime`, `passenger_count` (nullable), `trip_distance_mi`, `ratecode_id`, `store_and_fwd_flag`, `pickup_location_id`, `dropoff_location_id`, `payment_type`, montants financiers conservés pour traçabilité, `airport_fee` (casse normalisée), `cbd_congestion_fee` (présent sur toute la variante C 2025 ; nullable pour une éventuelle extension antérieure).

Champs techniques obligatoires : `schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version`, `trip_id` technique (stratégie D-14), features temporelles (`pickup_date`, `pickup_hour`, `pickup_dow`, `pickup_month`), `duration_minutes`, `estimated_speed_mph`, `quality_flags`, `is_valid`, `quarantine_reasons`.

## 9.3 Qualité, flags et quarantaine

Règles bloquantes candidates : timestamps manquants, `dropoff < pickup`, durée nulle (quarantaine ou flag selon D-05), LocationID manquant ou hors 1..265, distance négative. Flags non bloquants candidats : timestamp hors période cible, distance nulle, durée extrême, distance extrême, vitesse extrême, zones 264/265, `passenger_count` null, champ financier null, doublon candidat.

**Règle d'or : aucune ligne n'est supprimée silencieusement.** Chaque rejet est conservé avec fichier source, position, motifs et `run_id`. Un flag n'est pas une preuve d'erreur : les valeurs atypiques sont distinguées des erreurs certaines. Les seuils restent `TBD` tant que D-05 n'est pas tranchée ; le profilage complet 2025 du 2026-12-22 fournit les mesures nécessaires.

## 9.4 Réconciliation et versionnement

L'égalité **`raw_rows = valid_rows + rejected_rows`** est vérifiable si et seulement si : même périmètre de fichiers et `dataset_version` ; chaque ligne brute produit exactement une ligne harmonisée classée valide ou rejetée avec motif ; les lignes hors période suivent une politique explicite (rejet motivé ou compteur séparé) ; les comptages sont effectués après tout filtrage/déduplication ; toute erreur de lecture échoue explicitement ou est comptée.

Réconciliation des agrégats : `sum(demand.pickup_count) = sum(performance.trip_count) = sum(od.trip_count) = valid_rows`, sous réserve que toutes les lignes valides soient émises et qu'aucun filtrage supplémentaire ne soit appliqué ; tout filtrage spécifique doit être motivé et compté dans le manifest.

Chaque exécution est traçable par `run_id` et `dataset_version` ; un nouveau `dataset_version` produit de nouvelles clés Redis et n'écrase pas silencieusement une version publiée. Les écritures HDFS passent par un répertoire temporaire puis renommage contrôlé.

# 10. Qualité, tests et critères d'acceptation

## 10.1 Principes de vérification

Aucun résultat n'est déclaré sans **preuve d'exécution** (commande + sortie observée). Les seuils de qualité sont configurables et versionnés avec le run. Les benchmarks documentent matériel, dataset, paramètres, répétitions et méthodologie. Les tests couvrent : données/schéma/qualité, conversion Parquet, transformations logiques et réduction, environnement Docker, MongoDB, Redis (obligatoire), API, prévision, dashboard.

## 10.2 Critères de validation du projet

| ID | Critère | Preuve attendue | Statut initial |
|---|---|---|---|
| **V-01** | Faisabilité des données documentée avec mesures réelles | Rapport de faisabilité + preuves JSON | **Fait** (2026-12-15) |
| **V-02** | Profilage complet de la période retenue | Rapport par fichier : nulls, distributions, doublons, zones 264/265 | **Fait pour 2025** (2026-12-22) ; profil étendu 2022–2025 (2026-12-20) conservé (différé) |
| **V-03** | Schéma canonique et harmonisation validés | Tests de schéma sur la variante C (2025 ; mapping A/B pour l'extension différée) | À faire |
| **V-04** | Qualité : rejets motivés, aucune perte silencieuse | `raw_rows = valid_rows + rejected_rows` par run | À faire |
| **V-05** | Agrégats Hadoop déterministes et réconciliés | Tests fixtures + comparaison à un calcul de référence | À faire |
| **V-06** | Traitements Hadoop retenus documentés et testés | Analyse D-03 + contrats + tests + architecture exécutée décrite | À faire |
| **V-07** | Publication MongoDB idempotente et requêtes validées | Tests upsert + `explain` + requêtes dashboard | À faire |
| **V-08** | Cache Redis démontré avec mesures (obligatoire) | Service Docker, hit/miss, TTL, invalidation, fallback, latences | À faire |
| **V-09** | Prévision évaluée vs baseline sur split temporel | MAE/RMSE globaux et par zone, absence de leakage | À faire |
| **V-10** | Dashboard complet et honnête | 4 pages, filtres, métadonnées, avertissements | À faire |
| **V-11** | Documentation et ADR cohérents | Liens, statuts, décisions ouvertes mis à jour | Itératif |
| **V-12** | Sécurité de base | Secrets hors Git, ports non exposés, filtres bornés | À faire |
| **V-13** | Environnement Docker opérationnel et persistant | Démarrage réel, logs, HDFS/MongoDB testés, redémarrage avec volumes conservés, job pilote WordCount Java exécuté via `hadoop jar` | À faire |

## 10.3 Tests spécifiques attendus

- **Données** : colonnes/types canoniques, casse `airport_fee`, `cbd_congestion_fee`, bornes temporelles, contraintes durée/distance, intégrité référentielle 1..265, doublons/`trip_id`, distinction des couches, conversion Parquet (échappement, déterminisme, `exchange_rows`).
- **WordCount Java** : compilation de `nyc-mobility-wordcount.jar` (JDK 17, classe `org.nycmobility.WordCount`), chargement d'un corpus texte dans HDFS, soumission `hadoop jar nyc-mobility-wordcount.jar org.nycmobility.WordCount <input> <output>`, vérification du comptage attendu (mots et occurrences) et journalisation de la commande, de la sortie et du statut YARN ; preuve technique séparée des agrégats Streaming.
- **Transformations logiques** : entrées valides, nulls, valeurs limites (durée/distance nulles, vitesse extrême, zones 264/265), plusieurs lignes par clé, sorties conformes aux contrats ; reducer : sommes/counts, moyennes dérivées, groupe vide, division par zéro (`mean_speed_mph=null`), stabilité numérique et tolérance.
- **Docker** : démarrage observé de `nyc-mobility-hadoop:3.5.0`, MongoDB et Redis (image officielle tirée), NameNode hors safe mode, DataNode enregistré, écriture/lecture HDFS, persistance après recréation des conteneurs, `mongosh ping` et `redis-cli ping`, healthchecks, absence d'exposition publique.
- **Redis** : miss puis hit, TTL, invalidation/contournement par `dataset_version`, clés normalisées, fallback MongoDB si Redis erreur/arrêt, métriques hit/miss et benchmark latence.
- **MongoDB / API** : schémas, index et `explain`, upsert idempotent, filtres bornés, erreurs structurées, enveloppe avec provenance et avertissements.
- **Prévision** : split chronologique strict, baseline vs modèle candidat sur le même holdout, MAE/RMSE globaux et par zone, gestion des volumes nuls, reproductibilité.
- **Performance** : comparaison local de référence vs Hadoop Streaming sur mêmes données, et MongoDB sans cache vs Redis hit, avec méthodologie et limites explicites.

**Definition of Done** : contrat/specification mis à jour ; tests unitaires et d'intégration exécutés avec résultat observé ; réconciliation des comptages effectuée ; documentation et ADR mis à jour ; limites et risques consignés.

# 11. Plan de réalisation et roadmap

Le planning est **relatif** (sprints), à ajuster selon la date de remise, le barème et les résultats du profilage. Aucune date absolue n'est fixée.

| Phase | Contenu | Critère de sortie |
|---|---|---|
| **Phase 0 — Cadrage** | Faisabilité, décisions (D-01 tranchée 2025, D-02 Docker), Spec Kit, ADR, analyse Parquet/jobs, profilage 2025 (réalisé le 2026-12-22) ; benchmark format, clarification D-03, test Docker (à faire) | D-01 actée, D-02 Docker retenu, profilage 2025 exploité pour figer D-05/D-06/D-14 |
| **Phase 1 — Docker, ingestion, qualité, WordCount pilote** | Compose dev (noms `nyc-mobility-*`), test réel HDFS/YARN/MongoDB, structure HDFS, chargement raw/reference 2025, manifest, harmonisation variante C, qualité/quarantaine, features, conversion Parquet → échange ; compiler et exécuter le job pilote WordCount Java | Stack Docker prouvée, ingestion 2025 rejouable, réconciliation vérifiée, flux d'échange compté, WordCount Java exécuté sur YARN/HDFS avec sortie observée |
| **Phase 2 — Hadoop MapReduce/Streaming** | Architecture finale D-03, transformations Demande/Performance/OD, orchestration, tests, réconciliation, benchmark format (WordCount Java reste une preuve technique distincte) | Agrégats déterministes et réconciliés ; mode d'orchestration décrit sans ambiguïté |
| **Phase 3 — MongoDB** | Collections, index validés (`explain`), publication idempotente versionnée, requêtes | Requêtes servies, re-run sans doublon |
| **Phase 4 — API + cache Redis (obligatoire en démonstration)** | Endpoints, validation, enveloppe ; Redis dans Docker et cache-aside ; benchmark | API testée ; miss/hit, TTL/invalidation et fallback vérifiés ; benchmark documenté honnêtement |
| **Phase 5 — Prévision** | Séries horaires, baseline naïve, split chronologique, modèle candidat, MAE/RMSE | Baseline et modèle comparés sur holdout temporel, sans leakage |
| **Phase 6 — Dashboard** | 4 vues, filtres, métadonnées, avertissements (framework D-09) | Parcours de démonstration complet |
| **Phase 7 — Validation finale** | Tests E2E, réconciliation, benchmarks, rapport, soutenance, mise à jour ADR/registre | Critères V-01 à V-13 satisfaits, preuves réelles |

**Jalons de validation :**

| Jalon | Moment | Preuve attendue |
|---|---|---|
| **J0** — Faisabilité et environnement | Fin Phase 0 / début Phase 1 | Rapport de faisabilité + décisions + preuves de démarrage Docker et persistance |
| **J1** — Données propres | Fin Phase 1 | Profilage 2025 + réconciliation raw/clean/quarantine + conversion testée + WordCount Java exécuté (preuve J0/J1) |
| **J2** — Agrégats distribués | Fin Phase 2 | Sorties Hadoop comparées à un calcul de référence |
| **J3** — Service analytique | Fin Phase 4 | Requêtes MongoDB + API testée + cache Redis (Docker) mesuré |
| **J4** — Prédiction | Fin Phase 5 | MAE/RMSE baseline vs modèle sur holdout temporel |
| **J5** — Démonstration | Fin Phase 7 | Scénario complet + documentation finale |

**Priorisation MoSCoW.** *Must-have* : profilage 2025 (fait), Docker testé, HDFS/ingestion/qualité, conversion Parquet, job pilote WordCount Java, Hadoop/MongoDB, Redis déployé via Docker et démontré avec mesures, dashboard demande/performance, tests et réconciliation. *Should-have* : prévision, carte géographique, benchmark cache détaillé, monitoring des runs. *Could-have* : autres types de taxi, météo/calendrier externe, détection d'anomalies avancée, extension 2026 / 2022–2024 différé.

# 12. Décisions, ADR et gouvernance

## 12.1 Décisions retenues

- **D-01 — Périmètre 2025 uniquement** (tranchée le 2026-12-22) : 12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C ; **2022–2024 différé**. ADR-001 est `Accepted`.
- **D-02 — Docker tranché** pour le développement et l'exécution, avec la convention projet `nyc-mobility-*` (noms cibles à construire/taguer). ADR-009 est `Accepted` pour le choix Docker ; la configuration de déploiement (compose, volumes, healthchecks, ports), le dimensionnement et la validation d'exécution restent en attente.
- **WordCount Java** : job pilote séparé (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) pour valider Java/YARN/HDFS ; sans rôle analytique, non implémenté/compilé/exécuté.
- **Parquet → Hadoop Streaming** : conversion explicite nécessaire vers un format d'échange texte ; format ouvert (D-13), choisi par benchmark.
- **Conception Hadoop** : aucun nombre fixe de mappers, reducers ou jobs ; architecture candidate issue de l'analyse (D-03 ouverte).
- **Redis** : obligatoire pour la démonstration (exigence du professeur) et déployé via Docker ; cache-aside ciblé, jamais source de vérité, non requis pour la disponibilité des données (ADR-007 Accepted pour le principe).
- **Honnêteté** : aucun outil ou environnement présenté comme opérationnel sans test réel ; résultats limités aux mesures effectuées.

## 12.2 Décisions ouvertes (registre central)

| ID | Sujet | Statut | Condition pour trancher |
|---|---|---|---|
| **D-01** | Période finale | **Décidé (2026-12-22)** : 2025 uniquement ; 2022–2024 différé | — |
| **D-02** | Configuration/déploiement Docker, dimensionnement, validation d'exécution | **Décidé (Docker)** ; convention `nyc-mobility-*` — mise en œuvre à valider | Construire/taguer les images cibles, démarrer réellement et tester la persistance |
| **D-03** | Architecture MapReduce (jobs, mappers, reducers) | Ouvert | Clarification du professeur + profilage + benchmark |
| **D-04** | Dimensionnement HDFS (block, réplication, nœuds) | Ouvert | Inventaire hôte fait (2026-12-20 : 4 vCPU, ~15,5 GiB RAM) ; mesure des couches dérivées après Docker |
| **D-05** | Règles et seuils de qualité, zones 264/265 | Ouvert | Profilage complet 2025 disponible (2026-12-22) ; analyse et validation à faire |
| **D-06** | Fuseau horaire et gestion DST | Ouvert | Profilage DST 2025 disponible (11 687 fall-back / 0 spring-forward) ; confirmation guide TLC + politique documentée |
| **D-07** | Grain analytique, médiane exacte, grain OD | Ouvert | Analyse des volumes séries et décision D-03 |
| **D-08** | Schémas, clés et index MongoDB | Ouvert | Validation par `explain` sur requêtes réelles |
| **D-09** | Framework API et dashboard | Ouvert | Après contrats API et besoins d'apprentissage frontend |
| **D-10** | Paramètres Redis : TTL, invalidation, benchmark, tag d'image | **Décidé (partiel)** : Redis obligatoire en démonstration via Docker ; paramètres ouverts | Tirer l'image, mesurer, figer TTL/invalidation |
| **D-11** | Modèle, horizon et zones de prévision | Ouvert | Après examen des séries et évaluation baseline |
| **D-12** | Période de référence et seuil minimal de variation | Ouvert | Après profilage et choix des vues |
| **D-13** | Format d'échange Parquet → Streaming | Ouvert | Benchmark sur échantillon (taille, temps, parsing) |
| **D-14** | Identification et déduplication (`trip_id`) | Ouvert | Doublons 2025 mesurés (1 strict / 2 clé réduite ; contexte étendu 8 / 9) ; politique à trancher et tester |
| **D-15** | Authentification / accès API et dashboard | Ouvert | Au moment de l'API selon exposition réelle |
| **D-16** | Extension 2026 / autres taxis | **Hors périmètre initial** | Réévaluation après MVP validé |

## 12.3 Architecture Decision Records (ADR)

| ADR | Sujet | Statut |
|---|---|---|
| ADR-001 | Source, périmètre et période | **Accepted** (2026-12-22 : 2025 uniquement, 2022–2024 différés) |
| ADR-002 | Demande observée vs demande non satisfaite | Proposed |
| ADR-003 | Organisation HDFS, persistance Docker et réplication | Proposed |
| ADR-004 | Conception des traitements Hadoop MapReduce / Streaming (+ job pilote WordCount Java) | Proposed |
| ADR-005 | Schéma canonique, évolution et traçabilité | Proposed |
| ADR-006 | MongoDB pour les agrégats analytiques | Proposed |
| ADR-007 | Redis comme cache de lecture obligatoire en démonstration | **Accepted** pour le principe (paramètres ouverts) |
| ADR-008 | Prévision de la demande observée | Proposed |
| ADR-009 | Environnement d'exécution Docker et orchestration | **Accepted** (choix Docker ; déploiement/dimensionnement en attente) |

Les ADR sont dans `docs/adr/`. Une ADR `Proposed` ne devient `Accepted` qu'après validation explicite ; une ADR acceptée ne se modifie que par une nouvelle ADR ou une révision datée documentée.

# 13. Risques et mesures de maîtrise

| Risque | Probabilité | Impact | Mitigation |
|---|---|---|---|
| Changements de schéma TLC (3 variantes sur 2022–2025 ; variante C seule sur 2025) | Moyenne (Élevée si extension) | Élevé | Schéma canonique versionné, tests de schéma, manifest de version |
| Anomalies de qualité (dates hors période, durées nulles, vitesses extrêmes) | Élevée | Moyen/Élevé | Règles explicites, flags, quarantaine, profilage complet |
| Confusion demande observée / demande non satisfaite | Moyenne | Élevé | Nommage des KPI, avertissements API/dashboard, ADR-002 |
| Job pilote WordCount Java non compilé/exécuté, ou confondu avec les agrégats | Moyenne | Moyen | Tâche dédiée en Phase 1, preuve de sortie YARN/HDFS archivée séparément, libellé explicite dans specs/diagrammes |
| Environnement Docker non testé ou ressources insuffisantes | Moyenne/Élevée | Élevé | Démarrer et tester la stack tôt, volumes persistants, limites documentées |
| Parquet mal pris en charge ou conversion coûteuse | Moyenne | Élevé | Conversion explicite, benchmark, format borné par D-13 |
| Barème mapper/reducer ambigu | Moyenne | Moyen | Clarifier D-03 avant la Phase 2 ; architecture candidate documentée |
| Taille MongoDB ou lenteur des requêtes | Moyenne | Moyen | Grain agrégé, index, sous-période si nécessaire, cache mesuré |
| Médiane exacte coûteuse en MapReduce | Moyenne | Moyen | Optionnelle/différée (D-07), jamais approximée silencieusement |
| Flottants non associatifs → écarts de réconciliation | Faible/Moyenne | Moyen | Tolérance de réconciliation ou représentation déterministe documentée |
| Fuite de données futures dans la prévision | Moyenne | Élevé | Split chronologique, tests anti-leakage, revue des features |
| Bénéfice Redis limité ou image à tirer indisponible | Moyenne | Moyen (exigence de démo) | Tirer l'image officielle tôt, mesurer et documenter honnêtement, ne pas simuler de gain ; Redis non critique pour la disponibilité des données |
| Dérive documentation / implémentation | Moyenne | Moyen | Documentation source de vérité, mise à jour dans le même changement |
| Secrets ou ports exposés | Faible | Élevé | `.env` ignoré, secrets hors Git, ports loopback, pas d'exposition publique |

# 14. Livrables et organisation du dépôt

| Livrable | Emplacement | État |
|---|---|---|
| Cahier des charges (présent document) | `docs/cahier-des-charges.md` / `.pdf` | v1.2 du 2026-12-22 (périmètre 2025, profilage 2025, WordCount Java) |
| Charter, problème/KPI, faisabilité, plan de données | `docs/01` à `docs/04` | Finalisé |
| Architecture, schémas/API, plan, roadmap | `docs/05` à `docs/08` | Finalisé |
| Tests/critères de validation, registre des décisions, glossaire | `docs/09` à `docs/11` | Finalisé |
| Environnement Docker, analyse Parquet/jobs Hadoop | `docs/12`, `docs/13` | Finalisé |
| ADR-001 à ADR-009 | `docs/adr/` | Finalisé (statuts au 2026-12-22 : ADR-001 Accepted pour 2025 uniquement, ADR-007 Accepted pour le principe Redis obligatoire en démonstration, ADR-009 Accepted pour Docker, 6 Proposed) |
| Spécification Spec Kit, plan, research, data model, contrats, tâches | `specs/001-core-analytics/` | Finalisé (seules les tâches documentaires réellement faites sont cochées) |
| Diagrammes (6 SVG) | `diagrams/` (+ sources JSON versionnées dans `diagrams/sources/`) | Mis à jour le 2026-12-22 (périmètre 2025, noms cibles, WordCount Java ; XML valide ; `architecture`/`dataflow` revalidés et réexportés Archify ; revue visuelle perceptuelle non demandée) |
| Preuves de faisabilité et profilages | `reports/evidence/`, `reports/data-profile-2026-12-20.md`, `reports/data-profile-2026-12-22.md` | Profilage 2025 actif (2026-12-22) ; profil étendu conservé (différé) |
| Rapports de revue documentaire | `docs/reviews/documentation-finalization-2026-12-15.md`, `docs/reviews/documentation-consistency-pass-2026-12-15.md`, `docs/reviews/documentation-fixes-2026-12-15.md` | Traces historiques du 2026-12-15 |
| Pipeline, jobs, WordCount Java, API, dashboard, prévision | `src/`, `tests/`, `scripts/` | **À implémenter** (seul `scripts/profile_data.py` existe et a été exécuté) |

Le dépôt Git contient la documentation versionnée, y compris les **sources JSON éditables** des diagrammes Archify dans `diagrams/sources/` ; les autres artefacts locaux d'outillage (`.specify/`, `.archify/`, `.opencode/`) et les données brutes (`data/raw/`, `data/reference/`, `*.parquet`, `*.csv`) sont ignorés. La documentation distingue systématiquement **fait vérifié**, **hypothèse** et **décision ouverte**.

# 15. Conclusion

La documentation de conception est finalisée et cohérente (v1.2, 2026-12-22) : elle définit un périmètre Demand-Performance clairement borné — **2025 uniquement** (12 fichiers, 48 722 602 lignes, variante C ; 2022–2024 différé) —, des exigences fonctionnelles et non fonctionnelles tracées, une architecture distribuée justifiée (HDFS, Hadoop MapReduce/Streaming, job pilote WordCount Java, MongoDB, Redis obligatoire en démonstration via Docker, API/dashboard), un environnement Docker tranché avec convention `nyc-mobility-*` et des critères de validation mesurables.

Les points encore ouverts — architecture Hadoop exacte (D-03), format d'échange (D-13), seuils qualité (D-05), fuseau/DST (D-06), index, frameworks API/dashboard, paramètres Redis (TTL/invalidation/benchmark) et modèle de prévision — sont explicites et associés à des conditions de résolution. Aucun composant n'est présenté comme opérationnel sans test réel : construire/taguer les images cibles et démarrer la stack Docker, compiler/exécuter le job pilote WordCount Java, arbitrer les décisions à partir du profilage 2025 disponible et implémenter le pipeline par incréments avec preuves d'exécution constituent les prochaines étapes.

## Annexe — Références et glossaire minimal

**Documents de référence.** `README.md` ; `docs/01-project-charter.md` ; `docs/02-problem-and-metrics.md` ; `docs/03-data-feasibility-report.md` ; `docs/04-data-plan-and-contracts.md` ; `docs/05-architecture.md` ; `docs/06-data-schemas-and-api.md` ; `docs/07-implementation-plan.md` ; `docs/08-roadmap.md` ; `docs/09-testing-and-validation-criteria.md` ; `docs/10-open-decisions-and-risks.md` ; `docs/11-glossary.md` ; `docs/12-docker-environment.md` ; `docs/13-processing-and-parquet-analysis.md` ; `docs/adr/` ; `specs/001-core-analytics/` ; `diagrams/`.

**Glossaire minimal.**

- **Demande observée** : courses enregistrées dans les fichiers TLC, utilisées comme proxy de l'activité de déplacement en taxi jaune.
- **HDFS** : système de fichiers distribué Hadoop stockant les couches du pipeline.
- **Hadoop Streaming** : interface permettant d'exécuter des scripts mapper/reducer sur stdin/stdout dans un job MapReduce ; consomme un flux de lignes texte.
- **Parquet** : format colonne compressé des fichiers TLC sources, non lisible directement ligne par ligne par Hadoop Streaming.
- **Quarantaine** : conservation des lignes rejetées avec motif et provenance, sans suppression silencieuse.
- **Cache-aside** : stratégie où l'application consulte le cache, puis la source de vérité en cas de miss et remplit le cache.
- **`run_id` / `dataset_version` / `schema_version`** : identifiants de traçabilité d'une exécution, d'un ensemble de données figé (`yellow_2025_v001` pour le périmètre 2025) et de la version du schéma canonique.
- **WordCount Java** : job pilote MapReduce Java (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) sur corpus texte HDFS, validant Java/YARN/HDFS ; distinct des agrégats Streaming et non implémenté/compilé/exécuté à ce jour.
- **Convention `nyc-mobility-*`** : noms cibles projet des images (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-api:dev`), conteneurs (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api`) et jar (`nyc-mobility-wordcount.jar`) ; noms non encore construits/tagués/testés.
