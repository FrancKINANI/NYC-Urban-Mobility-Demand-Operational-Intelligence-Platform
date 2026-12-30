> **Rapport daté — historique.** Ce document décrit l'état vérifié à la date de la mission. Les statuts et décisions ont évolué depuis : voir `docs/README.md`, `docs/10-open-decisions-and-risks.md` et `docs/reviews/mission010-global-audit-report.md`. Les faits et preuves restent valables pour cette date.

# Mission 005 — Socle de préparation/qualité par lots (étape B), sans règles de production

**Date :** 2026-12-28
**Statut :** **socle technique réalisé, testé et exécuté sur fixtures et sur un échantillon HDFS borné.** Aucun traitement B de production n'a été lancé : `valid_rows`, `rejected_rows` et `flagged_rows` restent `null` (classification non exécutée), aucune règle qualité D-05/D-06/D-14 n'a été codée, aucun fichier n'a été écrit dans `staging/`, `clean/` ou `quarantine/` HDFS, aucun job analytique C, aucune analyse métier, aucune publication MongoDB/Redis. L'infrastructure Docker, le NameNode, `raw/` HDFS et les sources locales n'ont pas été modifiés. Aucun commit ni push Git n'a été effectué.
**Preuves :** [`reports/evidence/mission005_batch_quality_2026-12-28.txt`](../../reports/evidence/mission005_batch_quality_2026-12-28.txt) et JSON archivés :
[`mission005_hdfs_layout.json`](../../reports/evidence/mission005_hdfs_layout.json),
[`mission005_local_fixture_sample.json`](../../reports/evidence/mission005_local_fixture_sample.json),
[`mission005_hdfs_bounded_sample.json`](../../reports/evidence/mission005_hdfs_bounded_sample.json)
**Code :** [`src/quality/`](../../src/quality/README.md), [`tests/`](../../tests/README.md), [`pyproject.toml`](../../pyproject.toml)
**Décisions :** D-03/D-13 et D-05/D-06/D-14 restent **ouvertes** ; aucune décision n'est tranchée par cette mission.

---

## 1. Périmètre et garde-fous

Mission 005 = préparer le socle de l'étape B (`docs/14` §4.B) **sans** franchir les décisions humaines bloquantes :

| Élément | Fait | Non fait (volontairement) |
|---|---|---|
| Configuration Python et dépendances (T020) | `pyproject.toml` (Python `>=3.12,<3.13`, `pyarrow==17.0.0`, `pymongo==4.10.1`, `redis==5.2.1`, dev `pytest==8.3.4`), `.python-version` = 3.12, venv local `.venv` | aucune dépendance HDFS native ajoutée |
| Structure HDFS dérivée (T021) | 5 répertoires créés/vérifiés par `hdfs_layout.py` (`staging/yellow_taxi`, `clean/yellow_taxi`, `quarantine/yellow_taxi`, `features/exchange`, `aggregates`) | aucune écriture de données dans ces répertoires |
| Schéma canonique et harmonisation (T025) | `canonical.py` : variante C → `canonical_v1` (20 champs canoniques + 5 champs de provenance = 25 colonnes, tous les champs canoniques nullables), `source_row_number` base 0 continu | mapping variantes A/B non implémenté (extension 2022–2024 différée) ; pas d'écriture `staging/` HDFS de production |
| Lecture/écriture bornée | `batches.py` : lots PyArrow (`batch_size`), téléchargement HDFS via `HdfsClient` + suppression systématique, writer Parquet zstd au fil de l'eau | pas de writer HDFS ; pas de lecture des 48,7 M de lignes |
| Profilage par lots (T024 partielle) | `profile.py` : nulls, bornes min/max (numériques/timestamps), comptages zones 264/265 | ni quantiles, ni distributions détaillées, ni doublons exacts (couverts par le profilage DuckDB du 2026-12-22) |
| Mécanique de classification/réconciliation | `partition.py` : masques bloquants/flags **fournis par l'appelant**, sorties `clean`/`quarantine` (schémas), motifs, comptages, invariant `raw_rows = valid_rows + rejected_rows` | **aucune règle métier par défaut** (D-05/D-06/D-14) ; pas de règles de production |
| CLI d'échantillon borné | `prepare_batches.py` : lecture → harmonisation → profilage → sortie locale optionnelle → mesures temps/RSS/tailles + JSON ; en mode `--hdfs-path`, `--max-rows` **obligatoire** | pas de run B de production possible par accident |
| Fixtures et tests (T029 partielle) | fixtures déterministes 12 lignes / 2 row groups / anomalies contrôlées ; 18 tests unitaires | pas de test d'intégration HDFS automatisé ; pas de tests de contrat C |

**Garde-fous vérifiés :** `prepare_batches.py --hdfs-path` sans `--max-rows` échoue (test unitaire) ; `raw/` et les sources n'ont reçu aucune écriture ; la lecture HDFS télécharge un seul fichier Parquet (59 158 238 o pour 2025-01) dans `/tmp/opencode/mission005-quality`, puis le supprime (répertoire vide après le run).

---

## 2. Code et choix d'implémentation

### 2.1 Modules créés

| Fichier | Rôle |
|---|---|
| `pyproject.toml`, `.python-version` | Configuration projet Python 3.12, dépendances épinglées, configuration pytest (`testpaths=["tests"]`, `pythonpath=["."]`, `addopts="-ra"`). |
| `src/quality/__init__.py` | Paquet et version `QUALITY_SCRIPT_VERSION = "1.0.0"`. |
| `src/quality/canonical.py` | Mapping variante C (`VendorID`→`vendor_id`, `Airport_fee`→`airport_fee`, etc.), `staging_schema()` 25 colonnes, `harmonize_batch()` sans filtrage ni jugement de validité. |
| `src/quality/batches.py` | `iter_local_parquet_batches()` retournant `(batch_index, start_row_number, batch)` ; `downloaded_hdfs_parquet()` (context manager, nettoyage succès/erreur) ; `BoundedParquetWriter` (zstd, un lot à la fois). |
| `src/quality/profile.py` | `BatchProfiler` incrémental (nulls, min/max numériques et timestamps, zones 264/265), résultat identique lot par lot ou en un lot. |
| `src/quality/partition.py` | `partition_batch()` sur masques booléens explicites, `clean_schema()` / `quarantine_schema()`, `assert_reconciliation()`, `ReconciliationError` ; valide longueur/type/absence de null des masques ; `flagged_rows` inclus dans `valid_rows`. |
| `src/quality/prepare_batches.py` | CLI d'échantillon borné : sources locales (`--input-file`/`--input-dir`) ou HDFS (`--hdfs-path` + `--max-rows` obligatoire), sortie locale Parquet optionnelle, JSON de mesures et profil, `production_B_run=false`, `classification="NOT_RUN_DECISIONS_OPEN (D-05/D-06/D-14)"`. |
| `src/quality/hdfs_layout.py` | Création idempotente des 5 répertoires dérivés ADR-003 en une commande `hdfs dfs -mkdir -p`, puis vérification `DIRECTORY` de chacun. |
| `src/quality/README.md` | Documentation du socle, garanties, commandes, limites. |
| `tests/fixtures/build_fixtures.py` | Fixture variante C déterministe : 12 lignes, 2 row groups (7+5), anomalies contrôlées (pickup NULL, `passenger_count` NULL, vendor 2, distance 3, montants négatifs, zones 264/265, timestamp hors période, `cbd_congestion_fee`). |
| `tests/conftest.py`, `tests/unit/test_quality_*.py` | 18 tests (voir §3). |

### 2.2 Choix structurants et conséquences

- **`source_row_number` base 0** : index physique continu par fichier, à travers row groups et lots ; documenté dans `canonical.py` et `src/quality/README.md`. C'est un choix d'implémentation du socle, pas une décision D-14 (`trip_id`/déduplication reste ouverte).
- **25 colonnes de staging** : 20 champs canoniques (tous nullables pour préserver les NULL bruts) + 5 champs de provenance non nuls (`schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version`). `trip_id` (D-14) et les features temporelles (D-06) sont **exclus** du staging.
- **Aucune décision masquée** : l'harmonisation conserve les valeurs négatives, NULL, zones 264/265 et timestamps hors période ; les tests vérifient que ces anomalies sont préservées et non filtrées.
- **Classification pilotée par l'appelant** : `partition_batch` exige des masques booléens explicites (sans règle par défaut) ; les tests utilisent des codes synthétiques `TEST_ONLY_*` qui ne sont pas des règles D-05.
- **Garde CLI HDFS** : `--hdfs-path` sans `--max-rows` échoue avec un message explicite rappelant D-05/D-06/D-14.

---

## 3. Tests et résultats observés

Environnement : `.venv` Python **3.12.14**, `pyarrow 17.0.0`, `pymongo 4.10.1`, `redis 5.2.1`, `pytest 8.3.4`.

Commande : `.venv/bin/python -m pytest -v` → **18 passed in 0.28s** (exit 0).

| Fichier | Nb | Couverture |
|---|---:|---|
| `tests/unit/test_quality_batches.py` | 6 | bornes/offsets des lots ; `batch_size` invalide refusé ; aller-retour writer borné ; mauvais schéma refusé ; nettoyage du téléchargement HDFS en succès et en erreur (faux client) |
| `tests/unit/test_quality_canonical.py` | 3 | schéma staging 25 colonnes (20+5) ; harmonisation sans perte et anomalies préservées ; schéma non variante C refusé |
| `tests/unit/test_quality_cli_and_layout.py` | 5 | CLI échantillon borné avec sortie Parquet et JSON ; CLI répertoire complet fixtures (24 lignes) ; `--max-rows` obligatoire en HDFS ; layout HDFS en une commande ; refus d'un chemin non répertoire |
| `tests/unit/test_quality_partition.py` | 3 | réconciliation 12 = 10 + 2 sur fixture avec masques `TEST_ONLY_*`, motifs multiples, flags comptés seulement sur lignes valides, partition unique des `source_row_number` 0..11 ; erreur de réconciliation ; masques invalides refusés |
| `tests/unit/test_quality_profile.py` | 1 | profilage lot par lot (2 lots) identique au profilage en un lot ; nulls, bornes, zones 264/265 |

**Limite de preuve :** le téléchargement HDFS réel n'est pas couvert par un test automatisé (seul un faux client est testé) ; il a été exécuté manuellement une fois sur un échantillon borné (§5). Aucun test d'intégration HDFS complet (12 fichiers) ni de contrat C n'existe.

---

## 4. Structure HDFS dérivée (T021)

Commande exécutée : `.venv/bin/python -m src.quality.hdfs_layout --json-out /tmp/opencode/mission005/hdfs_layout.json` → `SUCCEEDED`.

| Répertoire créé/vérifié | Contenu après mission |
|---|---|
| `/data/nyc_mobility/staging/yellow_taxi` | vide (0) |
| `/data/nyc_mobility/clean/yellow_taxi` | vide (0) |
| `/data/nyc_mobility/quarantine/yellow_taxi` | vide (0) |
| `/data/nyc_mobility/features/exchange` | vide (0) |
| `/data/nyc_mobility/aggregates` | vide (0) |

- Seconde exécution : `SUCCEEDED`, sortie identique (idempotence `-mkdir -p`).
- État HDFS après : `raw/yellow_taxi/year=2025` **791,5 MiB**, 12 fichiers Parquet présents, `reference/` 12,0 Kio, `runs/` et `validation/` inchangés ; les 5 couches dérivées sont vides.
- `raw/` n'a pas été modifié ; aucune donnée existante supprimée.
- La persistance des volumes HDFS/MongoDB a été vérifiée par les 10 tests réels de la Mission 001 (2026-12-25) ; elle n'a pas été retestée pendant la Mission 005 (infrastructure non modifiée).

---

## 5. Mesures réelles (échantillons bornés)

### 5.1 Fixtures locales (2 fichiers de 12 lignes dans le répertoire ; lecture plafonnée à 8 lignes, lots de 5 — seul `a_month.parquet` lu)

| Mesure | Valeur observée |
|---|---:|
| Statut / portée | `SUCCEEDED` / `bounded_batch_sample` (`production_B_run=false`) |
| `raw_rows_read` / `staged_rows_written` | 8 / 8 (`reconciliation_raw_eq_staged=true`) |
| `valid_rows` / `rejected_rows` / `flagged_rows` | `null` / `null` / `null` (classification non exécutée) |
| Fichier(s) lu(s) | `a_month.parquet` uniquement : `--max-rows 8` arrête la lecture dans le premier fichier (le second fichier du répertoire n'est pas ouvert ; le test CLI répertoire complet lit bien 24 lignes) |
| Lots | 2 (5 + 3 tronqué par `--max-rows 8`) |
| Temps mural | 0,041 s (`download_seconds=0,0`) |
| Pic RSS Python | 78,52 MiB (82 329 600 o) |
| Sortie harmonisée locale | 18 854 o (1 Parquet zstd, SHA-256 `d0085d33…5422`) |
| Profil | 6 colonnes avec nulls (ex. `passenger_count`=3, `pickup_datetime`=1) ; zones 264/265 comptées ; `source_row_number` 0..7 |

### 5.2 Échantillon HDFS borné (`yellow_tripdata_2025-01.parquet`, lots de 50 000, `--max-rows 100000`)

| Mesure | Valeur observée |
|---|---:|
| Statut / portée | `SUCCEEDED` / `bounded_batch_sample` (`production_B_run=false`) |
| Fichier source HDFS | `.../year=2025/month=01/yellow_tripdata_2025-01.parquet` (3 475 226 lignes, 59 158 238 o) |
| Lignes lues / écrites | **100 000 / 100 000** (2,88 % du fichier source ; 0,205 % de 2025) |
| Lots | 2 (50 000 + 50 000) |
| Réconciliation raw/staged | `true` |
| `valid_rows` / `rejected_rows` / `flagged_rows` | `null` / `null` / `null` (classification non exécutée) |
| Téléchargement HDFS | 3,809 s (via adaptateur `docker cp` + `hdfs dfs -get`) |
| Temps mural total | 4,411 s |
| Pic RSS Python | 144,07 MiB (151 068 672 o) — un seul lot de 50 000 lignes matérialisé |
| Sortie harmonisée locale | 2 140 942 o (1 Parquet zstd, SHA-256 `5b60e635…0a26`) |
| `source_row_number` | 0..99 999 |
| Profil | aucun null sur les 25 colonnes de cet échantillon ; pickups `2024-12-31T20:47:55` → `2025-01-02T13:11:14` (anomalies hors mois conservées) ; zones 264/265 : pickup {264:239, 265:121}, dropoff {264:357, 265:713} |
| Nettoyage | répertoire temporaire `/tmp/opencode/mission005-quality` vide après le run |
| Écriture HDFS | aucune (les 5 couches dérivées restent vides) |

**Lecture honnête des mesures :** ces chiffres portent sur **100 000 lignes** d'un seul fichier (un seul run, sans répétition) ; le temps mural n'est pas extrapolable aux 12 fichiers / 48 722 602 lignes. Le pic RSS de 144 MiB inclut l'interpréteur, PyArrow et le lot de 50 000 lignes ; aucune mesure de débit sur fichier complet ni de stabilité multi-fichiers n'a été faite. Les couches dérivées de production (tailles de `staging/`, `clean/`, `quarantine/`) restent **non mesurées** ; D-04 reste ouverte.

---

## 6. Limites et ce qui n'a pas été fait

- **Aucune classification de production** : pas de règles D-05, pas de politique DST D-06, pas de `trip_id`/déduplication D-14 ; `valid_rows`/`rejected_rows`/`flagged_rows` sont explicitement `null`.
- **Aucun writer HDFS** : `staging/`, `clean/`, `quarantine/` ne reçoivent aucun fichier ; la sortie locale Parquet sert uniquement à valider le mécanisme et mesurer tailles/temps sur échantillon. Le manifeste de préparation `runs/{run_id}/preparation_manifest.json` n'est pas encore écrit.
- **Mapping variantes A/B** non implémenté (2022–2024 différé) ; seul le schéma variante C 2025 est accepté (tout autre schéma échoue explicitement).
- **Profilage par lots** limité aux nulls, bornes et zones 264/265 ; distributions/quantiles/doublons restent couverts par le profilage DuckDB 2025 du 2026-12-22.
- **Pas de test d'intégration HDFS automatisé** du téléchargement/lecture ; exécution manuelle unique sur 100 000 lignes.
- **Aucun job analytique C** (D-03/D-13), aucune conversion d'échange (T030), aucune API/cache/MongoDB/prévision/dashboard.
- **Aucune décision tranchée** : D-03/D-13 (Hadoop/format), D-05/D-06/D-14 (qualité/DST/doublons) restent ouvertes et bloquent respectivement C et B de production.

---

## 7. Incohérences documentaires corrigées dans cette mission

1. `specs/001-core-analytics/tasks.md` : **T008, T012 et T013 avaient été cochées `[x]` à tort** dans le commit `2296f0d` alors que D-03 (T008), D-05/D-06 (T012) et D-13 (T013) restent ouvertes → **remises `[ ]`** avec justification explicite.
2. `docs/04-data-plan-and-contracts.md` et `docs/cahier-des-charges.md` : la couche `Quarantine` était décrite comme « Parquet/JSONL (D-13) » alors que **D-13 ne concerne que le format d'échange Streaming** ; la quarantaine est une couche de données principale recommandée en Parquet (format exact à confirmer, indépendamment de D-13).
3. Rapport/évidence Mission 004 : la mention « aucun commit/push » décrivait l'état au moment de l'exécution ; les livrables Mission 004 sont dans le commit `2296f0d` sur `main` (addendum de traçabilité ajouté au fichier de preuves Mission 004 et rapport corrigé).
4. Statuts Mission 005 mis à jour de façon cohérente dans README, docs, specs et READMEs de code/tests/preuves (socle B partiel, pas de B de production, pas de C).

---

## 8. Prochaine suite (sous réserve des décisions humaines)

1. Trancher **D-05/D-06/D-14** à partir du profilage 2025 : seuils/flags bloquants, politique zones 264/265, timestamps hors période, DST, `trip_id`/déduplication.
2. Implémenter alors les règles correspondantes au-dessus de `partition_batch` (masques explicites), l'écriture HDFS `staging/`/`clean/`/`quarantine/` par lots avec répertoire temporaire + renommage, les features (D-06), `trip_id` (D-14) et le manifeste `runs/{run_id}/preparation_manifest.json`, puis mesurer les couches dérivées complètes (D-04).
3. Trancher **D-03/D-13** avant tout job C ; compléter le benchmark de parsing Streaming si Option B est retenue.
4. Ne toujours pas lancer de traitement B de production, de job C, d'analyse métier ni de commit/push sans validation explicite.
