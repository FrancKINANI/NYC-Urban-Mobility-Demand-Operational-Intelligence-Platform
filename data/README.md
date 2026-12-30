# Data directory

Emplacement local des données téléchargées pour l'inspection et le développement. Les fichiers Parquet bruts ne sont pas versionnés dans Git (voir `.gitignore`), à l'exception du snapshot du Taxi Zone Lookup décrit ci-dessous.

**Périmètre de travail actif (D-01, tranchée le 2026-12-22) :** **2025 uniquement** — 12 fichiers `yellow_tripdata_2025-01.parquet` → `yellow_tripdata_2025-12.parquet` (48 722 602 lignes, 829 973 299 octets compressés). **2022–2024 (36 fichiers) est différé** ; les fichiers correspondants peuvent rester présents localement sans être utilisés par le pipeline actif.

Contenu local observé le 2026-12-15 (non versionné) :
- `raw/yellow_taxi/` : 48 fichiers mensuels complets pour 2022–2025 (`yellow_tripdata_YYYY-MM.parquet`), totalisant exactement 2 773 818 293 octets, sans fichier `.part` ; sous-ensemble actif 2025 = 12 fichiers (829 973 299 octets), les 36 fichiers 2022–2024 étant différés.
- `reference/taxi_zone_lookup.csv` : lookup des 265 zones, **snapshot versionné par Git** (voir § Taxi Zone Lookup ci-dessous).

Structure locale prévue :
- `raw/yellow_taxi/` : fichiers `yellow_tripdata_YYYY-MM.parquet` (12 fichiers 2025 actifs ; 36 fichiers 2022–2024 différés) ;
- `reference/taxi_zone_lookup.csv` ;
- `profiled/` : rapports de profilage générés (créé lors de l'implémentation).

> **Profilage complet 2025** exécuté le 2026-12-22 (T011, V-02) : `reports/data-profile-2026-12-22.md` et `reports/evidence/data_profile_2026-12-22.json` (12 fichiers, 48 722 602 lignes, variante C). Le **profilage étendu 2022–2025** du 2026-12-20 (`reports/data-profile-2026-12-20.md`, `reports/evidence/data_profile_2026-12-20.json`) est conservé comme référence pour les années différées. Les mesures de faisabilité du 2026-12-15 portent sur les 48 fichiers via métadonnées HTTP et sur 3 fichiers complets inspectés séparément (`reports/evidence/`). Les seuils D-05/D-06/D-14 ont été **décidés le 2026-12-29** et sont implémentés/exécutés par `src/quality/policy.py` et `src/quality/prepare_production.py` (Mission 009) : rejet minimal, flags non bloquants, seuils 360 min / 100 mi / 100 mph / zones 1..265. Le chemin de travail utilisé pour le profilage 2025 (symboles de `/tmp/opencode/yellow_2025/`) n'est pas versionné.

## Taxi Zone Lookup — provenance, licence et snapshot reproductible

Décision Mission 010-C (2026-12-30) : **conserver `data/reference/taxi_zone_lookup.csv` comme snapshot immuable versionné par Git**, sans téléchargement automatique au démarrage du pipeline. Le fichier est suivi depuis le commit `0a9b122` ; `.gitignore` l'exclut puis le réautorise explicitement (`!data/reference/taxi_zone_lookup.csv`).

| Élément | Valeur vérifiée |
|---|---|
| Source officielle | NYC Taxi & Limousine Commission (TLC), page *TLC Trip Record Data* : `https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page` (lien « Taxi Zone Lookup Table (CSV) ») |
| URL du fichier | `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv` |
| Version / date serveur | `Last-Modified: 2024-02-22`, HTTP 200, `Content-Length: 12 331` octets (relevé 2026-12-15, re-vérifié 2026-12-30) |
| Snapshot local | 12 331 octets, 266 lignes physiques = 1 en-tête + **265 zones**, colonnes `LocationID,Borough,Zone,service_zone`, `LocationID` 1..265 contigus |
| Intégrité | SHA-256 `1a99e105092230f8620f301edcca7f80d3080642ff404d28ed957d3fa222c8ed` |
| Contenu sensible | Aucun : référentiel géographique public de zones de taxi (boroughs/zones/service_zone) |
| Licence | **Aucune licence explicite (SPDX/CC) n'est déclarée dans le CSV ni sur la page TLC** ; le champ `license` de la métadonnée Socrata consultée est vide. Ne pas présenter ce fichier comme « domaine public » ou « CC BY » : attribution à la NYC TLC, usage académique/local, vérifier auprès de TLC avant toute redistribution. |

**Contrôles associés** : `src/ingestion/ingest_hdfs.py` échoue explicitement si le fichier est absent (`IngestionError`) ; `validate_lookup_csv()` (`src/ingestion/contracts.py`) vérifie colonnes, 265 lignes et `LocationID` 1..265 ; le manifeste d'ingestion enregistre taille et SHA-256 source/HDFS. Toute mise à jour du référentiel doit être un nouveau snapshot documenté (URL, date, SHA-256, contrôle des 265 lignes) et non un écrasement silencieux.
