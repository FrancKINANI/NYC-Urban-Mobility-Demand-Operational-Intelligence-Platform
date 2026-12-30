# Data directory

Emplacement local des données téléchargées pour l'inspection et le développement. Les données brutes ne sont pas versionnées dans Git (voir `.gitignore`).

**Périmètre de travail actif (D-01, tranchée le 2026-12-22) :** **2025 uniquement** — 12 fichiers `yellow_tripdata_2025-01.parquet` → `yellow_tripdata_2025-12.parquet` (48 722 602 lignes, 829 973 299 octets compressés). **2022–2024 (36 fichiers) est différé** ; les fichiers correspondants peuvent rester présents localement sans être utilisés par le pipeline actif.

Contenu local observé le 2026-12-15 (non versionné) :
- `raw/yellow_taxi/` : 48 fichiers mensuels complets pour 2022–2025 (`yellow_tripdata_YYYY-MM.parquet`), totalisant exactement 2 773 818 293 octets, sans fichier `.part` ; sous-ensemble actif 2025 = 12 fichiers (829 973 299 octets), les 36 fichiers 2022–2024 étant différés.
- `reference/taxi_zone_lookup.csv` : lookup des 265 zones.

Structure locale prévue :
- `raw/yellow_taxi/` : fichiers `yellow_tripdata_YYYY-MM.parquet` (12 fichiers 2025 actifs ; 36 fichiers 2022–2024 différés) ;
- `reference/taxi_zone_lookup.csv` ;
- `profiled/` : rapports de profilage générés (créé lors de l'implémentation).

> **Profilage complet 2025** exécuté le 2026-12-22 (T011, V-02) : `reports/data-profile-2026-12-22.md` et `reports/evidence/data_profile_2026-12-22.json` (12 fichiers, 48 722 602 lignes, variante C). Le **profilage étendu 2022–2025** du 2026-12-20 (`reports/data-profile-2026-12-20.md`, `reports/evidence/data_profile_2026-12-20.json`) est conservé comme référence pour les années différées. Les mesures de faisabilité du 2026-12-15 portent sur les 48 fichiers via métadonnées HTTP et sur 3 fichiers complets inspectés séparément (`reports/evidence/`). Les seuils D-05/D-06/D-14 ont été **décidés le 2026-12-29** et sont implémentés/exécutés par `src/quality/policy.py` et `src/quality/prepare_production.py` (Mission 009) : rejet minimal, flags non bloquants, seuils 360 min / 100 mi / 100 mph / zones 1..265. Le lookup `reference/taxi_zone_lookup.csv` est dé-ignoré par `.gitignore` (`!data/reference/taxi_zone_lookup.csv`) mais reste **non suivi** tant qu'aucun commit ne l'a ajouté (décision de suivi à prendre explicitement ; le pipeline le lit depuis `data/reference/` ou HDFS `reference/`). Le chemin de travail utilisé pour le profilage 2025 (symboles de `/tmp/opencode/yellow_2025/`) n'est pas versionné.
