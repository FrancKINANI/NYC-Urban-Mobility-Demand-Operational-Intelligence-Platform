# Tests — état actuel

**État au 2026-12-30 (compléments post-audit Mission 010)** : **87 tests unitaires Python** passent (`.venv/bin/python -m pytest -q` → `87 passed`, 5 tests d'intégration ignorés par défaut), **37 tests JUnit Java** passent via Maven (`35` dans `jobs/analytics-mapreduce`, `2` dans `poc/wordcount`), et **5 tests d'intégration HDFS** ont été exécutés avec succès contre le Lab B réel (opt-in via `NYC_RUN_INTEGRATION=1`). Les tests utilisent des fixtures déterministes (`tests/fixtures/build_fixtures.py`, 12 lignes variante C, 2 row groups 7+5, anomalies contrôlées) et des fichiers Parquet temporaires.

## 1. Tests unitaires Python (`tests/unit/`)

| Fichier | Nb | Couverture |
|---|---:|---|
| `tests/unit/test_hdfs_utils.py` | 43 | validation des composants et chemins (S-09) : `validate_run_id`, `validate_dataset_version`, `validate_hdfs_path` ; parsing robuste de `hdfs dfs -df` (format réel Hadoop 3.5.0 sans colonne « Mounted on », chiffres dans le filesystem/point de montage, sorties malformées) |
| `tests/unit/test_quality_batches.py` | 6 | bornes/offsets des lots, `batch_size` invalide, writer borné, mauvais schéma refusé, nettoyage du téléchargement HDFS (faux client, succès et erreur) |
| `tests/unit/test_quality_canonical.py` | 3 | schéma staging 25 colonnes (20 canoniques + 5 provenance), harmonisation sans perte/anomalies préservées, schéma non variante C refusé |
| `tests/unit/test_quality_cli_and_layout.py` | 5 | CLI échantillon borné avec sortie Parquet/JSON, CLI répertoire fixtures, `--max-rows` obligatoire en HDFS, layout HDFS idempotent, refus d'un chemin non répertoire |
| `tests/unit/test_quality_partition.py` | 3 | réconciliation 12 = 10 + 2 avec masques **synthétiques** `TEST_ONLY_*`, motifs multiples, flags comptés sur lignes valides, partition unique, erreur de réconciliation, masques invalides refusés |
| `tests/unit/test_quality_profile.py` | 1 | profilage lot par lot (2 lots) identique au profilage en un lot ; nulls, bornes, zones 264/265 |
| `tests/unit/test_quality_production_policy.py` | 8 | règles D-05/D-06/D-14 (`src/quality/policy.py`), hash doublon, features, schéma clean, et régressions Mission 010 : refus d'écrasement `--local-output` sans `--overwrite-local-output`, rejet mois inconnu/doublon, échec précoce non masqué (`output_root` non lié) |
| `tests/unit/test_analytics_validation.py` | 10 | validation/réconciliation des sorties Job A/Job B, échantillon indépendant, régressions Mission 010 (distance/durée non finie, comptage OD non partitionné), **et détection des clés dupliquées entre partitions Job A/OD par fusion k-way (tout en acceptant des partitions disjointes aux plages recouvrantes)** |
| `tests/unit/test_publish_mongodb.py` | 8 | publication MongoDB idempotente/versionnée, index, rédaction URI dans les manifestes, échec structuré sur manifeste invalide |

## 2. Tests JUnit Java

Les tests utilisent JUnit 5 et Mockito pour exercer réellement les mappers, combiners, clés `WritableComparable`, sérialisation `Writable` et constructeurs JSON (les méthodes `reduce` ne sont pas simulées : la logique testée est celle appelée par les jobs).

| Module | Classe de test | Nb | Couverture |
|---|---|---:|---|
| `jobs/analytics-mapreduce` | `AdditiveStatsTest` | 3 | accumulation additive des 6 champs (jamais de moyenne), aller-retour `Writable`, état initial nul |
| `jobs/analytics-mapreduce` | `JobAComponentsTest` | 11 | `StatsMapper` sur lignes Parquet `SimpleGroup` réelles (arrondi heure, compteurs, vitesse absente/valide, ligne invalide, zone hors 1..265, pickup NULL, durée négative/NaN), `StatsCombiner`, JSON `demand`/`performance` exact, `median_duration_min=null`, `mean_speed_mph=null` sans vitesse valide |
| `jobs/analytics-mapreduce` | `JobBComponentsTest` | 6 | `OdMapper` (clé jour/origine/destination, compteurs, ligne invalide, dropoff NULL, bornes zones), `OdCombiner`, JSON OD exact |
| `jobs/analytics-mapreduce` | `JsonUtilTest` | 7 | ISO naïf (y compris pré-1970 et troncature micro), arrondi horaire/journalier avec valeurs négatives, `fixed6` indépendant de la locale, échappement JSON/contrôles |
| `jobs/analytics-mapreduce` | `WritableKeysTest` | 8 | aller-retour binaire, ordre `compareTo`, égalité/hash/`toString` de `HourZoneKey` et `DayOdKey` |
| `poc/wordcount` | `WordCountTest` | 2 | tokenisation réelle du mapper, somme du reducer au-delà de `Integer.MAX_VALUE` (accumulation en `long`) |

Commande (JDK 17 + Maven 3.9 ; dans cet environnement via `mise exec java@temurin-17 maven@3.9 -- mvn -B verify`) :

```bash
for d in jobs/analytics-mapreduce poc/parquet-hadoop poc/wordcount; do
  (cd "$d" && mvn -B verify)
done
```

## 3. Tests d'intégration HDFS (`tests/integration/`, opt-in)

`tests/integration/test_hdfs_lab_integration.py` exerce le **vrai HDFS du Lab B** (WebHDFS + CLI dans `nyc-mobility-lab-master`) dans un répertoire isolé `/tmp/nyc-mobility-it-<uuid>` supprimé systématiquement ; aucune donnée du pipeline n'est touchée. Le module est ignoré par défaut (`skip`) tant que `NYC_RUN_INTEGRATION != 1`.

| Test | Vérification réelle |
|---|---|
| `test_layout_is_created_idempotently_in_isolated_root` | création des 5 répertoires dérivés par `ensure_layout`, statuts WebHDFS, second appel idempotent, listing récursif |
| `test_upload_download_roundtrip_preserves_bytes_and_metadata` | `docker cp` + `hdfs dfs -put`, taille/type WebHDFS, téléchargement `-get` + `docker cp`, SHA-256 identique, `read_text` |
| `test_upload_refuses_overwrite_existing_file` | deuxième `hdfs dfs -put` refusé (`HdfsError`), contenu initial préservé |
| `test_missing_path_status_and_delete_are_consistent` | `exists`/`status`/`list_recursive` sur chemin absent, puis suppression `rm -r` vérifiée |
| `test_hdfs_df_bytes_reports_coherent_cluster_capacity` | parsing du `hdfs dfs -df` réel (Hadoop 3.5.0) et cohérence `used + available <= size` |

Exécution (Lab B healthy requis ; ~4 min à cause des démarrages JVM CLI HDFS) :

```bash
NYC_RUN_INTEGRATION=1 \
NYC_HDFS_CONTAINER=nyc-mobility-lab-master \
NYC_WEBHDFS_URL=http://127.0.0.1:19870/webhdfs/v1 \
.venv/bin/python -m pytest tests/integration -q -m integration
```

Dernier résultat observé : **5 passed** (dont une première exécution ayant réellement détecté un écart de format du `hdfs dfs -df` du Lab B, corrigé dans `parse_hdfs_df_output`).

## 4. Limites (état réel, non masquées)

- les codes `TEST_ONLY_*` des tests de partition ne sont pas des règles D-05 ;
- pas encore de test d'intégration **MongoDB** automatisé dans `tests/integration/` (la publication réelle est couverte par les tests unitaires et les preuves Mission 009) ;
- pas de test d'orchestration `run_analytics.py` avec faux YARN/WebHDFS ;
- pas de test API/dashboard/Redis applicatif/prévision (non implémentés) ;
- pas de `tests/contract/` ni `tests/e2e/` complets ;
- les tests d'intégration HDFS sont opt-in et **non exécutés par le workflow CI GitHub** (pas de cluster dans la CI) ; ils sont reproductibles localement avec le Lab B.

## 5. CI (`.github/workflows/ci.yml`)

`compileall`, `pip check`, `pytest -q` (87 tests unitaires ; intégration ignorée), `bash -n` des entrypoints, liens locaux du README, `docker compose config` dev + Lab B, et cycle Maven `verify` des trois modules Java (les 37 tests JUnit Java s'exécutent donc en CI). Le workflow **ne lance pas** les 5 tests d'intégration HDFS opt-in (pas de cluster en CI) et **ne lance aucun scan CVE** (`pip-audit`/Trivy absents de la CI). Dernier run observé sur `main` : **`success`** sur `539687acd3032c4b0d58450d24d65a47ea8b9ede`, run `52776410451` (event `push`) : job `Repository checks` (`87 passed, 5 skipped`) et job `Build Java jobs and PoCs` (`mvn verify` OK).

## 6. Structure cible

- `tests/unit/` : transformations, règles qualité, validation analytique, publication, chemins HDFS ;
- `tests/integration/` : HDFS (fait), MongoDB, Redis (obligatoire en démonstration), API, Docker ;
- `tests/contract/` : contrats d'échange et de sortie ;
- `tests/e2e/` : parcours dashboard ;
- `tests/fixtures/` : jeux canoniques et cas limites.
