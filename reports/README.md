# Reports

**Périmètre actif (D-01, 2026-12-22) : 2025 uniquement** — 12 fichiers, 48 722 602 lignes. Les mesures 2022–2025 sont conservées comme référence pour les années différées.

- `evidence/mission004_hdfs_ingestion_2025.txt` : **preuves Mission 004 (2026-12-25)** — audit local, préflight, ingestion HDFS des 12 Parquet 2025 + lookup (12 fichiers, 48 722 602 lignes, 829 973 299 octets, SHA-256 source = HDFS), vérification indépendante 31/31, idempotence `ALREADY_INGESTED`, test de refus d'écrasement, échec initial corrigé, exécution du job pilote WordCount Java T019a sur YARN/HDFS, état final HDFS/services et hashes. Rapport : `docs/reviews/mission004-hdfs-ingestion-report.md`.
- `data-profile-2026-12-22.md` : **profilage complet 2025** (12 fichiers, 48 722 602 lignes, aucun échantillonnage) produit par `scripts/profile_data.py` ; rapport lisible et implications pour D-05/D-06/D-14.
- `evidence/data_profile_2026-12-22.json` : preuves chiffrées complètes du profilage 2025 (global, par fichier, schéma variante C, doublons, DST, montants négatifs, quantiles, ressources).
- `evidence/tlc_yellow_2022_2025_metadata.json` : mesures réelles des 48 fichiers Yellow Taxi 2022–2025 via lecture des footers Parquet (date, lignes, tailles compressée/non compressée) ; sous-ensemble actif 2025 = 12 fichiers. Il s'agit de métadonnées Parquet, pas d'un profilage du contenu.
- `evidence/sample_quality_3_months.json` : comptages qualité réels sur les seuls fichiers 2022-01, 2024-01 et 2025-01 (vérification historique du 2026-12-15). Ne pas généraliser ces observations.
- `data-profile-2026-12-20.md` : **profilage complet étendu 2022–2025** (48 fichiers, 167 858 646 lignes, aucun échantillonnage), **hors périmètre actif** (2022–2024 différé) ; conservé comme référence.
- `evidence/data_profile_2026-12-20.json` : preuves chiffrées complètes du profilage étendu (global, par fichier, par année, schémas, doublons, DST, montants négatifs, ressources hôte).
- Le rapport de faisabilité correspondant est `docs/03-data-feasibility-report.md`.
- Les rapports de revue documentaire sont dans `docs/reviews/`.

Les profilages ont été réalisés hors pipeline (DuckDB local). Depuis la Mission 004 (2026-12-25), l'ingestion HDFS 2025 + lookup et le job pilote WordCount Java T019a ont été exécutés sur la stack Hadoop (preuves dans `reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; aucun job analytique, aucune analyse métier, aucune publication MongoDB ni cache Redis applicatif n'a été exécuté. Les rapports des futurs benchmarks/prévisions seront versionnés datés ou placés dans `reports/generated/` (ignoré par Git) selon la décision d'équipe.
