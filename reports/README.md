# Reports

- `evidence/tlc_yellow_2022_2025_metadata.json` : mesures réelles des 48 fichiers Yellow Taxi 2022–2025 via lecture des footers Parquet (date, lignes, tailles compressée/non compressée). Il s'agit de métadonnées Parquet, pas d'un profilage du contenu des 48 fichiers.
- `evidence/sample_quality_3_months.json` : comptages qualité réels sur les seuls fichiers 2022-01, 2024-01 et 2025-01. Ne pas généraliser ces observations aux 48 fichiers.
- Le rapport lisible correspondant est `docs/03-data-feasibility-report.md`.
- Le rapport de revue documentaire est `docs/reviews/documentation-finalization-2026-12-15.md`.

Les rapports générés par le futur pipeline (profilage complet, benchmarks, évaluation de prévision) iront dans `reports/generated/` (ignoré par Git) ou dans des fichiers versionnés datés selon la décision d'équipe. Aucun résultat de pipeline n'existe à ce jour.
