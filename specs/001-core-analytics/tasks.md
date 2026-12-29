# Tasks: Core NYC Mobility Analytics (Demand-Performance)

**Input:** Design documents from `/specs/001-core-analytics/`

**Prerequisites:** `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`

**Organization:** Tâches groupées par phase et story. Une tâche n'est cochée que lorsqu'elle a été **exécutée et vérifiée avec des preuves archivées** ; les tâches restantes restent non cochées. Les chemins pointent vers le dépôt.

> **Mission 003 (2026-12-25) :** étude et conception du pipeline analytique complet (`docs/14-analytical-pipeline-architecture.md`). Aucune tâche d'implémentation n'est cochée ni modifiée par cette mission ; les recommandations (RD-01 à RD-09) sont soumises à validation humaine et D-03 à D-15 restent ouvertes. T018 reste partiel (conversion locale mesurée, parsing Streaming non mesuré).
>
> **Mission 004 (2026-12-25) :** étape A ingestion HDFS réalisée et vérifiée — **T022** et **T023** cochées (12 fichiers 2025 + lookup, manifeste `SUCCEEDED` vérifié indépendamment, idempotence/refus d'écrasement) ; **T019a** WordCount Java compilé et exécuté sur YARN/HDFS (`SUCCEEDED`). **T021** était resté partiel (`raw/`, `reference/`, `runs/`, `validation/wordcount/` créés ; `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/` à créer en B/C). Preuves : `reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport : `docs/reviews/mission004-hdfs-ingestion-report.md`. Les étapes B–F restent non implémentées et D-03 à D-15 inchangées.
>
> **Mission 008-A (2026-12-29) :** clôture **documentaire** des décisions D-01 à D-16 (registre, ADR, contrats, docs alignés ; rapport `docs/reviews/mission008a-architecture-decision-closure-report.md`). **Aucune tâche d'implémentation n'est cochée** ; les décisions lèvent les blocages mais les tâches restent à exécuter. **T008 reste ouverte** : condition académique D-03 (vérifier les exigences effectives du professeur, ne jamais inventer, escalader si contrainte incompatible). T019 est close par décision D-13 (Option A Java native, pas de conversion texte) ; T013/T018/T030 restent non exécutées mais ne sont requises que pour le repli historique Streaming, hors MVP. T012 est cadrée par D-05/D-06 (seuils configurables à justifier par profilage à l'implémentation). Aucun code, conteneur, benchmark, HDFS ou commit/push.
>
> **Mission 005 (2026-12-28) :** socle de préparation/qualité par lots (B) réalisé et testé **sans règles de production**. **T020** et **T021** cochées (`pyproject.toml` + `.venv` Python 3.12 ; 5 répertoires HDFS dérivés créés/vérifiés le 2026-12-28) ; **T025** cochée pour la variante C active 2025 (harmonisation 20+5 colonnes, fixtures + échantillon HDFS borné 100 000 lignes ; mapping A/B différé non implémenté, pas d'écriture HDFS `staging/`) ; **T024** et **T029** restent partielles (profilage nulls/bornes/zones sans quantiles/doublons ; 18 tests unitaires du socle, pas d'intégration HDFS automatisée ni de tests C). **T026** (règles D-05/D-06/D-14), **T027** (features D-06), **T028** (`trip_id` D-14) et **T030** (échange D-13) restent non cochées/ bloquées ; aucun traitement B de production ni job C. **T008, T012 et T013 ont été remises `[ ]`** (cochées à tort dans `2296f0d` alors que D-03/D-05/D-06/D-13 sont ouvertes). Preuves : `reports/evidence/mission005_batch_quality_2026-12-28.txt` (+ 3 JSON), rapport : `docs/reviews/mission005-batch-quality-report.md`.

## Phase 0 — Cadrage, faisabilité et décisions (partiellement fait)

**Objectif :** valider périmètre, données, environnement et barème avant tout code pipeline.

- [x] **T001** Vérifier la disponibilité des fichiers Yellow Taxi (contrôle des 48 URL 2022–2025 ; **sous-ensemble actif 2025 = 12 fichiers**) et mesurer tailles/lignes via HTTP HEAD + footers Parquet (`docs/03-data-feasibility-report.md`, `reports/evidence/tlc_yellow_2022_2025_metadata.json`).
- [x] **T002** Identifier les variantes de schéma (A/B/C sur le contexte étendu ; **variante C seule sur 2025**) et les champs à harmoniser (`docs/04-data-plan-and-contracts.md`, ADR-005).
- [x] **T003** Inspecter Taxi Zone Lookup (265 lignes, IDs 1..265, cas 1/264/265).
- [x] **T004** Inspecter la qualité de 3 fichiers complets (2022-01, 2024-01, 2025-01) (`reports/evidence/sample_quality_3_months.json`).
- [x] **T005** Inventorier l'environnement local (Python, Docker, absence Hadoop/HDFS/mongosh/redis-cli) et le consigner.
- [x] **T006** Initialiser Spec Kit CLI 1.1.0 dans le dépôt (`specify init --here --non-interactive --integration opencode`).
- [x] **T007** Rédiger README, docs 01–11, ADR, spec/plan/research/data-model/quickstart/contracts, diagrammes (version initiale).
- [ ] **T008** [P] Confirmer avec le professeur la contrainte exacte éventuelle sur les jobs/mappers/reducers (D-03) et le barème, **sans inventer d'exigence**. *(Ouverte : non confirmée à ce jour ; la cocher à tort a été corrigée le 2026-12-28. **D-03 est décidée (Option A Java MapReduce natif Parquet, 2026-12-29)** mais cette vérification académique reste une **condition résiduelle** : si le professeur impose Hadoop Streaming, escalader et rouvrir D-03/D-13 par décision documentée.)*
- [x] **T009** [P] Valider la période finale et l'extension 2026 hors scope (D-16). *(Fait le 2026-12-22 : D-01 tranchée — **2025 uniquement**, 12 fichiers, 2022–2024 différé ; **D-16 confirmée le 2026-12-29** : Yellow Taxi 2025 conservé, autres années/types hors MVP, non rouverts sans justification explicite.)*
- [x] **T010** Inventorier les ressources (CPU/RAM/disque/nœuds) de la machine Docker et compléter D-04 (block size/réplication) après mesure des couches dérivées. *(Inventaire hôte fait le 2026-12-20, actualisé le 2026-12-25 : 4 vCPU, 15,5 GiB RAM, ~125 Go libres sur `/home`, Docker 29.10.1 ; stack Docker stabilisée et validée le 2026-12-25 avec la config de base RF=1 / block 128 MiB ; **D-04 décidée le 2026-12-29** : configuration métier/dev 128 MiB + RF selon environnement (politique documentée), labo B 1 MiB/RF=2 petit corpus synthétique, block size ≠ splits ≠ reducers ; condition résiduelle : documenter la politique RF et mesurer les couches dérivées.)*
- [x] **T011** Profiler la période retenue (2025) : nulls par colonne, bornes, distributions, quantiles, doublons, zones 264/265, DST ; produire `reports/data-profile-<date>.md` (V-02). Ne pas généraliser les 3 échantillons. *(Fait le 2026-12-22 pour 2025 : `reports/data-profile-2026-12-22.md`, preuves `reports/evidence/data_profile_2026-12-22.json`, script `scripts/profile_data.py`, 12 fichiers / 48 722 602 lignes. Profilage étendu 2022–2025 du 2026-12-20 conservé pour les années différées.)*
- [ ] **T012** Figer les seuils qualité et la politique 264/265 (D-05) et la politique temporelle/DST (D-06) à partir du profilage. *(Décisions **cadrées le 2026-12-29** : D-05 rejet minimal + flags + sous-ensembles valides + seuils configurables justifiés par profilage ; D-06 `America/New_York`, timestamps naïfs, fall-back fusionné dans le bucket mural, pas de reconstruction UTC exacte. Tâche non cochée : les **seuils configurables** restent à fixer/justifier à l'implémentation, sans les inventer ici.)*
- [ ] **T013** Définir les critères d'évaluation du format d'échange Parquet → Streaming (D-13) avant le benchmark (T018) et la décision (T019). *(**Sans objet dans le MVP** : D-13 décidée le 2026-12-29 — Option A Java native, pas de conversion texte de production ; ne concerne plus que le repli historique si le professeur imposait Streaming.)*
- [x] **T014** Inventorier réellement les bases Docker locales (tags, composants, configuration pseudo-distribuée, ports, chemins de données ; absence d'image Redis), définir la convention de nommage projet `nyc-mobility-*` et le consigner dans `docs/12-docker-environment.md`. *(Fait le 2026-12-15 : inventaire initial. Depuis le 2026-12-23 et la Mission 001 du 2026-12-25, les images/conteneurs `nyc-mobility-*` sont construits/tagués et la stack est validée ; voir `docs/12-docker-environment.md`.)*
- [x] **T015** Réaliser l'analyse Parquet vs Hadoop Streaming et l'évaluation des architectures Hadoop candidates (jobs, clés, combiner, skew) dans `docs/13-processing-and-parquet-analysis.md` et ADR-004, sans nombre de mappers/reducers présupposé.

**Checkpoint Phase 0 :** **D-01 à D-16 closes le 2026-12-29** (Mission 008-A), profilage complet 2025 disponible ; **condition académique D-03 résiduelle** (T008 : vérifier les exigences effectives du professeur, ne jamais inventer, escalader si contrainte incompatible).

## Phase 1 — Docker, ingestion, harmonisation, qualité et conversion

- [x] **T016** Écrire la configuration Docker de développement avec les noms projet (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` — service obligatoire en démonstration à partir de l'image officielle `redis:8.8` présente localement, `nyc-mobility-api:dev` future ; construire/taguer les images cibles depuis les bases locales ; réseau dédié, volumes NameNode/DataNode/MongoDB, healthchecks dont `redis-cli ping`, ports loopback) ; séparer la configuration de démonstration. *(Fait le 2026-12-23 et stabilisé le 2026-12-25 : `docker-compose.dev.yml`, `docker/hadoop/Dockerfile` + conf/entrypoint ; `nyc-mobility-hadoop:3.5.0` reconstruite avec piège SIGTERM et garde `ALLOW_NAMENODE_FORMAT=1`, `nyc-mobility-mongodb:8.0` taguée, Redis `redis:8.8` cache volatile, `restart: unless-stopped`, limites mémoire, healthcheck HDFS+YARN ; configuration de démonstration non encore créée.)*
- [x] **T017** **Exécuter et vérifier** la stack Docker : démarrage HDFS/YARN, `hdfs dfs -ls /`, MongoDB ping/écriture, healthchecks, redémarrage des conteneurs avec volumes conservés (non-reformatage du NameNode) ; archiver les sorties réelles (V-13). *(Fait le 2026-12-23 et validé par 10 tests réels le 2026-12-25 : 3 services `healthy`, HDFS safe mode OFF + 1 DataNode, YARN 1 nœud RUNNING, job d'exemple Hadoop `wordcount` `SUCCEEDED` (infrastructure uniquement), MongoDB insert/read/delete, Redis SET/GET/expiration, communication inter-conteneurs, persistance HDFS/MongoDB après `down`/`up --force-recreate` sans `-v`, Redis volatile attendu, Redis arrêté sans impact infrastructure ; preuves `reports/evidence/docker_stack_2026-12-23.txt`, `reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`.)*
- [ ] **T018** Benchmarker le format d'échange (JSONL, TSV, hybride `clé\tvaleur_json`) sur un échantillon : taille, temps de conversion/parsing, déterminisme ; documenter les résultats (D-13). *(Partiel/historique — Mission 002 du 2026-12-25 : conversion locale CSV/JSONL/TSV mesurée sur 100 000 lignes : TSV 6,10× / CSV 6,03× / JSONL 23,31× le Parquet, round-trip exact sous conventions, CSV ambigu vide/NULL ; l'hybride et le parsing dans Hadoop Streaming ne sont pas mesurés ; **hors MVP par D-13** (pas de conversion texte de production), ne serait requis qu'en repli si Streaming était imposé.)*
- [x] **T019** Trancher D-13 à partir des résultats de T018 : consigner le format retenu, mettre à jour `contracts/mapper-reducer-contracts.md` et le registre des décisions ; aucun format imposé avant le benchmark. *(**Close le 2026-12-29 par décision D-13** (Mission 008-A) : Option A Java MapReduce natif Parquet retenue, pas de conversion texte de production ; JSONL possible pour agrégats intermédiaires ; contrats et registre mis à jour ; condition académique D-03 résiduelle.)*
- [x] **T019a** Implémenter le job pilote **WordCount Java** (`org.nycmobility.WordCount`, API `org.apache.hadoop.mapreduce`, JDK 17), le packager en `nyc-mobility-wordcount.jar`, charger un corpus texte dans HDFS et le soumettre via `hadoop jar nyc-mobility-wordcount.jar org.nycmobility.WordCount <input> <output>` ; journaliser commande, sortie observée et statut YARN (FR-023, SC-011). Validation technique Java/YARN/HDFS uniquement, sans rôle analytique. *(Fait le 2026-12-25, Mission 004 : code `poc/wordcount/`, build JDK 17/Maven hors conteneur, corpus contrôlé 14 mots dans `/data/nyc_mobility/validation/wordcount/input/corpus.txt`, `job_1798188482141_0008` / `application_1798188482141_0008` `FINISHED` `SUCCEEDED`, sortie conforme `hadoop 4`, `hdfs 2`, `java 1`, `mapreduce 2`, `mobility 1`, `nyc 1`, `wordcount 1`, `yarn 2` ; preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`.)*
- [x] **T020** Définir la configuration du projet et les dépendances Python (version fixée, pyarrow, drivers MongoDB et Redis) dans `pyproject.toml`/`requirements` selon l'existant — `src/ingestion/` existe (Mission 004) mais la configuration/dépendances formalisées du pipeline Python restent à créer. *(Fait le 2026-12-28, Mission 005 : `pyproject.toml` avec Python `>=3.12,<3.13`, `pyarrow==17.0.0`, `pymongo==4.10.1`, `redis==5.2.1`, dev `pytest==8.3.4`, config pytest ; `.python-version` = 3.12 ; `.venv` Python 3.12.14 installé et versions vérifiées ; preuves `reports/evidence/mission005_batch_quality_2026-12-28.txt`.)*
- [x] **T021** Créer la structure HDFS (`raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`) selon ADR-003 et vérifier la persistance des volumes. *(Fait : `raw/`, `reference/`, `runs/`, `validation/wordcount/` créés par Mission 004 (2026-12-25) ; `staging/yellow_taxi`, `clean/yellow_taxi`, `quarantine/yellow_taxi`, `features/exchange`, `aggregates` créés et vérifiés vides le 2026-12-28 par `src/quality/hdfs_layout.py` (idempotent) — Mission 005. Persistance des volumes déjà validée par les 10 tests réels Mission 001 (2026-12-25), non retestée pendant Mission 005 ; aucune écriture de données dans les couches dérivées.)*
- [x] **T022** Implémenter l'ingestion des fichiers TLC et du lookup dans HDFS sans modification (`src/ingestion/`). *(Fait le 2026-12-25, Mission 004 : 12 fichiers 2025 + lookup ingérés sous `/data/nyc_mobility/raw/` et `reference/`, contrôles taille/SHA-256/schéma/lignes, dépôt temporaire puis renommage, refus d'écrasement, idempotence, reprise ; vérification indépendante 31/31 ; rapport `docs/reviews/mission004-hdfs-ingestion-report.md`.)*
- [x] **T023** Implémenter le manifest de run (`run_id`, `dataset_version`, `schema_version`, fichiers, hash/config, timestamps, comptages) (`src/ingestion/`). *(Fait le 2026-12-25, Mission 004 : `runs/{run_id}/ingestion_manifest.json` avec `run_id`, `dataset_version=yellow_2025_v001`, `schema_version=canonical_v1`, fichiers (tailles, SHA-256, lignes, row groups, schéma, chemins HDFS), lookup, hash de configuration, statuts `SUCCEEDED`/`ALREADY_INGESTED`/`FAILED`/`PARTIAL`, métriques ; vérifié indépendamment.)*
- [ ] **T024** Implémenter le profilage reproductible (nulls, bornes, distributions, doublons, zones 264/265) et le rapport (`src/quality/`). *(Partiel — Mission 005 du 2026-12-28 : `BatchProfiler` par lots implémente nulls, bornes min/max numériques/timestamps et comptages zones 264/265 ; les distributions/quantiles et doublons exacts restent couverts par le profilage DuckDB 2025 du 2026-12-22 (`scripts/profile_data.py`), non portés dans `src/quality/` ; pas de rapport de profilage de production.)*
- [x] **T025** Implémenter l'harmonisation vers le schéma canonique (variante C active 2025 ; mapping A/B conservé pour l'extension différée ; `airport_fee`, types, `cbd_congestion_fee`, champs techniques, provenance) (`src/quality/`). *(Fait le 2026-12-28, Mission 005, pour la variante C active 2025 : `src/quality/canonical.py` mappe les 20 colonnes vers `canonical_v1` (`Airport_fee`→`airport_fee`, types int32/int64→int32/double/string/timestamp, `cbd_congestion_fee`) et ajoute 5 champs de provenance = 25 colonnes ; `source_row_number` base 0 ; aucune perte/anomalie filtrée ; testé sur fixtures et échantillon HDFS borné 100 000 lignes. Limites : mapping variantes A/B non implémenté (2022–2024 différé) ; pas d'écriture HDFS `staging/` de production.)*
- [ ] **T026** Implémenter les règles qualité, flags non bloquants et quarantaine motivée ; distinguer harmonisé / valide / rejeté / feature et vérifier `raw_rows = valid_rows + rejected_rows` selon les conditions documentées (`src/quality/`). *(Décisions **D-05/D-06/D-14 closes le 2026-12-29**, règles à implémenter — Mission 005 : mécanique `partition_batch` + réconciliation testée sur masques synthétiques `TEST_ONLY_*` uniquement ; aucune règle qualité codée, `valid_rows`/`rejected_rows`/`flagged_rows` non exécutés, pas d'écriture `clean/`/`quarantine/` HDFS.)*
- [ ] **T027** Implémenter les features temporelles et de trajet (`duration_minutes`, `estimated_speed_mph`, buckets) (`src/features/`). *(D-06 décidée le 2026-12-29 : `America/New_York`, timestamps naïfs, buckets horaires locaux, fall-back fusionné ; non implémentée — features volontairement exclues du staging.)*
- [ ] **T028** Décider et implémenter `trip_id` / déduplication (D-14) (`src/quality/`). *(D-14 décidée le 2026-12-29 : provenance `source_file + source_row_number`, hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier, idempotence ; non implémentée — `trip_id` exclu du staging actuel.)*
- [ ] **T029** Écrire les tests de données/schéma/qualité/couches sur fixtures (`tests/unit/`, `tests/fixtures/`). *(Partiel — Mission 005 du 2026-12-28 : fixtures déterministes variante C 12 lignes/2 row groups/anomalies contrôlées et **18 tests unitaires** du socle B (canonical, batches, profile, partition/réconciliation, CLI/layout) exécutés `18 passed` ; restent les tests des règles qualité de production, l'intégration HDFS automatisée et les tests de contrat C.)*
- [ ] **T030** Implémenter la **conversion explicite Parquet → format d'échange texte** (D-13) avec comptage `exchange_rows`, absence de lignes invalides et tests de contrat (`src/features/`, `tests/contract/`) ; les mappers Streaming ne lisent pas les Parquet. *(**Non requise dans le MVP** : D-13 décidée le 2026-12-29 — lecture directe Parquet en Java MapReduce, aucune conversion texte de production ; ne reste qu'un repli historique si le professeur imposait Streaming (escalade D-03).)*

**Checkpoint Phase 1 :** stack Docker opérationnelle avec preuves ; `raw_rows = valid_rows + rejected_rows` vérifié ; quarantaine motivée ; **`clean/` Parquet prêt pour la lecture directe Java (D-13, pas de flux texte de production)**. **État au 2026-12-29 :** seuls la stack, l'ingestion HDFS 2025 (A), le WordCount Java, le socle B (harmonisation/fixtures/mécanique de réconciliation sur échantillon borné) et le cluster labo B (arrêté) sont réalisés ; la réconciliation de production, la quarantaine motivée et les features restent à implémenter (règles D-05/D-06/D-14 désormais décidées) ; `clean/` n'est pas encore produit.

## Phase 2 — Hadoop MapReduce Java natif Parquet (US1, US2, US3)

- [ ] **T031** Implémenter la transformation logique **Demande observée** (`src/hadoop/`) conforme à `contracts/mapper-reducer-contracts.md` (**Job A Java**, lecture directe Parquet, D-03/D-13).
- [ ] **T032** Implémenter la transformation logique **Performance** (`src/hadoop/`), statistiques additives et dérivation des moyennes (**Job A Java**, `median_duration_min=null`, D-07).
- [ ] **T033** Implémenter la transformation logique **OD** (`src/hadoop/`), **Job B Java**, clé `(period_grain, period_start, origin, destination)`, `period_grain=day` (D-03/D-07).
- [ ] **T034** Implémenter les jobs **Job A Demande+Performance** et **Job B OD** en Java MapReduce natif (`ParquetInputFormat`/`parquet-hadoop 1.15.2`), combiner éventuel à tester et orchestration Python (soumission/surveillance YARN) ; nombre de mappers/reducers non figé, sorties structurées compatibles validation/publication Python (JSONL possible) ; **vérifier la condition académique D-03** (`src/hadoop/`).
- [ ] **T035** Écrire les tests unitaires des transformations et de la réduction sur fixtures (`tests/unit/`, `tests/fixtures/`).
- [ ] **T036** Exécuter un test d'intégration **Java MapReduce natif Parquet** sur échantillon (fixture + `clean/` borné) et journaliser le résultat réel (commande + sortie) ; le test Streaming n'est requis qu'en repli historique.
- [ ] **T037** Réconcilier les agrégats Hadoop avec un calcul local de référence sur échantillon (comptages, sommes, moyennes, tolérance numérique documentée).
- [ ] **T038** Implémenter l'omission explicite `median_duration_min = null` dans le MVP (D-07) ; aucune approximation silencieuse (`src/hadoop/`).
- [ ] **T039** Vérifier le partitionnement/skew et le comportement des tâches mapper/reducer sur le volume mesuré ; documenter le nombre réellement utilisé.

**Checkpoint Phase 2 :** agrégats déterministes et réconciliés ; sorties conformes aux contrats ; architecture réellement exécutée décrite ; logs/manifest disponibles.

## Phase 3 — MongoDB (US1, US2, US3)

- [ ] **T040** Créer les index ciblés alignés sur les contrats (D-08, six collections) puis exécuter `explain("executionStats")` (`src/mongodb/`).
- [ ] **T041** Implémenter la publication idempotente par upsert versionnée (`run_id`, `dataset_version`) (`src/mongodb/`).
- [ ] **T042** Implémenter les requêtes/pipelines d'agrégation pour overview, demand, performance, OD (rollups par sommes/counts) (`src/mongodb/`).
- [ ] **T043** Écrire les tests d'idempotence, de filtrage et de cohérence des agrégats (`tests/integration/`).
- [ ] **T044** Documenter les `explain` des requêtes principales et ajuster les index si nécessaire.

**Checkpoint Phase 3 :** collections peuplées avec `run_id`/`dataset_version` ; re-run sans doublon ; requêtes dashboard servies.

## Phase 4 — API et cache Redis obligatoire en démonstration (US3)

- [ ] **T050** Implémenter l'API **FastAPI** (D-09) et la structure des endpoints (`src/api/`).
- [ ] **T051** Implémenter la validation/bornage des paramètres, la pagination, l'enveloppe de réponse commune (provenance, avertissements) et la règle de variation **D-12** (période précédente de même durée ; référence nulle → `null` ; référence < 20 pickups → pourcentage masqué, valeurs absolues conservées) (`src/api/`). Bornes de pagination et plage maximale restent `TBD` à fixer à l'implémentation, sans invention.
- [ ] **T052** Le service Redis est déjà déployé et vérifié les 2026-12-23 et 2026-12-25 (`redis:8.8`, cache volatile sans persistance, obligatoire en démonstration) ; implémenter le cache-aside **D-10** avec clés `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` (run actif) et **TTL initial 300 s** configurable (`src/cache/`).
- [ ] **T053** Implémenter l'invalidation/contournement par `dataset_version` **ou nouveau `run_id` actif** et le **fallback MongoDB** (source de vérité) ; vérifier que l'API fonctionne sans Redis alors que Redis reste requis pour la démonstration (`src/cache/`).
- [ ] **T054** Écrire les tests API/cache (miss, hit, TTL 300 s, clés distinctes, fallback, erreurs 400/404) (`tests/integration/`).
- [ ] **T055** Exécuter un benchmark répétable sans cache vs cache hit **avec l'API et des requêtes réelles** et consigner méthodologie + résultats réels, même si le bénéfice est faible (D-10, différé à l'implémentation).

**Checkpoint Phase 4 :** validation API testée ; Redis déployé dans Docker et démontré (cache miss/hit, TTL, invalidation, fallback) ; latences mesurées ; fonctionnement sans Redis démontré pour la disponibilité des données.

## Phase 5 — Prévision (US4)

- [ ] **T060** Construire les séries horaires par zone depuis `demand_hourly_zone` et les examiner (trous, saisonnalités), horizon **24 h** (D-11) (`src/forecasting/`).
- [ ] **T061** Implémenter les baselines **naïve (même heure le jour précédent, t-24 h)** et **saisonnière (même heure la semaine précédente, t-168 h)** et le split chronologique strict sans fuite (D-11) (`src/forecasting/`).
- [ ] **T062** Sélectionner et entraîner un modèle candidat **après** examen des séries et évaluation des baselines, **seulement s'il est justifié** (D-11) (`src/forecasting/`).
- [ ] **T063** Évaluer MAE/RMSE globales et par zone, vérifier absence de leakage et traiter les zones à faible volume (`src/forecasting/`).
- [ ] **T064** Publier les prévisions dans MongoDB avec `model_version` (`src/forecasting/`, `src/mongodb/`).
- [ ] **T065** Écrire les tests de prévision (split, métriques, reproductibilité) (`tests/unit/`).

**Checkpoint Phase 5 :** baseline et modèle évalués sur le même holdout ; limites documentées ; prévisions publiées.

## Phase 6 — Dashboard (US1, US2, US3, US4)

- [ ] **T070** Mettre en place le dashboard **React/TypeScript + Recharts** (D-09, Streamlit exclu) (`src/dashboard/`).
- [ ] **T071** Implémenter la vue Overview (KPI, période, run, avertissements).
- [ ] **T072** Implémenter la vue Demand (filtres date/zone/borough, séries, top zones).
- [ ] **T073** Implémenter la vue Performance (durée, distance, vitesse, flags).
- [ ] **T074** Implémenter la vue Forecast (prévisions vs réel/baseline si disponible).
- [ ] **T075** Ajouter l'état des données, la date de calcul et la mention « demande observée ».
- [ ] **T076** Tester le parcours de démonstration complet et les états d'erreur (`tests/e2e/`).

**Checkpoint Phase 6 :** parcours utilisateur complet de la question métier à la décision.

## Phase 7 — Validation finale et livraison

- [ ] **T080** Exécuter les tests unitaires, intégration, contrat et E2E ; archiver les résultats observés.
- [ ] **T081** Vérifier la réconciliation globale et les critères V-01..V-13 (`docs/09-testing-and-validation-criteria.md`).
- [ ] **T082** Mesurer temps/ressources et documenter la méthodologie de benchmark.
- [ ] **T083** Compléter le README d'installation/exécution et le rapport technique.
- [ ] **T084** Préparer la démonstration/soutenance avec limites et travaux futurs.
- [ ] **T085** Finaliser la mise à jour des ADRs et du registre en fin de projet. *(Partiel — Mission 008-A, 2026-12-29 : ADR-001/003/004/005/006/007/008/009 passées `Accepted` avec conditions résiduelles, registre D-01 à D-16 clos, contrats alignés ; ADR-002 reste `Proposed` (cadrage conceptuel).)*
- [ ] **T086** Vérifier qu'aucun secret n'est versionné et que MongoDB/Redis ne sont pas exposés.
- [ ] **T087** Vérifier la traçabilité de bout en bout source → clean → agrégats → MongoDB (fichier source, ligne source, `run_id`, `dataset_version`, `schema_version`) sur un échantillon documenté (FR-020).
- [ ] **T088** Vérifier la cohérence finale README / ADR / specs / contrats / diagrammes / rapport avec l'architecture réellement exécutée, sans affirmation non vérifiée.

**Checkpoint Phase 7 :** tous les critères de validation satisfaits ; documentation cohérente ; démo reproductible.

## Dépendances

- T008 éclaire D-03 ; T009 est fait (D-01 2025 uniquement, D-16 hors scope) ; T011 (fait pour 2025) fournit les mesures nécessaires à D-05, D-06 et D-14 ; T012 fige D-05/D-06 à partir de T011 ; T013 définit les critères du benchmark T018, dont T019 tire la décision D-13.
- T019a (WordCount Java) dépend de T016–T017 (stack Docker/HDFS/YARN opérationnelle, faits les 2026-12-23 et 2026-12-25) et ne dépend pas de D-03/D-13.
- T016 dépend de T010 et de l'inventaire T014 (D-02 étant tranché) ; T017 dépend de T016 ; T018 (benchmark du format d'échange) dépend de T011 et T013 ; T019 dépend de T018.
- T021–T029 dépendent de T016–T017, T020 et T011/T012 pour le profilage et les règles ; T030 dépend de T019 (format d'échange), T020 et T027. État 2026-12-28 : T020, T021, T025 et T019a/T022/T023 sont faites ; T024 et T029 partielles ; T012/T026/T027/T028/T030 bloquées par D-05/D-06/D-14/D-13.
- T031–T039 dépendent de T016–T017, T020–T030 et de la décision D-03 (T008).
- T040–T044 dépendent de T031–T037.
- T050–T055 dépendent de T040–T042 ; T052–T055 dépendent de D-10 (TTL/invalidation/benchmark) — le service Redis est déjà déployé et vérifié (`redis:8.8`, cache volatile) les 2026-12-23 et 2026-12-25.
- T060–T065 dépendent de T031–T037 et T040–T041.
- T070–T076 dépendent de T050–T055 et T060–T065.
- T080–T088 dépendent de toutes les phases précédentes.
