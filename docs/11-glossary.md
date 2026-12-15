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
| **Hadoop Streaming** | Interface permettant d'exécuter des scripts mapper/reducer via stdin/stdout dans Hadoop. |
| **Mapper logique** | Responsabilité de transformation clé/valeur (Demand, Performance, OD), indépendamment de son déploiement physique. |
| **Reducer** | Étape d'agrégation par clé après shuffle/sort. |
| **`run_id`** | Identifiant unique d'une exécution du pipeline. |
| **`dataset_version`** | Identifiant d'un ensemble figé de données source et référentiel. |
| **Quarantaine** | Stockage des lignes rejetées avec leur motif et traçabilité. |
| **Cache-aside** | Pattern où l'application lit le cache, puis la source de vérité en cas de miss, et remplit le cache. |
| **TTL** | Time To Live ; durée de vie d'une clé Redis avant expiration. |
| **Baseline naïve** | Prévision de référence simple (ex. même heure la veille) utilisée pour comparer un modèle. |
| **MAE / RMSE** | Mean Absolute Error / Root Mean Squared Error ; métriques d'erreur de prévision. |
| **Leakage** | Utilisation involontaire d'information future ou de la cible dans les features d'entraînement. |
| **ADR** | Architecture Decision Record ; document court décrivant contexte, décision, conséquences. |
| **Spec Kit** | Outil GitHub de spécification pilotée par documents ; CLI `specify` initialisée dans ce dépôt. |
| **`TBD`** | To Be Determined ; décision non prise. |
| **`Proposed`** | Proposition documentée non encore validée/accepted. |
