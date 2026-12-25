# Job pilote T019a — WordCount Java (`org.nycmobility.WordCount`)

Job MapReduce Java minimal (API `org.apache.hadoop.mapreduce`, JDK 17) destiné uniquement à
valider la chaîne **compilation Java → soumission YARN → entrée/sortie HDFS** sur la stack
`nyc-mobility-hadoop:3.5.0`. Il ne lit aucun fichier TLC, ne produit aucun agrégat analytique
et ne tranche ni D-03 ni D-13.

## Fichiers

- `pom.xml` : `hadoop-client:3.5.0` et `slf4j-api:1.7.36` en scope `provided`, Java 17,
  jar final `target/nyc-mobility-wordcount.jar`.
- `src/main/java/org/nycmobility/WordCount.java` : mapper `TokenizerMapper`, reducer
  `IntSumReducer` (utilisé aussi comme combiner), driver `WordCount`.
- `corpus.txt` : petit corpus texte contrôlé (4 lignes, 14 mots), sans données TLC.

## Prérequis et dépendances

- JDK 17 et Maven 3.9.x **hors conteneur** : l'image Hadoop fournit JDK 17 mais pas Maven,
  et le conteneur n'a pas d'accès à Maven Central. Le jar est compilé sur l'hôte puis copié
  dans le conteneur avec `docker cp`.
- `hadoop-client:3.5.0` est fourni par l'image Hadoop (`provided`), le jar ne contient donc
  que les classes du job.
- Stack Mission 001 démarrée (`nyc-mobility-hadoop` healthy).

## Commandes de référence

```bash
# 1. Compilation hors conteneur (exemple avec un JDK 17 + Maven locaux)
export JAVA_HOME=/chemin/vers/jdk-17
cd poc/wordcount
mvn -q package
ls -lh target/nyc-mobility-wordcount.jar

# 2. Corpus contrôlé et jar dans le conteneur / HDFS (répertoire de validation dédié)
docker cp target/nyc-mobility-wordcount.jar nyc-mobility-hadoop:/tmp/nyc-mobility-wordcount.jar
docker cp corpus.txt nyc-mobility-hadoop:/tmp/nyc-mobility-wordcount-corpus.txt
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'hdfs dfs -mkdir -p /data/nyc_mobility/validation/wordcount/input && \
   hdfs dfs -put /tmp/nyc-mobility-wordcount-corpus.txt \
     /data/nyc_mobility/validation/wordcount/input/corpus.txt'

# 3. Soumission YARN réelle (sans choisir de nombre de mappers/reducers)
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount \
   /data/nyc_mobility/validation/wordcount/input \
   /data/nyc_mobility/validation/wordcount/output'

# 4. Lecture de la sortie
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'hdfs dfs -ls /data/nyc_mobility/validation/wordcount/output && \
   hdfs dfs -cat /data/nyc_mobility/validation/wordcount/output/part-r-*'
```

Sortie attendue sur `corpus.txt` :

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

Ce répertoire est une preuve technique T019a, pas une couche analytique du pipeline.
