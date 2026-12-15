# Data directory

Emplacement local des données téléchargées pour l'inspection et le développement. Les données brutes ne sont pas versionnées dans Git (voir `.gitignore`).

Contenu local observé le 2026-12-15 (non versionné) :
- `raw/yellow_taxi/` : 48 fichiers mensuels complets pour 2022–2025 (`yellow_tripdata_YYYY-MM.parquet`), totalisant exactement 2 773 818 293 octets, sans fichier `.part` ; ces fichiers sont présents localement mais ne constituent pas une preuve de profilage complet.
- `reference/taxi_zone_lookup.csv` : lookup des 265 zones.

Structure locale prévue :
- `raw/yellow_taxi/` : fichiers `yellow_tripdata_YYYY-MM.parquet` (48 fichiers pour 2022–2025) ;
- `reference/taxi_zone_lookup.csv` ;
- `profiled/` : rapports de profilage générés (créé lors de l'implémentation).

> Les mesures de faisabilité du 2026-12-15 portent sur les 48 fichiers via métadonnées HTTP et sur 3 fichiers complets inspectés séparément (`reports/evidence/`). Le profilage complet des 48 fichiers reste à exécuter (D-05, V-02).
