# Data Feasibility Report — NYC TLC Yellow Taxi (périmètre 2025)

**Date des vérifications :** 2026-12-15 (disponibilité/métadonnées), 2026-12-22 (profilage complet 2025)  
**Périmètre retenu (D-01, tranchée) :** fichiers Yellow Taxi mensuels **2025-01 à 2025-12** sur le CDN officiel TLC — **12 fichiers**, **48 722 602 lignes**, **829 973 299 octets compressés (0,83 GB)**.  
**Périmètre différé :** 2022–2024 (36 fichiers), 2026 et les autres types de taxi sont hors du périmètre du MVP (D-01/D-16, confirmées le 2026-12-29) ; ils pourront être traités plus tard (voir §8).  
**Méthode :** requêtes HTTP `HEAD` et lectures HTTP Range des footers Parquet avec `pyarrow` (via `uv run --with pyarrow --python 3.12`) le 2026-12-15, puis **profilage complet 2025** avec DuckDB 2.0.1 le 2026-12-22 (aucun échantillonnage).  
**Preuves :** `reports/evidence/tlc_yellow_2022_2025_metadata.json` (contient les 48 fichiers ; sous-ensemble 2025 = 12 fichiers), `reports/evidence/sample_quality_3_months.json` (vérification historique 2026-12-15), `reports/evidence/data_profile_2026-12-22.json` (profilage 2025) et `reports/evidence/data_profile_2026-12-20.json` (profilage 2022–2025, différé).

> Ce rapport distingue ce qui a été **réellement mesuré** de ce qui reste à décider/implémenter. Le profilage 2025 a été exécuté **hors pipeline** (DuckDB local) et aucun job analytique Hadoop n'a été lancé à ce stade ; les Missions 001, 002 et 004 (2026-12-25) ont ensuite validé la stack Docker/HDFS/YARN/MongoDB/Redis, exécuté le PoC de lecture Parquet, chargé les 12 fichiers 2025 + lookup dans HDFS et exécuté le job pilote WordCount Java (voir `docs/reviews/mission004-hdfs-ingestion-report.md`) ; la Mission 005 (2026-12-28) a livré le socle B par lots sans règles de production et l'a testé sur fixtures et un échantillon HDFS borné de 100 000 lignes (voir `docs/reviews/mission005-batch-quality-report.md`) ; la Mission 008 (2026-12-28) a validé le cluster labo B, rendu **permanent et en double profil HDFS par la Mission 008-B (2026-12-29 : profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB/RF=2 par surcharge explicite par fichier ; référence `docs/15-lab-b-reference-and-experimentation.md`)** ; la **Mission 008-A (2026-12-29)** a clos les décisions D-01 à D-16 ; la **Mission 009 (2026-12-29)** a implémenté et exécuté la préparation B de production (48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés), les jobs Job A/Job B Java Parquet (1 430 167 clés heure×zone, 4 349 888 clés OD, réconciliation `sum=48 720 153`) et la publication MongoDB (`nyc_mobility`), voir `docs/reviews/mission009-production-pipeline-report.md` ; la **Mission 010 (2026-12-30)** a réalisé l'audit global et clos définitivement D-03/D-13/T008 (`docs/reviews/mission010-global-audit-report.md`).

## 1. Source et observations de la page officielle

Page consultée : https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

Constats de la page TLC au 2026-12-15 :
- Les données Yellow Taxi sont publiées **mensuellement en Parquet**, typiquement avec environ deux mois de délai.
- TLC précise que les données sont fournies par les prestataires technologiques agréés et que **TLC ne garantit pas leur exactitude**.
- TLC signale que des **changements mineurs de schéma** peuvent intervenir.
- La page indique qu'à partir de **2025**, une colonne `cbd_congestion_fee` a été ajoutée aux datasets Yellow, Green et HVFHV.
- Les fichiers 2026 sont listés sur la page mais restent **hors périmètre** (D-16) ; 2022–2024 sont **différés** (hors périmètre actuel, D-01).

## 2. Disponibilité réelle des fichiers

Vérification HTTP sur les 12 URL `yellow_tripdata_2025-MM.parquet` (dans le cadre de la vérification des 48 URL 2022–2025 du 2026-12-15) :

| Année | Fichiers OK / demandés | Lignes (footer Parquet) | Taille compressée | Variante de schéma |
|---|---:|---:|---:|---|
| **2025** | **12 / 12** | **48 722 602** | **829 973 299 B (0,83 GB / 0,77 GiB)** | **C** |

Autres mesures (2025) :
- Taille par fichier : de **59 158 238 B (56,4 MiB / 59,2 Mo)** (2025-01) à **77 837 865 B (74,2 MiB / 77,8 Mo)** (2025-05).
- Taille non compressée des pages/chunks Parquet : **1 292 228 587 B (1,29 GB / 1,20 GiB)**, soit un ratio d'environ **1,56** par rapport au fichier compressé. Cela ne représente pas la taille future des couches CSV/JSON nettoyées.
- Tous les fichiers 2025 sont accessibles en HTTP 200 ; aucun fichier manquant.

> **Contexte étendu différé (2022–2025, 48 fichiers)** : mesures du 2026-12-15 — 167 858 646 lignes, 2 773 818 293 B compressés (2,77 GB), 4 494 265 491 B non compressés, 3 variantes de schéma (A : 2022-01 → 2023-01 ; B : 2023-02 → 2024-12 ; C : 2025). Ces années sont **hors périmètre actuel** et ne sont pas retraitées par le profilage 2025.

## 3. Variante de schéma observée (2025)

Sur les 12 fichiers 2025, une **seule variante** est présente : la **variante C** (20 colonnes), identique à la variante B (2023-02 → 2024-12) avec en plus la colonne **`cbd_congestion_fee`** (double).

| Variante | Mois concernés (contexte 2022–2025) | Nb mois | Colonnes | Différences principales |
|---|---|---:|---:|---|
| **C** (périmètre 2025) | 2025-01 → 2025-12 | 12 | 20 | `VendorID` int32, `passenger_count`/`RatecodeID` int64, `store_and_fwd_flag` large_string, IDs int32, **`Airport_fee`** (majuscule), + `cbd_congestion_fee` (double) |

Colonnes 2025 (20) : `VendorID`, `tpep_pickup_datetime`, `tpep_dropoff_datetime`, `passenger_count`, `trip_distance`, `RatecodeID`, `store_and_fwd_flag`, `PULocationID`, `DOLocationID`, `payment_type`, `fare_amount`, `extra`, `mta_tax`, `tip_amount`, `tolls_amount`, `improvement_surcharge`, `total_amount`, `congestion_surcharge`, `Airport_fee`, `cbd_congestion_fee`.

Types importants : `tpep_pickup_datetime` et `tpep_dropoff_datetime` sont des `timestamp[us]` ; `trip_distance` et les montants sont des `double`.

**Conséquence :** sur 2025 seul, aucun conflit de schéma entre fichiers n'existe. Le **schéma canonique versionné reste appliqué** par robustesse et pour préparer une éventuelle extension à 2022–2024 (harmonisation `Airport_fee` → `airport_fee`, casts entiers, conservation de `cbd_congestion_fee`). Le détail est dans `04-data-plan-and-contracts.md` et ADR-005. `cbd_congestion_fee` est conservée pour traçabilité mais n'entre pas dans les KPI Demand-Performance du MVP.

## 4. Taxi Zone Lookup

Téléchargement et inspection du CSV :
- URL : `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv`
- HTTP 200, `Content-Length` 12 331 octets, `Last-Modified` 2024-02-22.
- Colonnes : `LocationID`, `Borough`, `Zone`, `service_zone`.
- **265 lignes**, `LocationID` de 1 à 265 **contigus** ; snapshot local suivi par Git : 12 331 octets, SHA-256 `1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed`.
- **Licence** : aucune licence explicite (SPDX/CC) n'est déclarée dans le CSV ni sur la page TLC ; attribution à la NYC TLC et vérification avant redistribution (détail et décision de versionnement dans [`../data/README.md`](../data/README.md)).
- Répartition Borough : Queens 69, Manhattan 69, Brooklyn 61, Bronx 43, Staten Island 20, EWR 1, Unknown 1, N/A 1.
- Cas particuliers à traiter explicitement :
  - `1` : Newark Airport, Borough `EWR`, service_zone `EWR` ;
  - `264` : Borough `Unknown`, Zone `N/A`, service_zone `N/A` ;
  - `265` : Borough `N/A`, Zone `Outside of NYC`, service_zone `N/A`.
- Les valeurs nulles/vides de type `N/A` ne doivent pas être jointes comme des zones NYC ordinaires sans règle dédiée ; **D-05 (2026-12-29)** : zones invalides rejetées, 264/265 conservées avec flag et exclues des métriques exigeant une zone connue (règle implémentée en Mission 009).

## 5. Qualité — profilage complet 2025 (mesures réelles)

Rapport détaillé : **`reports/data-profile-2026-12-22.md`** ; preuves : **`reports/evidence/data_profile_2026-12-22.json`** (12 fichiers, 48 722 602 lignes, aucun échantillonnage, durée 178,2 s, DuckDB 2.0.1 sur 4 vCPU / ~15,5 GiB RAM). Script : `scripts/profile_data.py`.

### 5.1 Synthèse par année de pickup (fichiers 2025 uniquement)

| Année pickup | Lignes |
|---|---:|
| 2007 | 1 |
| 2008 | 1 |
| 2009 | 6 |
| 2024 | 21 |
| **2025** | **48 722 573** |
| Hors mois du fichier | 214 |
| **Total** | **48 722 602** |

- **29 lignes** ont un pickup hors 2025 (dates 2007–2009 et 2024) ; le max pickup est `2025-12-31 23:59:59`, le min `2007-12-05 18:45:00`.
- Dropoff : min `2007-12-05 19:02:00`, max `2026-01-05 13:00:34`.
- 214 pickups tombent hors du mois du fichier.

### 5.2 Anomalies de qualité mesurées

| Indicateur | Lignes | % |
|---|---:|---:|
| Pickup / dropoff NULL | 0 / 0 | 0 |
| Dropoff < pickup (= durée < 0) | 2 235 | 0,0046 % |
| Durée = 0 | 544 069 | 1,1167 % |
| Durée > 6 h | 14 916 | 0,0306 % |
| Durée > 24 h | 352 | 0,0007 % |
| Distance NULL / < 0 | 0 / 0 | 0 |
| Distance = 0 | 1 402 958 | 2,8795 % |
| Distance > 100 mi | 2 870 | 0,0059 % |
| Distance > 500 mi | 2 064 | 0,0042 % |
| Vitesse > 60 mph | 16 918 | 0,0347 % |
| Vitesse > 100 mph | 12 242 | 0,0251 % |
| Vitesse > 200 mph | 9 021 | 0,0185 % |
| PU LocationID 264 (Unknown) | 80 873 | 0,1660 % |
| PU LocationID 265 (N/A) | 22 170 | 0,0455 % |
| DO LocationID 264 (Unknown) | 105 193 | 0,2159 % |
| DO LocationID 265 (N/A) | 219 073 | 0,4496 % |
| `passenger_count` NULL | 11 611 894 | 23,8327 % |
| `passenger_count` = 0 / > 6 | 260 062 / 146 | 0,5338 % / 0,0003 % |
| `fare_amount` < 0 | 2 848 620 | 5,8466 % |
| `total_amount` < 0 | 973 721 | 1,9985 % |
| `tip_amount` < 0 | 1 693 | 0,0035 % |
| `Airport_fee` NULL | 11 611 894 | 23,8327 % |
| `cbd_congestion_fee` NULL | 0 | 0 |

**Lecture (sans interprétation abusive) :**
- Les `passenger_count` NULL (11 611 894) correspondent exactement au nombre de lignes `payment_type=0` (11 611 894) ; les `Airport_fee` NULL sont du même ordre (11 611 894). Ces nulls ne sont donc pas aléatoires et ne doivent pas être interprétés comme des trajets invalides sans règle métier explicite.
- Les montants négatifs se concentrent sur certains types de paiement : `payment_type=0` (2 047 089 fares < 0), `4` (514 027), `2` (186 208), `3` (100 166), `1` (1 130). Ils ne doivent pas être assimilés à des trajets invalides sans règle métier explicite.

### 5.3 Scénarios de règles (D-05) — comptages non additifs

Les lignes peuvent cumuler plusieurs anomalies ; ces scénarios ne s'additionnent pas.

| Scénario | Lignes | % |
|---|---:|---:|
| Rejet minimal (timestamps manquants, dropoff < pickup, durée < 0, distance < 0, LocationID hors 1..265) | 2 235 | 0,0046 % |
| Rejet minimal + durée = 0 ou distance = 0 | 1 933 711 | 3,9688 % |
| PU ou DO dans 264/265 | 371 657 | 0,7628 % |
| Durée > 6 h ou distance > 100 mi ou vitesse > 100 mph | 27 846 | 0,0572 % |
| Durée = 0 ET distance = 0 | 15 539 | 0,0319 % |

### 5.4 Anomalies temporelles et DST (2025)

- Pickup hors 2025 : **29** lignes ; pickup hors mois du fichier : **214** lignes.
- Fenêtre locale du **fall-back** (heure répétée, novembre 2025) : **11 687** pickups (heure ambiguë).
- Fenêtre locale du **spring-forward** (heure inexistante, mars 2025) : **0** pickup.
- **D-06 (2026-12-29)** : fuseau métier `America/New_York`, timestamps naïfs conservés, buckets horaires en heure locale, les deux occurrences du fall-back (11 687 pickups) fusionnées dans le même bucket mural, aucune reconstruction d'instant UTC exact ; aucune ligne synthétique créée (règle implémentée en Mission 009).

### 5.5 Doublons (2025)

| Définition | Lignes dupliquées | Groupes | Lignes excédentaires | Multiplicité max |
|---|---:|---:|---:|---:|
| Toutes colonnes métier | 1 | 1 | 1 | 2 |
| Clé métier réduite | 2 | 2 | 2 | 2 |

- Fichier concerné par un doublon strict : `yellow_tripdata_2025-07.parquet` (1 ligne). Hash 64 bits : collisions négligeables mais non nulles.

### 5.6 Limites du profilage

- Aucun job Hadoop, HDFS, MongoDB ou Redis n'a été exécuté pour ce profilage.
- Les seuils « extrêmes » sont des bornes de mesure, pas des décisions métier ; **D-05** fixe un rejet minimal (2 235 lignes selon le scénario de rejet minimal) et conserve les anomalies suspectes avec flags ; les seuils configurables restent à justifier par le profilage à l'implémentation (aucun seuil définitif inventé ici).
- Les comptages de scénarios ne sont pas additifs.
- Le profilage porte sur 12 fichiers (2025 uniquement) ; 2022–2024 ne sont pas couverts par ce rapport.

## 6. Conséquences pour HDFS (dimensionnement indicatif, 2025)

Mesures brutes 2025 :
- 12 fichiers, 56,4–74,2 MiB chacun ; **8 fichiers dépassent 64 MiB**, aucun ne dépasse 128 MiB.
- Stockage logique compressé : **0,83 GB** (0,77 GiB).
- Stockage non compressé des chunks Parquet : **1,29 GB** (1,20 GiB).
- Stockage des couches dérivées (`staging`, `clean`, `features`, `aggregates`, `quarantine`) : **non mesuré** à ce stade.

Exemples de blocs selon la configuration (calculs de planification, pas une décision) :

| Block size | Blocs si fichiers stockés séparément | Blocs si concaténation | Stockage physique RF=2 (brut seul) | RF=3 (brut seul) |
|---|---:|---:|---:|---:|
| 64 MiB | 20 | 13 | 1,66 GB | 2,49 GB |
| 128 MiB | 12 | 7 | 1,66 GB | 2,49 GB |
| 256 MiB | 12 | 4 | 1,66 GB | 2,49 GB |

Notes :
- À 128 MiB et 256 MiB, chaque fichier mensuel tient dans un bloc ; 12 blocs au total. Le nombre de fichiers est faible (12), donc le problème « petits fichiers » reste limité pour la couche brute.
- La réplication multiplie le stockage brut ; les métadonnées, les couches dérivées et les overheads ne sont pas inclus.
- **D-04 (2026-12-29)** : deux configurations explicites — métier/dev blocksize **128 MiB** + RF adapté à l'environnement (politique RF documentée, pas de tolérance aux pannes physiques sur un seul hôte) ; **labo B** blocksize **1 MiB** + RF=2 pour petit corpus synthétique ; ne pas confondre block size, input splits et nombre de reducers ; les couches dérivées restent à mesurer.

## 7. Environnement d'exécution inspecté (2026-12-15) et ressources hôte

| Élément | Observation réelle |
|---|---|
| Python | 3.14.10 disponible ; `pyarrow`/`duckdb` utilisés via `uv run --with ... --python 3.12` |
| `specify` | CLI Spec Kit **1.1.0** installée ; `specify init --here --non-interactive --integration opencode` exécuté sur le dépôt |
| Java / Hadoop / HDFS | non trouvés sur le PATH |
| `mongosh` / `redis-cli` | non trouvés sur le PATH |
| Docker | CLI/daemon 29.10.1 ; **stack projet de développement construite le 2026-12-23, auditée, stabilisée et validée par 10 tests réels le 2026-12-25** (`docker-compose.dev.yml`, `docker/hadoop/Dockerfile`, entrypoint stabilisé) : `nyc-mobility-hadoop:3.5.0` (HDFS/YARN, `hdfs://localhost:9000`, RF=1, block 128 MiB, `hadoop-streaming-3.5.0.jar`, JDK 17), `nyc-mobility-mongodb:8.0` (MongoDB 8.0.38) et `nyc-mobility-redis` (`redis:8.8`, cache volatile sans persistance) sains ; écriture/lecture MongoDB et Redis + expiration, `hdfs dfs`, `yarn node -list`, job d'exemple Hadoop `wordcount` `SUCCEEDED` (test d'infrastructure) vérifiés ; persistance HDFS/MongoDB après `down`/`up --force-recreate` sans `-v` (aucun reformatage du NameNode, `VERSION` identique). Preuves : `reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt` ; rapport : `docs/reviews/audit-infrastructure-docker-2026-12-25.md` (voir `12-docker-environment.md`). |
| Ressources hôte (2026-12-20/22/25) | 4 vCPU, ~15,5 GiB RAM, disque `/home` ~237 GB dont ~125 GB libres au 2026-12-25, Docker 29.10.1 |

> **D-02 est retenue : Docker Compose** ; la stack de développement a été construite le 2026-12-23 puis stabilisée et validée par 10 tests réels le 2026-12-25 (rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`, détails dans `12-docker-environment.md`). Elle reste un **pseudo-cluster mono-nœud** (RF=1) : pas de tolérance aux pannes multi-nœuds. Les données 2025 (12 fichiers + lookup) sont chargées et vérifiées dans HDFS depuis le 2026-12-25 (Mission 004) et le job pilote WordCount Java y a été compilé et exécuté avec succès (`SUCCEEDED`) ; le socle B par lots est testé sur fixtures et un échantillon HDFS borné de 100 000 lignes depuis le 2026-12-28 (Mission 005), sans règles qualité de production ni écriture HDFS dérivée ; le cluster labo B (2 DataNodes, RF=2, petit corpus synthétique) a été validé le 2026-12-28 (Mission 008) puis rendu **permanent en double profil par la Mission 008-B (2026-12-29)** : profil A métier blocksize 128 MiB + RF=2 par défaut, profil B expérimental 1 MiB par surcharge explicite par fichier + RF=2 (`docs/15-lab-b-reference-and-experimentation.md`). **D-04 (2026-12-29)** sépare la configuration métier/dev (blocksize 128 MiB, RF selon environnement : RF=1 stack dev mono-nœud, RF=2 Lab B) du profil expérimental 1 MiB réservé aux corpus synthétiques. **Couches dérivées mesurées en Mission 009 sur Lab B** : staging 1 061 908 833 o, clean 1 509 305 639 o, quarantine 2 166 804 o ; agrégats JSONL 1 857 189 355 o (1 430 167 clés heap×zone, 4 349 888 clés OD).

## 8. Conclusion de faisabilité

**Faisable sous conditions** pour le périmètre Demand-Performance **2025 uniquement** :
1. Les **12 fichiers 2025** sont disponibles et représentent **48,72 M de lignes** et **0,83 GB compressés** (1,29 GB non compressés), ce qui reste compatible avec un projet pédagogique Hadoop. 2022–2024 sont différés (hors périmètre actuel).
2. Une seule variante de schéma est présente sur 2025 (variante C, 20 colonnes) ; le schéma canonique et l'harmonisation sont conservés pour la robustesse et une éventuelle extension aux années différées.
3. Les anomalies de qualité sont réelles et distinctes : **2 235** incohérences dures (`dropoff < pickup`, avec durée négative), **544 069** durées **égales à 0**, **1 402 958** distances **égales à 0** (2,8795 %) — et **0** distance `NULL`, **0** distance négative —, valeurs extrêmes (14 916 durées > 6 h, 2 870 distances > 100 mi, 12 242 vitesses > 100 mph ; 27 846 lignes concernées par au moins un seuil extrême), 371 657 lignes en zones 264/265, 29 pickups hors 2025, 11 687 heures DST ambiguës ; elles doivent être traitées par flags/quarantaine, pas ignorées. Un zéro n'est pas un `NULL` (cf. D-05 et `src/quality/policy.py`).
4. La stack Docker de développement (Hadoop/HDFS/YARN, MongoDB et Redis) a été déployée et vérifiée le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25 (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`) ; les données 2025 (12 fichiers + lookup) sont chargées dans HDFS et le job pilote WordCount Java est exécuté sur YARN/HDFS depuis le 2026-12-25 (Mission 004, `reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`) ; le socle B par lots (harmonisation, profilage, réconciliation mécanique, 18 tests unitaires) est réalisé et testé sur échantillon borné le 2026-12-28 (Mission 005, `reports/evidence/mission005_batch_quality_2026-12-28.txt`, rapport `docs/reviews/mission005-batch-quality-report.md`) sans règles de production. La configuration Hadoop est mono-nœud (RF=1) ; ses limites doivent être explicites.
5. La donnée ne permet **pas** de mesurer la demande non satisfaite ni la disponibilité des taxis ; le périmètre doit rester celui de la demande observée.

## 9. Prochaine vérification requise

Avant de figer les seuils et le dimensionnement :
- ~~trancher D-05/D-06/D-14~~ **décidées le 2026-12-29 (Mission 008-A)** : exploiter le profilage complet 2025 (`reports/data-profile-2026-12-22.md`) pour fixer/justifier les seuils configurables à l'implémentation ;
- ~~déployer et tester réellement la stack Docker~~ **fait le 2026-12-25 (Mission 001, 10 tests réels)** ; ~~charger les données 2025 dans HDFS et exécuter le job pilote WordCount Java~~ **fait le 2026-12-25 (Mission 004)** ; ~~socle B par lots sans règles de production~~ **fait le 2026-12-28 (Mission 005 : 18 tests, échantillon HDFS borné 100 000 lignes, répertoires dérivés créés vides)** ; **règles qualité de production implémentées/exécutées et couches dérivées mesurées par la Mission 009 (2026-12-29)** : 48 720 153 valides, 2 449 rejetés, staging 1,06 GB / clean 1,51 GB / quarantine 2,17 MB, agrégats 1,86 GB ; restent API/dashboard/cache/prévision ;
- ~~benchmarker la conversion Parquet → format d'échange Hadoop Streaming~~ **D-13 décidée le 2026-12-29 : Option A Java MapReduce natif Parquet retenue, aucune conversion texte de production** ; le benchmark de parsing Streaming n'est requis qu'en repli historique non retenu (`docs/reviews/parquet-hadoop-ingestion-study.md`) ;
- **D-03/D-13 closes définitivement (Mission 010, 2026-12-30)** sur critères techniques ; aucune validation externe requise.
- **fait en Mission 009 (2026-12-29)** : règles de production D-05/D-06/D-14, jobs Java natifs Job A/Job B, collections/index MongoDB, publication idempotente, couches dérivées mesurées. **Fait en Missions 011–012 (2026-12-30/31)** : API FastAPI lecture seule, variation D-12 côté API, cache Redis applicatif avec fallback et benchmark réel. **Fait en Missions 013–014 (2026-12-31)** : dashboard React/TypeScript/Recharts 5 vues (D-09) et prévision horaire 24 h par zone avec publication `forecast_hourly_zone` et vue Forecast (D-11) ; tests JUnit, d'intégration HDFS, MongoDB/API, Redis et forecast réels faits (37 + 5 + 11 + 6 + 3 opt-in).
