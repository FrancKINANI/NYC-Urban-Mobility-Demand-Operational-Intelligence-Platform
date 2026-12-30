# Scripts

## Scripts présents

- `profile_data.py` (T011) : profilage complet reproductible des fichiers Yellow Taxi avec DuckDB. Lit tous les Parquet du répertoire (aucun échantillonnage), écrit un JSON de preuves dans `reports/evidence/` et un rapport Markdown daté dans `reports/`.
  - Exécuté le 2026-12-22 sur les **12 fichiers 2025** (périmètre actif) : 48 722 602 lignes, 829 973 299 octets, durée observée 178,2 s sur 4 vCPU / ~15,5 GiB RAM, 3 threads DuckDB, limite 10 Go.
  - Exécuté le 2026-12-20 sur les 48 fichiers 2022–2025 (contexte étendu différé) : 167 858 646 lignes, 2 773 818 293 octets, durée 636,0 s.
  ```bash
  uv run --with duckdb --with pyarrow --python 3.12 python scripts/profile_data.py --data-dir /tmp/opencode/yellow_2025 --out-dir reports
  ```
  Options : `--data-dir`, `--out-dir`, `--threads`, `--memory-limit`, `--temp-dir`.
  Dépendance déclarée dans l'extra optionnel `profile` de `pyproject.toml` (`duckdb==2.0.1`, version mesurée le 2026-12-22) : `pip install -e ".[profile]"` ou `uv run --extra profile python scripts/profile_data.py ...`. Le script reste hors du chemin d'exécution du pipeline.

## Contexte

Les vérifications de faisabilité du 2026-12-15 ont été réalisées avec des scripts ponctuels hors dépôt (requêtes HTTP HEAD, lecture Range des footers Parquet avec `pyarrow`, inspection de 3 fichiers échantillons). L'inventaire Docker a été fait par commandes `docker images` / `docker image inspect` / inspection de la configuration de l'image, sans déployer de service. Le répertoire local `/tmp/opencode/yellow_2025/` contenant les symboles des 12 fichiers 2025 n'est pas versionné.

Scripts futurs possibles (à créer lors de l'implémentation, avec documentation et tests) :
- lancement de la stack Docker (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis`) et vérification des healthchecks ;
- compilation et soumission du job pilote WordCount Java (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) ;
- conversion Parquet → format d'échange Hadoop Streaming ;
- orchestration HDFS / Hadoop Streaming ;
- publication MongoDB / benchmark Redis (obligatoire en démonstration).

Ne pas ajouter de script non testé ou présenté comme exécuté.
