> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 004 — Audit, ingestion et validation des données NYC TLC 2025 dans HDFS

**Date :** 2026-12-25
**Statut :** **mission réalisée et vérifiée** — les 12 fichiers Parquet Yellow Taxi 2025 et le Taxi Zone Lookup sont chargés dans HDFS, intégrité et manifeste vérifiés indépendamment ; le job pilote WordCount Java (T019a) est compilé et exécuté avec succès sur YARN/HDFS. **Aucune analyse métier, aucun nettoyage D-05, aucune agrégation, aucune API/dashboard, aucune modification de l'infrastructure Docker.** *(Traçabilité Git : aucun commit/push n'a été effectué **pendant** l'exécution de la Mission 004 ; ses livrables ont ensuite été intégrés au commit `2296f0d` sur `main`, aligné sur `origin/main` avant la Mission 005. Voir l'addendum dans `reports/evidence/mission004_hdfs_ingestion_2025.txt`.)*
**Preuves :** [`reports/evidence/mission004_hdfs_ingestion_2025.txt`](../../reports/evidence/mission004_hdfs_ingestion_2025.txt)
**Code :** [`src/ingestion/`](../../src/ingestion/README.md) (ingestion, contrats, vérification), [`poc/wordcount/`](../../poc/wordcount/README.md) (T019a)
**Décisions :** D-03, D-04, D-05, D-06, D-07, D-13, D-14 restent **ouvertes** ; aucune décision n'est tranchée par cette mission.

---

## 1. Audit initial (Phase 0)

### 1.1 Environnement et état de HDFS avant toute écriture

| Élément | Constat du 2026-12-25 (avant ingestion) |
|---|---|
| Hôte | Linux x86_64, 4 vCPU, ~15,5 GiB RAM ; `/home` ~132 Go libres, `/tmp` ~6,6 Go libres |
| Docker | 29.10.1 ; `nyc-mobility-hadoop` (`nyc-mobility-hadoop:3.5.0`), `nyc-mobility-mongodb`, `nyc-mobility-redis` tous `Up (healthy)` depuis ~14 h |
| HDFS | `hdfs://localhost:9000`, NameNode/DataNode actifs, safe mode OFF ; racine ne contenait que `/tmp` (répertoire YARN), **`/data` inexistant, aucune donnée 2025 dans HDFS** |
| YARN | ResourceManager `STARTED`, 1 NodeManager actif, 4096 Mo / 2 vCores ; 7 applications soumises/terminées (PoC Mission 002 + tests Mission 001), aucune en cours |
| Outils | Python 3.14.10 sans pyarrow/pandas ; `uv 0.12.7` disponible ; toolchain temporaire Mission 002 (`/tmp/opencode/mission002-venv` : Python 3.12.14 + pyarrow 17.0.0 ; JDK 17.0.21.1 + Maven 3.9.11) réutilisée ; pas de JDK/Maven sur l'hôte ni dans l'image Hadoop |
| Sources | `data/raw/yellow_taxi/` : 48 fichiers 2022–2025 ; **12 fichiers 2025** actifs ; `data/reference/taxi_zone_lookup.csv` |
| Infrastructure Mission 001 | Non modifiée (compose, volumes, entrypoint, images intacts) |

### 1.2 Inventaire des 12 fichiers 2025 (métadonnées lues dans les footers Parquet)

- **12 fichiers présents**, lisibles, non vides, noms `yellow_tripdata_2025-01.parquet` → `2025-12.parquet`.
- **829 973 299 octets** au total ; **48 722 602 lignes** ; **53 row groups** (4 ou 5 par fichier).
- **Schéma unique identique sur les 12 fichiers** : variante C, 20 colonnes, toutes `nullable`, timestamps `timestamp[us]`, `store_and_fwd_flag` `large_string`, `VendorID`/`PULocationID`/`DOLocationID` `int32`, `passenger_count`/`RatecodeID`/`payment_type` `int64`, 10 montants/distances `double`, `created_by = parquet-cpp-arrow version 16.1.0`.
- Empreinte de schéma canonique (JSON trié des noms/types/nullabilité) : `ec2b70e23697bdfb4ccde8cb171491044ea39acb6be49f97673331f45fd92d7d`.
- **Lookup** : `taxi_zone_lookup.csv`, 12 331 octets, 266 lignes physiques (en-tête + **265 lignes**), colonnes `LocationID,Borough,Zone,service_zone`, IDs 1..265 uniques, SHA-256 `1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed`.
- Cohérent avec le profilage 2025 du 2026-12-22 (D-01) ; aucun fichier manquant, illisible ou incomplet.

### 1.3 Choix de structure HDFS

L'énoncé proposait la structure candidate `/nyc-taxi/raw/yellow/2025/`, `/nyc-taxi/reference/`, `/nyc-taxi/manifests/`.
L'architecture Mission 003 (`docs/14` §4.A, table « Sorties et organisation HDFS (ADR-003) ») et l'ADR-003
définissent le contrat existant `/data/nyc_mobility/...`. La mission demandant une structure **cohérente
avec l'architecture Mission 003**, c'est **le contrat ADR-003 qui a été appliqué** :

```text
/data/nyc_mobility/raw/yellow_taxi/year=2025/month=MM/yellow_tripdata_2025-MM.parquet
/data/nyc_mobility/reference/taxi_zone_lookup/taxi_zone_lookup.csv
/data/nyc_mobility/runs/{run_id}/ingestion_manifest.json
/data/nyc_mobility/validation/wordcount/input/corpus.txt       # preuve technique T019a
/data/nyc_mobility/validation/wordcount/output/part-r-00000    # preuve technique T019a
```

Le script accepte `--hdfs-root` : si le barème imposait littéralement `/nyc-taxi/...`, ce point
nécessiterait une validation humaine et un avenant explicite à ADR-003 (voir §9).

---

## 2. Fichiers créés et modifiés

### 2.1 Créés

| Fichier | Rôle |
|---|---|
| `src/ingestion/__init__.py` | Paquet + version du script (`1.0.0`) |
| `src/ingestion/contracts.py` | Contrats 2025 (12 fichiers, 48 722 602 lignes, 829 973 299 octets, 53 row groups, variante C 20 colonnes, lookup 265 IDs 1..265), métadonnées footer Parquet, empreinte schéma, SHA-256 streaming, validation lookup |
| `src/ingestion/hdfs_utils.py` | Adaptateur Docker CLI (`docker cp`, `hdfs dfs -put/-get/-mv/-cat/-rm/-df/-stat`) + WebHDFS (`GETFILESTATUS`/`LISTSTATUS`) ; nettoyage systématique des répertoires temporaires conteneur |
| `src/ingestion/ingest_hdfs.py` | Préflight, contrôle des cibles, transfert sécurisé temporaire → vérification → `mv`, refus d'écrasement, idempotence/reprise, manifeste, mesures |
| `src/ingestion/verify_hdfs.py` | Vérification indépendante HDFS / sources / manifeste, sortie JSON optionnelle, code retour non nul si écart |
| `src/ingestion/README.md` | Procédure, format du manifeste, contrôles d'intégrité, reprise, limites |
| `poc/wordcount/pom.xml` | Build Maven Java 17, `hadoop-client:3.5.0` + `slf4j-api:1.7.36` en `provided`, jar `nyc-mobility-wordcount.jar` |
| `poc/wordcount/src/main/java/org/nycmobility/WordCount.java` | Job pilote T019a (`TokenizerMapper`, `IntSumReducer` + combiner, driver) |
| `poc/wordcount/corpus.txt` | Corpus texte contrôlé (4 lignes, 14 mots, hors données TLC) |
| `poc/wordcount/README.md` | Dépendances, compilation, soumission, sortie attendue |
| `docs/reviews/mission004-hdfs-ingestion-report.md` | Le présent rapport |
| `reports/evidence/mission004_hdfs_ingestion_2025.txt` | Preuves complètes (audit, logs, vérification, idempotence, conflit, T019a, état final, hashes) |

`poc/wordcount/target/` est ignoré par `.gitignore` (`target/`).

### 2.2 Mis à jour

| Fichier | Mise à jour |
|---|---|
| `README.md` | Statut d'implémentation (ingestion HDFS 2025 et WordCount T019a réalisés), commandes d'ingestion/vérification et liens vers le rapport/preuves Mission 004 |
| `docs/14-analytical-pipeline-architecture.md` | Statut et §4.A mis à jour : étape A désormais implémentée, exécutée et vérifiée (Mission 004) ; B–F inchangées et non implémentées |
| `docs/07-implementation-plan.md` | Phase 1 : WordCount Java et ingestion 2025 marqués réalisés ; reste qualité/préparation B |
| `docs/10-open-decisions-and-risks.md` | Journal Mission 004, état « ce qui n'a pas été fait » et prochaines actions actualisés ; D-03/D-04/D-05/D-06/D-13/D-14 inchangées |
| `docs/README.md` | Carte documentaire : statuts et lien vers le rapport Mission 004 |
| `specs/001-core-analytics/tasks.md` | T019a, T022, T023 marquées `[x]` avec références de preuves (T021 partiel : seule la structure nécessaire à l'ingestion A est créée) |
| `src/README.md` | `src/ingestion/` n'est plus un simple placeholder |
| `reports/README.md` | Ajout de la preuve Mission 004 |

Aucun fichier source dans `data/raw/` ou `data/reference/` n'a été modifié ; aucun fichier Docker/Compose n'a été modifié.

---

## 3. Organisation HDFS finale

```text
/data/nyc_mobility/
├── raw/yellow_taxi/year=2025/
│   ├── month=01/yellow_tripdata_2025-01.parquet ... month=12/yellow_tripdata_2025-12.parquet
├── reference/taxi_zone_lookup/taxi_zone_lookup.csv
├── runs/
│   ├── run_20261225T224900Z_94f26c/ingestion_manifest.json   # FAILED (tentative initiale, voir §8)
│   ├── run_20261225T225052Z_3b7f14/ingestion_manifest.json   # SUCCEEDED / LOADED
│   └── run_20261225T230044Z_d1875a/ingestion_manifest.json   # ALREADY_INGESTED (seconde exécution)
└── validation/wordcount/
    ├── input/corpus.txt
    └── output/{_SUCCESS, part-r-00000}
```

- `du -s -h` : `raw/yellow_taxi/year=2025` **791,5 MiB** (= 829 973 299 octets), `reference/taxi_zone_lookup` 12,0 KiB, `runs` 153,8 KiB ; `validation` 167 octets.
- `hdfs dfs -df` après ingestion : 236,5 G taille, **800,6 M utilisés** (avant : 2,4 M), 122,5 G disponibles.
- `hdfs fsck /data/nyc_mobility/raw/yellow_taxi/year=2025` : **HEALTHY**, 0 bloc manquant/corrompu (RF=1, 12 blocs attendus, fichiers < 128 MiB).
- **Aucun résidu** : aucun `tmp_ingestion`, `.part`, `_COPYING_` sous `runs/` ; `/tmp/nyc-mobility-ingestion` du conteneur vide ; source HDFS temporaire de test conflit supprimée.
- Les fichiers bruts sont **immuables** : noms d'origine conservés, aucun réencodage, SHA-256 identique source/HDFS.

---

## 4. Contrôles par fichier (12/12)

Vérification indépendante (`verify_hdfs.py` sur le run `SUCCEEDED`) : **31 checks PASS, 0 FAIL**, durée 110,61 s.
Pour chaque fichier : présence HDFS, taille, SHA-256 source = HDFS, lignes, row groups, schéma (empreinte + 20 colonnes/types) et mtime/taille/SHA-256 source reconstatés — **tous OK**.

| Mois | Fichier | Taille (o) | Lignes | Row groups | SHA-256 (source = HDFS) |
|---|---|---:|---:|---:|---|
| 2025-01 | `yellow_tripdata_2025-01.parquet` | 59 158 238 | 3 475 226 | 4 | `9af277e4c0d3f9deb30644da822981e1e7df6af58313170fd3aa8a474485488a` |
| 2025-02 | `yellow_tripdata_2025-02.parquet` | 60 343 086 | 3 577 543 | 4 | `037cba555a73663f3a51a2c27816e40e3feb364769942bdf122b9da31e377bd3` |
| 2025-03 | `yellow_tripdata_2025-03.parquet` | 69 964 745 | 4 145 257 | 4 | `20c4b77cce457b7cfdae77c5069ca7dc91c167f876a41467f4502ab69487a186` |
| 2025-04 | `yellow_tripdata_2025-04.parquet` | 67 352 824 | 3 970 553 | 4 | `6f98938de9380a3f85600533816f0dc0e6d9b5b210e485d623952bac599bbe28` |
| 2025-05 | `yellow_tripdata_2025-05.parquet` | 77 837 865 | 4 591 845 | 5 | `7ef46bcd0fceee7f8c0bb38a532be05bceefabb512d4bb0b32a7727dd862b15c` |
| 2025-06 | `yellow_tripdata_2025-06.parquet` | 73 542 954 | 4 322 960 | 5 | `1bea7f5b09c744414451fa7fef09fbc5a393ffb1621c859be6ba0df23a14e1b6` |
| 2025-07 | `yellow_tripdata_2025-07.parquet` | 66 943 728 | 3 898 963 | 4 | `1efa6a0458dc60341f7f81dcbb5015af731f42d1a109f4e0d594dd46970fd4ef` |
| 2025-08 | `yellow_tripdata_2025-08.parquet` | 62 293 743 | 3 574 091 | 4 | `b982ace703e3564d92e94edae5ec93515f4f1fb07a5b95e7404c32464c1a6a89` |
| 2025-09 | `yellow_tripdata_2025-09.parquet` | 72 432 945 | 4 251 015 | 5 | `cd39b9901f01d1fd752d45cbaec91ee5f68c4dddf9e261e938c1dbab404644c7` |
| 2025-10 | `yellow_tripdata_2025-10.parquet` | 75 267 589 | 4 428 699 | 5 | `e1f63caf331bc6230d9c6f757cb88e55fdc2bddde185fb414d2c947abdc773c3` |
| 2025-11 | `yellow_tripdata_2025-11.parquet` | 71 134 255 | 4 181 444 | 4 | `2cf2f3127f96d4d5dea30f8afe05119cf8e4ba57bd9e60b789d3f296fc8459ab` |
| 2025-12 | `yellow_tripdata_2025-12.parquet` | 73 701 327 | 4 305 006 | 5 | `eaba7ff61ebb6453fc6f673fda43d621380307f869b768b124992e8486c785e1` |

**Lookup** : `taxi_zone_lookup.csv`, 12 331 octets source = HDFS, SHA-256
`1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed`, 265 lignes, colonnes conformes, IDs 1..265 — **OK** (source inchangée).

**Autres contrôles indépendants** : manifeste présent et lisible ; champs requis présents ; `status=SUCCEEDED` ;
`config_hash` recalculé identique ; 12 noms et chemins attendus sans doublon ; `raw/` contient exactement 12 fichiers ;
`reference/` exactement le lookup ; aucun résidu temporaire ; totaux HDFS = manifeste ; total lignes/octets/row groups conformes D-01.

---

## 5. Totaux

| Mesure | Valeur vérifiée |
|---|---:|
| Fichiers Parquet | **12** |
| Lignes (somme footers) | **48 722 602** |
| Octets (source = HDFS) | **829 973 299** (~791,5 MiB) |
| Row groups | **53** |
| Schémas distincts | **1** (variante C, 20 colonnes) |
| Lookup | **265** lignes, 12 331 octets |
| SHA-256 source = HDFS | **12/12 + lookup** |
| Fichiers temporaires/résidus | **0** |
| Manifeste | `SUCCEEDED` vérifié ; `ALREADY_INGESTED` pour la seconde exécution |

---

## 6. Mesures de performance, d'espace et de mémoire

### 6.1 Ingestion réelle (`run_20261225T225052Z_3b7f14`, `SUCCEEDED`)

- **Durée totale du run : 424,52 s** (7 min 04,5 s), incluant préflight SHA-256, contrôle des cibles, création des répertoires HDFS, 12 transferts + lookup, vérification HDFS avant publication, renommages, contrôles finaux et écriture du manifeste.
- Somme des transferts `docker cp` + `hdfs dfs -put` : **84,22 s** ; **débit moyen 9,85 Mo/s** (≈ 9,40 MiB/s), min 7,40 Mo/s (2025-02), max 13,54 Mo/s (2025-07) ; débit agrégé `829 973 299 / 84,22 s`.
- Somme des vérifications HDFS préalables (relecture `hdfs dfs -get` + `docker cp` + SHA-256 + footer) : **93,52 s** ; somme des renommages `mv` : **68,22 s**.
- Surcoût hors temps fichier (~171 s) : préflight local (SHA-256 des 0,83 Go + footers), création des 12 répertoires mensuels via CLI `hdfs` (démarrage JVM par commande), contrôles finaux, écriture du manifeste (4,04 s pour le `put`).
- **Mémoire du processus d'ingestion** : pic RSS Python **57,72 MiB** (`ru_maxrss`, hôte), enfants `docker` **57,72 MiB** ; aucun fichier chargé en RAM (hash par blocs de 1 MiB, fichiers transférés par `docker cp`/`hdfs put`). Les JVM HDFS du conteneur ne sont pas comptées dans ce chiffre.
- **Espace disque** :
  - HDFS : `used_bytes` 2 509 533 → 839 025 052 octets (**+836 515 519 o**, soit ~797,8 MiB, incluant données + manifestes/métadonnées) ; `available` 132 422 316 032 → 131 539 922 944.
  - Hôte : libre 132 422 316 032 → 131 539 922 944 octets (**−882 393 088 o**) ; écart dû au volume HDFS + stockage Docker/overlay des copies temporaires supprimées.
- **Snapshot ressources conteneurs après exécution** (`docker stats --no-stream`, non un pic) : Hadoop **838,5 MiB / 8 GiB** (10,24 %), MongoDB 108,3 MiB / 2 GiB, Redis 1,54 MiB / 512 MiB. Conteneurs tous `healthy` ; YARN 8 applications soumises/complétées, 0 échec.

### 6.2 Détail par fichier

| Mois | Transfert `cp`+`put` (s) | Débit (o/s) | Vérification HDFS (s) | Publication `mv` (s) | Total fichier (s) |
|---|---:|---:|---:|---:|---:|
| 2025-01 | 7,453 | 7 937 041,97 | 10,616 | 6,407 | 25,248 |
| 2025-02 | 8,151 | 7 402 999,83 | 6,971 | 5,217 | 21,211 |
| 2025-03 | 5,316 | 13 160 224,03 | 6,777 | 4,011 | 16,451 |
| 2025-04 | 6,119 | 11 006 704,51 | 7,143 | 8,223 | 21,930 |
| 2025-05 | 7,084 | 10 987 146,34 | 5,848 | 4,545 | 17,993 |
| 2025-06 | 6,421 | 11 454 060,84 | 7,461 | 4,106 | 18,360 |
| 2025-07 | 4,943 | 13 541 970,82 | 6,225 | 5,387 | 17,071 |
| 2025-08 | 6,837 | 9 111 107,71 | 8,265 | 5,622 | 21,344 |
| 2025-09 | 7,339 | 9 869 773,82 | 7,364 | 7,108 | 22,325 |
| 2025-10 | 8,849 | 8 505 913,70 | 8,785 | 5,936 | 24,575 |
| 2025-11 | 7,883 | 9 023 702,84 | 9,277 | 5,949 | 23,701 |
| 2025-12 | 7,822 | 9 422 170,55 | 8,785 | 5,707 | 22,871 |

Lecture : le démarrage JVM de chaque commande `hdfs dfs` (plusieurs secondes) domine les temps
sur ces fichiers de 56–74 MiB ; le débit effectif de transfert (~7,4–13,5 Mo/s) est une mesure
réelle sur cette machine 4 vCPU, non extrapolée.

### 6.3 Vérification indépendante et idempotence

- **Vérification indépendante** (run `SUCCEEDED`) : **110,61 s** pour relire les 12 fichiers + lookup depuis HDFS, recalculer SHA-256/footers et vérifier les sources et le manifeste ; 31 checks PASS / 0 FAIL. Le coût fort est la relecture complète (~0,83 Go) via `hdfs dfs -get` (démarrage JVM + copie hôte).
- **Seconde exécution** (`run_20261225T230044Z_d1875a`) : **89,82 s**, `status=ALREADY_INGESTED`, **0 fichier transféré**, 12 fichiers + lookup déjà présents et identiques, pic RSS **57,30 MiB** ; **mtimes HDFS des 12 fichiers bruts strictement inchangés** avant/après (preuve §[5b]).
- **Test de refus d'écrasement** (HDFS temporaire `/tmp/mission004-conflict-test`, supprimé après test) : fichier existant divergent dans `raw/` → `OverwriteConflictError` (taille, SHA-256), code retour 1, **aucun transfert/écrasement**, manifeste `FAILED`, rien publié.

---

## 7. Test technique T019a — WordCount Java

- **Code** : `poc/wordcount/` (`org.nycmobility.WordCount`, API `org.apache.hadoop.mapreduce`, Java 17, mapper + reducer + combiner, driver `Job`). Aucun nombre de mappers/reducers fixé dans le code (valeurs par défaut Hadoop).
- **Compilation hors conteneur** : JDK 17.0.21.1 + Maven 3.9.11 (toolchain temporaire hors dépôt). Le premier build **hors-ligne** a échoué car `snappy-java:1.1.10.4` (dépendance transitive `provided`) manquait du cache local ; la résolution Maven en ligne l'a téléchargé (2,1 Mo depuis Maven Central), puis **BUILD SUCCESS**. Jar produit : `poc/wordcount/target/nyc-mobility-wordcount.jar` (5,2 Ko), SHA-256 `b1f402e1d55f9c472b4f8ee59c5309bf5af6955271b6b63de0a5dc4f4ba9e008` (identique dans le conteneur).
- **Corpus contrôlé** : `poc/wordcount/corpus.txt`, 4 lignes, 14 mots, SHA-256 `4a61d75b5792e8c6215a29c458cd7b1af4ea0e433cfa8c78a29158d701aa175a` (identique local/HDFS), déposé dans `/data/nyc_mobility/validation/wordcount/input/corpus.txt`.
- **Soumission** : `hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount /data/nyc_mobility/validation/wordcount/input /data/nyc_mobility/validation/wordcount/output` → code retour 0.
- **YARN** : `job_1798188482141_0008` / `application_1798188482141_0008`, `State: FINISHED`, **`Final-State: SUCCEEDED`**, elapsed YARN ~24,17 s ; `Launched map tasks=1`, `Launched reduce tasks=1` (défaut, non choisis), `Map input records=4`, `Map output records=14`, `Combine input records=14`, `Combine output records=8`, `Reduce input groups=8`, `Reduce output records=8`, `Peak Map Physical memory=267 165 696 o` (~254,8 MiB), `Peak Reduce Physical memory=209 170 432 o` (~199,5 MiB), `HDFS bytes written=71`.
- **Sortie HDFS** (`_SUCCESS` + `part-r-00000`, 71 o, SHA-256 `3cd044dc13ec259a6cad161614a11b7fc606b8a046f07fd13320075d7456044c`) :

```text
hadoop	4
hdfs	2
java	1
mapreduce	2
mobility	1
nyc	1
wordcount	1
yarn	2
```

Conforme au comptage attendu. **Validation technique Java/YARN/HDFS uniquement** : ce job ne lit aucune donnée TLC, ne produit aucun agrégat et ne tranche pas D-03/D-13. La sortie est conservée sous `validation/wordcount/` (preuve, hors couches analytiques).

---

## 8. Problèmes rencontrés et résolus

1. **Tentative réelle initiale échouée (`run_20261225T224900Z_94f26c`)** : le script ne créait pas les répertoires parents `raw/yellow_taxi/year=2025/month=MM/` avant `hdfs dfs -mv` ; échec après transfert/vérification du premier fichier temporaire. **Aucun fichier publié**, temporaire nettoyé, **manifeste `FAILED` conservé** comme trace. Correction (création des parents des seuls fichiers manquants) puis relance → `SUCCEEDED` (§6).
2. **Test de conflit initial** : avant durcissement, un fichier existant non Parquet déclenchait `ArrowInvalid` au lieu d'un conflit explicite. Corrigé : taille/SHA-256 comparés avant lecture du footer ; le test final produit bien `OverwriteConflictError` (§6.3).
3. **WebHDFS `OPEN`** redirige vers le hostname interne du DataNode (`90ab742d606a`), non résoluble depuis l'hôte. Les métadonnées (`GETFILESTATUS`/`LISTSTATUS`) fonctionnent sur `127.0.0.1:9870` ; la lecture des manifestes et des fichiers passe par `hdfs dfs -cat`/`-get` dans le conteneur. Aucun changement d'infrastructure.
4. **Débit/coût des commandes HDFS** : JVM démarrée à chaque commande (`-mkdir`, `-put`, `-get`, `-mv`) ; c'est la raison principale des ~425 s du run et des 110 s de vérification. Aucune optimisation non mesurée n'a été appliquée.
5. **Build Maven T019a hors-ligne** : dépendance transitive manquante dans le cache ; résolue par accès réseau Maven Central, sans modifier le projet ni l'image.
6. Aucune corruption, aucun checksum mismatch, aucune source modifiée, aucun résidu temporaire, aucun volume/image/conteneur supprimé ou modifié.

---

## 9. Décisions nécessitant une validation humaine

1. **Chemin HDFS** : ADR-003 / `docs/14` (`/data/nyc_mobility/...`) retenu ; la structure candidate `/nyc-taxi/...` de l'énoncé n'est pas appliquée. Si le barème exige littéralement `/nyc-taxi/...`, valider un changement de contrat ADR-003 (le script est paramétrable via `--hdfs-root`, mais les emplacements déjà chargés devraient être déplacés/réingérés).
2. **Conservation des preuves T019a dans HDFS** (`/data/nyc_mobility/validation/wordcount/`) et des manifestes `FAILED`/`ALREADY_INGESTED` sous `runs/` : utiles à la traçabilité ; leur nettoyage éventuel nécessite une validation (aucune commande destructive n'a été faite).
3. **D-04** : dimensionnement HDFS toujours ouvert ; le volume brut est désormais mesuré (829 973 299 octets, ~791,5 MiB, 12 blocs RF=1), mais les couches dérivées B ne le sont pas.
4. **D-03/D-13/D-05/D-06/D-14** inchangées et toujours bloquantes pour la suite (B de production et C).
5. **Outillage Java de compilation** : JDK/Maven ne sont pas dans l'image Hadoop ; le jar est compilé hors conteneur. Faut-il enrichir l'image ou conserver ce mode ? Décision non prise ; l'infrastructure Mission 001 n'a pas été modifiée.
6. **Persistance après recréation** : non retestée pendant la Mission 004 (infrastructure non modifiée ; persistance HDFS/MongoDB déjà validée par 10 tests Mission 001). Les données sont dans les volumes HDFS existants ; un test de redémarrage dédié reste possible si souhaité.

---

## 10. Prochaine mission recommandée

**Mission 005 — socle de préparation/qualité par lots (B) sur les données HDFS 2025, avec mesures réelles** (après ou en parallèle de la clarification D-03/D-13) :

1. implémenter la lecture/écriture Parquet par lots bornés (fichier → row group → lots PyArrow) depuis `raw/` (téléchargement/streaming borné, jamais 48,7 M lignes en RAM) ;
2. poser les fixtures de tests couvrant les cas limites et la réconciliation `raw_rows = valid_rows + rejected_rows`, sans figer les règles D-05/D-06/D-14 non validées ;
3. mesurer temps, RSS, tailles de `staging/`, `clean/`, `quarantine/` sur un fichier puis sur le corpus, et documenter les preuves ;
4. avant tout traitement B de production, trancher D-05/D-06/D-14 à partir du profilage 2025 ; ne pas implémenter C avant D-03/D-13 ; ne toujours pas modifier l'infrastructure Docker validée, ne pas lancer d'analyse métier complète, ne pas committer/pousser sans autorisation.

---

## 11. Critères d'acceptation — bilan

| Critère | Statut | Preuve |
|---|---|---|
| 12 fichiers Parquet 2025 présents dans HDFS | **OK** | §3, §4, vérification indépendante |
| SHA-256 source = HDFS | **OK** (12/12 + lookup) | §4, `verify_hdfs.py` |
| Tailles source = HDFS | **OK** (12/12 + lookup) | §4 |
| Métadonnées et nombres de lignes vérifiés | **OK** (lignes, row groups, schéma identique, 48 722 602) | §4, §5 |
| Manifeste reflète l'état final | **OK** (`SUCCEEDED`, 57 153 o, SHA-256 `db931c5a…b733a` ; vérifié indépendamment) | §4, preuves §[10] |
| Aucun fichier source modifié | **OK** (SHA-256, taille, mtime source recontrôlés) | §4 |
| Ingestion reproductible et refuse les écrasements | **OK** (`ALREADY_INGESTED`, mtimes inchangés ; conflit refusé) | §6.3 |
| Mesures réelles documentées | **OK** | §6 |
| Infrastructure reste saine | **OK** (3 conteneurs healthy, YARN 0 échec, fsck HEALTHY) | §3, preuves §[9] |
| Aucune analyse métier lancée | **OK** | aucun job analytique, aucun nettoyage/agrégation |
| T019a WordCount Java | **OK** (compilé, YARN `SUCCEEDED`, sortie conforme) | §7 |
| Aucun commit/push pendant la mission | **OK à l'exécution** | modifications laissées non commitées le 2026-12-25 ; livrables intégrés ensuite au commit `2296f0d` sur `main` (addendum dans les preuves Mission 004) |

**Limites restantes** : aucune analyse métier ; D-04 et décisions ouvertes non tranchées ; restauration de volume non testée ;
persistance après recréation non retestée dans cette mission ; le débit dépend fortement du démarrage JVM par commande `hdfs dfs`.
