# Data directory

Emplacement local prévu pour les données téléchargées lors de l'inspection et du développement. Les données brutes ne doivent pas être committées dans Git (voir `.gitignore`).

Structure locale suggérée :
- `raw/yellow_taxi/` : fichiers `yellow_tripdata_YYYY-MM.parquet` ;
- `reference/taxi_zone_lookup.csv` ;
- `profiled/` : rapports de profilage générés.

> Aucune donnée n'est stockée ici dans cette livraison documentaire. La faisabilité a été vérifiée via HTTP et un échantillon temporaire hors dépôt.
