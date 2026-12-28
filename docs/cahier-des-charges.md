<div class="cover">
  <div class="cover-kicker">Projet académique — Big Data et Bases de Données NoSQL</div>
  <h1 class="cover-title">NYC Urban Mobility<br>Demand &amp; Operational Intelligence System</h1>
  <div class="cover-subtitle">Cahier des charges — conception, exigences et architecture cible</div>
  <div class="cover-line"></div>
  <table class="cover-meta">
    <tr><td>Version</td><td>1.4 — mise à jour le 25 décembre 2026 (Missions 001 à 004 : Docker validé, étude/PoC Parquet, architecture A–F, ingestion HDFS 2025, WordCount T019a)</td></tr>
    <tr><td>Statut</td><td>Documentation de cadrage et de conception ; stack Docker de développement validée, PoC Parquet exécuté, ingestion HDFS 2025 vérifiée et job pilote WordCount Java exécuté ; pipeline analytique (étapes B–F) non implémenté (PDF à régénérer après cette mise à jour Markdown)</td></tr>
    <tr><td>Environnement retenu</td><td>Docker (D-02) — convention projet <code>nyc-mobility-*</code> ; stack de développement auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (<code>nyc-mobility-hadoop:3.5.0</code>, MongoDB 8.0, Redis <code>redis:8.8</code> volatile) ; cluster mono-nœud</td></tr>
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

Le périmètre de travail est acté **2025 uniquement** (décision D-01, 2026-12-22) : **12 fichiers Parquet**, **48 722 602 lignes**, **829 973 299 octets compressés (0,83 GB)** et **1 292 228 587 octets non compressés (1,29 GB)**, avec une seule variante de schéma (**C**, 20 colonnes). Le **profilage complet 2025** a été exécuté le 2026-12-22 (`reports/data-profile-2026-12-22.md`, preuves JSON associées), sans échantillonnage ; **2022–2024 (36 fichiers) est différé**, le profilage étendu 2022–2025 du 2026-12-20 étant conservé comme référence. L'environnement d'exécution retenu est **Docker** (décision D-02), avec la convention de nommage projet `nyc-mobility-*`. La stack de développement (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` sous `redis:8.8` volatile) a été construite, auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (Mission 001 ; `reports/evidence/mission001_docker_2026-12-25.txt`). La **Mission 002** (2026-12-25) a validé par PoC un job Java MapReduce natif lisant directement Parquet sur YARN/Hadoop 3.5.0 (Option A : fixture synthétique 120 lignes + échantillon réel limité 100 000 lignes, 0,205 % de 2025, types exacts et projection) et mesuré la conversion Option B sur 100 000 lignes (TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet, hors Hadoop Streaming), sans trancher D-03/D-13 (`docs/reviews/parquet-hadoop-ingestion-study.md`). La **Mission 004** (2026-12-25) a réalisé l'étape A : les 12 fichiers Parquet 2025 et le Taxi Zone Lookup sont chargés dans HDFS (`raw/`, `reference/`) sans modification — 48 722 602 lignes, 829 973 299 octets, SHA-256 source = HDFS — avec manifeste `SUCCEEDED` vérifié indépendamment (31 checks PASS), idempotence `ALREADY_INGESTED` et refus d'écrasement testés (`docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`, code `src/ingestion/`). Le job pilote **WordCount Java** (`poc/wordcount/`, `nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) a été compilé et exécuté avec succès sur YARN/HDFS (`application_1798188482141_0008` `SUCCEEDED`, sortie conforme). La **Mission 005** (2026-12-28) a réalisé le **socle de préparation/qualité par lots B sans règles de production** : configuration Python 3.12 (`pyproject.toml`), 5 répertoires HDFS dérivés créés et vides, harmonisation variante C → `canonical_v1` (20 champs + 5 de provenance = 25 colonnes, `source_row_number` base 0), profilage par lots (nulls/bornes/zones), lecture/écriture bornée, mécanique de classification/réconciliation pilotée par masques explicites, CLI borné (`--max-rows` obligatoire en HDFS), fixtures et 18 tests unitaires ; échantillon HDFS borné de 100 000 lignes (2 lots, réconciliation `raw == staged`, pic RSS 144,07 MiB, 4,411 s) ; aucun traitement B de production, aucune écriture `staging/`/`clean/`/`quarantine/` HDFS, aucune règle D-05/D-06/D-14 (`reports/evidence/mission005_batch_quality_2026-12-28.txt`, `docs/reviews/mission005-batch-quality-report.md`, code `src/quality/`). Aucun job analytique, aucune API et aucun dashboard n'est implémenté. L'architecture finale des jobs Hadoop (D-03), le format d'échange texte (D-13) et plusieurs règles qualité restent ouverts.

> **Limite structurante.** Les données TLC décrivent des trajets effectivement enregistrés. Elles ne mesurent ni la demande non satisfaite, ni la disponibilité des taxis. Tous les KPI et toutes les prévisions portent donc sur la **demande observée**, jamais sur la demande réelle ou latente.

| Élément | État au 25 décembre 2026 |
|---|---|
| Cadrage, architecture, ADR, spécifications Spec Kit, contrats, diagrammes | **Finalisés** (version documentaire de référence, révisée les 2026-12-22 et 2026-12-25) |
| Périmètre des données | **Acté : 2025 uniquement** (D-01, ADR-001 Accepted) ; 12 fichiers, 48 722 602 lignes ; 2022–2024 différé |
| Faisabilité des données | **Vérifiée** sur métadonnées des 12 fichiers 2025 et 3 fichiers complets (dont 2025-01) |
| Profilage complet 2025 | **Fait** le 2026-12-22 (V-02) — `reports/data-profile-2026-12-22.md` ; profil étendu 2022–2025 du 2026-12-20 conservé (différé) |
| Environnement Docker | **Retenu** (D-02) ; stack de développement `nyc-mobility-hadoop:3.5.0` / MongoDB 8.0 / Redis `redis:8.8` construite, auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (Mission 001) ; cluster mono-nœud |
| Étude et PoC de lecture Parquet (Mission 002) | **Réalisés le 2026-12-25** : Option A Java MapReduce natif (`ParquetInputFormat`/`parquet-hadoop 1.15.2`) validée sur YARN/Hadoop 3.5.0 (fixture 120 lignes + échantillon réel limité 100 000 lignes ; types exacts, projection -9,4 %) ; Option B mesurée localement sur 100 000 lignes (TSV 6,10× / CSV 6,03× / JSONL 23,31× ; TSV recommandé si Streaming) ; rapport `docs/reviews/parquet-hadoop-ingestion-study.md`, preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt` |
| Ingestion HDFS 2025 (Mission 004) | **Réalisée et vérifiée le 2026-12-25** : 12 fichiers Parquet 2025 + Taxi Zone Lookup dans HDFS (48 722 602 lignes, 829 973 299 octets), manifeste `run_20261225T225052Z_3b7f14` `SUCCEEDED` vérifié indépendamment (31 checks PASS), idempotence et refus d'écrasement testés ; code `src/ingestion/` |
| Job pilote WordCount Java | **Réalisé le 2026-12-25 (Mission 004, T019a)** : compilé (`poc/wordcount/`, `nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) et exécuté sur YARN/HDFS (`application_1798188482141_0008` `SUCCEEDED`, sortie conforme sous `validation/wordcount/`) ; preuve technique distincte des agrégats |
| Socle B par lots (Mission 005) | **Réalisé le 2026-12-28 sans règles de production** : harmonisation variante C → `canonical_v1` (25 colonnes), profilage par lots, lecture/écriture bornée, mécanique de partition/réconciliation, CLI d'échantillon borné, fixtures, 18 tests unitaires ; 5 répertoires HDFS dérivés créés et vides ; échantillon HDFS borné 100 000 lignes (`raw == staged`, pic RSS 144,07 MiB) ; aucune règle D-05/D-06/D-14, aucune écriture HDFS dérivée |
| Pipeline analytique, jobs Hadoop, MongoDB applicatif, API, dashboard, prévision | **Non implémentés** (infrastructure Docker/HDFS/YARN/MongoDB/Redis validée, couche A ingérée, socle B partiel ; règles qualité/features/publication B, jobs C, service E, API/dashboard/prévision à développer ; MongoDB/Redis sans code applicatif) |
| Redis | **Obligatoire en démonstration** (exigence du professeur) ; image officielle `redis:8.8` locale, conteneur `nyc-mobility-redis` validé le 2026-12-25 en **cache volatile sans persistance AOF/RDB** (volatilité approuvée par l'humain) ; TTL/invalidation/benchmark à définir |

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
| Lecture Parquet pour Hadoop : Option A Java native (PoC validé) si Java MapReduce, sinon conversion explicite Parquet → format d'échange texte (Option B, D-13 ouverte) | Demande non satisfaite, disponibilité des taxis |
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
- L'étape A (ingestion HDFS 2025 + lookup) et le job pilote WordCount Java sont réalisés et vérifiés le 2026-12-25 (Mission 004) ; le socle B par lots est réalisé et testé le 2026-12-28 (Mission 005) sans règles de production ni écriture HDFS dérivée ; aucun pipeline analytique complet (étapes B de production à F) n'a été exécuté et aucun résultat d'agrégation ou de prévision n'existe à ce stade.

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
| **FR-021** | Convertir les enregistrements valides de Parquet vers un format d'échange texte compatible Hadoop Streaming (D-13), avec comptage `exchange_rows` et tests de contrat ; les mappers Streaming ne lisent pas directement Parquet. *(Si Hadoop Streaming est retenu ; l'Option A Java MapReduce native validée par le PoC Mission 002 du 2026-12-25 lit directement Parquet sans échange texte et est recommandée si les jobs passent en Java — alternative soumise à validation humaine, D-03/D-13 ouvertes.)* |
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

**Décision retenue : Docker** pour le développement et l'exécution. Inventaire réel des bases locales effectué le 15 décembre 2026 ; **convention projet** : images `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0` construites, image `nyc-mobility-api:dev` à créer, image officielle `redis:8.8` locale ; conteneurs `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` déployés, auditée et validés par 10 tests réels le 2026-12-25 (`docs/reviews/audit-infrastructure-docker-2026-12-25.md`, preuves `reports/evidence/mission001_docker_2026-12-25.txt`) ; `nyc-mobility-api` reste à créer. La stack est stabilisée (entrypoint SIGTERM, garde `ALLOW_NAMENODE_FORMAT=1` approuvée, `restart: unless-stopped`, `stop_grace_period: 30s`, limites mémoire, healthcheck HDFS+YARN, Redis volatile). L'override systemd `TimeoutStopSec>=60s` est **à examiner, non appliqué** (`docs/12-docker-environment.md` §3.8).

| Base / image locale inspectée | État | Informations observées |
|---|---|---|
| Hadoop 3.5.0 configurée pseudo-distribuée (base de l'image cible `nyc-mobility-hadoop:3.5.0`) | Présente | Hadoop 3.5.0, JDK 17, `hdfs://localhost:9000`, RF=1, block 128 MiB, YARN local, `hadoop-streaming-3.5.0.jar` présent |
| `apache/hadoop:3.5.0` | Présente | Image amont Hadoop 3.5.0, non pseudo-distribuée prête à l'emploi |
| `mongo:8.0` (base de l'image cible `nyc-mobility-mongodb:8.0`) | Présente | MongoDB 8.0.38 |
| `python:3.14-slim` | Présente | Base Python 3.14 slim (`pyarrow` non vérifié) |
| `ubuntu:24.04` | Présente | Base Ubuntu |
| Redis | **Validée (infrastructure)** | Image officielle `redis:8.8` locale, conteneur `nyc-mobility-redis` healthy, **cache volatile sans persistance AOF/RDB** (volatilité approuvée par l'humain le 2026-12-25 ; volume historique `redis_data` conservé non monté) ; TTL/invalidation/benchmark ouverts (D-10) |
| Mission 002 — PoC lecture Parquet | **Validé sur YARN** | Job Java map-only `poc/parquet-hadoop/` (`parquet-hadoop 1.15.2`, JDK 17, jar shaded 15 Mo compilé hors image) exécuté sur Hadoop 3.5.0/YARN le 2026-12-25 : fixture synthétique 120 lignes + échantillon réel limité 100 000 lignes, types/NULL/timestamps/doubles exacts, projection 11/20 colonnes (-9,4 % d'octets Parquet lus) ; rapport `docs/reviews/parquet-hadoop-ingestion-study.md` |

L'architecture Docker mise en place comprend un réseau bridge dédié, des volumes nommés (7 volumes projet conservés) pour le NameNode/DataNode HDFS et `/data/db` MongoDB, un service `nyc-mobility-redis` (`redis:8.8`, cache volatile), des healthchecks HDFS+YARN et une séparation entre configuration de développement et de démonstration. Composants Hadoop nécessaires : HDFS, YARN, MapReduce/Streaming, JDK 17 ; pas de Hive, Spark ni HBase. L'image `nyc-mobility-hadoop:3.5.0` contient JDK 17 et Hadoop 3.5.0 mais **ni Maven ni jars Parquet** et n'a pas d'accès à Maven Central : le jar shaded du PoC Mission 002 a été compilé hors conteneur (JDK 17 + Maven 3.9.11) puis copié via `docker cp` et soumis par `hadoop jar`. Le job pilote **WordCount Java** (`poc/wordcount/`, `nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) a été compilé hors conteneur (JDK 17 + Maven) et exécuté sur YARN/HDFS le 2026-12-25 (Mission 004, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme).

> **Limite importante.** La stack de développement est **opérationnelle et validée par 10 tests réels le 2026-12-25** (HDFS/YARN, MongoDB, Redis, persistance, redémarrage), mais reste **mono-nœud** (RF=1, pas de tolérance aux pannes multi-nœuds) ; les données 2025 + lookup sont chargées et vérifiées dans HDFS le 2026-12-25 (Mission 004) et le job pilote WordCount Java est exécuté sur YARN/HDFS ; le PoC Parquet est une validation de lecture map-only (fixture 120 lignes + échantillon réel limité 100 000 lignes), pas un job analytique ; le socle B par lots est testé sur fixtures et échantillon borné (Mission 005, sans règles de production ni écriture HDFS dérivée) ; aucun pipeline analytique complet (B de production à F), aucune API ni dashboard n'existe.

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
| `quarantine/` | Lignes rejetées avec motif et provenance | Parquet recommandé (types et motifs conservés) ; format exact à confirmer, indépendant de D-13 (échange Streaming uniquement) |
| `features/exchange/` | Enregistrements texte destinés à Hadoop Streaming | Format d'échange ouvert (D-13) |
| `aggregates/` | Agrégats produits par `dataset_version` | JSONL/TSV |
| `runs/{run_id}/` | Manifest, paramètres, métriques, statut | JSON |
| `validation/wordcount/` | Corpus texte et sortie du job pilote WordCount Java (validation technique, hors couches analytiques) | Texte |

Le partitionnement proposé est `year=YYYY/month=MM/` pour raw/staging/clean. Le dimensionnement (block size, réplication, nœuds) reste ouvert (D-04) jusqu'à l'inventaire des ressources Docker et la mesure des couches dérivées ; la configuration de l'image (`RF=1`, 128 MiB) est un point de départ de développement. Pour 2025 : 12 blocs si chaque fichier mensuel est stocké séparément à 128 MiB (7 si concaténé), 20 blocs à 64 MiB ; stockage brut seul RF=2 ≈ 1,66 GB, RF=3 ≈ 2,49 GB (hors couches dérivées).

## 8.4 Parquet, Hadoop MapReduce / Streaming et architecture des jobs

**Contrainte technique clarifiée.** Hadoop Streaming standard consomme un flux de lignes texte ; il ne lit pas directement des fichiers Parquet. **Si Hadoop Streaming Python est retenu**, une **étape de conversion explicite Parquet → format d'échange texte** est nécessaire entre `clean/` et Hadoop Streaming ; le format d'échange (JSON Lines, TSV ou hybride) reste ouvert (D-13). **Alternative validée par la Mission 002 (2026-12-25)** : un job **Java MapReduce natif** (`ParquetInputFormat`/`GroupReadSupport`, `parquet-hadoop 1.15.2`, jar shaded 15 Mo, build Maven hors image) lit directement les Parquet sans échange texte ; le PoC a été exécuté avec succès sur YARN/Hadoop 3.5.0 sur une fixture synthétique de 120 lignes et un échantillon réel limité de 100 000 lignes (0,205 % de 2025), avec NULL, timestamps microsecondes et 400 000 doubles vérifiés bit à bit, et une projection 11/20 colonnes réduisant les octets Parquet lus de 9,4 %. La conversion Option B mesurée localement sur le même échantillon (3 passes, hors Streaming) donne TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet, round-trip exact sous conventions explicites, CSV ambigu vide/NULL ; **TSV** est recommandé si Streaming est conservé. Recommandation Mission 002 : **Option A si les jobs passent en Java MapReduce, sinon Option B avec TSV** ; D-03/D-13 restent ouvertes et la validation humaine est requise (`docs/reviews/parquet-hadoop-ingestion-study.md`, preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt`). Dans tous les cas, les lignes invalides ne sont jamais envoyées aux mappers ; leur trace reste en quarantaine.

**D-03 ouverte : aucun nombre de mappers, de reducers ou de jobs n'est figé a priori.** La conception distingue la fonction logique de mapping, la classe mapper, la tâche mapper, le job MapReduce, la fonction logique de réduction et la tâche reducer. Les responsabilités analytiques à couvrir sont :

1. **Demande observée** : comptage des pickups par clé `(hour_start, pickup_location_id)`.
2. **Performance** : compteurs et sommes additives par `(hour_start, pickup_location_id)` (durée, distance, vitesse valide, flags) ; moyennes dérivées après réduction ; jamais de moyenne de moyennes.
3. **Flux OD** : comptage par `(period_grain, period_start, origine, destination)`.

**Architecture candidate issue de l'analyse** (à confirmer après profilage, benchmark et clarification éventuelle avec le professeur) :

- **Hors Hadoop (Python)** : profilage, harmonisation, qualité/quarantaine, features, manifest de run ; conversion Parquet → échange texte **uniquement si Option B/Streaming** (si Option A Java native, la qualité produit un Parquet propre relu directement par Java, ou est portée en Java — D-03).
- **Job candidat A** : Demande + Performance sur la clé commune `(hour_start, pickup_location_id)`, opérations additives, combiner possible ; moyennes calculées après réduction ; lit les trajets valides du flux d'échange (Option B) ou directement Parquet (Option A).
- **Job candidat B** : flux OD sur une clé séparée à plus forte cardinalité ; grain journalier proposé (D-07).
- **Variante composite** : si une contrainte pédagogique l'exige, un job unique à clés préfixées (`D|`, `P|`, `O|`) sans modifier les contrats logiques.

Les options jobs indépendants, jobs chaînés, clés préfixées, map-only, combiner et partitionnement/skew ont été évaluées dans `docs/13-processing-and-parquet-analysis.md` et ADR-004. **La médiane n'est pas additive** : elle est soit omise explicitement (`median_duration_min: null`), soit calculée par une méthode exacte dédiée ; aucune approximation silencieuse n'est autorisée. Les sommes de flottants n'étant pas strictement associatives, une tolérance de réconciliation ou une représentation déterministe est documentée.

**Job pilote WordCount Java (validation Java/YARN/HDFS).** En complément des agrégats Streaming, un job MapReduce classique écrit en Java (`org.nycmobility.WordCount`, API `org.apache.hadoop.mapreduce`, JDK 17), packagé en `nyc-mobility-wordcount.jar`, consomme un corpus texte HDFS et écrit des paires `mot\toccurrences` dans un répertoire HDFS de validation. Commande exécutée : `hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount /data/nyc_mobility/validation/wordcount/input /data/nyc_mobility/validation/wordcount/output`. Il ne consomme pas le flux d'échange Parquet, ne produit ni `demand_hourly_zone`, ni `performance_hourly_zone`, ni `od_flows`, n'est pas publié dans MongoDB et ne tranche pas D-03. **Statut : implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (Mission 004, T019a)** — `application_1798188482141_0008` `SUCCEEDED`, sortie conforme ; rapport `docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt` §7.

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

Champs techniques obligatoires : `schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version`, `trip_id` technique (stratégie D-14), features temporelles (`pickup_date`, `pickup_hour`, `pickup_dow`, `pickup_month`), `duration_minutes`, `estimated_speed_mph`, `quality_flags`, `is_valid`, `quarantine_reasons`. **Socle B Mission 005 (2026-12-28)** : le staging effectif contient les 20 champs canoniques nullables + les 5 champs de provenance non nuls (`schema_version`, `source_file`, `source_row_number` base 0, `run_id`, `dataset_version`) = 25 colonnes ; `trip_id` (D-14) et les features temporelles (D-06) sont exclus du staging ; `clean_schema()` et `quarantine_schema()` existent dans `src/quality/partition.py` sans classification de production exécutée.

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
| **V-13** | Environnement Docker opérationnel et persistant | Démarrage réel, logs, HDFS/MongoDB testés, redémarrage avec volumes conservés, job pilote WordCount Java exécuté via `hadoop jar` | **Fait pour la stack de développement (2026-12-25)** : infrastructure validée par 10 tests réels (`reports/evidence/mission001_docker_2026-12-25.txt`), PoC Java map-only de lecture Parquet exécuté sur YARN (Mission 002), données 2025 + lookup ingérés dans HDFS et job pilote WordCount Java `SUCCEEDED` (`reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; configuration de démonstration/API à créer |

## 10.3 Tests spécifiques attendus

- **Données** : colonnes/types canoniques, casse `airport_fee`, `cbd_congestion_fee`, bornes temporelles, contraintes durée/distance, intégrité référentielle 1..265, doublons/`trip_id`, distinction des couches, conversion Parquet si Option B (échappement, déterminisme, `exchange_rows`) ou lecture native Parquet si Option A (types/NULL/timestamps/doubles exacts, projection, lignes valides uniquement — PoC Mission 002 : 410 puis 400 000 doubles vérifiés bit à bit).
- **WordCount Java** *(fait le 2026-12-25, Mission 004)* : compilation de `nyc-mobility-wordcount.jar` (JDK 17, classe `org.nycmobility.WordCount`), chargement d'un corpus texte dans HDFS, soumission `hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount <input_hdfs> <output_hdfs>`, vérification du comptage attendu (mots et occurrences) et journalisation de la commande, de la sortie et du statut YARN (`application_1798188482141_0008` `SUCCEEDED`, 14 occurrences conformes) ; preuve technique séparée des agrégats Streaming (`reports/evidence/mission004_hdfs_ingestion_2025.txt` §7).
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
| **Phase 0 — Cadrage** | Faisabilité, décisions (D-01 tranchée 2025, D-02 Docker), Spec Kit, ADR, analyse Parquet/jobs, profilage 2025 (réalisé le 2026-12-22) ; benchmark format, clarification D-03, test Docker (**fait le 2026-12-25, Mission 001**) | D-01 actée, D-02 Docker retenu, profilage 2025 exploité pour figer D-05/D-06/D-14 |
| **Phase 1 — Docker, ingestion, qualité, WordCount pilote** | Compose dev (noms `nyc-mobility-*`), test réel HDFS/YARN/MongoDB (**fait, Mission 001**), structure HDFS complète (`raw/`/`reference/`/`runs/` **Mission 004** ; `staging/`/`clean/`/`quarantine/`/`features/exchange/`/`aggregates/` créés vides **Mission 005**), chargement raw/reference 2025, manifest (**fait, Mission 004**), job pilote WordCount Java (**fait, Mission 004**), socle B par lots sans règles de production (**fait, Mission 005** : harmonisation variante C, profilage, réconciliation sur fixtures, 18 tests, échantillon HDFS borné) ; restent règles qualité/quarantaine de production, écriture HDFS dérivée, features, manifeste de préparation, conversion Parquet → échange | Stack Docker et WordCount Java prouvés, ingestion 2025 rejouable (fait), socle B testé sur échantillon borné (fait) ; restent réconciliation de production vérifiée et flux d'échange compté |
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
| **J1** — Données propres | Fin Phase 1 | Profilage 2025 (fait) + ingestion HDFS 2025 (faite) + WordCount Java exécuté (fait, Mission 004) + socle B et réconciliation mécanique testés sur fixtures/échantillon borné (fait, Mission 005) ; réconciliation raw/clean/quarantine de production et conversion/lecture native restent à faire |
| **J2** — Agrégats distribués | Fin Phase 2 | Sorties Hadoop comparées à un calcul de référence |
| **J3** — Service analytique | Fin Phase 4 | Requêtes MongoDB + API testée + cache Redis (Docker) mesuré |
| **J4** — Prédiction | Fin Phase 5 | MAE/RMSE baseline vs modèle sur holdout temporel |
| **J5** — Démonstration | Fin Phase 7 | Scénario complet + documentation finale |

**Priorisation MoSCoW.** *Must-have* : profilage 2025 (fait), Docker testé (fait), HDFS/ingestion 2025 (étape A faite, socle B fait Mission 005, qualité de production à faire), conversion Parquet ou lecture native, job pilote WordCount Java (fait, Mission 004), Hadoop/MongoDB, Redis déployé via Docker et démontré avec mesures, dashboard demande/performance, tests et réconciliation. *Should-have* : prévision, carte géographique, benchmark cache détaillé, monitoring des runs. *Could-have* : autres types de taxi, météo/calendrier externe, détection d'anomalies avancée, extension 2026 / 2022–2024 différé.

# 12. Décisions, ADR et gouvernance

## 12.1 Décisions retenues

- **D-01 — Périmètre 2025 uniquement** (tranchée le 2026-12-22) : 12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C ; **2022–2024 différé**. ADR-001 est `Accepted`.
- **D-02 — Docker tranché** pour le développement et l'exécution, avec la convention projet `nyc-mobility-*`. ADR-009 est `Accepted` pour le choix Docker ; la stack de développement (compose, volumes, healthchecks) a été construite, auditée, stabilisée et validée par 10 tests réels le 2026-12-25 ; la garde `ALLOW_NAMENODE_FORMAT=1` est approuvée par l'humain ; l'override systemd `TimeoutStopSec>=60s` est à examiner (non appliqué) ; le dimensionnement D-04 et la configuration de démonstration restent à faire.
- **WordCount Java** : job pilote séparé (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) pour valider Java/YARN/HDFS ; sans rôle analytique, implémenté, compilé et exécuté le 2026-12-25 (Mission 004, `application_1798188482141_0008` `SUCCEEDED`).
- **Parquet → Hadoop** : si Streaming Python est retenu, conversion explicite nécessaire vers un format d'échange texte (D-13 ouverte) ; la Mission 002 (2026-12-25) a validé un PoC Java MapReduce natif lisant directement Parquet sur YARN/Hadoop 3.5.0 (Option A) et mesuré la conversion sur 100 000 lignes (Option B : TSV recommandé parmi les formats mesurés) ; recommandation soumise à validation humaine, aucune décision tranchée.
- **Conception Hadoop** : aucun nombre fixe de mappers, reducers ou jobs ; architecture candidate issue de l'analyse (D-03 ouverte, y compris Streaming Python vs Java MapReduce).
- **Redis** : obligatoire pour la démonstration (exigence du professeur) et déployé via Docker ; cache-aside ciblé, jamais source de vérité, non requis pour la disponibilité des données (ADR-007 Accepted pour le principe).
- **Honnêteté** : aucun outil ou environnement présenté comme opérationnel sans test réel ; résultats limités aux mesures effectuées.

## 12.2 Décisions ouvertes (registre central)

| ID | Sujet | Statut | Condition pour trancher |
|---|---|---|---|
| **D-01** | Période finale | **Décidé (2026-12-22)** : 2025 uniquement ; 2022–2024 différé | — |
| **D-02** | Configuration/déploiement Docker, dimensionnement, validation d'exécution | **Décidé (Docker)** ; stack de développement validée par 10 tests réels le 2026-12-25 ; dimensionnement D-04 et configuration de démonstration ouverts | Mesurer les couches dérivées ; override systemd à examiner |
| **D-03** | Architecture MapReduce (jobs, mappers, reducers) | Ouvert | Clarification du professeur (Hadoop Streaming Python vs Java MapReduce accepté) + profilage + benchmark |
| **D-04** | Dimensionnement HDFS (block, réplication, nœuds) | Ouvert | Inventaire hôte fait (2026-12-20 : 4 vCPU, ~15,5 GiB RAM) ; mesure des couches dérivées après Docker |
| **D-05** | Règles et seuils de qualité, zones 264/265 | Ouvert | Profilage complet 2025 disponible (2026-12-22) ; analyse et validation à faire |
| **D-06** | Fuseau horaire et gestion DST | Ouvert | Profilage DST 2025 disponible (11 687 fall-back / 0 spring-forward) ; confirmation guide TLC + politique documentée |
| **D-07** | Grain analytique, médiane exacte, grain OD | Ouvert | Analyse des volumes séries et décision D-03 |
| **D-08** | Schémas, clés et index MongoDB | Ouvert | Validation par `explain` sur requêtes réelles |
| **D-09** | Framework API et dashboard | Ouvert | Après contrats API et besoins d'apprentissage frontend |
| **D-10** | Paramètres Redis : TTL, invalidation, benchmark, tag d'image | **Décidé (partiel)** : Redis obligatoire en démonstration via Docker ; paramètres ouverts | Tirer l'image, mesurer, figer TTL/invalidation |
| **D-11** | Modèle, horizon et zones de prévision | Ouvert | Après examen des séries et évaluation baseline |
| **D-12** | Période de référence et seuil minimal de variation | Ouvert | Après profilage et choix des vues |
| **D-13** | Format d'échange Parquet → Streaming (ou lecture native sans échange) | Ouvert | Benchmark Mission 002 partiel (conversion locale sur 100 000 lignes : TSV 6,10× / CSV 6,03× / JSONL 23,31× ; Option A Java native validée par PoC) ; validation humaine + parsing Streaming à compléter |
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
| Job pilote WordCount Java confondu avec les agrégats ou preuve non traçée | Faible (exécuté le 2026-12-25) | Moyen | Preuve de sortie YARN/HDFS archivée séparément (`mission004_hdfs_ingestion_2025.txt` §7), libellé explicite dans specs/diagrammes |
| Environnement Docker ou ressources insuffisantes | Faible (stack validée par 10 tests réels le 2026-12-25 ; cluster mono-nœud) | Élevé | Volumes persistants, limites mémoire documentées, healthchecks HDFS+YARN, override systemd à examiner (`docs/12` §3.8) |
| Parquet mal pris en charge ou conversion coûteuse | Faible/Moyenne | Élevé | Lecture native Java validée par PoC Mission 002 (Hadoop 3.5.0, types exacts, projection -9,4 %) ; sinon conversion explicite bornée par D-13 (TSV recommandé parmi les formats mesurés), benchmark |
| Barème mapper/reducer ambigu | Moyenne | Moyen | Clarifier D-03 avant la Phase 2 ; architecture candidate documentée |
| Taille MongoDB ou lenteur des requêtes | Moyenne | Moyen | Grain agrégé, index, sous-période si nécessaire, cache mesuré |
| Médiane exacte coûteuse en MapReduce | Moyenne | Moyen | Optionnelle/différée (D-07), jamais approximée silencieusement |
| Flottants non associatifs → écarts de réconciliation | Faible/Moyenne | Moyen | Tolérance de réconciliation ou représentation déterministe documentée |
| Fuite de données futures dans la prévision | Moyenne | Élevé | Split chronologique, tests anti-leakage, revue des features |
| Bénéfice Redis limité ou cache volatile (image `redis:8.8` et conteneur validés le 2026-12-25) | Moyenne | Moyen (exigence de démo) | Mesurer et documenter honnêtement, ne pas simuler de gain ; Redis non critique pour la disponibilité des données ; TTL/invalidation à définir (D-10) |
| Dérive documentation / implémentation | Moyenne | Moyen | Documentation source de vérité, mise à jour dans le même changement |
| Secrets ou ports exposés | Faible | Élevé | `.env` ignoré, secrets hors Git, ports loopback, pas d'exposition publique |

# 14. Livrables et organisation du dépôt

| Livrable | Emplacement | État |
|---|---|---|
| Cahier des charges (présent document) | `docs/cahier-des-charges.md` / `.pdf` | v1.5 du 2026-12-28 (Markdown à jour : Missions 001 à 005) ; **PDF à régénérer depuis le Markdown** |
| Charter, problème/KPI, faisabilité, plan de données | `docs/01` à `docs/04` | Finalisé (révisé 2026-12-25 : Missions 002 et 004) |
| Architecture, schémas/API, plan, roadmap | `docs/05` à `docs/08` | Finalisé (révisé 2026-12-25 : Missions 002, 003 et 004) |
| Tests/critères de validation, registre des décisions, glossaire | `docs/09` à `docs/11` | Finalisé (révisé 2026-12-25 : Missions 001 à 004) |
| Environnement Docker, analyse Parquet/jobs Hadoop | `docs/12`, `docs/13` | Finalisé (révisé 2026-12-25 : Missions 001, 002 et 004) |
| ADR-001 à ADR-009 | `docs/adr/` | Finalisé (statuts au 2026-12-25 : ADR-001 Accepted pour 2025 uniquement, ADR-007 Accepted pour le principe Redis obligatoire en démonstration, ADR-009 Accepted pour Docker, ADR-004 reste Proposed après l'étude Mission 002, 6 Proposed) |
| Spécification Spec Kit, plan, research, data model, contrats, tâches | `specs/001-core-analytics/` | Finalisé (seules les tâches exécutées et vérifiées sont cochées ; Mission 004 : T019a/T022/T023 ; Mission 005 : T020/T021/T025, T024/T029 partielles ; T008/T012/T013 remises non cochées car D-03/D-05/D-06/D-13 ouvertes ; T018/T019/T030 en attente D-03/D-13) |
| Diagrammes (6 SVG) | `diagrams/` (+ sources JSON versionnées dans `diagrams/sources/`) | Mis à jour le 2026-12-22 (périmètre 2025, noms cibles, WordCount Java ; XML valide ; `architecture`/`dataflow` revalidés et réexportés Archify ; revue visuelle perceptuelle non demandée) |
| Preuves de faisabilité, profilages et missions | `reports/evidence/`, `reports/data-profile-2026-12-20.md`, `reports/data-profile-2026-12-22.md` | Profilage 2025 actif (2026-12-22) ; preuves Mission 001 (`mission001_docker_2026-12-25.txt`, `mission001_host_start_stop_analysis_2026-12-25.txt`), Mission 002 (`mission002_parquet_poc_2026-12-25.txt`), Mission 004 (`mission004_hdfs_ingestion_2025.txt`) et Mission 005 (`mission005_batch_quality_2026-12-28.txt` + 3 JSON) |
| Rapports de revue et d'étude | `docs/reviews/` | `audit-infrastructure-docker-2026-12-25.md` (Mission 001), `parquet-hadoop-ingestion-study.md` (Mission 002), `mission004-hdfs-ingestion-report.md` (Mission 004), `mission005-batch-quality-report.md` (Mission 005), revues documentaires 2026-12-15 (traces) |
| PoC de lecture Parquet et WordCount Java | `poc/parquet-hadoop/`, `poc/wordcount/` | Code reproductible versionnable (`pom.xml`, sources Java, corpus, scripts, README) ; jar et cibles `target/` ignorés par Git ; WordCount compilé et exécuté le 2026-12-25 (T019a) |
| Pipeline analytique, jobs, API, dashboard, prévision | `src/`, `tests/`, `scripts/` | **Partiellement implémenté** : `src/ingestion/` (étape A, Mission 004), `src/quality/` (socle B sans règles de production, Mission 005, 18 tests unitaires dans `tests/unit/`) et `scripts/profile_data.py` existent ; restent à créer `src/features/` (features D-06 et conversion D-13), jobs analytiques C (`src/hadoop/`), MongoDB (`src/mongodb/`), API/cache (`src/api/`, `src/cache/`), prévision (`src/forecasting/`), dashboard (`src/dashboard/`), tests d'intégration/contrat et règles qualité de production |

Le dépôt Git contient la documentation versionnée, y compris les **sources JSON éditables** des diagrammes Archify dans `diagrams/sources/` ; les autres artefacts locaux d'outillage (`.specify/`, `.archify/`, `.opencode/`) et les données brutes (`data/raw/`, `data/reference/`, `*.parquet`, `*.csv`) sont ignorés. La documentation distingue systématiquement **fait vérifié**, **hypothèse** et **décision ouverte**.

# 15. Conclusion

La documentation de conception est finalisée et cohérente (v1.5, 2026-12-28) : elle définit un périmètre Demand-Performance clairement borné — **2025 uniquement** (12 fichiers, 48 722 602 lignes, variante C ; 2022–2024 différé) —, des exigences fonctionnelles et non fonctionnelles tracées, une architecture distribuée justifiée (HDFS, Hadoop MapReduce/Streaming, job pilote WordCount Java, MongoDB, Redis obligatoire en démonstration via Docker, API/dashboard), un environnement Docker tranché avec convention `nyc-mobility-*` et des critères de validation mesurables. La stack Docker de développement est validée par 10 tests réels le 2026-12-25 ; la Mission 002 du 2026-12-25 a validé un PoC Java MapReduce natif lisant directement Parquet sur YARN/Hadoop 3.5.0 et mesuré la conversion Option B sur 100 000 lignes, sans trancher D-03/D-13 ; la Mission 003 a formalisé l'architecture A–F ; la Mission 004 du 2026-12-25 a chargé et vérifié les 12 fichiers 2025 + lookup dans HDFS (manifeste `SUCCEEDED`, idempotence, refus d'écrasement) et exécuté le job pilote WordCount Java (`SUCCEEDED`) ; la Mission 005 du 2026-12-28 a livré le socle B par lots (harmonisation variante C 25 colonnes, profilage, réconciliation, fixtures, 18 tests, échantillon HDFS borné 100 000 lignes, répertoires HDFS dérivés créés et vides) sans règles de production, sans écriture HDFS dérivée et sans job analytique.

Les points encore ouverts — architecture Hadoop exacte (D-03, notamment Streaming Python vs Java MapReduce), format d'échange ou lecture native sans échange (D-13), seuils qualité (D-05), fuseau/DST (D-06), index, frameworks API/dashboard, paramètres Redis (TTL/invalidation/benchmark) et modèle de prévision — sont explicites et associés à des conditions de résolution. Aucun composant n'est présenté comme opérationnel sans test réel : l'ingestion HDFS 2025, le job pilote WordCount Java (Mission 004) et le socle B par lots (Mission 005, sans règles de production) étant réalisés, les prochaines étapes sont de valider humainement la recommandation Mission 002 (Option A si Java MapReduce, sinon Option B avec TSV) et trancher les décisions bloquantes (D-03/D-13/D-05/D-06/D-14), puis d'implémenter les règles qualité et la production B (écriture HDFS `staging/`/`clean/`/`quarantine/`, features, manifeste de préparation) et le reste du pipeline par incréments avec preuves d'exécution (réconciliation `raw_rows = valid_rows + rejected_rows`, agrégats, MongoDB, API/cache, prévision, dashboard).

## Annexe — Références et glossaire minimal

**Documents de référence.** `README.md` ; `docs/01-project-charter.md` ; `docs/02-problem-and-metrics.md` ; `docs/03-data-feasibility-report.md` ; `docs/04-data-plan-and-contracts.md` ; `docs/05-architecture.md` ; `docs/06-data-schemas-and-api.md` ; `docs/07-implementation-plan.md` ; `docs/08-roadmap.md` ; `docs/09-testing-and-validation-criteria.md` ; `docs/10-open-decisions-and-risks.md` ; `docs/11-glossary.md` ; `docs/12-docker-environment.md` ; `docs/13-processing-and-parquet-analysis.md` ; `docs/adr/` ; `specs/001-core-analytics/` ; `diagrams/`.

**Glossaire minimal.**

- **Demande observée** : courses enregistrées dans les fichiers TLC, utilisées comme proxy de l'activité de déplacement en taxi jaune.
- **HDFS** : système de fichiers distribué Hadoop stockant les couches du pipeline.
- **Hadoop Streaming** : interface permettant d'exécuter des scripts mapper/reducer sur stdin/stdout dans un job MapReduce ; consomme un flux de lignes texte.
- **Parquet** : format colonne compressé des fichiers TLC sources, non lisible directement ligne par ligne par Hadoop Streaming ; lisible directement par un job Java MapReduce natif (`ParquetInputFormat`/`parquet-hadoop`, validé par le PoC Mission 002).
- **Quarantaine** : conservation des lignes rejetées avec motif et provenance, sans suppression silencieuse.
- **Cache-aside** : stratégie où l'application consulte le cache, puis la source de vérité en cas de miss et remplit le cache.
- **`run_id` / `dataset_version` / `schema_version`** : identifiants de traçabilité d'une exécution, d'un ensemble de données figé (`yellow_2025_v001` pour le périmètre 2025) et de la version du schéma canonique.
- **WordCount Java** : job pilote MapReduce Java (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) sur corpus texte HDFS, validant Java/YARN/HDFS ; distinct des agrégats Streaming et implémenté, compilé et exécuté le 2026-12-25 (Mission 004, `application_1798188482141_0008` `SUCCEEDED`).
- **Convention `nyc-mobility-*`** : noms projet des images (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0` construites et validées ; `nyc-mobility-api:dev` à créer), conteneurs (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` validés ; `nyc-mobility-api` à créer) et jar (`nyc-mobility-wordcount.jar` construit et exécuté le 2026-12-25 ; `nyc-mobility-parquet-poc.jar` jar du PoC Mission 002, non analytique).
