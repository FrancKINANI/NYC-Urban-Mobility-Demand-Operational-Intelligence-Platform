# PoC Mission 002 — lecture native Parquet avec Hadoop

Ce répertoire contient le PoC isolé de la Mission 002 : un job MapReduce **map-only** qui lit
un fichier Parquet avec `ParquetInputFormat` / `GroupReadSupport` (parquet-hadoop 1.15.2)
dans l'environnement Hadoop 3.5.0 existant, avec projection de colonnes.

Ce n'est **pas** un job analytique et il ne fixe aucun nombre de mappers/reducers de production.
Le PoC valide uniquement la lecture : colonnes, `NULL`, timestamps microsecondes et doubles
bit à bit. Voir le rapport `docs/reviews/parquet-hadoop-ingestion-study.md`.

## Fichiers

- `pom.xml` : build Maven Java 17, `parquet-hadoop:1.15.2`, Hadoop `3.5.0` en `provided`,
  jar shaded `nyc-mobility-parquet-poc.jar`.
- `src/main/java/org/nycmobility/poc/ParquetReadPoC.java` : driver et mapper.
- `generate_fixture.py` : génère un petit Parquet synthétique (120 lignes, 3 row groups, ZSTD)
  au schéma exact d'un fichier Yellow Taxi 2025, avec NULL, timestamps DST/bornes et valeurs
  numériques limites.
- `verify_poc.py` : relit le Parquet avec pyarrow (indépendamment de Java) et vérifie la sortie
  du job (lignes, NULL, timestamps, bits IEEE 754 des doubles).
- `benchmark_conversion.py` : mesure sur un échantillon limité (100 000 lignes d'**un seul**
  fichier 2025, row groups 0 et 3) la conversion Parquet → CSV/JSONL/TSV ; sert à la
  comparaison Option B de l'étude.

## Prérequis

- JDK 17 et Maven 3.9.x pour compiler (hors image Hadoop ; l'image `nyc-mobility-hadoop:3.5.0`
  contient JDK 17 mais pas Maven).
- Un environnement Python avec `pyarrow` (testé avec `pyarrow==17.0.0`) pour générer la
  fixture, vérifier et mesurer. Exemple : `uv run --with pyarrow==17.0.0 python ...`.
- La stack Mission 001 démarrée (`nyc-mobility-hadoop` healthy).

## Commandes exécutées (Mission 002, 2026-12-25)

```bash
# 1. Build du jar shaded (sortie dans target/, ignorée par Git)
cd poc/parquet-hadoop
mvn -q package
ls -lh target/nyc-mobility-parquet-poc.jar

# 2. Fixture synthétique + vérification du schéma contre un vrai fichier 2025
uv run --with pyarrow==17.0.0 python generate_fixture.py \
  --out /tmp/opencode/mission002-poc/fixture_parquet_2025_synthetic.parquet \
  --reference-parquet ../../data/raw/yellow_taxi/yellow_tripdata_2025-01.parquet

# 3. Copie dans le conteneur et dépôt HDFS temporaire
docker exec nyc-mobility-hadoop bash -lc 'rm -rf /tmp/mission002-run && mkdir -p /tmp/mission002-run'
docker cp target/nyc-mobility-parquet-poc.jar nyc-mobility-hadoop:/tmp/mission002-run/
docker cp /tmp/opencode/mission002-poc/fixture_parquet_2025_synthetic.parquet \
  nyc-mobility-hadoop:/tmp/mission002-run/
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'hdfs dfs -mkdir -p /tmp/mission002-2026-12-25/input && \
   hdfs dfs -put -f /tmp/mission002-run/fixture_parquet_2025_synthetic.parquet /tmp/mission002-2026-12-25/input/'

# 4. Soumission YARN réelle
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'cd /tmp/mission002-run && hadoop jar nyc-mobility-parquet-poc.jar \
   org.nycmobility.poc.ParquetReadPoC \
   /tmp/mission002-2026-12-25/input /tmp/mission002-2026-12-25/output'

# 5. Récupération de la sortie et vérification indépendante
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'hdfs dfs -get -f /tmp/mission002-2026-12-25/output/part-m-00000 /tmp/mission002-run/actual_output.tsv'
docker cp nyc-mobility-hadoop:/tmp/mission002-run/actual_output.tsv /tmp/opencode/mission002-poc/actual_output.tsv
uv run --with pyarrow==17.0.0 python verify_poc.py \
  /tmp/opencode/mission002-poc/fixture_parquet_2025_synthetic.parquet \
  /tmp/opencode/mission002-poc/actual_output.tsv

# 6. Nettoyage du HDFS temporaire (jamais les volumes ni les données métier)
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'hdfs dfs -rm -r -f /tmp/mission002-2026-12-25 && rm -rf /tmp/mission002-run'
```

## Notes de dépendances

- `parquet-hadoop:1.15.2` déclare Hadoop `provided` (3.3.6 à la compilation) ; le PoC compile
  contre Hadoop `3.5.0` et s'exécute sur l'image `nyc-mobility-hadoop:3.5.0` (JDK 17).
- Le jar shaded embarque les dépendances runtime Parquet (parquet-column/common/encoding/
  format-structures, parquet-jackson shaded, aircompressor, commons-pool, zstd-jni).
- `snappy-java` et `javax.annotation-api` sont exclus du jar shaded pour éviter de dupliquer
  les classes déjà fournies par Hadoop (snappy 1.1.10.9 dans les images projet reconstruites le 2026-12-30, annotations 1.3.2) ; le codec ZSTD
  des fichiers TLC 2025 est embarqué (zstd-jni 1.5.6-6).
- Aucun jar Hadoop, aucun Avro, aucun Guava/Jackson applicatif n'est embarqué.

## Limites

- Le PoC lit 120 lignes synthétiques et un échantillon de 100 000 lignes réelles (0,2 % de
  2025) ; aucune mesure de débit à l'échelle des 48,7 millions de lignes n'est prétendue.
- Aucun nombre de mappers/reducers n'est choisi : `setNumReduceTasks(0)` est imposé uniquement
  parce que le PoC de lecture est map-only ; le nombre de splits/mappers est laissé à Hadoop
  (1 split sur les fichiers de test).
- La fixture synthétique ajoute des cas limites (NULL sur colonnes normalement sans NULL,
  timestamps DST, valeurs négatives) pour tester le typage, pas pour représenter les taux
  métier 2025.
