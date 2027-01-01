<div class="cover">
  <div class="cover-kicker">Projet académique — Big Data et Bases de Données NoSQL</div>
  <h1 class="cover-title">NYC Urban Mobility<br>Demand &amp; Operational Intelligence System</h1>
  <div class="cover-subtitle">Cahier des charges — conception, exigences et architecture cible</div>
  <div class="cover-line"></div>
  <table class="cover-meta">
    <tr><td>Version</td><td>1.9 — mise à jour le 31 décembre 2026 (Missions 011–014 : API FastAPI 8 endpoints, cache Redis TTL 300 s, dashboard 5 vues dont Forecast, prévision horaire 24 h par zone `seasonal_blend_v1` publiée dans `forecast_hourly_zone`, 6 288 docs rétrospectifs 2025 ; 157 tests unitaires Python, 20 intégrations opt-in, 45 tests frontend, 37 tests JUnit, 5 tests HDFS ; diagrammes 6/6 régénérés le 2026-12-31 ; migration Kiri à venir pour la démo publique ; PDF v1.9)</td></tr>
    <tr><td>Statut</td><td>Documentation de cadrage, de conception et d'exécution vérifiée : stack Docker de développement validée, PoC Parquet exécuté, ingestion HDFS 2025 vérifiée, job pilote WordCount Java exécuté, socle B et règles de production exécutés, Lab B permanent double profil HDFS validé, <strong>pipeline analytique A–D exécuté en Mission 009 (2026-12-29)</strong> : préparation B (48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés), Job A/Job B Java MapReduce natif Parquet (1 430 167 clés heure×zone, 4 349 888 clés OD, réconciliation `sum=48 720 153`), publication MongoDB idempotente (265 zones, 8 `explain` IXSCAN) ; <strong>décisions D-01 à D-16 closes définitivement (Mission 010, 2026-12-30)</strong> ; <strong>API FastAPI, cache Redis, dashboard 5 vues et prévision D-11 implémentés et vérifiés en Missions 011–014 (2026-12-31)</strong> (8 endpoints, 45 tests frontend, vérification Playwright réelle 25/25, `forecast_hourly_zone` 6 288 docs) ; <strong>migration Kiri (URL publique de démo) à venir</strong> (`docs/17`) ; <strong>PDF v1.9 régénéré depuis ce Markdown le 2026-12-31</strong></td></tr>
    <tr><td>Environnement retenu</td><td>Docker (D-02) — convention projet <code>nyc-mobility-*</code> ; stack de développement auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (<code>nyc-mobility-hadoop:3.5.0</code>, MongoDB 8.0, Redis <code>redis:8.8</code> volatile) ; cluster mono-nœud</td></tr>
    <tr><td>Périmètre</td><td>NYC TLC Yellow Taxi — Demand-Performance — 2025 uniquement (12 fichiers, 48 722 602 lignes, D-01/D-16) ; 2022–2024, 2026 et autres types de taxi hors MVP</td></tr>
    <tr><td>Dépôt</td><td>github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform</td></tr>
  </table>
  <div class="cover-note">Document de référence pour la validation du projet et le démarrage de l'implémentation. Les faits mesurés, les hypothèses, les décisions closes et les conditions résiduelles y sont distingués explicitement.</div>
</div>

<!-- TOC -->

# 1. Résumé exécutif

Le projet **NYC Urban Mobility Demand & Operational Intelligence System** vise à concevoir une plateforme Big Data batch exploitant les historiques de courses **NYC TLC Yellow Taxi** pour analyser la **demande observée** (courses enregistrées) et la **performance des trajets** à New York, puis exposer des agrégats analytiques et des prévisions dans un tableau de bord.

La plateforme cible s'articule autour de quatre briques technologiques demandées par le cours :

- **HDFS** pour le stockage distribué des couches brutes, harmonisées, valides, en quarantaine, features et agrégats ;
- **Hadoop MapReduce Java natif lisant directement Parquet** (D-03/D-13, Option A retenue) pour les agrégations distribuées (Job A Demande+Performance, Job B OD), complété par un **job pilote WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) validant Java/YARN/HDFS ;
- **MongoDB** comme base NoSQL documentaire de service pour les agrégats analytiques versionnés (six collections, D-08) ;
- **Redis** comme cache-aside **obligatoire pour la démonstration** (exigence du professeur), déployé via Docker, dérivé/volatil/non critique, jamais source de vérité ; TTL 300 s, clé avec `run_id` actif, fallback MongoDB ; cache, tests et benchmark réel exécutés en Mission 012 (D-10).

Le périmètre de travail est acté **Yellow Taxi 2025 uniquement** (décisions D-01 et D-16) : **12 fichiers Parquet**, **48 722 602 lignes**, **829 973 299 octets compressés (0,83 GB)** et **1 292 228 587 octets non compressés (1,29 GB)**, avec une seule variante de schéma (**C**, 20 colonnes). Le **profilage complet 2025** a été exécuté le 2026-12-22 (`reports/data-profile-2026-12-22.md`, preuves JSON associées), sans échantillonnage ; **2022–2024 (36 fichiers), 2026 et les autres types de taxi sont hors MVP**, le profilage étendu 2022–2025 du 2026-12-20 étant conservé comme référence. L'environnement d'exécution retenu est **Docker Compose** (décision D-02), avec la convention de nommage projet `nyc-mobility-*`. La stack de développement (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` sous `redis:8.8` volatile) a été construite, auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (Mission 001 ; `reports/evidence/mission001_docker_2026-12-25.txt`). La **Mission 002** (2026-12-25) a validé par PoC un job Java MapReduce natif lisant directement Parquet sur YARN/Hadoop 3.5.0 (Option A : fixture synthétique 120 lignes + échantillon réel limité 100 000 lignes, 0,205 % de 2025, types exacts et projection) et mesuré la conversion Option B sur 100 000 lignes (TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet, hors Hadoop Streaming) (`docs/reviews/parquet-hadoop-ingestion-study.md`). La **Mission 004** (2026-12-25) a réalisé l'étape A : les 12 fichiers Parquet 2025 et le Taxi Zone Lookup sont chargés dans HDFS (`raw/`, `reference/`) sans modification — 48 722 602 lignes, 829 973 299 octets, SHA-256 source = HDFS — avec manifeste `SUCCEEDED` vérifié indépendamment (31 checks PASS), idempotence `ALREADY_INGESTED` et refus d'écrasement testés (`docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`, code `src/ingestion/`). Le job pilote **WordCount Java** (`poc/wordcount/`, `nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) a été compilé et exécuté avec succès sur YARN/HDFS (`application_1798188482141_0008` `SUCCEEDED`, sortie conforme). La **Mission 005** (2026-12-28) a réalisé le **socle de préparation/qualité par lots B sans règles de production** : configuration Python 3.12 (`pyproject.toml`), 5 répertoires HDFS dérivés créés et vides, harmonisation variante C → `canonical_v1` (20 champs + 5 de provenance = 25 colonnes, `source_row_number` base 0), profilage par lots (nulls/bornes/zones), lecture/écriture bornée, mécanique de classification/réconciliation pilotée par masques explicites, CLI borné (`--max-rows` obligatoire en HDFS), fixtures et 18 tests unitaires ; échantillon HDFS borné de 100 000 lignes (2 lots, réconciliation `raw == staged`, pic RSS 144,07 MiB, 4,411 s) ; aucun traitement B de production, aucune écriture `staging/`/`clean/`/`quarantine/` HDFS (`reports/evidence/mission005_batch_quality_2026-12-28.txt`, `docs/reviews/mission005-batch-quality-report.md`, code `src/quality/`). La **Mission 008** (2026-12-28) a validé un cluster labo B (2 DataNodes, RF=2, blocksize 1 MiB, petit corpus synthétique) puis l'a arrêté. La **Mission 008-A** (2026-12-29) a enregistré les **décisions D-01 à D-16** : D-03/D-13 Option A Java MapReduce natif Parquet (Job A Demande+Performance, Job B OD, pas de conversion texte de production, nombre de mappers/reducers non figé) ; D-04 deux configurations explicites ; D-05/D-06/D-14 rejet minimal/flags, `America/New_York` avec fall-back fusionné, provenance `source_file + source_row_number` et hash candidat doublon ; D-07 grains heure×zone/jour×OD et `median_duration_min=null` ; D-08 six collections/index/`explain` ; D-09 FastAPI + React/TypeScript + Recharts (Streamlit exclu) ; D-10 cache-aside Redis TTL initial 300 s/clé `run_id` actif/fallback MongoDB ; D-11 prévision 24 h/baselines t-24 h et t-168 h ; D-12 variation période précédente/référence nulle → `null`/< 20 pickups → pourcentage masqué ; D-15 MVP local sans auth. **Mission 009 (2026-12-29)** : préparation B de production, jobs Java MapReduce natif Parquet Job A/Job B (12 maps / 2 reduces), validation/réconciliation et publication MongoDB idempotente exécutés sur les 48 722 602 lignes 2025 ; **Mission 010 (2026-12-30)** : audit global et clôture technique définitive D-03/D-13/T008 (aucune validation externe requise). **Missions 011–014 (2026-12-30/31)** : API FastAPI lecture seule 8 endpoints, cache-aside Redis avec fallback et benchmark réel, dashboard React/TypeScript/Recharts 5 vues (dont Forecast), prévision horaire 24 h par zone `seasonal_blend_v1` (séries DST, baselines t-24 h/t-168 h, split chronologique strict, évaluation MAE/RMSE, 9 contrôles anti-leakage) publiée dans `forecast_hourly_zone` (6 288 documents rétrospectifs 2025, aucune prévision 2026), endpoint `/api/v1/analytics/forecast` caché Redis et vue Forecast avec mention obligatoire 2025≠2026 ; 157 tests unitaires Python, 20 intégrations opt-in, 45 tests frontend, lint/build OK, vérification réelle 25/25 ; rapports `docs/reviews/mission014-forecasting-report.md`, preuves `reports/evidence/mission014/` ; **migration Kiri (URL publique de démonstration en classe) planifiée mais non exécutée** (`docs/17-migration-kiri-demonstration-publique.md`).

> **Limite structurante.** Les données TLC décrivent des trajets effectivement enregistrés. Elles ne mesurent ni la demande non satisfaite, ni la disponibilité des taxis. Tous les KPI et toutes les prévisions portent donc sur la **demande observée**, jamais sur la demande réelle ou latente.

| Élément | État au 30 décembre 2026 |
|---|---|
| Cadrage, architecture, ADR, spécifications Spec Kit, contrats, diagrammes | **Finalisés** (version documentaire de référence, décisions D-01 à D-16 enregistrées le 2026-12-29, Mission 008-A) |
| Périmètre des données | **Acté : Yellow Taxi 2025 uniquement** (D-01/D-16, ADR-001 Accepted) ; 12 fichiers, 48 722 602 lignes ; 2022–2024, 2026 et autres types de taxi hors MVP |
| Faisabilité des données | **Vérifiée** sur métadonnées des 12 fichiers 2025 et 3 fichiers complets (dont 2025-01) |
| Profilage complet 2025 | **Fait** le 2026-12-22 (V-02) — `reports/data-profile-2026-12-22.md` ; profil étendu 2022–2025 du 2026-12-20 conservé (différé) |
| Environnement Docker | **Retenu** (D-02) ; stack de développement `nyc-mobility-hadoop:3.5.0` / MongoDB 8.0 / Redis `redis:8.8` construite, auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (Mission 001) ; cluster mono-nœud |
| Étude et PoC de lecture Parquet (Mission 002) | **Réalisés le 2026-12-25** : Option A Java MapReduce natif (`ParquetInputFormat`/`parquet-hadoop 1.15.2`) validée sur YARN/Hadoop 3.5.0 (fixture 120 lignes + échantillon réel limité 100 000 lignes ; types exacts, projection -9,4 %) ; Option B mesurée localement sur 100 000 lignes (TSV 6,10× / CSV 6,03× / JSONL 23,31× ; TSV recommandé si Streaming) ; rapport `docs/reviews/parquet-hadoop-ingestion-study.md`, preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt` |
| Ingestion HDFS 2025 (Mission 004) | **Réalisée et vérifiée le 2026-12-25** : 12 fichiers Parquet 2025 + Taxi Zone Lookup dans HDFS (48 722 602 lignes, 829 973 299 octets), manifeste `run_20261225T225052Z_3b7f14` `SUCCEEDED` vérifié indépendamment (31 checks PASS), idempotence et refus d'écrasement testés ; code `src/ingestion/` |
| Job pilote WordCount Java | **Réalisé le 2026-12-25 (Mission 004, T019a)** : compilé (`poc/wordcount/`, `nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) et exécuté sur YARN/HDFS (`application_1798188482141_0008` `SUCCEEDED`, sortie conforme sous `validation/wordcount/`) ; preuve technique distincte des agrégats |
| Socle B par lots (Mission 005) et production (Mission 009) | **Socle réalisé le 2026-12-28** (harmonisation variante C 25 colonnes, profilage par lots, partition/réconciliation, CLI borné, fixtures) ; **règles D-05/D-06/D-14 implémentées et exécutées en Mission 009** (`src/quality/policy.py`, `prepare_production.py`) : 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés, staging/clean/quarantine HDFS, 813,1 s, pic RSS 247,6 MiB ; **87 tests unitaires Python, 37 tests JUnit Java et 5 tests d'intégration HDFS** après compléments post-audit (2026-12-30) |
| Décisions D-01 à D-16 | **Closes définitivement (Mission 010, 2026-12-30)** dans `docs/10-open-decisions-and-risks.md`, ADR, specs et contrats ; D-03/D-13 closes sur critères techniques, T008 close ; aucune condition académique externe ; décision approuvée ≠ fonctionnalité implémentée |
| Lab B permanent (Missions 008/008-B) | **Validé et laissé healthy (2026-12-29)** : 1 master + 2 workers, 2 DataNodes LIVE, 2 NodeManagers RUNNING, 10 volumes `lab_*`, RF=2 logique sur hôte unique, profil A métier 128 MiB par défaut et profil B expérimental 1 MiB par surcharge explicite ; utilisé pour le pipeline A–D Mission 009 |
| Pipeline analytique, jobs Hadoop, MongoDB | **Implémentés et exécutés (Mission 009)** : B de production, Job A Demande+Performance et Job B OD Java natifs Parquet, validation/réconciliation, publication MongoDB versionnée/idempotente (`nyc_mobility` : 1 430 167 demand, 1 430 167 performance, 4 349 888 od_flows, 265 zones, `pipeline_runs` SUCCEEDED) ; 8 `explain` IXSCAN |
| API, dashboard, cache Redis applicatif, prévision | **Implémentés et vérifiés (Missions 011–014, 2026-12-31)** : API FastAPI lecture seule 8 endpoints, cache-aside Redis TTL 300 s avec fallback et benchmark réel, dashboard React/TypeScript/Recharts 5 vues (dont Forecast), prévision 24 h D-11 `seasonal_blend_v1` publiée (`forecast_hourly_zone`, 6 288 docs rétrospectifs 2025) ; 157 tests unitaires Python, 20 intégrations opt-in, 45 tests frontend, vérification réelle 25/25 ; **migration Kiri (URL publique de démo) à venir** |
| Redis | **Obligatoire en démonstration** (exigence du professeur) ; image officielle `redis:8.8` locale, conteneur `nyc-mobility-redis` validé le 2026-12-25 en **cache volatile sans persistance AOF/RDB** ; **D-10 implémentée et benchmarkée (Mission 012)** : cache-aside TTL 300 s, clé avec `run_id` actif, fallback MongoDB, `reports/evidence/mission012-redis-benchmark.json` |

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
7. Démontrer le rôle et l'apport de HDFS, Hadoop MapReduce Java natif (lecture directe Parquet, D-03/D-13), MongoDB et Redis dans une architecture cohérente, et valider la chaîne Java/YARN/HDFS avec un job pilote WordCount Java.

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
| **Yellow Taxi 2025 uniquement** (12 fichiers, 48 722 602 lignes, variante C) — D-01/D-16 ; 2022–2024, 2026 et autres types hors MVP | Extension 2026, 2022–2024, autres types de taxi (D-16) |
| Ingestion Parquet brute immuable + Taxi Zone Lookup | Streaming temps réel Kafka |
| Profilage 2025, harmonisation du schéma (variante C active ; mapping A/B pour extension différée), qualité, quarantaine motivée | Détection de fraude, tarification dynamique |
| Features temporelles et de trajet | GPS continu, trafic routier temps réel |
| Lecture directe Parquet par **Java MapReduce natif** (`ParquetInputFormat`, D-03/D-13, Option A retenue) ; aucune conversion texte de production | Demande non satisfaite, disponibilité des taxis |
| **Job A Demande+Performance** et **Job B OD** en Java natif (D-03/D-07), nombre de mappers/reducers non figé + job pilote WordCount Java (validation Java/YARN/HDFS) | Optimisation mathématique de flotte |
| Six collections MongoDB versionnées et idempotentes + index validés par `explain("executionStats")` (D-08) | Application mobile |
| API **FastAPI** de lecture analytique + dashboard **React/TypeScript + Recharts** 5 vues (D-09, Streamlit exclu) | Modèle de prévision imposé a priori |
| Cache Redis obligatoire en démonstration, cache-aside TTL initial 300 s, clé `run_id` actif, fallback MongoDB (D-10) | Redis comme dépendance obligatoire de toutes les requêtes ou source de vérité |
| Prévision horaire par zone à 24 h : baselines naïve t-24 h et saisonnière t-168 h, modèle complexe seulement si justifié (D-11) | |

# 5. Données et faisabilité

## 5.1 Sources officielles

- **Yellow Taxi Trip Records** : fichiers mensuels Parquet sur le CDN officiel TLC — `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_YYYY-MM.parquet`.
- **Taxi Zone Lookup** : `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv`.
- **Documentation TLC** : `https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page`.

Les fichiers Parquet bruts sont téléchargés localement dans `data/` et **ne sont jamais versionnés dans Git** ; **exception** : le snapshot du Taxi Zone Lookup `data/reference/taxi_zone_lookup.csv` (12 331 octets, 265 zones, SHA-256 `1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed`) est **versionné par Git** (provenance TLC, licence explicite non déclarée — détail dans [`../data/README.md`](../data/README.md)).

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

Le **profilage complet 2025** du 2026-12-22 (12 fichiers, 48 722 602 lignes) mesure notamment : **2 235** incohérences dures (`dropoff < pickup`), **544 069** durées égales à 0, **1 402 958** distances égales à 0 (2,8795 % ; **0** distance `NULL`, **0** distance négative), **371 657** lignes avec PU ou DO en zone 264/265 (PU 103 043, DO 324 266), **27 846** lignes extrêmes (durée > 6 h ou distance > 100 mi ou vitesse > 100 mph), 14 916 durées > 6 h, 352 durées > 24 h, 12 242 vitesses > 100 mph, **29** pickups hors 2025, **214** pickups hors mois du fichier, **11 611 894** `passenger_count` NULL (égaux aux lignes `payment_type=0`), **2 848 620** fares négatifs, **973 721** `total_amount` négatifs, **1 doublon strict** (2025-07 ; 2 sur clé réduite) et **11 687** pickups dans l'heure DST fall-back de novembre (0 spring-forward). Quantiles 2025 : durée médiane 13,48 min / p99 70,85 ; distance 1,85 mi / p99 19,55 ; vitesse 9,49 mph / p99 34,45. **D-05, D-06 et D-14 sont décidées le 2026-12-29** (rejet minimal + flags + sous-ensembles valides + seuils configurables justifiés par profilage ; `America/New_York`, fall-back fusionné dans le bucket mural ; provenance `source_file + source_row_number`, hash candidat doublon) ; ces mesures éclairent la mise en œuvre ; les règles D-05/D-06/D-14 sont implémentées et exécutées en Mission 009 (`src/quality/policy.py`, `prepare_production.py`).

## 5.5 Limites de preuve et état local

- Le corpus complet présent localement dans `data/raw/yellow_taxi/` couvre 2022–2025 (48 fichiers, ignorés par Git) et le lookup est dans `data/reference/` ; **seuls les 12 fichiers 2025** constituent le périmètre actif, les 36 fichiers 2022–2024 étant différés.
- Le **profilage complet 2025** (doublons, nulls financiers, distributions, quantiles, zones 264/265, DST) a été exécuté le 2026-12-22 : `reports/data-profile-2026-12-22.md` et `reports/evidence/data_profile_2026-12-22.json` (V-02, script `scripts/profile_data.py`, DuckDB 2.0.1, 178,2 s) ; il porte sur les 12 fichiers 2025, hors pipeline Hadoop. Le profilage étendu 2022–2025 du 2026-12-20 est conservé pour les années différées.
- L'étape A (ingestion HDFS 2025 + lookup) et le job pilote WordCount Java sont réalisés et vérifiés le 2026-12-25 (Mission 004) ; le socle B par lots est réalisé et testé le 2026-12-28 (Mission 005) sans règles de production ni écriture HDFS dérivée ; le cluster labo B a été validé le 2026-12-28 (Mission 008) puis rendu permanent en double profil HDFS le 2026-12-29 (Mission 008-B : profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB/RF=2 par surcharge explicite ; `docs/15-lab-b-reference-and-experimentation.md`) ; les décisions D-01 à D-16 sont closes le 2026-12-29 (Mission 008-A) ; **la Mission 009 (2026-12-29) a exécuté la préparation B de production, les jobs Java MapReduce natifs Parquet Job A/Job B et la publication MongoDB sur les 48 722 602 lignes 2025** (48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés ; 1 430 167 clés heure×zone, 4 349 888 clés OD ; `sum=48 720 153` réconcilié ; base `nyc_mobility`) ; **Missions 011–014 (2026-12-30/31)** : API FastAPI lecture seule 8 endpoints (dont `forecast`), cache Redis applicatif avec fallback et benchmark réel, dashboard React/TypeScript/Recharts 5 vues, prévision D-11 publiée dans `forecast_hourly_zone` (6 288 docs rétrospectifs 2025) et `explain` revalidé sur les requêtes API réelles ; migration Kiri (URL publique de démo) à venir (`docs/17`).

# 6. Exigences fonctionnelles

Les exigences ci-dessous constituent le contrat fonctionnel du système. Elles sont détaillées dans `specs/001-core-analytics/spec.md` et ses contrats.

| Réf. | Exigence fonctionnelle |
|---|---|
| **FR-001** | Ingérer les fichiers TLC Yellow Taxi retenus (Parquet) et le Taxi Zone Lookup dans HDFS `raw/` et `reference/` sans modifier les originaux. |
| **FR-002** | Harmoniser la variante C (2025, active) vers le schéma canonique documenté et versionné ; le mapping des variantes A/B reste défini pour l'extension différée 2022–2024. |
| **FR-003** | Profiler les fichiers (lignes, nulls, bornes temporelles, zones, distributions) et produire un rapport versionné. |
| **FR-004** | Appliquer les règles de qualité **D-05** (rejet minimal : timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période ; flags conservés : durées très longues, distances/vitesses extrêmes, montants négatifs, valeurs nulles, zones inconnues ; sous-ensembles valides par métrique ; seuils configurables justifiés par profilage) et écrire toute ligne rejetée en quarantaine avec motif et provenance. |
| **FR-005** | Journaliser pour chaque run `run_id`, `dataset_version`, `schema_version`, fichiers source, comptages lus/harmonisés/valides/flaggés/rejetés, paramètres et statut ; provenance `source_file + source_row_number` (D-14). |
| **FR-006** | Calculer le volume de pickups observés par heure × zone de pickup (`demand_hourly_zone`, D-07). |
| **FR-007** | Calculer durées, distances et vitesses estimées par heure × zone de pickup (`performance_hourly_zone`) à partir des sommes et comptages (moyennes = sommes/comptages, jamais moyenne de moyennes ; `median_duration_min = null` dans le MVP, D-07). |
| **FR-008** | Calculer les flux origine-destination au grain **jour × origine × destination** (`od_flows`, D-07). |
| **FR-009** | Exécuter les traitements distribués via **Java MapReduce natif lisant directement Parquet** (D-03/D-13) : **Job A Demande+Performance** clé `(hour_start, pickup_location_id)`, **Job B OD** clé `(period_grain, period_start, origin, destination)` ; 12 maps / 2 reduces mesurés en Mission 009 ; implémenté et exécuté ; **D-03/D-13 closes définitivement (Mission 010)**, aucune condition académique externe. |
| **FR-010** | Respecter des contrats de clé/valeur documentés et produire des sorties structurées/documentées, déterministes et compatibles validation/publication Python (JSONL possible pour agrégats intermédiaires ; tolérance numérique documentée si nécessaire). |
| **FR-011** | Publier les agrégats dans MongoDB de manière idempotente et versionnée (`run_id`, `dataset_version`) dans les **six collections D-08** (`pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`), clés/index alignés contrats puis validés par `explain("executionStats")`. |
| **FR-012** | Exposer une **API FastAPI** (D-09) validant et bornant les filtres (dates, zones, borough, granularité, pagination), avec enveloppe de métadonnées, avertissements et règle de variation **D-12** (période précédente de même durée ; référence nulle → `null` ; volume de référence < 20 pickups → pourcentage masqué, valeurs absolues conservées). |
| **FR-013** | Déployer Redis via Docker et implémenter un cache-aside **D-10** (clés `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` avec `run_id` actif, **TTL initial 300 s**, MongoDB source de vérité, **fallback MongoDB**) ; Redis est obligatoire pour la démonstration exigée par le professeur, dérivé/volatil/non critique et jamais source de vérité. |
| **FR-014** | Mesurer hit/miss et latence cache vs MongoDB sur un workload répétable **avec l'API et des requêtes réelles** (benchmark différé à l'implémentation, D-10). |
| **FR-015** | Construire les séries horaires par zone, inspecter trous/saisonnalités, comparer les **baselines naïve (même heure jour précédent, t-24 h) et saisonnière (même heure semaine précédente, t-168 h)** pour une **prévision horaire par zone à 24 h** (D-11), avec évaluation chronologique sans fuite et MAE/RMSE ; modèle plus complexe seulement s'il est justifié. |
| **FR-016** | Publier les prévisions dans `forecast_hourly_zone` avec `model_version`. |
| **FR-017** | Proposer un dashboard **React/TypeScript + Recharts** (D-09, Streamlit exclu) avec les vues Overview, Demand, Performance, Forecast, filtres et métadonnées de run/période ; API **FastAPI** ; **sécurité locale D-15** (MVP sans auth, API/frontend sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin). |
| **FR-018** | Afficher dans l'API et le dashboard que les volumes représentent des courses enregistrées (demande observée), pas la demande non satisfaite. |
| **FR-019** | Rendre configurables et documentés les seuils de qualité (D-05), la politique temporelle (D-06) et les paramètres restants (bornes API, politique RF), sans valeur cachée ni seuil inventé. |
| **FR-020** | Conserver la traçabilité source → clean → agrégats → MongoDB (fichier source, ligne source, `run_id`, `dataset_version`, `schema_version`) ; **D-14** : `source_file + source_row_number`, hash = détection de candidats doublons seulement, aucune suppression automatique sans règle métier, ingestion et publication idempotentes. |
| **FR-021** | **D-13** : les jobs Java lisent **directement les Parquet valides** de `clean/` via `ParquetInputFormat` ; aucune conversion systématique des 48,7 M lignes en TSV/CSV/JSONL ; sorties analytiques structurées/documentées compatibles validation/publication Python (JSONL possible pour agrégats intermédiaires si contrats existants). La conversion `exchange_rows` ne concerne que le repli historique non retenu (D-03/D-13 closes). |
| **FR-022** | Distinguer explicitement brut, harmonisé, valide, rejeté/quarantaine et feature calculée ; documenter les conditions de vérification de `raw_rows = valid_rows + rejected_rows`. |
| **FR-023** | Fournir un job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, classe `org.nycmobility.WordCount`, soumission `hadoop jar ... org.nycmobility.WordCount <input> <output>`) exécuté sur un corpus texte HDFS pour valider Java/YARN/HDFS ; distinct des jobs Java analytiques, il ne produit aucune donnée analytique publiée. |
| **FR-024** | Appliquer la règle de variation **D-12** : période précédente de même durée ; référence nulle → variation `null` ; volume de référence < 20 pickups → pourcentage masqué, valeurs absolues conservées (seuil 20 = règle initiale d'affichage). |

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
| **NFR-008** | Distinguer faits vérifiés, hypothèses, décisions closes et conditions résiduelles ; ne présenter aucun outil ou environnement comme opérationnel sans test réel ; décision approuvée ≠ fonctionnalité implémentée. |
| **NFR-009** | Architecture cohérente entre README, ADR, specs, contrats, diagrammes et registre ; Redis est obligatoire pour la démonstration (via Docker, cache-aside D-10 mesuré), dérivé/volatil/non critique et jamais requis pour la disponibilité des données ; **D-15** : MVP local sans auth sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs/admin. |

# 8. Architecture et choix techniques

## 8.1 Vue d'ensemble

L'architecture est une chaîne batch reproductible : ingestion et contrôle qualité côté Python, stockage distribué HDFS, agrégations **Java MapReduce natif lisant directement Parquet** (Job A Demande+Performance, Job B OD ; D-03/D-13), persistance analytique MongoDB (six collections, D-08), API **FastAPI** et dashboard **React/TypeScript + Recharts** (D-09), plus un job pilote **WordCount Java** pour valider Java/YARN/HDFS. Redis est déployé dans Docker et s'insère comme cache-aside **D-10** obligatoire pour la démonstration (TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB), dérivé/volatil/non critique. Le périmètre actif est **Yellow Taxi 2025 uniquement** (12 fichiers, 48,7 M lignes, variante C ; D-01/D-16).

![Architecture logique cible](../diagrams/architecture.svg)

*Figure 1 — Architecture logique cible (étapes A–D exécutées en Missions 004/009 ; étapes E/F API, cache applicatif, prévision, dashboard restantes).*

## 8.2 Environnement d'exécution Docker (D-02)

**Décision retenue : Docker Compose** pour le développement et l'exécution locale (D-02). Inventaire réel des bases locales effectué le 15 décembre 2026 ; **convention projet** : images `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0` construites, image `nyc-mobility-api:dev` à créer, image officielle `redis:8.8` locale ; conteneurs `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` déployés, auditée et validés par 10 tests réels le 2026-12-25 (`docs/reviews/audit-infrastructure-docker-2026-12-25.md`, preuves `reports/evidence/mission001_docker_2026-12-25.txt`) ; `nyc-mobility-api` reste à créer. La stack est stabilisée (entrypoint SIGTERM, garde `ALLOW_NAMENODE_FORMAT=1` approuvée, `restart: unless-stopped`, `stop_grace_period: 30s`, limites mémoire, healthcheck HDFS+YARN, Redis volatile). L'override systemd `TimeoutStopSec>=60s` est **à examiner, non appliqué** (`docs/12-docker-environment.md` §3.8). **D-04** distingue la configuration métier/dev (blocksize 128 MiB, RF adapté à l'environnement, politique RF documentée) de la configuration **labo B** (blocksize 1 MiB, RF=2, petit corpus synthétique, validée puis arrêtée le 2026-12-28, Mission 008) ; block size, input splits et nombre de reducers sont trois notions distinctes ; aucun déploiement mono-hôte ne démontre la tolérance aux pannes physiques.

| Base / image locale inspectée | État | Informations observées |
|---|---|---|
| Hadoop 3.5.0 configurée pseudo-distribuée (base de l'image cible `nyc-mobility-hadoop:3.5.0`) | Présente | Hadoop 3.5.0, JDK 17, `hdfs://localhost:9000`, RF=1, block 128 MiB, YARN local, `hadoop-streaming-3.5.0.jar` présent |
| `apache/hadoop:3.5.0` | Présente | Image amont Hadoop 3.5.0, non pseudo-distribuée prête à l'emploi |
| `mongo:8.0` (base de l'image cible `nyc-mobility-mongodb:8.0`) | Présente | MongoDB 8.0.38 |
| `python:3.14-slim` | Présente | Base Python 3.14 slim (`pyarrow` non vérifié) |
| `ubuntu:24.04` | Présente | Base Ubuntu |
| Redis | **Validée (infrastructure)** | Image officielle `redis:8.8` locale, conteneur `nyc-mobility-redis` healthy, **cache volatile sans persistance AOF/RDB** (volatilité approuvée par l'humain le 2026-12-25 ; volume historique `redis_data` conservé non monté) ; **D-10** : cache-aside TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB, benchmark différé avec l'API réelle |
| Mission 002 — PoC lecture Parquet | **Validé sur YARN** | Job Java map-only `poc/parquet-hadoop/` (`parquet-hadoop 1.15.2`, JDK 17, jar shaded 15 Mo compilé hors image) exécuté sur Hadoop 3.5.0/YARN le 2026-12-25 : fixture synthétique 120 lignes + échantillon réel limité 100 000 lignes, types/NULL/timestamps/doubles exacts, projection 11/20 colonnes (-9,4 % d'octets Parquet lus) ; rapport `docs/reviews/parquet-hadoop-ingestion-study.md` |

L'architecture Docker mise en place comprend un réseau bridge dédié, des volumes nommés (7 volumes projet conservés) pour le NameNode/DataNode HDFS et `/data/db` MongoDB, un service `nyc-mobility-redis` (`redis:8.8`, cache volatile), des healthchecks HDFS+YARN et une séparation entre configuration de développement et de démonstration. Composants Hadoop nécessaires : HDFS, YARN, MapReduce/Streaming, JDK 17 ; pas de Hive, Spark ni HBase. L'image `nyc-mobility-hadoop:3.5.0` contient JDK 17 et Hadoop 3.5.0 mais **ni Maven ni jars Parquet** et n'a pas d'accès à Maven Central : le jar shaded du PoC Mission 002 a été compilé hors conteneur (JDK 17 + Maven 3.9.11) puis copié via `docker cp` et soumis par `hadoop jar`. Le job pilote **WordCount Java** (`poc/wordcount/`, `nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) a été compilé hors conteneur (JDK 17 + Maven) et exécuté sur YARN/HDFS le 2026-12-25 (Mission 004, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme).

> **Limite importante.** La stack de développement est **opérationnelle et validée par 10 tests réels le 2026-12-25** (HDFS/YARN, MongoDB, Redis, persistance, redémarrage), mais reste **mono-nœud** (RF=1, pas de tolérance aux pannes physiques) ; les données 2025 + lookup sont chargées et vérifiées dans HDFS le 2026-12-25 (Mission 004) et le job pilote WordCount Java est exécuté sur YARN/HDFS ; le PoC Parquet est une validation de lecture map-only (fixture 120 lignes + échantillon réel limité 100 000 lignes), pas un job analytique ; le socle B par lots est testé sur fixtures et échantillon borné (Mission 005, sans règles de production ni écriture HDFS dérivée) ; le Lab B permanent (2 DataNodes, RF=2, hôte physique unique, 1 master + 2 workers) a été validé en double profil HDFS le 2026-12-29 (Mission 008-B : profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB/RF=2 par surcharge explicite ; `docs/15-lab-b-reference-and-experimentation.md`) ; les décisions D-01 à D-16 sont closes le 2026-12-29 ; **Mission 009 (2026-12-29) : pipeline B de production → Job A/Job B Java Parquet → validation/réconciliation → publication MongoDB exécuté sur 2025** ; aucune API, aucun dashboard, aucun cache Redis applicatif ni prévision n'existe encore.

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
| `features/exchange/` | Enregistrements texte destinés à Hadoop Streaming — **repli historique uniquement**, hors MVP (D-13 : lecture directe Parquet) | Format d'échange TSV si repli Streaming (non retenu) |
| `aggregates/` | Agrégats produits par `dataset_version` | JSONL/TSV |
| `runs/{run_id}/` | Manifest, paramètres, métriques, statut | JSON |
| `validation/wordcount/` | Corpus texte et sortie du job pilote WordCount Java (validation technique, hors couches analytiques) | Texte |

Le partitionnement proposé est `year=YYYY/month=MM/` pour raw/staging/clean. **D-04** : configuration métier/dev blocksize **128 MiB** + RF adapté à l'environnement (politique RF documentée, pas de tolérance aux pannes physiques sur un seul hôte) ; configuration **labo B** blocksize **1 MiB** + RF=2 pour petit corpus synthétique ; les couches dérivées restent à mesurer pour affiner le dimensionnement ; ne pas confondre block size, input splits et nombre de reducers. Pour 2025 : 12 blocs si chaque fichier mensuel est stocké séparément à 128 MiB (7 si concaténé), 20 blocs à 64 MiB ; stockage brut seul RF=2 ≈ 1,66 GB, RF=3 ≈ 2,49 GB (hors couches dérivées).

## 8.4 Parquet, Java MapReduce natif et architecture des jobs

**Décision D-03/D-13 (closes définitivement, Mission 010) : lecture directe Parquet par Java MapReduce natif, exécutée en Mission 009.** Hadoop Streaming standard ne lit pas directement Parquet ; une conversion texte n'est nécessaire que dans ce repli historique. **Option A retenue** : jobs **Java MapReduce natifs** (`ParquetInputFormat`/`GroupReadSupport`, `parquet-hadoop 1.15.2`, jar shaded 15 Mo, build Maven hors image) lisant directement les Parquet valides de `clean/`, validée par le PoC Mission 002 sur YARN/Hadoop 3.5.0 (fixture 120 lignes + échantillon réel 100 000 lignes, NULL/timestamps/doubles exacts, projection 11/20 colonnes −9,4 % d'octets lus ; `docs/reviews/parquet-hadoop-ingestion-study.md`). **Aucune conversion texte de production des 48,7 M lignes** (JSONL possible pour agrégats intermédiaires si contrats existants). La conversion Option B (TSV 6,10× / CSV 6,03× / JSONL 23,31×, mesurée localement sur 100 000 lignes) ne reste qu'une étude de repli historique non retenue (D-03/D-13 closes définitivement, Mission 010) ; toute révision relèverait d'une nouvelle décision documentée. Dans tous les cas, les lignes invalides ne sont jamais envoyées aux mappers ; leur trace reste en quarantaine.

**D-03 retenue : aucun nombre de mappers, de reducers ou de jobs n'est figé a priori** (dimensionnement par mesures ; splits ≠ blocksize ≠ reducers). La conception distingue la fonction logique de mapping, la classe mapper, la tâche mapper, le job MapReduce, la fonction logique de réduction et la tâche reducer. Les responsabilités analytiques à couvrir sont :

1. **Demande observée** : comptage des pickups par clé `(hour_start, pickup_location_id)`.
2. **Performance** : compteurs et sommes additives par `(hour_start, pickup_location_id)` (durée, distance, vitesse valide, flags) ; moyennes dérivées après réduction ; jamais de moyenne de moyennes.
3. **Flux OD** : comptage par `(period_grain, period_start, origine, destination)`.

**Architecture retenue (D-03/D-07/D-13)** :

- **Hors Hadoop (Python)** : profilage, harmonisation, qualité/quarantaine, features, manifest de run ; aucune conversion texte de production (`clean/` Parquet relu directement par Java).
- **Job A — Demande + Performance** : clé commune `(hour_start, pickup_location_id)`, opérations additives (sommes/comptages), combiner possible à tester ; moyennes calculées après réduction à partir de sommes/comptages, jamais moyenne de moyennes ; `median_duration_min = null` dans le MVP (D-07) ; lit directement `clean/` Parquet.
- **Job B — OD** : clé `(period_grain, period_start, origin, destination)` ; `period_grain = day` (D-07) ; lit directement `clean/` Parquet.
- **Variante composite non retenue** (clés préfixées `D|`, `P|`, `O|`) : toute révision relèverait d'une nouvelle décision documentée.

Les options jobs indépendants, jobs chaînés, clés préfixées, map-only, combiner et partitionnement/skew ont été évaluées dans `docs/13-processing-and-parquet-analysis.md` et ADR-004. **D-07** : la médiane n'est pas additive et vaut `median_duration_min = null` dans le MVP ; aucune approximation silencieuse n'est autorisée. Les sommes de flottants n'étant pas strictement associatives, une tolérance de réconciliation ou une représentation déterministe est documentée.

**Job pilote WordCount Java (validation Java/YARN/HDFS).** En complément des jobs analytiques, un job MapReduce classique écrit en Java (`org.nycmobility.WordCount`, API `org.apache.hadoop.mapreduce`, JDK 17), packagé en `nyc-mobility-wordcount.jar`, consomme un corpus texte HDFS et écrit des paires `mot\toccurrences` dans un répertoire HDFS de validation. Commande exécutée : `hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount /data/nyc_mobility/validation/wordcount/input /data/nyc_mobility/validation/wordcount/output`. Il ne consomme pas les Parquet, ne produit ni `demand_hourly_zone`, ni `performance_hourly_zone`, ni `od_flows`, n'est pas publié dans MongoDB et ne remplace pas les jobs A/B. **Statut : implémenté, compilé et exécuté avec succès sur YARN/HDFS le 2026-12-25 (Mission 004, T019a)** — `application_1798188482141_0008` `SUCCEEDED`, sortie conforme ; rapport `docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt` §7.

![Traitement Hadoop candidat](../diagrams/hadoop-processing.svg)

*Figure 3 — Architecture retenue et exécutée des traitements Hadoop (2025) : Job A Demande+Performance et Job B OD en Java MapReduce natif Parquet (D-03/D-13), job pilote WordCount Java séparé.*

## 8.5 Persistance analytique MongoDB

MongoDB est la **source de vérité de service** pour les agrégats analytiques, et non un entrepôt des lignes brutes. **Six collections retenues (D-08)** :

| Collection | Grain / rôle |
|---|---|
| `pipeline_runs` | Manifest et métriques de chaque run (`run_id`, comptages, statut). |
| `zones` | Référentiel des 265 zones TLC. |
| `demand_hourly_zone` | Pickups observés par `(hour_start, pickup_location_id)`. |
| `performance_hourly_zone` | Durées, distances, vitesses et compteurs de flags par `(hour_start, pickup_location_id)`. |
| `od_flows` | Flux origine-destination au grain `day` × origine × destination (D-07). |
| `forecast_hourly_zone` | Prévisions par `(model_version, target_hour, pickup_location_id)`. |

Chaque document analytique porte `run_id` et `dataset_version`. La publication est idempotente par **upsert** sur une clé logique versionnée. **D-08** : clés/index alignés sur les contrats existants sans inventer de champs ; index ciblés (filtre version/zone/période, unicité des grains) puis validation par `explain("executionStats")` sur les requêtes réelles.

![Modèle documentaire MongoDB](../diagrams/mongodb-collections.svg)

*Figure 4 — Modèle documentaire MongoDB proposé.*

## 8.6 API, cache Redis obligatoire en démonstration et dashboard

- **API backend** : **FastAPI** (D-09), valide et borne les filtres (dates, zones, borough, granularité, pagination), réalise les agrégations légères à partir des sommes et comptages, applique la variation **D-12**, lit MongoDB et le cache Redis. **Sécurité locale D-15** : MVP sans auth, API/frontend sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin ; à revoir avant déploiement partagé/public.
- **Enveloppe de réponse** : `dataset_version`, `run_id`, `generated_at`, `cached`, `timezone`, `data_period`, `warnings` ; erreurs structurées 400/404/503.
- **Redis** : **obligatoire pour la démonstration** (exigence du professeur, service Docker) et cache-aside **D-10** ciblé sur des lectures répétées et coûteuses ; clés `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` avec `run_id` actif ; **TTL initial 300 s** configurable ; MongoDB source de vérité ; **fallback MongoDB** si Redis est indisponible ; Redis dérivé/volatil/non critique, jamais source de vérité. Les tests hit/miss/TTL/invalidation/fallback sont obligatoires ; le **benchmark avec l'API et des requêtes réelles est différé à l'implémentation** ; les résultats sont rapportés honnêtement même si le bénéfice est faible.
- **Dashboard** : **React/TypeScript + Recharts** (D-09, Streamlit exclu), consomme exclusivement l'API ; 5 vues — Overview, Demand Intelligence, Operational Performance, OD Flows, Forecast — avec filtres, période des données, version du run et avertissement « demande observée ».

Endpoints API proposés : `/health`, `/api/v1/meta/runs`, `/api/v1/zones`, `/api/v1/analytics/overview`, `/api/v1/analytics/demand`, `/api/v1/analytics/performance`, `/api/v1/analytics/od-flows`, `/api/v1/analytics/forecast`.

![Séquence cache-aside Redis](../diagrams/cache-aside-sequence.svg)

*Figure 5 — Séquence cache-aside Redis (D-10 : obligatoire en démonstration, service déployé via Docker, TTL initial 300 s, clé `run_id` actif, fallback MongoDB).*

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

Champs techniques obligatoires : `schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version`, `trip_id` technique si défini à l'implémentation (**D-14** : provenance `source_file + source_row_number`, hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier), features temporelles en heure locale `America/New_York` (`pickup_date`, `pickup_hour`, `pickup_dow`, `pickup_month` ; **D-06** : timestamps naïfs conservés, deux occurrences fall-back fusionnées dans le même bucket mural, pas de reconstruction UTC exacte), `duration_minutes`, `estimated_speed_mph`, `quality_flags`, `is_valid`, `quarantine_reasons`. **Socle B Mission 005 (2026-12-28)** : le staging effectif contient les 20 champs canoniques nullables + les 5 champs de provenance non nuls (`schema_version`, `source_file`, `source_row_number` base 0, `run_id`, `dataset_version`) = 25 colonnes ; `trip_id` (D-14) et les features temporelles (D-06) sont exclus du staging ; `clean_schema()` et `quarantine_schema()` existent dans `src/quality/partition.py` sans classification de production exécutée.

## 9.3 Qualité, flags et quarantaine

**D-05 (2026-12-29)** — rejet minimal : timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période. **Anomalies suspectes conservées avec flags** : durées très longues, distances/vitesses extrêmes, montants négatifs, valeurs nulles, zones inconnues (264/265 conservées avec flag et exclues des métriques exigeant une zone connue). **Chaque métrique a son propre sous-ensemble valide** ; seuils configurables et justifiés par le profilage, implémentés et exécutés en Mission 009.

**Règle d'or : aucune ligne n'est supprimée silencieusement.** Chaque rejet est conservé avec `source_file`, `source_row_number` (D-14), motifs et `run_id`. Un flag n'est pas une preuve d'erreur : les valeurs atypiques sont distinguées des erreurs certaines. Le profilage complet 2025 du 2026-12-22 fournit les mesures nécessaires à la justification des seuils.

## 9.4 Réconciliation et versionnement

L'égalité **`raw_rows = valid_rows + rejected_rows`** est vérifiable si et seulement si : même périmètre de fichiers et `dataset_version` ; chaque ligne brute produit exactement une ligne harmonisée classée valide ou rejetée avec motif ; les lignes hors période suivent une politique explicite (rejet motivé ou compteur séparé) ; les comptages sont effectués après tout filtrage/déduplication ; toute erreur de lecture échoue explicitement ou est comptée.

Réconciliation des agrégats : `sum(demand.pickup_count) = sum(performance.trip_count) = sum(od.trip_count) = valid_rows`, sous réserve que toutes les lignes valides soient émises et qu'aucun filtrage supplémentaire ne soit appliqué ; tout filtrage spécifique doit être motivé et compté dans le manifest.

Chaque exécution est traçable par `run_id` et `dataset_version` ; un nouveau `dataset_version` ou un nouveau `run_id` actif produit de nouvelles clés Redis (D-10) et n'écrase pas silencieusement une version publiée. Ingestion et publication sont idempotentes (D-14). Les écritures HDFS passent par un répertoire temporaire puis renommage contrôlé. **D-07** : les moyennes se dérivent des sommes et comptages (`sum/count`, jamais moyenne de moyennes) et `median_duration_min = null` dans le MVP.

# 10. Qualité, tests et critères d'acceptation

## 10.1 Principes de vérification

Aucun résultat n'est déclaré sans **preuve d'exécution** (commande + sortie observée). Les seuils de qualité sont configurables et versionnés avec le run. Les benchmarks documentent matériel, dataset, paramètres, répétitions et méthodologie. Les tests couvrent : données/schéma/qualité, conversion Parquet, transformations logiques et réduction, environnement Docker, MongoDB, Redis (obligatoire), API, prévision, dashboard.

## 10.2 Critères de validation du projet

| ID | Critère | Preuve attendue | Statut initial |
|---|---|---|---|
| **V-01** | Faisabilité des données documentée avec mesures réelles | Rapport de faisabilité + preuves JSON | **Fait** (2026-12-15) |
| **V-02** | Profilage complet de la période retenue | Rapport par fichier : nulls, distributions, doublons, zones 264/265 | **Fait pour 2025** (2026-12-22) ; profil étendu 2022–2025 (2026-12-20) conservé (différé) |
| **V-03** | Schéma canonique et harmonisation validés | Tests de schéma sur la variante C (2025 ; mapping A/B pour l'extension différée) | À faire |
| **V-04** | Qualité : rejets motivés, aucune perte silencieuse | `raw_rows = valid_rows + rejected_rows` par run ; règles D-05/D-06/D-14, flags et sous-ensembles valides par métrique | À faire |
| **V-05** | Agrégats Hadoop déterministes et réconciliés | Tests fixtures + comparaison à un calcul de référence (Job A/B Java natifs Parquet) | Réalisé (Mission 009, 2026-12-29) : Job A/B exécutés sur 48 720 153 lignes valides, réconciliation complète et contrôle indépendant Python/PyArrow sur échantillon borné |
| **V-06** | Traitements Hadoop retenus documentés et testés | D-03/D-13 (Option A Java natif, Job A/B, 12 maps / 2 reduces mesurés) + contrats + tests + architecture exécutée décrite | Réalisé et documenté (Mission 009) ; D-03/D-13 closes définitivement (Mission 010) |
| **V-07** | Publication MongoDB idempotente et requêtes validées | Tests upsert + index ciblés D-08 + `explain("executionStats")` + requêtes dashboard | Partiel (Mission 009) : publication validée/réexécutée sans doublon, index créés, `explain` exécuté sur 8 requêtes représentatives (IXSCAN) ; restent requêtes dashboard/API réelles et collection `forecast_hourly_zone` |
| **V-08** | Cache Redis démontré avec mesures (obligatoire) | Service Docker, hit/miss, TTL initial 300 s, clé `run_id` actif, invalidation, fallback MongoDB, benchmark avec l'API réelle (D-10, différé) | À faire |
| **V-09** | Prévision évaluée vs baseline sur split temporel | Prévision horaire par zone à 24 h (D-11), baselines naïve t-24 h et saisonnière t-168 h, MAE/RMSE globaux et par zone, absence de leakage | À faire |
| **V-10** | Dashboard complet et honnête | 4 pages React/TypeScript + Recharts (D-09), filtres, métadonnées, avertissements, variation D-12 | À faire |
| **V-11** | Documentation et ADR cohérents | Liens, statuts, décisions closes et conditions résiduelles à jour (Mission 008-A) | Itératif — fait le 2026-12-29 |
| **V-12** | Sécurité de base | D-15 : secrets hors Git, MongoDB/Redis non exposés, API/frontend sur `127.0.0.1`, CORS limité, filtres bornés, aucun endpoint navigateur de jobs/admin | À faire |
| **V-13** | Environnement Docker opérationnel et persistant | Démarrage réel, logs, HDFS/MongoDB testés, redémarrage avec volumes conservés, job pilote WordCount Java exécuté via `hadoop jar` | **Fait pour la stack de développement (2026-12-25)** : infrastructure validée par 10 tests réels (`reports/evidence/mission001_docker_2026-12-25.txt`), PoC Java map-only de lecture Parquet exécuté sur YARN (Mission 002), données 2025 + lookup ingérés dans HDFS et job pilote WordCount Java `SUCCEEDED` (`reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; configuration de démonstration/API à créer |

## 10.3 Tests spécifiques attendus

- **Données** : colonnes/types canoniques, casse `airport_fee`, `cbd_congestion_fee`, bornes temporelles, contraintes durée/distance, intégrité référentielle 1..265, provenance `source_file + source_row_number` et hash candidat doublon (D-14), distinction des couches, **lecture directe Parquet en Java MapReduce (D-13)** (types/NULL/timestamps/doubles exacts, projection, lignes valides uniquement — PoC Mission 002 : 410 puis 400 000 doubles vérifiés bit à bit) ; la conversion texte ne concerne que le repli historique Streaming. Règles D-05/D-06 : rejet minimal, flags, sous-ensembles valides, seuils configurables ; `America/New_York`, fall-back fusionné dans le bucket mural.
- **WordCount Java** *(fait le 2026-12-25, Mission 004)* : compilation de `nyc-mobility-wordcount.jar` (JDK 17, classe `org.nycmobility.WordCount`), chargement d'un corpus texte dans HDFS, soumission `hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount <input_hdfs> <output_hdfs>`, vérification du comptage attendu (mots et occurrences) et journalisation de la commande, de la sortie et du statut YARN (`application_1798188482141_0008` `SUCCEEDED`, 14 occurrences conformes) ; preuve technique séparée des jobs Java analytiques (`reports/evidence/mission004_hdfs_ingestion_2025.txt` §7).
- **Transformations logiques** : entrées valides, nulls, valeurs limites (durée/distance nulles, vitesse extrême, zones 264/265), plusieurs lignes par clé, sorties conformes aux contrats ; reducer : sommes/counts, moyennes dérivées, groupe vide, division par zéro (`mean_speed_mph=null`), stabilité numérique et tolérance.
- **Docker** : démarrage observé de `nyc-mobility-hadoop:3.5.0`, MongoDB et Redis (image officielle tirée), NameNode hors safe mode, DataNode enregistré, écriture/lecture HDFS, persistance après recréation des conteneurs, `mongosh ping` et `redis-cli ping`, healthchecks, absence d'exposition publique.
- **Redis (D-10)** : miss puis hit, TTL initial 300 s, invalidation/contournement par `dataset_version` ou nouveau `run_id` actif, clés normalisées, fallback MongoDB si Redis erreur/arrêt, métriques hit/miss et benchmark latence avec l'API et des requêtes réelles.
- **MongoDB / API (D-08/D-09/D-12/D-15)** : schémas, six collections, index ciblés et `explain("executionStats")`, upsert idempotent, filtres bornés, erreurs structurées, enveloppe avec provenance et avertissements, règle de variation (référence nulle → `null`, < 20 pickups → pourcentage masqué), sécurité locale.
- **Prévision (D-11)** : split chronologique strict, baselines naïve t-24 h et saisonnière t-168 h vs modèle candidat sur le même holdout (horizon 24 h), MAE/RMSE globaux et par zone, gestion des volumes nuls, reproductibilité.
- **Performance** : comparaison calcul local de référence vs jobs Java natifs Parquet sur mêmes données, et MongoDB sans cache vs Redis hit, avec méthodologie et limites explicites.

**Definition of Done** : contrat/specification mis à jour ; tests unitaires et d'intégration exécutés avec résultat observé ; réconciliation des comptages effectuée ; documentation et ADR mis à jour ; limites et risques consignés.

# 11. Plan de réalisation et roadmap

Le planning est **relatif** (sprints), à ajuster selon la date de remise, le barème et les résultats du profilage. Aucune date absolue n'est fixée.

| Phase | Contenu | Critère de sortie |
|---|---|---|
| **Phase 0 — Cadrage** | Faisabilité, **décisions D-01 à D-16 closes définitivement (Mission 010, 2026-12-30)**, Spec Kit, ADR, analyse Parquet/jobs, profilage 2025 (réalisé le 2026-12-22), test Docker (**fait le 2026-12-25, Mission 001**), **Lab B permanent double profil HDFS (validé Mission 008-B, 2026-12-29)** | Décisions enregistrées, profilage 2025 exploité, **D-03/D-13 closes sur critères techniques ; T008 close** |
| **Phase 1 — Docker, ingestion, qualité, WordCount pilote** | Compose dev (noms `nyc-mobility-*`), test réel HDFS/YARN/MongoDB (**fait, Mission 001**), structure HDFS complète (`raw/`/`reference/`/`runs/` **Mission 004** ; `staging/`/`clean/`/`quarantine/`/`features/exchange/`/`aggregates/` créés vides **Mission 005**), chargement raw/reference 2025, manifest (**fait, Mission 004**), job pilote WordCount Java (**fait, Mission 004**), socle B par lots sans règles de production (**fait, Mission 005** : harmonisation variante C, profilage, réconciliation sur fixtures, 18 tests, échantillon HDFS borné) ; restent règles qualité/quarantaine de production (D-05/D-06/D-14 décidées), écriture HDFS dérivée, features, manifeste de préparation ; **aucune conversion texte de production** (D-13) | Stack Docker et WordCount Java prouvés, ingestion 2025 rejouable (fait), socle B testé sur échantillon borné (fait) ; restent réconciliation de production vérifiée et `clean/` Parquet prêt pour Java |
| **Phase 2 — Hadoop MapReduce Java natif Parquet (D-03/D-13)** | Job A Demande+Performance, Job B OD, `ParquetInputFormat`, orchestration, tests, réconciliation, 12 maps / 2 reduces mesurés ; **fait en Mission 009** ; WordCount Java reste une preuve technique distincte | Agrégats déterministes et réconciliés ; `median_duration_min=null` (D-07) ; mode d'orchestration décrit sans ambiguïté |
| **Phase 3 — MongoDB (D-08)** | Six collections, index ciblés puis `explain("executionStats")`, publication idempotente versionnée, requêtes | Requêtes servies, re-run sans doublon |
| **Phase 4 — API FastAPI + cache Redis D-10** | Endpoints, validation, enveloppe, variation D-12, sécurité locale D-15 ; Redis dans Docker et cache-aside TTL 300 s/clé `run_id` actif/fallback MongoDB ; benchmark avec l'API réelle | API testée ; miss/hit, TTL/invalidation et fallback vérifiés ; benchmark documenté honnêtement |
| **Phase 5 — Prévision (D-11)** | Séries horaires par zone, baselines naïve t-24 h et saisonnière t-168 h, split chronologique, modèle complexe seulement si justifié, MAE/RMSE, horizon 24 h | Baselines et modèle comparés sur holdout temporel, sans leakage |
| **Phase 6 — Dashboard React/TypeScript + Recharts (D-09)** | 5 vues (dont Forecast), filtres, métadonnées, avertissements, variation D-12, mention obligatoire 2025≠2026 (Streamlit exclu) — fait Missions 013–014 | Parcours de démonstration complet ; migration Kiri (URL publique) à venir |
| **Phase 7 — Validation finale** | Tests E2E, réconciliation, benchmarks, rapport, soutenance, mise à jour ADR/registre | Critères V-01 à V-13 satisfaits, preuves réelles |

**Jalons de validation :**

| Jalon | Moment | Preuve attendue |
|---|---|---|
| **J0** — Faisabilité et environnement | Fin Phase 0 / début Phase 1 | Rapport de faisabilité + décisions + preuves de démarrage Docker et persistance |
| **J1** — Données propres | Fin Phase 1 | Profilage 2025 (fait) + ingestion HDFS 2025 (faite) + WordCount Java exécuté (fait, Mission 004) + socle B et réconciliation mécanique testés sur fixtures/échantillon borné (fait, Mission 005) + décisions D-05/D-06/D-14 closes (2026-12-29) ; réconciliation raw/clean/quarantine de production et `clean/` Parquet restent à produire |
| **J2** — Agrégats distribués | Fin Phase 2 | Sorties Job A/B Java natifs Parquet comparées à un calcul de référence (**fait Mission 009**, réconciliation `sum=48 720 153`) |
| **J3** — Service analytique | Fin Phase 4 | Requêtes MongoDB + index `explain("executionStats")` + API FastAPI testée + cache Redis (Docker) mesuré avec l'API réelle |
| **J4** — Prédiction | Fin Phase 5 | MAE/RMSE baseline naïve/saisonnière vs modèle sur holdout temporel, horizon 24 h |
| **J5** — Démonstration | Fin Phase 7 | Scénario complet + documentation finale |

**Priorisation MoSCoW.** *Must-have* : profilage 2025 (fait), Docker testé (fait), HDFS/ingestion 2025 (fait, Mission 004), qualité de production (faite, Mission 009), **jobs Java natifs Parquet (Job A/B, D-03/D-13) exécutés (Mission 009)**, job pilote WordCount Java (fait, Mission 004), MongoDB (collections/index créés, publication validée/idempotente, 8 `explain` IXSCAN — Mission 009), Redis déployé via Docker et démontré avec mesures avec l'API réelle (reste à faire), dashboard React/TypeScript/Recharts demande/performance (reste à faire), tests et réconciliation. *Should-have* : prévision (D-11), carte géographique, benchmark cache détaillé, monitoring des runs. *Could-have* : autres types de taxi, météo/calendrier externe, détection d'anomalies avancée, extension 2026 / 2022–2024 différé (hors MVP par D-16).

# 12. Décisions, ADR et gouvernance

## 12.1 Décisions retenues

- **D-01/D-16 — Yellow Taxi 2025 uniquement** (D-01 tranchée le 2026-12-22, D-16 confirmée le 2026-12-29) : 12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C ; 2022–2024, 2026 et autres types de taxi hors MVP, non rouverts sans justification explicite. ADR-001 est `Accepted`.
- **D-02 — Docker Compose** retenu pour le développement et l'exécution locale, avec la convention projet `nyc-mobility-*`. ADR-009 est `Accepted` ; la stack de développement (compose, volumes, healthchecks) a été construite, auditée, stabilisée et validée par 10 tests réels le 2026-12-25 ; la garde `ALLOW_NAMENODE_FORMAT=1` est approuvée par l'humain ; l'override systemd `TimeoutStopSec>=60s` est à examiner (non appliqué).
- **D-04 — deux configurations explicites** : métier/dev blocksize 128 MiB + RF adapté à l'environnement (politique RF documentée, pas de tolérance aux pannes physiques sur un seul hôte) ; Lab B permanent : profil A métier blocksize 128 MiB + RF=2 par défaut, profil B expérimental blocksize 1 MiB par surcharge explicite par fichier + RF=2 pour petit corpus synthétique ciblé (`docs/15-lab-b-reference-and-experimentation.md`, Mission 008-B) ; block size ≠ input splits ≠ nombre de reducers ; couches dérivées à mesurer.
- **D-03/D-13 — Option A Java MapReduce natif Parquet retenue** : lecture directe via `ParquetInputFormat` ; Job A Demande+Performance clé `(hour_start, pickup_location_id)`, Job B OD clé `(period_grain, period_start, origin, destination)` ; 12 maps / 2 reduces mesurés en Mission 009 ; aucune conversion texte de production (JSONL possible pour agrégats intermédiaires) ; **D-03/D-13 closes définitivement (Mission 010)**, aucune validation externe requise. ADR-004/ADR-005 `Accepted`.
- **D-05/D-06/D-14 — qualité, temps, provenance** : rejet minimal + flags + sous-ensembles valides + seuils configurables justifiés par profilage ; fuseau métier `America/New_York`, timestamps naïfs conservés, buckets horaires locaux, fall-back fusionné dans le bucket mural (pas de reconstruction UTC exacte) ; provenance `source_file + source_row_number`, hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier, ingestion/publication idempotentes.
- **D-07/D-08 — grains et persistance** : Demande+Performance heure × zone pickup ; OD jour × origine × destination ; sommes/comptages publiés (moyennes = sommes/comptages, jamais moyenne de moyennes) ; `median_duration_min = null` ; six collections `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`, clés/index alignés contrats sans champ inventé, index ciblés puis `explain("executionStats")`. ADR-006 `Accepted`.
- **D-09/D-10/D-11/D-12/D-15 — service et exposition** : FastAPI + React/TypeScript + Recharts (Streamlit exclu) ; cache-aside Redis TTL initial 300 s, clé `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` avec `run_id` actif, MongoDB source de vérité, fallback MongoDB, Redis dérivé/volatil/non critique, benchmark différé avec l'API réelle ; prévision horaire par zone à 24 h, baselines naïve t-24 h et saisonnière t-168 h, évaluation chronologique sans fuite, modèle complexe seulement si justifié ; variation période précédente de même durée, référence nulle → `null`, référence < 20 pickups → pourcentage masqué (valeurs absolues conservées) ; MVP local sans auth sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin, à revoir avant déploiement partagé/public. ADR-007/ADR-008 `Accepted`.
- **WordCount Java** : job pilote séparé (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) pour valider Java/YARN/HDFS ; sans rôle analytique, implémenté, compilé et exécuté le 2026-12-25 (Mission 004, `application_1798188482141_0008` `SUCCEEDED`).
- **Honnêteté** : aucun outil ou environnement présenté comme opérationnel sans test réel ; résultats limités aux mesures effectuées ; décision approuvée ≠ fonctionnalité implémentée.

## 12.2 Décisions closes et conditions résiduelles (registre central)

**D-01 à D-16 sont closes le 2026-12-29 (Mission 008-A)** ; registre détaillé dans `docs/10-open-decisions-and-risks.md`.

| ID | Sujet | Statut (2026-12-29) | Condition résiduelle |
|---|---|---|---|
| **D-01** | Période finale | **Décidé (2026-12-22)** : Yellow Taxi 2025 uniquement ; 2022–2024 hors MVP | — |
| **D-02** | Développement/exécution locale | **Décidé** : Docker Compose retenu | Configuration de démonstration/API à créer |
| **D-03** | Architecture MapReduce (jobs, mappers, reducers) | **Décidé (clos Mission 010)** : Option A Java MapReduce natif Parquet ; Job A Demande+Performance, Job B OD ; 12 maps / 2 reduces mesurés | **Clôture technique définitive** ; aucune condition académique externe |
| **D-04** | Dimensionnement HDFS (block, réplication, nœuds) | **Décidé** : métier/dev 128 MiB + RF selon environnement ; labo B 1 MiB/RF=2 petit corpus synthétique ; block size ≠ splits ≠ reducers | Documenter la politique RF ; mesurer les couches dérivées ; pas de tolérance aux pannes physiques sur un seul hôte |
| **D-05** | Règles et seuils de qualité, zones 264/265 | **Décidé** : rejet minimal + flags conservés + sous-ensembles valides par métrique + seuils configurables justifiés par profilage | Implémenter/tester les règles ; fixer/justifier les seuils à l'implémentation |
| **D-06** | Fuseau horaire et gestion DST | **Décidé** : `America/New_York`, timestamps naïfs conservés, buckets horaires locaux, fall-back fusionné dans le bucket mural, pas de reconstruction UTC exacte | Implémenter/tester (T027) et documenter la limite |
| **D-07** | Grain analytique, médiane exacte, grain OD | **Décidé** : Demande+Performance heure × zone pickup ; OD jour × origine × destination ; sommes/comptages ; `median_duration_min = null` | Jobs A/B et publication exécutés (Mission 009) |
| **D-08** | Schémas, clés et index MongoDB | **Décidé** : six collections, clés/index alignés contrats sans champ inventé | Index créés et `explain` exécuté sur 8 requêtes représentatives (IXSCAN) en Mission 009 ; revalidation API et `forecast_hourly_zone` restantes |
| **D-09** | Framework API et dashboard | **Décidé** : FastAPI + React/TypeScript + Recharts ; Streamlit exclu | Implémenter |
| **D-10** | Paramètres Redis : TTL, invalidation, benchmark, tag d'image | **Décidé** : cache-aside, TTL initial 300 s, clé avec `run_id` actif, MongoDB source de vérité, fallback MongoDB, Redis dérivé/volatil/non critique | Benchmark différé avec l'API et des requêtes réelles |
| **D-11** | Modèle, horizon et zones de prévision | **Décidé** : prévision horaire par zone à 24 h ; baselines naïve t-24 h et saisonnière t-168 h ; évaluation chronologique sans fuite ; modèle complexe seulement si justifié | Construire/inspecter les séries puis évaluer |
| **D-12** | Période de référence et seuil minimal de variation | **Décidé** : période précédente de même durée ; référence nulle → `null` ; volume de référence < 20 pickups → pourcentage masqué, valeurs absolues conservées | Appliquer dans l'API/dashboard |
| **D-13** | Format d'échange Parquet → Streaming (ou lecture native sans échange) | **Décidé** : lecture directe Parquet en Java MapReduce ; aucune conversion texte de production ; JSONL possible pour agrégats intermédiaires | Clos définitivement (Mission 010) ; repli historique Streaming non retenu |
| **D-14** | Identification et déduplication (`trip_id`) | **Décidé** : provenance `source_file + source_row_number` ; hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier ; ingestion/publication idempotentes | Implémenter/tester |
| **D-15** | Authentification / accès API et dashboard | **Décidé** : MVP local sans auth sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs/admin | Revoir avant déploiement partagé/public |
| **D-16** | Extension 2026 / autres taxis | **Décidé** : Yellow Taxi 2025 conservé ; ne pas rouvrir sans justification explicite | — |

## 12.3 Architecture Decision Records (ADR)

| ADR | Sujet | Statut |
|---|---|---|
| ADR-001 | Source, périmètre et période | **Accepted** (2026-12-29 : Yellow Taxi 2025 uniquement, D-16 confirmée ; 2022–2024/2026/autres taxis hors MVP) |
| ADR-002 | Demande observée vs demande non satisfaite | Proposed (cadrage conceptuel non tranché par D-01..D-16) |
| ADR-003 | Organisation HDFS, persistance Docker et réplication | **Accepted** (D-04/D-13, deux configurations, lecture directe, conditions résiduelles) |
| ADR-004 | Conception des traitements Hadoop MapReduce (+ job pilote WordCount Java) | **Accepted** (D-03/D-13 : Java natif Parquet, Job A/B, `median_duration_min=null`, implémenté/exécuté) |
| ADR-005 | Schéma canonique, évolution et traçabilité | **Accepted** (D-05/D-06/D-14, provenance/hash candidat, lecture directe) |
| ADR-006 | MongoDB pour les agrégats analytiques | **Accepted** (D-07/D-08/D-09/D-15, six collections, index + `explain("executionStats")`) |
| ADR-007 | Redis comme cache de lecture obligatoire en démonstration | **Accepted** (D-10 : TTL 300 s, `run_id` actif, fallback, benchmark différé) |
| ADR-008 | Prévision de la demande observée | **Accepted** (D-11 : 24 h, baselines t-24 h/t-168 h, évaluation chronologique) |
| ADR-009 | Environnement d'exécution Docker et orchestration | **Accepted** (D-02/D-04/D-09/D-15) |

Les ADR sont dans `docs/adr/`. Une ADR `Proposed` ne devient `Accepted` qu'après validation explicite ; une ADR acceptée ne se modifie que par une nouvelle ADR ou une révision datée documentée.

# 13. Risques et mesures de maîtrise

| Risque | Probabilité | Impact | Mitigation |
|---|---|---|---|
| Changements de schéma TLC (3 variantes sur 2022–2025 ; variante C seule sur 2025) | Moyenne (Élevée si extension) | Élevé | Schéma canonique versionné, tests de schéma, manifest de version |
| Anomalies de qualité (dates hors période, durées nulles, vitesses extrêmes) | Élevée | Moyen/Élevé | Règles explicites, flags, quarantaine, profilage complet |
| Confusion demande observée / demande non satisfaite | Moyenne | Élevé | Nommage des KPI, avertissements API/dashboard, ADR-002 |
| Job pilote WordCount Java confondu avec les agrégats ou preuve non traçée | Faible (exécuté le 2026-12-25) | Moyen | Preuve de sortie YARN/HDFS archivée séparément (`mission004_hdfs_ingestion_2025.txt` §7), libellé explicite dans specs/diagrammes |
| Environnement Docker ou ressources insuffisantes | Faible (stack validée par 10 tests réels le 2026-12-25 ; cluster mono-nœud) | Élevé | Volumes persistants, limites mémoire documentées, healthchecks HDFS+YARN, override systemd à examiner (`docs/12` §3.8) |
| Parquet mal pris en charge ou conversion coûteuse | Faible | Moyen | D-03/D-13 : lecture directe Java MapReduce native validée par PoC Mission 002 (Hadoop 3.5.0, types exacts, projection -9,4 %), aucune conversion texte de production ; repli TSV documenté seulement si Streaming imposé |
| D-03/D-13 — option historique Streaming non retenue | Faible | Faible | **Clos définitivement (Mission 010)** ; aucune vérification externe requise |
| Taille MongoDB ou lenteur des requêtes | Moyenne | Moyen | Grain agrégé, index, sous-période si nécessaire, cache mesuré |
| Médiane exacte coûteuse en MapReduce | Moyenne | Moyen | Optionnelle/différée (D-07), jamais approximée silencieusement |
| Flottants non associatifs → écarts de réconciliation | Faible/Moyenne | Moyen | Tolérance de réconciliation ou représentation déterministe documentée |
| Fuite de données futures dans la prévision | Moyenne | Élevé | Split chronologique, tests anti-leakage, revue des features (D-11) |
| Bénéfice Redis limité ou cache volatile (image `redis:8.8` et conteneur validés le 2026-12-25) | Moyenne | Moyen (exigence de démo) | Mesurer et documenter honnêtement, ne pas simuler de gain ; Redis dérivé/volatil/non critique ; TTL initial 300 s et benchmark différé avec l'API réelle (D-10) |
| Accès non protégé si déploiement partagé/public | Faible (MVP local) | Élevé | D-15 : MVP sans auth sur `127.0.0.1`, MongoDB/Redis non exposés, CORS limité, aucun endpoint navigateur de jobs/admin ; revoir avant exposition |
| Dérive documentation / implémentation | Moyenne | Moyen | Documentation source de vérité, mise à jour dans le même changement |
| Secrets ou ports exposés | Faible | Élevé | `.env` ignoré, secrets hors Git, ports loopback, pas d'exposition publique |

# 14. Livrables et organisation du dépôt

| Livrable | Emplacement | État |
|---|---|---|
| Cahier des charges (présent document) | `docs/cahier-des-charges.md` / `.pdf` | **v1.9 du 2026-12-31** : pipeline A–F et services implémentés/vérifiés (Missions 009–014), migration Kiri à venir ; **PDF v1.9 régénéré depuis cette version** |
| Charter, problème/KPI, faisabilité, plan de données | `docs/01` à `docs/04` | Finalisé (révisé 2026-12-29 : décisions closes, Mission 008-A) |
| Architecture, schémas/API, plan, roadmap | `docs/05` à `docs/08` | Finalisé (révisé 2026-12-29 : décisions closes, Mission 008-A) |
| Tests/critères de validation, registre des décisions, glossaire | `docs/09` à `docs/11` | Finalisé (révisé 2026-12-29 : décisions closes, conditions résiduelles) |
| Environnement Docker, analyse Parquet/jobs Hadoop | `docs/12`, `docs/13` | Finalisé (révisé 2026-12-29 : décisions closes, Mission 008-A) |
| ADR-001 à ADR-009 | `docs/adr/` | Finalisé (2026-12-29 : ADR-001/003/004/005/006/007/008/009 `Accepted`, ADR-002 reste `Proposed`) |
| Spécification Spec Kit, plan, research, data model, contrats, tâches | `specs/001-core-analytics/` | Aligné 2027-01-01 (Missions 010–014.1 : T008/T019/T060–T065/T074/T076 faites ; tests JUnit 37, HDFS 5, 22 intégrations opt-in (12 MongoDB/API, 6 Redis, 4 forecast), 159 tests unitaires Python et 45 frontend faits ; E2E Playwright 30/30 + job CI `e2e` vert (run `53087975299`, R-001 `CLOSED`) ; restent orchestration YARN/WebHDFS et contrat C (R-031) ; T012/T013/T018/T030 non cochées mais cadrées/hors MVP) |
| Diagrammes (6 SVG) | `diagrams/` (+ sources JSON versionnées dans `diagrams/sources/`) | **6/6 mis à jour le 2026-12-31** : 4 SVG Archify régénérés/validés (validate/deliver/check/browser-check PASS), 2 SVG directs mis à jour (pipeline Java natif Parquet, Lab B, services applicatifs, Kiri à venir) ; revue visuelle perceptuelle non demandée |
| Preuves de faisabilité, profilages et missions | `reports/evidence/`, `archive/profils-historiques/data-profile-2026-12-20.md`, `reports/data-profile-2026-12-22.md` | Profilage 2025 actif (2026-12-22) ; preuves Mission 001 (`mission001_docker_2026-12-25.txt`, `mission001_host_start_stop_analysis_2026-12-25.txt`), Mission 002 (`mission002_parquet_poc_2026-12-25.txt`), Mission 004 (`mission004_hdfs_ingestion_2025.txt`) et Mission 005 (`mission005_batch_quality_2026-12-28.txt` + 3 JSON) |
| Rapports de revue et d'étude | `docs/reviews/` | `audit-infrastructure-docker-2026-12-25.md` (Mission 001), `parquet-hadoop-ingestion-study.md` (Mission 002), `mission004-hdfs-ingestion-report.md` (Mission 004), `mission005-batch-quality-report.md` (Mission 005), `mission008a-architecture-decision-closure-report.md` (Mission 008-A), `mission009-production-pipeline-report.md` (Mission 009), `mission010-global-audit-report.md`, `mission011-api-foundation-report.md`, `mission012-redis-cache-report.md`, `mission013-dashboard-foundation-report.md`, `mission014-forecasting-report.md` (2026-12-31), revues documentaires 2026-12-15 archivées |
| PoC de lecture Parquet et WordCount Java | `poc/parquet-hadoop/`, `poc/wordcount/` | Code reproductible versionnable (`pom.xml`, sources Java, corpus, scripts, README) ; jar et cibles `target/` ignorés par Git ; WordCount compilé et exécuté le 2026-12-25 (T019a) |
| Pipeline analytique, jobs, API, dashboard, prévision | `src/`, `tests/`, `scripts/` | **Pipeline A–F implémenté et exécuté (Missions 004/009/014)** : `src/ingestion/` (étape A), `src/quality/` (socle B + règles `policy.py`/`prepare_production.py`), `jobs/analytics-mapreduce/` (Job A/Job B), `src/analytics/` (validation/publication MongoDB), `src/forecasting/` (séries DST, baselines, modèle `seasonal_blend_v1`, publication `forecast_hourly_zone` 6 288 docs), `src/api/` (FastAPI 8 endpoints), `src/cache/` (Redis TTL 300 s/fallback), `src/repositories/`, `src/services/`, `frontend/` (React/TS/Recharts 5 vues dont Forecast) ; 159 tests unitaires Python, 22 intégrations opt-in (MongoDB/API/Redis/forecast), 45 tests frontend, 37 tests JUnit Java, 5 tests HDFS ; scripts `profile_data.py`, `benchmark_redis_cache.py`, `src/forecasting/run_forecast.py`, `scripts/run_e2e_local.sh`, `scripts/benchmark_concurrent.py`, `scripts/verify_reliability.py` ; E2E Playwright 30/30 + job CI `e2e` vert (run `53087975299`), rolling-origin 32 origines, benchmark concurrent 2 100 requêtes et scénarios fiabilité 6/6 exécutés en Mission 014.1 ; **restent** : orchestration YARN/WebHDFS et contrat C (R-031), tests HDFS hors CI (R-012) et migration Kiri à venir (`docs/17`).

Le dépôt Git contient la documentation versionnée, y compris les **sources JSON éditables** des diagrammes Archify dans `diagrams/sources/` ; les autres artefacts locaux d'outillage (`.specify/`, `.archify/`, `.opencode/`) et les données brutes (`data/raw/`, `data/reference/`, `*.parquet`, `*.csv`) sont ignorés. La documentation distingue systématiquement **fait vérifié**, **hypothèse** et **décision ouverte**.

# 15. Conclusion

La documentation de conception est finalisée et cohérente (v1.9, 2026-12-31) : elle définit un périmètre Demand-Performance clairement borné — **Yellow Taxi 2025 uniquement** (12 fichiers, 48 722 602 lignes, variante C ; 2022–2024/2026/autres types hors MVP, D-01/D-16) —, des exigences fonctionnelles et non fonctionnelles tracées, une architecture distribuée justifiée (HDFS, **Java MapReduce natif Parquet D-03/D-13** avec Job A Demande+Performance et Job B OD, job pilote WordCount Java, MongoDB six collections D-08, Redis cache-aside D-10 obligatoire en démonstration via Docker, API FastAPI + dashboard React/TypeScript/Recharts D-09, sécurité locale D-15, prévision D-11, variation D-12), un environnement Docker Compose tranché (D-02/D-04) avec convention `nyc-mobility-*` et des critères de validation mesurables. La stack Docker de développement est validée par 10 tests réels le 2026-12-25 ; la Mission 002 a validé le PoC Java MapReduce natif Parquet ; la Mission 003 a formalisé l'architecture A–F ; la Mission 004 a chargé et vérifié les 12 fichiers 2025 + lookup dans HDFS et exécuté le job pilote WordCount Java (`SUCCEEDED`) ; la Mission 005 a livré le socle B par lots sans règles de production ; la Mission 008 a validé le cluster labo B ; la **Mission 008-B (2026-12-29)** l'a rendu permanent en double profil HDFS (profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB/RF=2 par surcharge explicite ; `docs/15`) ; la **Mission 008-A (2026-12-29) a clos et enregistré D-01 à D-16** (registre, ADR, contrats, documents alignés) ; la **Mission 009 (2026-12-29)** a implémenté et exécuté la préparation B de production, les jobs Job A/Job B Java MapReduce natifs Parquet et la publication MongoDB (`docs/reviews/mission009-production-pipeline-report.md`).

**État après Mission 014 (2026-12-31)** : **D-01 à D-16 closes**, pipeline A–F exécuté, API FastAPI 8 endpoints, cache Redis avec fallback et benchmark réel, dashboard 5 vues et prévision D-11 publiée dans `forecast_hourly_zone` (6 288 documents **rétrospectifs 2025**, origine `2025-10-31T23:00`, cibles `2025-11-01`, **aucune prévision 2026**) avec endpoint `/api/v1/analytics/forecast` et vue Forecast affichant la mention obligatoire. **Verdict Mission 014 : GO WITH RESERVATIONS — Phase 5 terminée** (réserves : prévisions rétrospectives 2025 uniquement, biais possible des zones à faible volume, E2E complets hors CI). La **Mission 014.1 (2026-12-31, clôture CI 2027-01-01)** a depuis exécuté le rolling-origin 32 origines, le benchmark concurrent 2 100 requêtes et les scénarios de fiabilité 6/6, porté l'E2E déterministe à 30/30 avec un job CI `e2e` vert (run `53087975299`, R-001 `CLOSED`, T076 cochée), durci les images Hadoop (R-013 `ACCEPTED`, résiduels upstream documentés) et statué le registre (22 CLOSED / 9 ACCEPTED / 5 DEFERRED) ; verdict Mission 014.1 **GO WITH RESERVATIONS**. Restent : orchestration YARN/WebHDFS et contrat C (R-031), tests HDFS hors CI (R-012) et durcissement avant exposition publique. **Migration Kiri (URL publique de démonstration en classe) : à venir, planifiée dans `docs/17-migration-kiri-demonstration-publique.md`, non exécutée.** Aucun composant n'est présenté comme opérationnel sans test réel ; décision approuvée ≠ fonctionnalité implémentée.

## Annexe — Références et glossaire minimal

**Documents de référence.** `README.md` ; `docs/01-project-charter.md` ; `docs/02-problem-and-metrics.md` ; `docs/03-data-feasibility-report.md` ; `docs/04-data-plan-and-contracts.md` ; `docs/05-architecture.md` ; `docs/06-data-schemas-and-api.md` ; `docs/07-implementation-plan.md` ; `docs/08-roadmap.md` ; `docs/09-testing-and-validation-criteria.md` ; `docs/10-open-decisions-and-risks.md` ; `docs/11-glossary.md` ; `docs/12-docker-environment.md` ; `docs/13-processing-and-parquet-analysis.md` ; `docs/adr/` ; `specs/001-core-analytics/` ; `diagrams/`.

**Glossaire minimal.**

- **Demande observée** : courses enregistrées dans les fichiers TLC, utilisées comme proxy de l'activité de déplacement en taxi jaune.
- **HDFS** : système de fichiers distribué Hadoop stockant les couches du pipeline.
- **Hadoop Streaming** : interface permettant d'exécuter des scripts mapper/reducer sur stdin/stdout dans un job MapReduce ; consomme un flux de lignes texte (repli historique uniquement, D-13).
- **Parquet** : format colonne compressé des fichiers TLC sources, non lisible directement ligne par ligne par Hadoop Streaming ; lisible directement par un job Java MapReduce natif (`ParquetInputFormat`/`parquet-hadoop`, validé par le PoC Mission 002).
- **Quarantaine** : conservation des lignes rejetées avec motif et provenance, sans suppression silencieuse.
- **Cache-aside** : stratégie où l'application consulte le cache, puis la source de vérité en cas de miss et remplit le cache.
- **`run_id` / `dataset_version` / `schema_version`** : identifiants de traçabilité d'une exécution, d'un ensemble de données figé (`yellow_2025_v001` pour le périmètre 2025) et de la version du schéma canonique.
- **WordCount Java** : job pilote MapReduce Java (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) sur corpus texte HDFS, validant Java/YARN/HDFS ; distinct des jobs Java analytiques (Job A/B) et implémenté, compilé et exécuté le 2026-12-25 (Mission 004, `application_1798188482141_0008` `SUCCEEDED`).
- **Convention `nyc-mobility-*`** : noms projet des images (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0` construites et validées ; `nyc-mobility-api:dev` à créer), conteneurs (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` validés ; `nyc-mobility-api` à créer) et jar (`nyc-mobility-wordcount.jar` construit et exécuté le 2026-12-25 ; `nyc-mobility-parquet-poc.jar` jar du PoC Mission 002, non analytique).
