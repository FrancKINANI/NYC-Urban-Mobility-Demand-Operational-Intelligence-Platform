# Glossaire

| Terme | Définition |
|---|---|
| **Demande observée** | Nombre de courses Yellow Taxi effectivement enregistrées et terminées ; proxy de l'activité, pas de la demande totale. |
| **Demande non satisfaite** | Personnes souhaitant un trajet en taxi sans en trouver ou renonçant ; non mesurable avec les seuls fichiers TLC. |
| **Pickup** | Départ d'un trajet enregistré (`tpep_pickup_datetime`, `PULocationID`). |
| **Dropoff** | Arrivée d'un trajet enregistré (`tpep_dropoff_datetime`, `DOLocationID`). |
| **Taxi Zone** | Zone géographique TLC identifiée par `LocationID` (1..265) via le lookup `Zone`, `Borough`, `service_zone`. |
| **Zone 264 / 265** | Zones spéciales du lookup : `Unknown / N/A` et `N/A / Outside of NYC`. |
| **TLC** | New York City Taxi & Limousine Commission. |
| **Parquet** | Format colonne compressé utilisé par TLC pour les fichiers mensuels. |
| **HDFS** | Hadoop Distributed File System ; stockage distribué des couches du pipeline. |
| **Hadoop Streaming** | Interface permettant d'exécuter des scripts mapper/reducer via stdin/stdout dans Hadoop. Standard, elle lit des lignes texte et ne lit pas directement Parquet ; **repli historique uniquement** si une contrainte académique imposait Streaming (D-03/D-13 : Java MapReduce natif Parquet retenu). |
| **WordCount Java** | Job pilote MapReduce écrit en Java (API `org.apache.hadoop.mapreduce`), packagé en `nyc-mobility-wordcount.jar` (classe `org.nycmobility.WordCount`) et soumis par `hadoop jar`. Il compte les occurrences de mots d'un corpus texte HDFS et sert uniquement à valider la chaîne Java/YARN/HDFS ; il ne produit pas les agrégats analytiques. Implémenté, compilé et exécuté avec succès le 2026-12-25 (Mission 004, T019a, `application_1798188482141_0008` `SUCCEEDED`). |
| **Fonction logique de mapping** | Transformation élémentaire « un enregistrement → paires clé/valeur » (Demande, Performance, OD), indépendante du nombre de jobs ou de classes mapper. |
| **Classe `Mapper` Hadoop** | Implémentation (Java ou script déclaré comme mapper) qui matérialise une fonction de mapping dans un job. |
| **Tâche mapper (map task)** | Exécution parallèle d'un mapper sur un split d'entrée ; un job peut lancer plusieurs tâches mapper. |
| **Job MapReduce** | Exécution complète d'une phase map, d'un shuffle/sort et d'une phase reduce ; un job Java natif peut lancer plusieurs tâches mapper et reducer (nombre non figé, D-03). |
| **Fonction logique de réduction /Reducer** | Agrégation associative par clé après shuffle/sort ; à distinguer de la tâche reducer et du nombre de tâches reducer. |
| **Tâche reducer (reduce task)** | Exécution parallèle d'un reducer sur une partition de clés ; son nombre (`mapreduce.job.reduces`) est un paramètre d'exécution. |
| **Format d'échange** | Représentation texte ligne par ligne produite depuis Parquet pour alimenter Hadoop Streaming ; hors MVP par D-13 (lecture directe Parquet), étudiée seulement comme repli historique. |
| **Enregistrement harmonisé** | Ligne convertie au schéma canonique avant décision de validité ; peut contenir des anomalies. |
| **Enregistrement valide** | Enregistrement harmonisé satisfaisant les règles bloquantes (`is_valid=true`), seul agrégé. |
| **Feature calculée** | Champ dérivé déterministe (durée, vitesse, heure), distinct des champs sources. |
| **Docker** | Environnement d'exécution retenu (D-02 : Docker Compose) ; convention projet `nyc-mobility-*` (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-api:dev` future ; conteneurs `nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`, `nyc-mobility-api` future) ; **stack de développement construite le 2026-12-23, auditée, stabilisée et validée par 10 tests réels le 2026-12-25** (HDFS/YARN, MongoDB, Redis `redis:8.8` volatile sans persistance, persistance HDFS-MongoDB) ; données 2025 + lookup chargées et vérifiées dans HDFS le 2026-12-25 (Mission 004). |
| **Variante C** | Variante de schéma des fichiers Yellow Taxi 2025 : 20 colonnes, identique à la variante B (2023-02 → 2024-12) avec en plus `cbd_congestion_fee`. Seule variante du périmètre 2025. |
| **Périmètre 2025** | Périmètre de travail actif (D-01/D-16) : Yellow Taxi 2025 uniquement, 12 fichiers, 48 722 602 lignes, 0,83 GB compressés, 1,29 GB non compressés ; 2022–2024, 2026 et autres types de taxi sont hors MVP. |
| **Healthcheck** | Contrôle de santé d'un service Docker utilisé pour l'ordre de démarrage et la disponibilité ; en place et validés le 2026-12-25 pour Hadoop (JMX + REST YARN), MongoDB (`mongosh ping`) et Redis (`redis-cli ping`) ; endpoint `/health` de l'API implémenté (Mission 011) avec statut Redis `ok`/`unavailable` (Mission 012). |
| **`run_id`** | Identifiant unique d'une exécution du pipeline. |
| **`dataset_version`** | Identifiant d'un ensemble figé de données source et référentiel. |
| **Quarantaine** | Stockage des lignes rejetées avec leur motif et traçabilité. |
| **Cache-aside** | Pattern où l'application lit le cache, puis la source de vérité en cas de miss, et remplit le cache. Obligatoire ici pour la démonstration Redis exigée par le professeur ; D-10 : TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB, Redis jamais source de vérité. |
| **TTL** | Time To Live ; durée de vie d'une clé Redis avant expiration. |
| **Baseline naïve / saisonnière** | Prévisions de référence comparées : naïve (même heure le jour précédent, t-24 h) et saisonnière (même heure la semaine précédente, t-168 h), D-11 ; horizon 24 h. |
| **MAE / RMSE** | Mean Absolute Error / Root Mean Squared Error ; métriques d'erreur de prévision. |
| **Leakage** | Utilisation involontaire d'information future ou de la cible dans les features d'entraînement. |
| **ADR** | Architecture Decision Record ; document court décrivant contexte, décision, conséquences. |
| **Spec Kit** | Outil GitHub de spécification pilotée par documents ; CLI `specify` initialisée dans ce dépôt. |
| **`TBD`** | To Be Determined ; valeur ou borne restant à fixer à l'implémentation sans invention (les décisions D-01 à D-16 sont closes le 2026-12-29 ; les conditions résiduelles ne sont pas des décisions ouvertes). |
| **`Proposed`** | Proposition documentée non encore validée/accepted. |
