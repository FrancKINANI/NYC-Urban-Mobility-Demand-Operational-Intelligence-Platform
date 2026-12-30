> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Étude et validation de la lecture des Parquet NYC TLC 2025 avec Hadoop

**Mission :** Mission 002 — stratégie de lecture des fichiers Parquet Yellow Taxi 2025 avec Hadoop
**Date :** 2026-12-25
**Statut :** étude et PoC **réalisés** ; recommandation **soumise à validation humaine** — aucune décision architecturale tranchée, `D-13` reste ouverte et `ADR-004` reste `Proposed`.
**Preuves :** `reports/evidence/mission002_parquet_poc_2026-12-25.txt` ; code reproductible dans `poc/parquet-hadoop/`.

## 1. Résumé exécutif

Le périmètre actif est 2025 uniquement : 12 fichiers Parquet Yellow Taxi, 48 722 602 lignes, 829 973 299 octets compressés, schéma **variante C** (20 colonnes, toutes `optional` en Parquet, timestamps `int64` microsecondes sans fuseau, compression `ZSTD`). Les traitements analytiques devront lire ces fichiers dans l'environnement Hadoop 3.5.0 existant (HDFS/YARN pseudo-distribué mono-conteneur, JDK 17, 4 vCPU / 15,5 GiB RAM sur l'hôte).

Trois familles d'options ont été comparées : **A** lecture native Java MapReduce (`parquet-hadoop` / `ParquetInputFormat`), **B** conversion préalable Parquet → texte (CSV/JSONL/TSV) pour Hadoop Streaming, **C** autres approches (Spark/Hive, DuckDB local, lecture Parquet dans un mapper Streaming).

Résultats établis par des exécutions réelles ou des mesures limitées :

1. **Option A validée techniquement sur YARN/Hadoop 3.5.0** : un job MapReduce Java map-only, `ParquetInputFormat` + `GroupReadSupport` (`parquet-hadoop 1.15.2`), a lu avec succès :
   - une fixture synthétique de **120 lignes**, au schéma exact 2025, avec 3 row groups ZSTD, NULL, timestamps DST et bornes d'année : **120/120 lignes**, 13 champs de contrôle, **410 doubles non nuls vérifiés bit à bit** (IEEE 754), NULL et timestamps exacts ;
   - un échantillon réel limité de **100 000 lignes** (0,205 % de 2025 ; 75 000 lignes du row group 0 + 25 000 du row group 3), sans lire les 12 fichiers complets : **100 000/100 000 lignes**, **400 000 doubles non nuls vérifiés bit à bit**, NULL exacts.
   - La projection `parquet.read.schema` (11 colonnes source sur 20) réduit les octets Parquet lus de **9,4 %** sur l'échantillon réel et **30,2 %** sur la fixture.
2. **Option B quantifiée sur le même échantillon de 100 000 lignes**, en conversion locale Python/pyarrow (pas exécutée dans Hadoop Streaming pendant cette mission) : le texte pèse **6,03× (CSV)**, **6,10× (TSV)** et **23,31× (JSONL)** le Parquet source ; le round-trip exact n'est démontré que sous conventions explicites (`\N`, ISO microsecondes, `repr` décimal), avec un risque structurel d'ambiguïté vide/NULL pour CSV. Extrapolé (non mesuré) aux 829 973 299 octets 2025, le texte représenterait ~5,0–5,1 GB en CSV/TSV et ~19,3 GB en JSONL.
3. **Recommandation technique** : **Option A** est la meilleure stratégie de lecture Parquet dans Hadoop si les traitements MapReduce sont Java : elle supprime la couche intermédiaire texte, préserve exactement les types et permet la projection de colonnes. **Option B reste obligatoire** si l'architecture conserve des mappers Python via Hadoop Streaming, car Streaming ne lit pas Parquet ; parmi les formats mesurés, **TSV** est le plus compact et le plus rapide, CSV souffre de l'ambiguïté vide/NULL et JSONL est ~4× plus volumineux que TSV.
4. **Aucune décision n'est actée** : le choix entre « traitements analytiques en Java MapReduce (Option A) » et « Streaming Python + conversion (Option B) » dépend d'une validation humaine (contrainte pédagogique éventuelle sur Hadoop Streaming, effort de portage Java, D-03/D-13). Aucun Spark/Hive n'est introduit ; aucune analyse métier, aucune API/dashboard, aucun nombre de mappers/reducers n'a été fixé.

## 2. Périmètre, méthode et environnement

### 2.1 Contraintes respectées

- Seuls le **footer de schéma** et un **échantillon limité** d'un fichier réel (`yellow_tripdata_2025-01.parquet`) ont été lus ; les 12 fichiers 2025 complets n'ont jamais été parcourus.
- La fixture synthétique reproduit exactement le schéma Arrow et Parquet de la variante C (`arrow_schema_equal_to_reference=true`, `parquet_schema_equal_to_reference=true`) et ajoute des cas limites : NULL sur colonnes normalement remplies, timestamps DST printemps/automne, bornes 2025, date 2007, valeurs négatives, doubles `0.30000000000000004` et `1.0E-7`.
- Le PoC est **map-only** (`setNumReduceTasks(0)`) uniquement parce qu'il n'effectue aucune agrégation ; le nombre de mappers/splits est laissé à Hadoop (1 split sur chaque fichier de test). Aucun réglage de production n'est fixé.
- Aucune analyse métier, aucun changement d'architecture, aucune API/dashboard, aucun commit/push.

### 2.2 Environnement et outils

| Élément | Valeur observée |
|---|---|
| Hôte | 4 vCPU, 15,5 GiB RAM, Docker 29.10.1 |
| Conteneur Hadoop | `nyc-mobility-hadoop` healthy, image `nyc-mobility-hadoop:3.5.0` |
| Hadoop / Java (conteneur) | Hadoop 3.5.0, OpenJDK 17.0.18 ; pas de Maven/Gradle, pas de DNS Internet externe, pas de jars Parquet |
| Compilation | Hors conteneur : OpenJDK 17.0.21.1 + Maven 3.9.11 temporaires (`/tmp/opencode/mission002-tools`), dépôt local temporaire |
| Python d'analyse | Python 3.12.14 + `pyarrow 17.0.0` (venv temporaire `/tmp/opencode/mission002-venv`) |
| Job PoC | `nyc-mobility-parquet-poc.jar`, shaded 15 Mo, 120 lignes puis 100 000 lignes sur YARN réel |
| Nettoyage | Données HDFS `/tmp/mission002-2026-12-25` et `/tmp/mission002-run` supprimées ; volumes et données métier intacts ; 3 conteneurs healthy |

### 2.3 Sources et empreintes

| Fichier (dans `poc/parquet-hadoop/`) | SHA-256 |
|---|---|
| `pom.xml` | `2580b9e2a1acfd12261fba01bd419bfd007420efe2b7d23cfd4a53ad953c2e92` |
| `src/main/java/org/nycmobility/poc/ParquetReadPoC.java` | `b590c0e7b3f3feb7624800fd754e437405e66bca5f1958769761886d3ff21e75` |
| `generate_fixture.py` | `0bcf315eaec908ad312e952688f767f0131efde56d87ed93be6a9ed6e585208d` |
| `verify_poc.py` | `79b90f3c6e343bb67029f626f47cd4145486a42574407c58ffb0df70ab0bc821` |
| `benchmark_conversion.py` | `e6aecbe836a515d8032a5df6bee4133357dbce6214775e1e67e476a8796436ec` |
| Fixture `fixture_parquet_2025_synthetic.parquet` (25 838 octets) | `d1f07e00c607f5fc79a542cec4d34eb3fdeec8f9762eb6a436ebb876a2eae48a` |
| Échantillon `sample_100k.parquet` (1 964 369 octets) | `2484e802e896be3e0bb9c5e37b54b401c360cee837ffdf02df976be88d0bb6d8` |
| Jar `target/nyc-mobility-parquet-poc.jar` (build local, ignoré par Git) | `a8ebf13b3e11be769d488b1d66322125980b81ca5ff1bfbe7b9987faa02784a8` |

Le mode opératoire complet (build, génération, copie HDFS, soumission YARN, vérification, nettoyage) est dans `poc/parquet-hadoop/README.md`.

## 3. Option A — Lecture native Parquet avec Java MapReduce

### 3.1 Principe et mise en œuvre

Le mapper reçoit directement des enregistrements Parquet décodés par `parquet-hadoop` (`org.apache.parquet.hadoop.ParquetInputFormat`), sans étape texte intermédiaire. `ParquetRecordReader` lit le fichier HDFS (y compris le footer et les row groups) et matérialise chaque ligne en objet `Group` via `GroupReadSupport`. Le PoC :

- déclare `ParquetInputFormat` comme `InputFormat` et `GroupReadSupport` comme `ReadSupport` ;
- applique une **projection de colonnes** par `ReadSupport.PARQUET_READ_SCHEMA` (ici 11 colonnes source sur 20 : `VendorID`, les deux timestamps, `passenger_count`, `trip_distance`, `PULocationID`, `DOLocationID`, `store_and_fwd_flag`, `fare_amount`, `total_amount`, `cbd_congestion_fee`) ;
- distingue un NULL par `getFieldRepetitionCount(fieldIndex) == 0` (les colonnes sont `optional` dans le schéma Parquet) ;
- lit les timestamps comme `INT64` microsecondes, sans appliquer de règle de fuseau (la politique D-06 reste ouverte ; l'affichage ISO du PoC utilise UTC par convention de contrôle uniquement) ;
- émet les doubles avec leur représentation texte **et** l'hexadécimal de leurs bits IEEE 754 (`Double.doubleToRawLongBits`) pour détecter toute perte de précision ou tout arrondi ;
- échoue explicitement si le type Parquet de `tpep_pickup_datetime` n'est pas `INT64`.

Le code complet est `poc/parquet-hadoop/src/main/java/org/nycmobility/poc/ParquetReadPoC.java`.

### 3.2 Compatibilité Hadoop 3.5.0 et dépendances

| Point | Constat |
|---|---|
| Artefact Parquet | `org.apache.parquet:parquet-hadoop:1.15.2` (Java 17) |
| Build | `hadoop-client:3.5.0` en scope `provided`, `slf4j-api:1.7.36` en `provided`, `maven-shade-plugin:3.6.0` ; compilation release 17 |
| Compatibilité amont | `parquet-hadoop:1.15.2` est publié en compilant contre Hadoop 3.3.6 (`provided` dans son POM amont) ; **l'exécution réelle sur Hadoop 3.5.0 a fonctionné sans adaptation** (YARN `SUCCEEDED`, deux jobs) |
| Dépendances embarquées dans le shaded jar | `parquet-column`, `parquet-common`, `parquet-encoding`, `parquet-format-structures`, `parquet-jackson` (Jackson shadé sous `shaded/parquet/...`), `aircompressor:2.0.2`, `commons-pool:1.6`, `zstd-jni:1.5.6-6` |
| Conflits évités | `snappy-java:1.1.10.7` et `javax.annotation-api:1.3.2` **exclus** du shaded jar car Hadoop 3.5.0 fournit déjà `snappy-java:1.1.10.4` et `javax.annotation-api:1.3.2` ; `slf4j-api` et Hadoop restent fournis par l'image (aucun jar Hadoop/Avro/Guava non shadé embarqué) |
| Codec ZSTD | Les fichiers TLC 2025 sont en ZSTD. L'image Hadoop contient `zstd-jni-1.5.6-4.jar` sous `share/hadoop/tools/lib/`, pas sur le classpath MapReduce par défaut : `zstd-jni:1.5.6-6` est donc embarqué dans le jar du job (deux versions côté à côte dans l'image, sans conflit observé) |
| Contrainte d'exploitation | Maven et JDK 17 sont absents de l'image Hadoop, et le conteneur n'a pas d'accès à Maven Central : le jar doit être compilé hors conteneur puis copié/soumis via `docker cp` + `hadoop jar` (ou l'image devrait être enrichie de Maven, ce qui n'a pas été fait) |

### 3.3 Résultats YARN réels

| Mesure | Fixture synthétique (120 lignes) | Échantillon réel limité (100 000 lignes) |
|---|---|---|
| Fichier d'entrée | 25 838 octets, 3 row groups ZSTD | 1 964 369 octets, 2 row groups ZSTD |
| Job / application | `job_1798188482141_0006` (`application_…_0006`) | `job_1798188482141_0007` (`application_…_0007`) |
| Statut | `SUCCEEDED`, `SUCCESS` présent | `SUCCEEDED`, `SUCCESS` présent |
| Splits / map tasks | 1 / 1 | 1 / 1 |
| `Map input records` / sortie | 120 / 120 | 100 000 / 100 000 |
| Vérification indépendante pyarrow | 120 lignes, 13 champs, 410 doubles bit à bit, NULL exacts (`passenger_count=38`, `trip_distance=11`, `store_and_fwd_flag=23`, `fare_amount=10`, `total_amount=10`, `cbd_congestion_fee=39`) | 100 000 lignes, 13 champs, 400 000 doubles bit à bit, NULL exacts (`passenger_count=25 000`, `store_and_fwd_flag=25 000`) |
| Octets Parquet lus (`parquet.bytesread`) | 11 194 sans projection → **7 815** avec projection (-30,2 %) | 1 953 372 sans projection → **1 769 605** avec projection (-9,4 %) |
| `Bytes Read` / `Bytes Written` (HDFS) | 16 275 / 21 218 | 1 776 239 / 18 105 271 |
| Mémoire physique pic du map | 236 695 552 octets (~226 MiB) | 334 680 064 octets (~319 MiB) |
| CPU map cumulé | 4 320 ms | 8 220 ms |
| Temps mural du job (incl. démarrage YARN) | 48,3 s | 46,8 s |

Lecture des résultats :

- La vérification est un **contrôle d'exactitude**, pas un benchmark de débit : le temps mural est dominé par l'ordonnancement YARN et les deux jobs ont des volumes très différents pour des durées voisines. Aucune extrapolation de performance aux 48,7 M lignes n'est faite.
- La mémoire observée est celle d'une JVM de map sur un seul split (et non un dimensionnement de production) ; elle reste très inférieure à la limite conteneur de 8 GiB, mais devra être mesurée sur des fichiers complets et plusieurs splits avant de fixer `mapreduce.map.memory.mb` (D-04).
- Les timestamps microsecondes, les NULL et les doubles sont préservés **au bit près** sur les deux jeux ; la projection réduit effectivement la lecture (les colonnes non demandées ne sont pas décodées).

### 3.4 Limites et points de vigilance de l'Option A

- Le PoC utilise `GroupReadSupport` et l'API générique `Group`/`SimpleGroup` (avec un cast vers `SimpleGroup` pour retrouver le schéma) : c'est simple et suffisant pour valider la lecture, mais un `ReadSupport` personnalisé ou un `RecordMaterializer` typé serait préférable pour un job de production (moins d'allocations, schéma explicite). À décider en phase d'implémentation.
- La projection du PoC déclare les timestamps comme `int64` simple (sans annotation `TIMESTAMP`), ce qui suffit à lire les microsecondes brutes ; la sémantique temporelle (fuseau/DST, D-06) reste à trancher séparément.
- Un seul fichier par job a été testé ; le comportement multi-fichiers/répertoires et le nombre de splits par fichier n'ont pas été mesurés (même si `FileInputFormat`/`ParquetInputFormat` le supportent par conception).
- `parquet-hadoop` ajoute ~15 Mo de jar shaded et un cycle de build Maven hors image ; toute mise à jour de version devra être testée contre le Hadoop de l'image (risque de conflit snappy/zstd/jackson à surveiller).
- L'Option A ne fournit pas le parsing Python ni la qualité/quarantaine : si celles-ci restent en Python, elles devront soit produire un Parquet propre relu par Java, soit être portées en Java — c'est un impact d'architecture à évaluer (D-03).

## 4. Option B — Conversion préalable Parquet → format texte

### 4.1 Principe

Une étape Python/pyarrow lit les Parquet (idéalement après harmonisation/qualité), applique le schéma canonique et écrit un format texte ligne par ligne dans HDFS (`features/exchange/`). Hadoop Streaming consomme ensuite ces lignes avec des mappers Python (stdin). C'est l'architecture actuellement décrite dans `docs/13-processing-and-parquet-analysis.md` (anciennement « Option A » de ce document, renommée **Option B** ici pour suivre la numérotation de la Mission 002).

### 4.2 Mesures sur échantillon limité (100 000 lignes)

Protocole : `poc/parquet-hadoop/benchmark_conversion.py` relit les 75 000 premières lignes du row group 0 (sans NULL) et 25 000 premières lignes du row group 3 (NULL sur `passenger_count`, `RatecodeID`, `store_and_fwd_flag`, `congestion_surcharge`, `Airport_fee`) de `yellow_tripdata_2025-01.parquet`, réécrit un Parquet ZSTD de référence (1 964 369 octets), puis convertit en JSONL, TSV et CSV sur l'hôte 4 vCPU (3 passes par format). Ce n'est **pas** un test Hadoop Streaming : seule la conversion est mesurée.

| Format | Taille (octets) | Ratio vs Parquet | Médiane (3 passes) | Lignes/s (médiane) | Round-trip exact | SHA-256 du fichier |
|---|---:|---:|---:|---:|---|---|
| Parquet ZSTD (référence) | 1 964 369 | 1,00× | lecture 0,53 s | — | — | `2484e802…bb6d8` |
| TSV (`NULL = \N`, ISO micros) | 11 989 761 | 6,10× | 2,26 s | ~44 200 | oui sous conventions | `f9518da2…196231` |
| CSV (`NULL = champ vide`) | 11 839 762 | 6,03× | 2,68 s | ~37 300 | oui sous conventions | `2b053ee7…f952e` |
| JSON Lines (`null`, ISO micros) | 45 789 473 | 23,31× | 2,69 s | ~37 100 | oui sous conventions | `c932cf58…413c2d` |

Variabilité observée : une passe antérieure sur la même machine a donné des médianes de 3,97–5,11 s (~19 600–25 200 lignes/s) selon la charge de l'hôte. Les débits locaux ne doivent pas être extrapolés à 48,7 M de lignes : le coût réel d'Option B inclut l'écriture HDFS du texte, sa relecture par Streaming et le parsing dans les mappers Python, non mesurés ici.

### 4.3 Préservation des types et conventions

- **Timestamps** : sérialisés en ISO `YYYY-MM-DDTHH:MM:SS.ffffff` puis relus en microsecondes ; le round-trip exact est vérifié sur l'échantillon. Cela suppose une convention de fuseau explicite (ici naïve, cohérente avec des timestamps sans fuseau) et un parseur strict côté consommateur.
- **Doubles** : sérialisés avec `repr()` Python (aller-retour binaire exact en Python) ; un consommateur Java/autre doit garantir un parsing IEEE 754 équivalent. Aucune troncature n'est introduite par `repr`, mais la garantie dépend du parseur et de la locale (séparateur décimal).
- **NULL** : `\N` en TSV (non ambigu avec une chaîne vide), chaîne vide en CSV. CSV **ne distingue structurellement pas** une chaîne vide d'un NULL sans convention supplémentaire ; l'échantillon ne contenait aucune chaîne vide, mais `store_and_fwd_flag` ou de futures colonnes texte pourraient en contenir. JSONL distingue `null` et `""` mais coûte 23,31× le Parquet.
- **Types** : le texte ne porte pas le schéma ; le consommateur doit connaître les 20 types et les 6 colonnes entières, 2 timestamps, 1 chaîne et 11 doubles. Toute évolution de schéma casse le parseur ou exige un contrat versionné.
- **Volumétrie intermédiaire** : extrapolation **indicative et non mesurée** sur les 829 973 299 octets Parquet 2025 : CSV ~5,0 GB, TSV ~5,1 GB, JSONL ~19,3 GB (en supposant un ratio constant et une compression HDFS absente ; les vrais fichiers peuvent varier). Le stockage et les I/O augmentent d'autant, alors que le Parquet source est déjà de 0,83 GB.

### 4.4 Limites de l'Option B

- Ajoute une étape de conversion, un stockage intermédiaire et deux passages I/O (écriture puis lecture HDFS) avant le job analytique ; cette étape doit être comptée, rejouable et réconciliée (`exchange_rows`).
- La qualité, la quarantaine et les features sont déjà prévues en Python dans le pipeline actuel : la conversion peut s'y intégrer naturellement, mais elle reste un coût et une duplication de données.
- Aucun benchmark de parsing dans Hadoop Streaming n'a été exécuté pendant cette mission ; T018/T019 restent donc à compléter avant de trancher D-13.
- Le format hybride `clé\tvaleur_json` n'a pas été mesuré ici.

## 5. Option C — Autres approches

| Approche | Évaluation | Verdict pour cette mission |
|---|---|---|
| **Spark** (Spark SQL / DataFrame) | Lit Parquet nativement, gère la projection et les types, écosystème riche ; mais introduit un nouveau moteur, de nouvelles images/services, une couche de configuration et une consommation mémoire supérieure ; absent de l'image Hadoop actuelle, non testé, et hors des technologies prévues par l'architecture/Docker | Non retenu sans besoin métier démontré ; si un besoin SQL distribué apparaît, nouvelle étude/ADR dédiée |
| **Hive** (tables externes Parquet) | Lecture Parquet via SerDe, SQL déclaratif ; ajoute HiveServer/Metastore et une nouvelle dépendance lourde pour un mono-nœud 4 vCPU ; non installé/non testé | Non retenu |
| **DuckDB local** | Très efficace pour lire/profiler Parquet sur un seul hôte (utilisé pour le profilage 2025 du 2026-12-22) ; ne s'exécute pas sur YARN/HDFS et ne satisfait pas la démonstration Hadoop | Outil complémentaire de profilage/contrôle, pas substitut au job Hadoop |
| **Lecture Parquet dans un mapper Streaming** | Contourne le contrat Streaming (un mapper reçoit des lignes, pas des fichiers) et devrait gérer les splits/chemins à la main ; fragile | Rejeté |
| **Variantes Java de A** | `AvroReadSupport` (Avro fourni par Hadoop 1.11.5) ou `ReadSupport` personnalisé typé ; le PoC a préféré `GroupReadSupport` pour éviter le couplage Avro et rester minimal | Variantes d'implémentation de A, pas des options concurrentes |

Aucun de ces choix n'est imposé : Spark/Hive ne sont pas introduits sans justification ; DuckDB reste un outil local de profilage.

## 6. Comparaison argumentée

| Critère | A — Java MapReduce natif | B — Conversion préalable + Streaming | C — Spark/Hive/autres |
|---|---|---|---|
| **Compatibilité Hadoop 3.5.0** | **Validée en exécution réelle** : YARN `SUCCEEDED`, 2 jobs, `parquet-hadoop 1.15.2` sur Hadoop 3.5.0/JDK 17 | Compatible par construction (Streaming + lignes texte) ; conversion non exécutée dans Hadoop pendant cette mission | Spark/Hive absents de l'image ; compatibilité non testée ; intégration lourde |
| **Complexité** | Élevée : build Maven/JDK hors image, shaded jar 15 Mo, gestion des versions (snappy/zstd/jackson), code Java à maintenir | Moyenne : conversion Python/pyarrow + conventions de sérialisation ; parseurs à écrire/tester | Élevée : nouveau moteur, images, configuration, exploitation |
| **Performances** | Pas de couche texte ni de conversion ; projection effective (-9,4 % d'octets lus sur 11/20 colonnes) ; débit global non mesuré | Coût de conversion mesuré localement (2,3–5,1 s pour 100k lignes selon format/charge) + écriture/lecture HDFS + parsing Streaming ; non mesuré globalement | Non mesuré ; surcoût mémoire/ordonnancement probable sur 15,5 GiB / 4 vCPU |
| **Mémoire** | JVM map : pic observé ~226 MiB (120 lignes) et ~319 MiB (100k lignes, 1 split) ; à mesurer à l'échelle | Conversion Python hors Hadoop : mémoire pyarrow non mesurée à l'échelle ; Streaming : mémoire par ligne texte faible | Potentiellement élevée (Spark/Hive) ; non mesurée |
| **Volume intermédiaire** | **Nul** (lecture directe du Parquet source ; seuls les résultats du job sont écrits) | **6,0–23,3×** le Parquet sur l'échantillon ; ~5,0–19,3 GB indicatifs pour 2025 (non mesuré) | Dépend du moteur |
| **Types / précision** | **Exacte** : NULL, timestamps micros et 400 000 doubles vérifiés bit à bit ; projection typée | Exacte seulement sous conventions explicites ; CSV ambigu vide/NULL ; TSV `\N` robuste ; JSONL lourd ; parsing à garantir | Dépend du moteur/format ; non testé ici |
| **Maintenabilité** | Dépendances Java à gouverner (Hadoop fournit snappy/javax ; zstd embarqué) ; code de lecture centralisé | Pipeline Python plus simple à lire, mais deux représentations des données et conventions fragiles | Multiplication des technologies et des compétences à maintenir |
| **Adéquation académique** | Java MapReduce natif sur Hadoop/YARN : bonne démonstration technique ; peut entrer en tension avec une exigence de Hadoop Streaming/Python si elle existe (à clarifier, D-03) | Compatible avec l'architecture Streaming/Python actuellement décrite et le cours | Hors périmètre technologique prévu sauf exigence explicite |
| **Déploiement Docker** | Aucun changement d'image requis pour exécuter le jar (copie + `hadoop jar`) ; build hors conteneur (Maven absent) ou image à enrichir | `pyarrow` requis pour la conversion (hôte/venv ou futur conteneur pipeline) ; échange stocké dans HDFS | Nouvelles images/services et ressources à ajouter |
| **Statut** | **PoC validé** ; candidat recommandé si les jobs passent en Java | **Mesures partielles** ; obligatoire si Streaming/Python est conservé | Non retenu à ce stade |

## 7. Recommandation et décisions à valider

### 7.1 Recommandation

1. **Pour la lecture des Parquet dans Hadoop, l'Option A est techniquement supérieure et validée** : elle lit directement les fichiers, supprime le volume intermédiaire (6–23×) et la double I/O, préserve exactement les types et permet la projection de colonnes. Elle est donc recommandée **à condition que la couche MapReduce soit Java** (au moins le mapper de lecture et les transformations associées), ce qui suppose de mettre à jour D-03 et ADR-004 et de porter les contrats logiques Demande/Performance/OD en Java MapReduce.
2. **Si une contrainte pédagogique ou le choix d'architecture impose Hadoop Streaming avec mappers Python**, l'Option A ne peut pas alimenter directement Streaming : **l'Option B reste nécessaire**. Parmi les formats mesurés, **TSV** est recommandé (6,10×, ~44k lignes/s localement, `\N` non ambigu) ; CSV n'est acceptable qu'avec une convention d'échappement et une règle explicite pour vide/NULL ; JSONL est à réserver aux cas où la lisibilité/évolution prime malgré ses 23,31× et ses ~45,8 MB pour 100k lignes. Le format hybride reste à mesurer si cette voie est retenue.
3. **Aucune décision n'est tranchée par ce rapport** : D-13 reste ouverte, ADR-004 reste `Proposed`. Le choix final appartient à l'humain après les questions ci-dessous.

### 7.2 Questions à trancher humainement

1. Le barème/le professeur impose-t-il **Hadoop Streaming** (scripts mapper/reducer Python ou équivalent) ou un job **MapReduce Java** est-il accepté ? (D-03)
2. Si Java MapReduce est accepté, valide-t-on le portage des traitements analytiques vers l'Option A (avec build hors conteneur et dépendances Parquet shaded), ou préfère-t-on conserver Python pour la qualité/features et utiliser une étape intermédiaire ?
3. Si Streaming Python est conservé, valide-t-on **TSV** comme format d'échange (D-13), avec les conventions documentées, avant de compléter T018/T019 par un test de parsing dans Streaming ?

Tant que ces réponses ne sont pas données, aucune valeur par défaut ne doit être présentée comme acquise dans le code ou la documentation.

## 8. Ce qui n'a pas été fait

- Aucun fichier 2025 complet n'a été lu ; aucune des 48 722 602 lignes n'a été traitée ; l'échantillon réel est limité à 100 000 lignes (0,205 %).
- Aucun job analytique (Demande, Performance, OD), aucun job pilote WordCount Java, aucune analyse métier, aucune API/dashboard.
- Aucun nombre de mappers/reducers de production n'a été fixé ; le PoC est map-only par nature.
- Option B : aucune conversion exécutée dans Hadoop Streaming, aucun benchmark de parsing des mappers Python, pas de mesure de débit distribué ; l'extrapolation de volume 2025 est indicative.
- Option A : pas de test multi-fichiers/répertoires, pas de `ReadSupport` typé personnalisé, pas de mesure mémoire à l'échelle des 12 fichiers, pas de décision sur le fuseau/DST (D-06).
- Spark/Hive n'ont pas été installés ni testés (choix assumé : ne pas introduire de technologie non justifiée).
- Aucun commit/push n'a été effectué ; l'override systemd `TimeoutStopSec` reste non appliqué (hors périmètre de cette mission).

## 9. Références et preuves

- Preuves d'exécution complètes : `reports/evidence/mission002_parquet_poc_2026-12-25.txt`.
- Code et scripts reproductibles : `poc/parquet-hadoop/` (`README.md`, `pom.xml`, source Java, générateur de fixture, vérificateur, benchmark Option B).
- Analyse et options Hadoop : `docs/13-processing-and-parquet-analysis.md`, `docs/adr/ADR-004-mapreduce-job-design.md`.
- Registre des décisions : `docs/10-open-decisions-and-risks.md` (D-03, D-13, journal du 2026-12-25).
- Environnement Docker/Hadoop : `docs/12-docker-environment.md`, `docs/reviews/audit-infrastructure-docker-2026-12-25.md`.
- Profilage 2025 : `reports/data-profile-2026-12-22.md`.
