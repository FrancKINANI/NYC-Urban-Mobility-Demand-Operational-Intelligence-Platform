# Data Feasibility Report — NYC TLC Yellow Taxi

**Date des vérifications :** 2026-12-15  
**Périmètre vérifié :** fichiers Yellow Taxi mensuels 2022-01 à 2025-12 sur le CDN officiel TLC.  
**Méthode :** requêtes HTTP `HEAD` et lectures HTTP Range des footers Parquet avec `pyarrow` (via `uv run --with pyarrow --python 3.12`), plus inspection de 3 fichiers complets (2022-01, 2024-01, 2025-01).  
**Preuves :** `reports/evidence/tlc_yellow_2022_2025_metadata.json` et `reports/evidence/sample_quality_3_months.json`.

> Ce rapport distingue ce qui a été **réellement mesuré** de ce qui reste à profiler. Aucun pipeline complet n'a été exécuté. La vérification de faisabilité du 2026-12-15 s'appuie sur les en-têtes HTTP, les footers Parquet lus par requêtes Range et 3 fichiers complets ; le corpus complet des 48 fichiers a ensuite été téléchargé localement dans `data/raw/yellow_taxi/` pour le développement (état local non versionné, voir `data/README.md`), sans profilage complet à ce stade.

## 1. Source et observations de la page officielle

Page consultée : https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

Constats de la page TLC au 2026-12-15 :
- Les données Yellow Taxi sont publiées **mensuellement en Parquet**, typiquement avec environ deux mois de délai.
- TLC précise que les données sont fournies par les prestataires technologiques agréés et que **TLC ne garantit pas leur exactitude**.
- TLC signale que des **changements mineurs de schéma** peuvent intervenir.
- La page indique qu'à partir de **2025**, une colonne `cbd_congestion_fee` a été ajoutée aux datasets Yellow, Green et HVFHV.
- Les fichiers 2026 sont également listés sur la page, mais ils sont **hors du périmètre proposé 2022–2025** (D-01/D-16).
- Taxi Zone Lookup CSV : https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv

## 2. Disponibilité réelle des fichiers

Vérification HTTP sur les 48 URL `yellow_tripdata_YYYY-MM.parquet` :

| Année | Fichiers OK / demandés | Lignes (footer Parquet) | Taille compressée | Variante de schéma |
|---|---:|---:|---:|---|
| 2022 | 12 / 12 | 39 656 098 | 615 099 663 B (0,62 GB) | A |
| 2023 | 12 / 12 | 38 310 226 | 635 743 618 B (0,64 GB) | A (jan.) puis B (fév.–déc.) |
| 2024 | 12 / 12 | 41 169 720 | 693 001 713 B (0,69 GB) | B |
| 2025 | 12 / 12 | 48 722 602 | 829 973 299 B (0,83 GB) | C |
| **Total** | **48 / 48** | **167 858 646** | **2 773 818 293 B (2,77 GB / 2,58 GiB)** | **3 variantes** |

Autres mesures :
- Taille par fichier : de **38,1 Mo** (2022-01) à **77,8 Mo** (2025-05).
- Taille non compressée des pages/chunks Parquet : **4 494 265 491 B (4,49 GB / 4,19 GiB)**, soit un ratio d'environ **1,62** par rapport au fichier compressé. Cela ne représente pas la taille future des couches CSV/JSON nettoyées.
- Tous les fichiers sont accessibles en HTTP 200 ; aucun fichier manquant sur 2022–2025.

## 3. Variantes de schéma observées

Les footers Parquet révèlent **3 variantes** sur les 48 fichiers :

| Variante | Mois concernés | Nb mois | Colonnes | Différences principales |
|---|---|---:|---:|---|
| **A** | 2022-01 → 2023-01 | 13 | 19 | `VendorID` int64, `passenger_count` double, `RatecodeID` double, `store_and_fwd_flag` string, `PULocationID`/`DOLocationID` int64, `airport_fee` en minuscules (double) |
| **B** | 2023-02 → 2024-12 | 23 | 19 | `VendorID` int32, `passenger_count` int64, `RatecodeID` int64, `store_and_fwd_flag` large_string, `PULocationID`/`DOLocationID` int32, **`Airport_fee`** avec majuscule |
| **C** | 2025-01 → 2025-12 | 12 | 20 | Identique à B + colonne **`cbd_congestion_fee`** (double) |

Colonnes communes (variantes A/B, 19 colonnes ; C en ajoute une) :

`VendorID`, `tpep_pickup_datetime`, `tpep_dropoff_datetime`, `passenger_count`, `trip_distance`, `RatecodeID`, `store_and_fwd_flag`, `PULocationID`, `DOLocationID`, `payment_type`, `fare_amount`, `extra`, `mta_tax`, `tip_amount`, `tolls_amount`, `improvement_surcharge`, `total_amount`, `congestion_surcharge`, `airport_fee`/`Airport_fee`, et `cbd_congestion_fee` (C uniquement).

Types communs importants : `tpep_pickup_datetime` et `tpep_dropoff_datetime` sont des `timestamp[us]` ; `trip_distance` et les montants sont des `double`.

**Conséquence :** un schéma canonique et une étape d'harmonisation sont obligatoires. Le détail est dans `04-data-plan-and-contracts.md` et ADR-005. `cbd_congestion_fee` est conservée pour traçabilité mais n'entre pas dans les KPI Demand-Performance du MVP.

## 4. Taxi Zone Lookup

Téléchargement et inspection du CSV :
- URL : `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv`
- HTTP 200, `Content-Length` 12 331 octets, `Last-Modified` 2024-02-22.
- Colonnes : `LocationID`, `Borough`, `Zone`, `service_zone`.
- **265 lignes**, `LocationID` de 1 à 265 **contigus**.
- Répartition Borough : Queens 69, Manhattan 69, Brooklyn 61, Bronx 43, Staten Island 20, EWR 1, Unknown 1, N/A 1.
- Cas particuliers à traiter explicitement :
  - `1` : Newark Airport, Borough `EWR`, service_zone `EWR` ;
  - `264` : Borough `Unknown`, Zone `N/A`, service_zone `N/A` ;
  - `265` : Borough `N/A`, Zone `Outside of NYC`, service_zone `N/A`.
- Les valeurs nulles/vides de type `N/A` ne doivent pas être jointes comme des zones NYC ordinaires sans règle dédiée (D-05).

## 5. Qualité observée sur 3 fichiers échantillons

Fichiers téléchargés et inspectés intégralement : **2022-01**, **2024-01**, **2025-01**. Les comptages ci-dessous sont des mesures réelles, pas des estimations. Ils ne remplacent pas le profilage complet des 48 fichiers.

| Métrique | 2022-01 | 2024-01 | 2025-01 |
|---|---:|---:|---:|
| Lignes | 2 463 931 | 2 964 624 | 3 475 226 |
| `tpep_pickup_datetime` min → max | 2008-12-31T22:23:09 → 2022-05-18T20:41:57 | 2002-12-31T22:59:39 → 2024-02-01T00:01:15 | 2024-12-31T20:47:55 → 2025-02-01T00:00:44 |
| `tpep_dropoff_datetime` min → max | 2008-12-31T23:06:56 → 2022-05-18T20:47:45 | 2002-12-31T23:05:41 → 2024-02-02T13:56:52 | 2024-12-18T07:52:40 → 2025-02-01T23:44:11 |
| Nulls pickup / dropoff / distance / PU / DO | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| Nulls `passenger_count` | 71 503 | 140 162 | 540 149 |
| Durée négative | 2 | 8 | 6 |
| Durée nulle | 30 001 | 35 113 | 40 105 |
| Durée > 6 h | 2 676 | 1 772 | 1 203 |
| Durée > 24 h | 14 | 16 | 20 |
| Distance négative | 0 | 0 | 0 |
| Distance nulle | 29 373 | 60 371 | 90 893 |
| Distance > 100 mi | 135 | 59 | 162 |
| Pickup hors du mois du fichier | 52 | 18 | 22 |
| Dropoff hors du mois du fichier | 558 | 611 | 1 811 |
| LocationID hors 1..265 (pickup / dropoff) | 0 / 0 | 0 / 0 | 0 / 0 |
| Zones distinctes PU / DO | 257 / 261 | 260 / 261 | 261 / 260 |
| Lignes avec vitesse calculable (durée > 0, distance > 0) | 2 422 237 | 2 893 256 | 3 370 734 |
| Vitesse > 60 mph | 948 | 381 | 594 |
| Vitesse > 100 mph | 445 | 121 | 263 |

### Interprétation

- Les fichiers contiennent bien des **anomalies temporelles** : dates très anciennes (2002, 2008) et dates postérieures au mois du fichier, en petit volume.
- Les **durées nulles ou négatives**, les **distances nulles** et les **vitesses extrêmes** existent : les règles de qualité et la quarantaine sont nécessaires.
- Les nulls de `passenger_count` sont nombreux et croissants ; ce champ n'est pas requis pour les KPI Demand-Performance et doit être nullable, avec un flag non bloquant si utile.
- Les LocationID observés restent dans 1..265 dans ces échantillons, mais cela n'exclut pas la présence de `264`/`265` (Unknown/Outside NYC), non quantifiée ici.
- Les seuils de rejet (ex. durée > 6 h, vitesse > 100 mph) ne sont **pas fixés** : ils doivent être choisis après distribution complète et justification métier (D-05).
- **Non mesurés dans cette passe :** doublons exacts, nulls des champs financiers, distribution complète des vitesses/durées, pourcentage de `264`/`265`, qualité des 45 autres fichiers, schémas des 45 autres fichiers au-delà des footers. Ces éléments restent dans le plan de profilage.

## 6. Conséquences pour HDFS (dimensionnement indicatif)

Mesures brutes 2022–2025 :
- 48 fichiers, 38,1–77,8 Mo chacun ; **8 fichiers dépassent 64 MiB**.
- Stockage logique compressé : **2,77 GB**.
- Stockage non compressé des chunks Parquet : **4,49 GB**.
- Stockage des couches dérivées (`staging`, `clean`, `features`, `aggregates`, `quarantine`) : **non mesuré** à ce stade.

Exemples de blocs selon la configuration (calculs de planification, pas une décision) :

| Block size | Blocs si fichiers stockés séparément | Blocs si concaténation | Stockage physique RF=2 (brut seul) | RF=3 (brut seul) |
|---|---:|---:|---:|---:|
| 64 MiB | 56 | 42 | 5,55 GB | 8,32 GB |
| 128 MiB | 48 | 21 | 5,55 GB | 8,32 GB |
| 256 MiB | 48 | 11 | 5,55 GB | 8,32 GB |

Notes :
- À 128 MiB et 256 MiB, chaque fichier mensuel tient dans un bloc ; 48 blocs au total. Le nombre de fichiers est faible (48), donc le problème « petits fichiers » reste limité pour la couche brute.
- La réplication multiplie le stockage brut ; les métadonnées, les couches dérivées et les overheads ne sont pas inclus.
- **Aucune décision** sur block size, facteur de réplication ou nombre de nœuds n'est prise ici (D-04 ; D-02 Docker est tranchée).

## 7. Environnement d'exécution inspecté (2026-12-15)

| Élément | Observation réelle |
|---|---|
| Python | 3.14.10 disponible |
| `pyarrow` | non installé sur le Python hôte ; utilisé via `uv run --with pyarrow --python 3.12` |
| `specify` | CLI Spec Kit **1.1.0** installée ; `specify init --here --non-interactive --integration opencode` exécuté sur le dépôt |
| Java / Hadoop / HDFS | non trouvés sur le PATH |
| `mongosh` / `redis-cli` | non trouvés sur le PATH |
| Docker | CLI/daemon 29.10.1 présents ; images locales inspectées : `tp-hadoop:3.5.0` (Hadoop 3.5.0, JDK 17, pseudo-distribué : `hdfs://localhost:9000`, RF=1, block 128 MiB, YARN local, `hadoop-streaming-3.5.0.jar` présent), `apache/hadoop:3.5.0`, `mongo:8.0` et `tp04-mongodb:8.0` (MongoDB 8.0.38), `python:3.14-slim`, `ubuntu:24.04` ; **aucune image Redis locale** (Redis est obligatoire en démonstration, image officielle à tirer dans Docker) ; aucun conteneur projet démarré |
| Espace disque | 130 GB libres sur `/home` au moment de l'inspection |

> Cela décrit la machine d'inspection, **pas** un environnement opérationnel. **D-02 est retenue : Docker** ; l'architecture envisagée, les volumes, healthchecks et vérifications restantes sont dans `12-docker-environment.md`. Le cluster n'est pas déclaré opérationnel tant qu'un démarrage et des tests réels ne l'ont pas démontré.

## 8. Conclusion de faisabilité

**Faisable sous conditions** pour le périmètre Demand-Performance 2022–2025 :
1. Les 48 fichiers sont disponibles et représentent 167,86 M de lignes et 2,77 GB compressés, ce qui est compatible avec un projet pédagogique Hadoop dans un temps raisonnable si la période est confirmée.
2. Les **3 variantes de schéma** imposent une harmonisation canonique (notamment `Airport_fee`/`airport_fee`, types entiers, `cbd_congestion_fee`).
3. Les anomalies de qualité sont réelles et doivent être traitées par flags/quarantaine, pas ignorées.
4. La faisabilité opérationnelle dépend du déploiement et du test réel de la stack Docker (Hadoop/HDFS/YARN, MongoDB et Redis, ce dernier étant obligatoire en démonstration) ; les images Hadoop et MongoDB sont présentes localement, l'image Redis officielle reste à tirer, et aucun conteneur n'a été démarré ni vérifié. La configuration `tp-hadoop` est mono-nœud (RF=1), ses limites doivent être explicites.
5. La donnée ne permet **pas** de mesurer la demande non satisfaite ni la disponibilité des taxis ; le périmètre doit rester celui de la demande observée.

## 9. Prochaine vérification requise

Avant de figer les seuils et le dimensionnement :
- profiler les 48 fichiers (schéma, nulls, bornes temporelles, zones, doublons, distributions) ;
- déployer et tester réellement la stack Docker (HDFS/YARN, MongoDB, Redis obligatoire en démonstration) et inventorier les ressources ;
- benchmarker la conversion Parquet → format d'échange Hadoop Streaming (D-13) ;
- valider la période retenue et le barème exact avec l'enseignant (sans inventer de contrainte).
