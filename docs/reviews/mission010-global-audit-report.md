# Mission 010 — Audit global, clôture technique définitive et consolidation du dépôt

**Date :** 2026-12-30 (rapport consolidé par la Mission 010-C le 2026-12-30)
**Statut :** **terminée, commitée et poussée** — audit global (architecture, code, sécurité, dépendances/infra/CI, documentation), clôture technique définitive de D-01 à D-16 sans condition académique externe, corrections ciblées du code et de la documentation, validation de non-régression, compléments post-audit (limites code, tests JUnit/intégration HDFS, scans CVE, diagrammes, PDF).
**Dépôt :** `FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform`, branche `main`.
**Commit de référence (dernier poussé) :** `539687acd3032c4b0d58450d24d65a47ea8b9ede` — `Complete Mission 010 post-audit: tests, scans, diagrams and docs v1.8` (54 fichiers).
**CI GitHub Actions :** run `52776410451` sur `539687acd3032c4b0d58450d24d65a47ea8b9ede` (event `push`), `completed/success` :
- job `Repository checks` : `pip check`, `compileall`, `pytest -q` → `87 passed, 5 skipped`, `bash -n` des entrypoints, `check_readme_links.py`, `docker compose config` dev + Lab B ;
- job `Build Java jobs and PoCs` : `mvn -B -q verify` sur `jobs/analytics-mapreduce`, `poc/parquet-hadoop`, `poc/wordcount` (37 tests JUnit inclus).
- **Hors CI** : les 5 tests d'intégration HDFS opt-in et les scans CVE (`pip-audit`/Trivy) ne sont **pas** exécutés par le workflow ; ils sont documentés ci-dessous (sorties brutes non versionnées).
**Périmètre :** Yellow Taxi 2025 uniquement ; aucune modification de pipeline métier ni de résultats ; aucune opération destructive HDFS/MongoDB/volumes ; API FastAPI, dashboard, cache applicatif et prévision **non commencés** (conformément au cadrage).
**Preuves de référence conservées intactes :** `reports/evidence/mission009_*` (48 722 602 lignes lues, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés, Job A et Job B `SUCCEEDED` 12 maps / 2 reduces, réconciliation `sum=48 720 153`, publication MongoDB idempotente, 8 `explain` IXSCAN).
**Réconciliation documentaire finale :** [`mission010c-final-closure-report.md`](mission010c-final-closure-report.md) (Mission 010-C, sections A–I). L'annexe historique en fin de ce rapport conserve les constats de l'audit initial avant compléments.

---

## A. Architecture

### A.1 Constat

L'architecture retenue est cohérente avec les décisions D-01 à D-16 et avec ce qui a été réellement exécuté en Mission 009 :

| Couche | Décision | État vérifié |
|---|---|---|
| A — Ingestion HDFS | D-01/D-16/D-02 | 12 Parquet 2025 + lookup dans HDFS, manifeste `SUCCEEDED`, SHA-256 vérifiés (Mission 004) ; réutilisé en Mission 009 |
| B — Préparation/qualité par lots | D-05/D-06/D-14 | `src/quality/policy.py`, `prepare_production.py` : rejet minimal, flags non bloquants, `America/New_York`, fall-back fusionné, hash doublon 128 bits sans suppression ; staging/clean/quarantine HDFS (Mission 009) ; distinction `NULL` vs zéro (`ZERO_*` ≠ `NULL_VALUE`) |
| C — Agrégats Hadoop | D-03/D-07/D-13 | Java MapReduce natif Parquet (`ParquetInputFormat`, `parquet-hadoop 1.15.2`), Job A `(hour_start_iso, pickup_location_id)`, Job B OD `(day_start, origin, dest)`, 12 maps / 2 reduces mesurés ; aucune conversion texte de production |
| D — Validation/réconciliation | D-03/D-13 | `validate_outputs.py` : réconciliation `sum=48 720 153`, contrôle indépendant Python/PyArrow sur 2025-01, fusion k-way triée anti-doublons inter-partitions |
| E — Publication MongoDB | D-08 | `publish_mongodb.py` : `nyc_mobility` (1 430 167 `demand`, 1 430 167 `performance`, 4 349 888 `od_flows`, 265 `zones`, `pipeline_runs` `SUCCEEDED`), réexécution idempotente, 8 `explain` IXSCAN |
| F — API/dashboard/cache/prévision | D-09/D-10/D-11/D-12/D-15 | **Non implémentés** — seuls Redis (image, conteneur, sans code applicatif) et MongoDB sont déployés ; rien n'est présenté comme opérationnel |

### A.2 Clôture définitive D-01 à D-16 (sans condition externe)

- **D-01 à D-16 closes définitivement** ; **D-03/D-13** le sont sur **critères techniques** (Option A Java MapReduce natif Parquet, implémentée et exécutée en Mission 009). **T008** est close et sans objet décisionnel ; aucune mention active de « condition académique D-03 » ne subsiste dans les documents actifs.
- Toute contrainte pédagogique externe incompatible, si elle était notifiée, ferait l'objet d'une **nouvelle décision documentée**, sans invalider l'état technique actuel. Les mentions factuelles Redis « exigence du professeur » (D-10) sont conservées car elles documentent le besoin de démonstration.
- **ADR-002** reste volontairement `Proposed` (cadrage conceptuel « demande observée vs non satisfaite », hors D-01..D-16).
- **Alternatives non inventées** : les ADR, le registre et les specs ne décrivent que les alternatives réellement considérées.

### A.3 Limites architecturales actuelles

- Le Lab B est un cluster logique multi-conteneurs sur **un seul hôte physique** (RF=2 logique, 2 DataNodes LIVE, 2 NodeManagers RUNNING) : les mesures de performance ne sont pas des mesures de montée en charge multi-machines.
- `median_duration_min = null` est le comportement contractuel retenu (D-07), pas un défaut.
- `forecast_hourly_zone` est différée avec la prévision D-11.
- La revalidation `explain("executionStats")` sur les requêtes réelles de l'API reste à faire (les 8 requêtes représentatives Mission 009 sont valides mais ne remplacent pas ce contrôle).

---

## B. Code et tests

### B.0 Organisation du dépôt

| Responsabilité attendue | Emplacement réel | Verdict |
|---|---|---|
| Ingestion | `src/ingestion/` (`contracts.py`, `hdfs_utils.py`, `ingest_hdfs.py`, `verify_hdfs.py`) | Adapté ; constantes partagées dans `contracts.py` |
| Qualité / préparation | `src/quality/` (socle, `policy.py`, `prepare_production.py`, `prepare_batches.py`, `hdfs_layout.py`) | Adapté ; `prepare_batches.py` documenté comme outil d'échantillon |
| Jobs Hadoop | `jobs/analytics-mapreduce/` (Maven, Java) ; PoC dans `poc/` | Adapté ; code Java analytique hors `src/` explicité dans `src/README.md` |
| Orchestration / validation / publication | `src/analytics/` (`run_analytics.py`, `validate_outputs.py`, `publish_mongodb.py`) | Adapté ; pas de paquet séparé inutile |
| Infrastructure | `docker/`, `docker-compose.dev.yml`, `docker-compose.lab-multinode.yml`, `.github/workflows/ci.yml` | Adapté ; deux profils Compose distincts |
| Contrats et schémas | `specs/001-core-analytics/contracts/`, `specs/.../data-model.md`, `docs/04`, `docs/06` | Alignés |
| Tests | `tests/unit/`, `tests/fixtures/`, `tests/integration/test_hdfs_lab_integration.py`, tests JUnit Java dans `jobs/analytics-mapreduce` et `poc/wordcount` ; `tests/contract/` et `tests/e2e/` absents | Adapté ; manques documentés |
| Documentation | `README.md`, `docs/` (01–15, `adr/`, `reviews/`), `diagrams/`, `reports/` | Index unique `docs/README.md` + `docs/reviews/README.md` + `reports/README.md` |
| Rapports et preuves | `docs/reviews/` (rapports datés), `reports/` (profilages, `evidence/mission*`) | Conservés ; aucun rapport historique supprimé |

- **Fichiers générés/suivis** : aucun artefact généré n'est suivi (`target/`, `__pycache__`, `.pytest_cache`, `data/raw/`, `.archify/`, `.venv/` ignorés). **`data/reference/taxi_zone_lookup.csv` est suivi par Git depuis le commit `0a9b122`** (snapshot versionné, décision Mission 010-C ; provenance, licence et SHA-256 dans `data/README.md`).
- **Conventions** : noms de collections/layers homogènes ; constantes centralisées dans `src/ingestion/contracts.py` (`DATASET_VERSION`, `DEFAULT_HDFS_ROOT`, `TIMEZONE`), fuseau Java dans `JsonUtil.TIMEZONE` (même valeur contractuelle).
- **Structure cible retenue** : conserver cette organisation ; futurs modules API/cache/prévision/dashboard prévus dans `src/api/`, `src/cache/`, `src/forecasting/`, `src/dashboard/` (documentés dans `src/README.md`), non créés.

### B.1 Audit du code et code mort

- Points d'entrée Python (`src/ingestion`, `src/quality`, `src/analytics`, `scripts/profile_data.py`) : imports et CLI vérifiés ; analyse AST des imports/définitions non référencés effectuée.
- Code Java : `jobs/analytics-mapreduce/` (Job A/Job B, clés, agrégats), `poc/parquet-hadoop/`, `poc/wordcount/` ; compilation et tests JUnit vérifiés via Maven.
- Classement : **A** nécessaires au fonctionnement (`src/ingestion/*`, `src/quality/*`, `src/analytics/*`, `jobs/analytics-mapreduce/*`, `docker/*`, compose, CI, `scripts/profile_data.py`) ; **B** évolution planifiée (`poc/parquet-hadoop`, `poc/wordcount`, `redis==5.2.1`, `prepare_batches.py`, `hdfs_layout.py`) ; **C** outils/preuves (`tests/fixtures`, `tests/unit`, `.archify` ignoré, rapports historiques) ; **D** réellement obsolètes supprimés après vérification de toutes les références (imports morts dans `policy.py`, `validate_outputs.py`, `verify_hdfs.py`, `run_analytics.py` ; `parse_ts` mort dans `poc/parquet-hadoop/generate_fixture.py` ; `a == b == a` dans `ingest_hdfs.py` ; constructeurs inutilisés `HourZoneKey`/`DayOdKey` ; helper `HdfsClient.hdfs_stat_mtime_ms`).

### B.2 Corrections appliquées (audit initial)

| Fichier | Correction | Justification |
|---|---|---|
| `src/analytics/publish_mongodb.py` | `redact_mongo_uri()` dans les manifestes ; manifeste malformé géré avec échec structuré | Éviter fuite d'identifiants ; robustesse CLI |
| `src/quality/prepare_production.py` | Refus d'écraser une sortie locale non vide sauf `--overwrite-local-output` ; refus si `--local-output` égal/ancêtre de `--input-dir` ; `output_root=None` + gardes `finally` ; mois absent/doublon rejeté ; `mkstemp` fermé ; empreinte vérifiée ; échec `persist_manifest` → `FAILED` + manifeste local | Prévenir pertes de données et faux succès |
| `src/quality/policy.py` | Imports/fonctions morts supprimés | Maintenabilité |
| `src/analytics/validate_outputs.py` | Imports morts ; durée/distance/vitesse non finies → `ValidationError` ; `HdfsFileSource.lines()` fusionne stderr ; OD unpartitioned scanné une seule fois ; parent du rapport créé | Exactitude et diagnostics fiables |
| `src/analytics/run_analytics.py` | `--job-timeout-seconds` (défaut 7200 s) ; erreur de soumission enregistrée ; `--log-dir` privé par défaut (`mkdtemp`) ; suffixe uuid au `run_id` ; manifeste temporaire `mkstemp` nettoyé ; conteneur via `NYC_HDFS_CONTAINER` | Blocage, collision, fichiers temporaires prévisibles |
| `src/ingestion/hdfs_utils.py` | `_cleanup_container_dir` ne masque plus l'erreur d'origine ; `validate_run_id`, `validate_dataset_version`, `validate_hdfs_path` (liste blanche, refus `..`, chemins relatifs, `/./`, `//`, espaces, métacaractères) | Diagnostic fiable ; S-09 corrigé |
| Modules ingestion/qualité/analytique | Application des validateurs `run_id` / `dataset_version` / chemins HDFS avant tout usage | Défense en profondeur S-09 |
| `src/quality/prepare_production.py`, `prepare_batches.py` | `DEFAULT_WORKDIR` portable ; messages alignés sur `prepare_production.py` ; `classification = NOT_RUN_BOUNDED_SAMPLE_ONLY` | Suppression chemin absolu ; alignement |
| `src/ingestion/contracts.py` | `DEFAULT_HDFS_ROOT`, `TIMEZONE` centralisés et importés par les modules concernés | Éviter valeurs contradictoires |
| `src/ingestion/ingest_hdfs.py`, `verify_hdfs.py` | Suppression `a == b == a` ; `--container` via `NYC_HDFS_CONTAINER` ; imports morts ; JSON invalide géré ; filtre `ACCEPTED_STATUSES` | Nettoyage/robustesse |
| `scripts/profile_data.py` | Validation/échappement de `memory_limit` et `temp_dir` | Empêcher injection SQL DuckDB |
| `poc/parquet-hadoop/*.py` | `with open`, parents créés, `parse_ts` mort supprimé, garde row group | Robustesse |
| `HourZoneKey.java`, `DayOdKey.java` | Constructeurs inutilisés supprimés | Code mort, sans changement de format |
| `docker/hadoop/entrypoint.sh`, `docker/hadoop-multinode/entrypoint.sh` | Trap SIGTERM/SIGINT installé avant `sshd`/démons ; `trap - TERM INT` dans `cleanup` et `wait` | Arrêt propre ; images non reconstruites |

### B.3 Corrections complémentaires (post-audit, commit `539687a`)

| Point | Correction | Vérification |
|---|---|---|
| Clés dupliquées inter-partitions dans `validate_outputs.py` (`prev_key` réinitialisé par partition) | Fusion k-way triée des partitions Job A (heure, zone) et Job B (jour, origine, destination) : toute clé présente dans deux partitions ou deux fois dans la même partition lève `ValidationError` ; partitions disjointes aux plages recouvrantes acceptées | 3 tests `test_analytics_validation.py` |
| `parse_hdfs_df_output` / `hdfs_df_bytes` ne comprenait pas le format réel Hadoop 3.5.0 (pas de colonne « Mounted on ») | Parseur tolérant au format réel (2 ou 3 colonnes finales) et à l'ordre des colonnes, ignorant les chiffres des chemins, refusant les sorties malformées | 4 tests `test_hdfs_utils.py` ; détecté par le test d'intégration réel |
| `poc/wordcount/WordCount.java` | Accumulation `int` → `long` (débordement) | Test au-delà d'`Integer.MAX_VALUE` (`WordCountTest`) |
| Dockerfiles Hadoop | `curl` et `jq` rendus explicites (S-10) | Images runtime non reconstruites |
| Poms Parquet | `snappy-java 1.1.10.9`, `aircompressor 2.0.3` (exclusions/upgrades), jars shaded reconstruits | `mvn verify` + scans Trivy poms/jars |

### B.4 Tests (état final)

- **Python** : **87 tests unitaires passent** (`.venv/bin/python -m pytest -q` ; `87 passed, 5 skipped` en CI car les 5 tests d'intégration sont ignorés sans `NYC_RUN_INTEGRATION=1`). +39 tests `test_hdfs_utils.py` (validation S-09), +3 `test_analytics_validation.py`, +4 `test_hdfs_utils.py` (parseur `df`) et +6 tests de régression initiaux.
- **JUnit Java** : **37 tests** via `mvn -B -q verify` — 35 dans `jobs/analytics-mapreduce` (`AdditiveStatsTest` 3, `JobAComponentsTest` 11, `JobBComponentsTest` 6, `JsonUtilTest` 7, `WritableKeysTest` 8) et 2 dans `poc/wordcount` (`WordCountTest`). Mappers/combiners testés sur lignes Parquet réelles `SimpleGroup` ; clés `WritableComparable` en aller-retour binaire et ordre ; WordCount au-delà d'`Integer.MAX_VALUE`.
- **Intégration HDFS** (`tests/integration/test_hdfs_lab_integration.py`, opt-in, Lab B réel) : **5 passed** (~4 min, `/tmp/nyc-mobility-it-<uuid>` nettoyé) : layout idempotent, roundtrip `docker cp`/`hdfs dfs -put`/WebHDFS/`-get` avec SHA-256 identique, refus d'écrasement, cohérence absent/status/list/delete, `hdfs dfs -df` réel cohérent. Le test a réellement échoué d'abord sur le format du cluster, puis le parseur a été corrigé.
- **Limites restantes** : pas de tests d'intégration MongoDB/Redis/API automatisés, pas de test d'orchestration `run_analytics.py` avec faux YARN/WebHDFS, pas de `tests/contract/` ni `tests/e2e/` complets, pas de test de charge. Les validations réelles Mission 009 (preuves archivées) restent la référence d'exécution.

---

## C. Sécurité

### C.1 Méthode et limites

Audit **manuel** proportionné (code, Dockerfiles, compose, workflow CI) complété par des **scans documentés** (non rejoués par la CI) : `pip-audit` sur venv Python 3.12, `trivy` sur poms/jars/config/secrets. Les sorties brutes de scans ne sont pas versionnées et rejoignent le fichier temporaire non suivi. **`trivy` n'est pas installé sur l'hôte au moment de la clôture 010-C** : les résultats ci-dessous sont ceux consignés lors des compléments post-audit. Aucun secret n'est recopié dans ce rapport.

### C.2 Scans CVE et dépendances (résultats consignés)

- **Python** : `pip-audit` → **0 vulnérabilité** après upgrade `pyarrow 17.0.0 → 23.0.1`, `pymongo 4.10.1 → 4.18.3`, `pytest 8.3.4 → 9.0.3` (tests et compilation verts).
- **Java** : Trivy poms/jars → **0 vulnérabilité HIGH/CRITICAL/MEDIUM** après exclusion/upgrade `snappy-java 1.1.10.9` et `aircompressor 2.0.3` dans `jobs/analytics-mapreduce/pom.xml` et `poc/parquet-hadoop/pom.xml` ; build `verify` et tests verts, jars reconstruits. Commentaires des poms citant les CVE traitées (CVE-2025-67721 et CVE-2026-93451/93452/108106/116590).
- **Runtime Hadoop (limite assumée, risque ouvert)** : les images `nyc-mobility-hadoop:3.5.0` (digest `sha256:8622e2a78cbcfe0626fdbba4e3321caca7ed6b11d27c8d947c3a99a9b3506765`, créée 2026-12-24T22:42:28Z) et `nyc-mobility-hadoop-lab:3.5.0` (digest `sha256:b936221baffb21d9f897f7378c7e180048340b2fa05fd330d45697aa77f2af1f`, créée 2026-12-29T17:22:55Z) embarquent encore `/opt/hadoop/share/hadoop/common/lib/snappy-java-1.1.10.4.jar` et `/opt/hadoop/share/hadoop/hdfs/lib/snappy-java-1.1.10.4.jar`. **Non reconstruites** ; la stack n'est donc pas déclarée exempte de vulnérabilités. Risque et action future tracés dans `docs/10-open-decisions-and-risks.md` §3 (reconstruction contrôlée avec version corrigée ≥ 1.1.10.9, non-régression Hadoop/Parquet, nouveau scan image Trivy).
- **Trivy config / secrets** : secrets → 0 ; misconfigurations → LOW uniquement (Dockerfiles/Compose, contexte local documenté).

### C.3 Registre des points de sécurité

| ID | Composant | Description | Gravité | Preuve | Impact | Correction | Statut |
|---|---|---|---|---|---|---|---|
| S-01 | `src/analytics/publish_mongodb.py` | URI MongoDB (potentiellement identifiants) écrite en clair dans les manifestes | Moyenne | Diff `publish_mongodb.py` ; test `test_mongo_uri_is_redacted_in_manifests` | Fuite d'identifiants si manifeste partagé | `redact_mongo_uri()` + test ; preuves Mission 009 locales non suivies | **Corrigé** |
| S-02 | `.github/workflows/ci.yml` | Credentials persistés par `actions/checkout` ; permissions non bornées ; dépendances hors `pyproject.toml` | Moyenne | Workflow avant/après | Portée jeton CI ; dérive deps | `permissions: contents: read`, `persist-credentials: false`, installation depuis `pyproject.toml`, limites de concurrence | **Corrigé et vérifié en CI (`52776410451`)** |
| S-03 | `src/analytics/run_analytics.py` | Logs/manifeste temporaires prévisibles ; `run_id` non unique | Faible | Diff `run_analytics.py` | Collision/lecture locale | `mkdtemp` privé, `mkstemp` fermé/nettoyé, suffixe uuid | **Corrigé** |
| S-04 | `scripts/profile_data.py` | `memory_limit` et `temp_dir` interpolés dans requête DuckDB | Moyenne | Diff `profile_data.py` | Injection SQL locale | Validation/échappement | **Corrigé** |
| S-05 | `validate_outputs.py`, `hdfs_utils.py` | Exception d'origine masquée ; durée/distance/vitesse non finies acceptées | Faible | Diff + tests | Diagnostic trompeur, validation permissive | Fusion stderr + propagation, `ValidationError` sur non-fini, test | **Corrigé** |
| S-06 | `docker/hadoop/Dockerfile` | Clé SSH statique, `NOPASSWD:ALL`, `StrictHostKeyChecking no` ; port 22 non publié | Faible (local) | Dockerfile l.10-17 ; compose | Compromission conteneur = accès SSH/sudo interne | Accepté D-15 ; ne jamais exposer le port 22 | **Accepté (limite documentée)** |
| S-07 | MongoDB, Redis, UIs Hadoop/YARN | Pas d'auth applicative ; ports publiés sur `127.0.0.1` uniquement | Faible (local) | Compose ports `127.0.0.1:*` ; D-15 | Accès local non authentifié | Accepté D-15 ; auth avant exposition | **Accepté (D-15)** |
| S-08 | Images et actions | Tags mutables (`apache/hadoop:3.5.0`, `mongodb:8.0`, `redis:8.8`, actions) | Faible | Dockerfiles, compose, CI | Mise à jour silencieuse | Épingler par digest en prod ; non bloquant local | **Ouvert (accepté local)** |
| S-09 | Modules CLI/HDFS | `run_id`, `dataset_version`, chemins HDFS non validés contre `../` | Faible | Revue code ; diff `hdfs_utils.py` | Écriture HDFS hors préfixe | Validateurs appliqués avant usage ; 39 tests | **Corrigé** |
| S-10 | Dockerfiles Hadoop | `curl`/`jq` non installés explicitement | Faible | Revue Dockerfile/healthchecks | Healthcheck cassé si image de base change | `curl`/`jq` explicites ; image runtime non reconstruite | **Corrigé (image à reconstruire)** |
| S-11 | Dépendances Python/Java + runtime | Scans CVE initialement absents | Information | Scans post-audit consignés | Vulnérabilité transitive/runtime | Python 0 vuln ; poms/jars 0 HIGH/CRITICAL/MEDIUM ; **runtime Hadoop `snappy-java 1.1.10.4` non reconstruit** ; scans à ajouter en CI | **Partiel — runtime ouvert, tracé §3 de `docs/10`** |
| S-12 | `poc/wordcount/WordCount.java` | Accumulation `int` | Faible | Revue + `WordCountTest` | Débordement hors PoC | Passage en `long`, test > `Integer.MAX_VALUE` | **Corrigé** |
| S-13 | Documentation/PDF | PDF antérieur au Markdown | Faible | Comparaison versions | Information obsolète | PDF v1.8 régénéré (28 pages A4, `pdfinfo`/`pdftotext`) | **Corrigé** |
| S-14 | Entrypoints Hadoop | Trap SIGTERM installé après démarrage ; `cleanup` sans `trap -` | Faible | Diff entrypoints | Arrêt non propre | Trap en tête, `trap - TERM INT`, `wait` enfant ; `bash -n` OK ; images non reconstruites | **Corrigé** |

**Conclusion sécurité** : aucun point critique/élevé non tracé dans le périmètre local ; risque résiduel principal = dépendance runtime `snappy-java 1.1.10.4` dans les images Hadoop non reconstruites, plus absence de scans CVE en CI. Ne pas déclarer la stack exempte de vulnérabilités.

---

## D. Dépendances, infrastructure et CI

### D.1 Python

- `pyproject.toml` final : `numpy==2.5.5`, `pyarrow==23.0.1`, `pymongo==4.18.3`, `redis==5.2.1` ; dev `pytest==9.0.3` ; extra `profile` `duckdb==2.0.1` (hors runtime/CI ; commande `pip install -e ".[profile]"` ou `uv run --extra profile python scripts/profile_data.py ...`).
- `numpy==2.5.5` ajouté car utilisé par `src/quality/policy.py`, `prepare_production.py`, `validate_outputs.py`.
- `redis==5.2.1` conservé pour le cache applicatif planifié (D-10, Mission 011) ; aucun code Python ne l'importe aujourd'hui.

### D.2 Java / Maven

- `jobs/analytics-mapreduce/pom.xml` et `poc/parquet-hadoop/pom.xml` : `parquet-hadoop 1.15.2`, Hadoop 3.5.0, JDK 17 ; `snappy-java 1.1.10.9` et `aircompressor 2.0.3` ; `poc/wordcount` séparé.
- `mvn -B -q verify` exécuté localement (via `mise exec java@temurin-17 maven@3.9`) et en CI : 37 tests JUnit, jars shaded reconstruits.
- Constructeurs inutilisés de `HourZoneKey`/`DayOdKey` supprimés ; `WordCount` en `long`.

### D.3 Docker / infrastructure

- `docker compose -f docker-compose.dev.yml config --quiet` et `docker compose -f docker-compose.lab-multinode.yml config --quiet` : rc=0 (local et CI).
- Images inchangées (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `redis:8.8`, `nyc-mobility-hadoop-lab:3.5.0`) ; aucun volume, aucune donnée HDFS/MongoDB touchée.
- Lab B laissé healthy : `nyc-mobility-lab-master`, `worker1`, `worker2` healthy, `nyc-mobility-mongodb` healthy ; `nyc-mobility-hadoop` et `nyc-mobility-redis` restent arrêtés (`Exited (0)`).
- CI : deux jobs (`Repository checks`, `Build Java jobs and PoCs`), `success` sur `539687a` (run `52776410451`). Ne lance **ni** tests d'intégration HDFS opt-in **ni** scans CVE.

### D.4 Configuration centralisée et secrets

- Centralisé dans `src/ingestion/contracts.py` : `DATASET_VERSION`, `DEFAULT_HDFS_ROOT`, `TIMEZONE` ; seuils métier dans `QualityPolicy` ; fuseau Java dans `JsonUtil.TIMEZONE` (valeur contractuelle identique).
- Aucun secret dans le dépôt ; `.env`/`.env.*` ignorés ; défauts loopback uniquement (`127.0.0.1`) ; `MONGO_URI`/`NYC_WEBHDFS_URL`/`NYC_HDFS_CONTAINER` via l'environnement.

---

## E. Documentation

### E.0 Points d'entrée par besoin

| Besoin | Point d'entrée principal | Compléments |
|---|---|---|
| 1. Vision, objectifs, fonctionnalités, stack, démarrage | [`README.md`](../../README.md) | `docs/01`, `docs/cahier-des-charges.md` |
| 2. Architecture | [`docs/05-architecture.md`](../05-architecture.md) | `docs/14`, `docs/02` |
| 3. ADR et justifications | [`docs/adr/README.md`](../adr/README.md) | `docs/10-open-decisions-and-risks.md` |
| 4. Data contracts | [`docs/04-data-plan-and-contracts.md`](../04-data-plan-and-contracts.md), [`docs/06`](../06-data-schemas-and-api.md) | `specs/001-core-analytics/contracts/`, `specs/.../data-model.md` |
| 5. Pipeline et exécution | [`docs/14`](../14-analytical-pipeline-architecture.md) | `src/*/README.md`, `specs/.../quickstart.md` |
| 6. Infrastructure | [`docs/12-docker-environment.md`](../12-docker-environment.md) | `docs/15` (Lab B), compose Docker |
| 7. Testing | [`docs/09-testing-and-validation-criteria.md`](../09-testing-and-validation-criteria.md) | `tests/README.md`, `reports/evidence/` |
| 8. Operations | README, `docs/12` §3.5–3.6, `docs/15` | `src/*/README.md`, `docs/reviews/mission009-production-pipeline-report.md` |
| 9. Reports | [`docs/reviews/README.md`](README.md), [`reports/README.md`](../../reports/README.md) | `reports/evidence/*`, `reports/data-profile-*.md` |

### E.1 Index et alignements

- `docs/README.md` : carte du projet, index académique par volet, règles de lecture, journal des révisions.
- `docs/reviews/README.md` : index des rapports datés (bannières historiques avant Mission 010) ; Mission 010 + clôture Mission 010-C.
- `tests/README.md` : 87 tests Python, 37 JUnit, 5 intégration HDFS ; périmètre exact CI (`success` run `52776410451` sur `539687a`, pas de HDFS opt-in ni CVE en CI).
- `reports/README.md`, `README.md`, `data/README.md`, `src/README.md`, `src/ingestion/README.md` alignés sur l'état final.
- `docs/cahier-des-charges.md` **v1.8** et `docs/cahier-des-charges.pdf` **v1.8** régénéré le 2026-12-30 (Chromium headless ; A4 28 pages, ~1,18 Mo, vérifié `pdfinfo`/`pdftotext`) ; terminologie zéro ≠ `NULL` précisée ; snapshot Taxi Zone Lookup documenté.
- `diagrams/README.md` : **6/6 SVG à jour** — 4 SVG Archify régénérés/validés (validate/deliver/check/browser-check PASS) + 2 SVG directs réécrits (`hadoop-processing`, `docker-deployment`) ; aucune revue visuelle perceptuelle humaine revendiquée.
- Alignement D-01..D-16 closes, T008 close, ADR-002 `Proposed`, mentions factuelles « exigence du professeur » conservées (D-10), aucune condition académique active.
- `data/README.md` : provenance TLC, URL, `Last-Modified 2024-02-22`, 12 331 octets, 265 zones, SHA-256, **aucune licence explicite déclarée** (ne pas inventer domaine public/CC), snapshot Git retenu, contrôles pipeline en cas d'absence.

### E.2 Limites documentaires

- Le rapport final académique n'est pas rédigé (hors périmètre) ; l'index est prêt.
- Les sorties brutes des scans CVE ne sont pas versionnées.
- Le PDF est un export daté : toute modification ultérieure du Markdown doit être suivie d'une régénération.

---

## F. Validation (état final vérifié)

| Vérification | Commande / preuve | Résultat |
|---|---|---|
| Syntaxe Python | `.venv/bin/python -m compileall -q scripts src poc` | rc=0 (CI) |
| Tests unitaires | `.venv/bin/python -m pytest -q` | **87 passed, 5 skipped** (CI run `52776410451`) |
| Tests JUnit Java | `mvn -B -q verify` (3 modules) | **37 tests**, build success (CI) |
| Intégration HDFS (opt-in, hors CI) | `NYC_RUN_INTEGRATION=1 pytest tests/integration/test_hdfs_lab_integration.py` | **5 passed** (~4 min, Lab B réel) |
| Syntaxe shell | `bash -n docker/hadoop/entrypoint.sh`, `docker/hadoop-multinode/entrypoint.sh` | rc=0 (CI) |
| Compose dev / Lab B | `docker compose ... config --quiet` | rc=0 (CI) |
| Liens README | `.venv/bin/python .github/scripts/check_readme_links.py` | OK (CI ; ne couvre que les liens locaux du `README.md` racine) |
| Points d'entrée Python | `PYTHONPATH=. .venv/bin/python -m <module> --help` | 8/8 OK |
| Scans CVE | `pip-audit` venv Python 3.12 ; `trivy` poms/jars/config/secrets | Python 0 vuln ; Java 0 HIGH/CRITICAL/MEDIUM ; runtime Hadoop `snappy-java 1.1.10.4` ouvert ; hors CI |
| État infra | `docker ps` | Lab B master + 2 workers healthy, MongoDB healthy ; Hadoop/Redis dev arrêtés |
| Non-régression données | Aucun rerun des 48,7 M lignes, aucune écriture HDFS/MongoDB, volumes et identité NameNode intacts | Conforme au cadrage |
| CI | GitHub Actions run `52776410451` sur `539687a` | `completed/success` |

Non exécutés (et non revendiqués) : rerun pipeline 48,7 M lignes, tests d'intégration MongoDB/Redis/API, orchestration YARN/WebHDFS, benchmark Redis, scan de l'image Hadoop runtime.

---

## G. État final

### G.1 Prêt pour la Mission 011 (API FastAPI / dashboard / cache / prévision)

- **Socle de données stable et versionné** : MongoDB `nyc_mobility` contient les agrégats validés (`demand`, `performance`, `od_flows`, `zones`, `pipeline_runs`) avec index et `explain` IXSCAN documentés ; contrats alignés.
- **Code Python testé** (87 tests) ; **modules Java compilent et 37 tests JUnit passent** ; CI verte sur `539687a`.
- **Documentation prête** : `docs/README.md`, `docs/10` (D-01..D-16 closes, risques runtime/CI tracés), specs/ADR/contrats cohérents, rapports historiques identifiés, preuves Mission 009 indexées, PDF v1.8 et diagrammes 6/6.
- **Contraintes pour l'API** : cache-aside Redis TTL 300 s avec clé `dataset_version`/`run_id` et fallback MongoDB (D-10), `explain("executionStats")` à rejouer sur requêtes réelles (D-08), sécurité locale loopback (D-15), pas de modification des résultats métier.

### G.2 Restes ouverts

- API FastAPI, dashboard React/TypeScript/Recharts, cache Redis applicatif, prévision 24 h (D-11), règle de variation (D-12), collection `forecast_hourly_zone`.
- Tests d'intégration MongoDB/Redis/API automatisés, orchestration YARN/WebHDFS, `tests/contract/` complets, `tests/e2e/`.
- Revalidation `explain` sur requêtes API réelles ; benchmark Redis réel.
- Image Hadoop runtime non reconstruite (`snappy-java 1.1.10.4`) ; tags par digest (S-08) ; scans CVE et tests HDFS opt-in hors CI.
- Revue visuelle humaine des SVG non effectuée.

### G.3 Risques

| Risque | Probabilité | Impact | Mitigation |
|---|---|---|---|
| Dérive doc ↔ preuves après Mission 011 | Moyenne | Moyen | Mettre à jour `docs/README.md`/`tests/README.md`/`reports/README.md` à chaque mission |
| Vulnérabilité runtime image Hadoop (`snappy-java 1.1.10.4`) | Faible en local (D-15), moyenne si exposé | Moyen/Élevé si exploité | Risque classé `docs/10` §3 ; reconstruction contrôlée image + non-régression + scan Trivy avant déploiement |
| CI sans scans CVE ni intégration HDFS | Moyenne | Moyen | Ajouter `pip-audit`/Trivy/étapes HDFS lorsque l'outillage CI le permet, preuves versionnées |
| Confusion sécurité locale vs déploiement | Faible | Élevé si exposition | Interdire toute publication hors loopback ; auth avant exposition |
| Cluster Lab B mono-hôte | Certaine | Moyen (capacité) | Ne pas extrapoler les performances ; documenter la limite |
| Non-reproductibilité Archify/PDF | Certaine localement | Faible | Conserver SVG/exports datés et Markdown v1.8 comme source de vérité |

### G.4 Recommandations Mission 011

1. Démarrer l'API FastAPI en lecture seule sur `nyc_mobility` avec les contrats existants, puis cache Redis (TTL 300 s, invalidation par `run_id`, fallback MongoDB) et benchmark réel.
2. Rejouer `explain("executionStats")` sur les requêtes API effectives ; ajouter tests d'intégration MongoDB/Redis/API et orchestration.
3. Durcir la CI : scan CVE, épinglage par digest des images, étapes d'intégration contrôlées.
4. Planifier la reconstruction des images Hadoop avec `snappy-java` corrigé (≥ 1.1.10.9), non-régression Hadoop/Parquet et nouveau scan image.
5. Ouvrir le dashboard React/TypeScript/Recharts et la prévision D-11 ; régénérer les diagrammes/PDF à chaque évolution notable.

---

## Annexe historique — constats de l'audit initial (avant compléments et Mission 010-C)

Cette annexe conserve, à titre de trace datée, l'état de l'audit **au moment du premier jet** (avant commit `539687a` et avant consolidation 010-C). Ces constats sont **périmés** pour l'état courant ; ils sont corrigés dans les sections A–G ci-dessus :

- **Tests** : l'audit initial comptait **80 tests Python**, sans tests JUnit dédiés ni `tests/integration/`. État final : **87 tests Python, 37 JUnit Java, 5 tests d'intégration HDFS** (`5 skipped` en CI).
- **Scans CVE** : non réalisés à l'audit initial (outils absents). État final : `pip-audit` 0 vuln et Trivy poms/jars 0 HIGH/CRITICAL/MEDIUM documentés (hors CI) ; limite runtime `snappy-java 1.1.10.4` ouverte et tracée.
- **Points de code non corrigés** : clés dupliquées inter-partitions dans `validate_outputs.py` et parsing `hdfs dfs -df` — corrigés avec tests de régression (commit `539687a`).
- **Dépendances** : `pyarrow 17.0.0`, `pymongo 4.10.1`, `pytest 8.3.4` à l'audit initial, puis passées à `23.0.1`, `4.18.3`, `9.0.3` ; poms `snappy-java 1.1.10.9` / `aircompressor 2.0.3`.
- **Documentation** : PDF initialement en v1.5 / Markdown v1.7, SVG non régénérés, `data/reference/taxi_zone_lookup.csv` annoncé non suivi (en réalité déjà suivi depuis `0a9b122`, décision confirmée en 010-C) — état final : PDF v1.8 (28 pages), diagrammes 6/6 à jour, snapshot lookup versionné et documenté.
- **Git/CI** : audit initial sans commit ni push après réécriture, CI non exécutée sur le nouveau workflow (dernier run connu `0a9b122`) — état final : commit `539687a` poussé sur `origin/main`, CI `success` run `52776410451` (jobs `Repository checks` et `Build Java jobs and PoCs`), limitée à `pytest`/`pip check`/`compileall`/`bash -n`/liens README/compose/Maven `verify`.
- **Sécurité** : conclusion initiale « aucune vulnérabilité critique ou élevée non traitée » à nuancer par la limite runtime `snappy-java 1.1.10.4` et l'absence de scans automatiques en CI (cf. C).

---

## Annexes

- **Commit de clôture Mission 010** : `539687a` (54 fichiers), poussé sur `origin/main` ; état Mission 010-C non commité au moment de ce rapport consolidé (voir rapport 010-C).
- **Preuves Mission 009 inchangées** : `reports/evidence/mission009_*`.
- **Rapport de clôture documentaire** : [`mission010c-final-closure-report.md`](mission010c-final-closure-report.md).
