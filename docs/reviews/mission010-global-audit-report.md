# Mission 010 — Audit global, clôture technique définitive et consolidation du dépôt

**Date :** 2026-12-30
**Statut :** **terminée** — audit global (architecture, code, sécurité, dépendances/infra/CI, documentation), clôture technique définitive de D-01 à D-16 sans condition académique externe, corrections ciblées du code et de la documentation, validation de non-régression, rapport A–G.
**Dépôt :** `FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform`, branche `main`, HEAD de départ `1c2828b` (aligné `origin/main`).
**Périmètre :** Yellow Taxi 2025 uniquement ; aucune modification de pipeline métier ni de résultats ; aucune opération destructive HDFS/MongoDB/volumes ; API FastAPI, dashboard, cache applicatif et prévision **non commencés** (conformément au cadrage).
**Preuves de référence conservées intactes :** `reports/evidence/mission009_*` (48 722 602 lignes lues, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés, Job A et Job B `SUCCEEDED` 12 maps / 2 reduces, réconciliation `sum=48 720 153`, publication MongoDB idempotente, 8 `explain` IXSCAN).
**État Git final :** modifications non commitées (84 fichiers suivis, +1084/−596 lignes, plus `docs/reviews/README.md`, `docs/reviews/mission010-global-audit-report.md` et `tests/unit/test_hdfs_utils.py` non suivis, et `data/reference/taxi_zone_lookup.csv` non suivi) ; **aucun commit ni push effectué** (autorisation explicite requise).

---

## A. Architecture

### A.1 Constat

L'architecture retenue est cohérente avec les décisions D-01 à D-16 et avec ce qui a été réellement exécuté en Mission 009 :

| Couche | Décision | État vérifié |
|---|---|---|
| A — Ingestion HDFS | D-01/D-16/D-02 | 12 Parquet 2025 + lookup dans HDFS, manifeste `SUCCEEDED`, SHA-256 vérifiés (Mission 004) ; réutilisé en Mission 009 |
| B — Préparation/qualité par lots | D-05/D-06/D-14 | `src/quality/policy.py`, `prepare_production.py` : rejet minimal, flags non bloquants, `America/New_York`, fall-back fusionné, hash doublon 128 bits sans suppression ; staging/clean/quarantine HDFS (Mission 009) |
| C — Agrégats Hadoop | D-03/D-07/D-13 | Java MapReduce natif Parquet (`ParquetInputFormat`, `parquet-hadoop 1.15.2`), Job A `(hour_start_iso, pickup_location_id)`, Job B OD `(day_start, origin, dest)`, 12 maps / 2 reduces mesurés ; aucune conversion texte de production |
| D — Validation/réconciliation | D-03/D-13 | `validate_outputs.py` : réconciliation `sum=48 720 153`, contrôle indépendant Python/PyArrow sur 2025-01 |
| E — Publication MongoDB | D-08 | `publish_mongodb.py` : `nyc_mobility` (1 430 167 `demand`, 1 430 167 `performance`, 4 349 888 `od_flows`, 265 `zones`, `pipeline_runs` `SUCCEEDED`), réexécution idempotente, 8 `explain` IXSCAN |
| F — API/dashboard/cache/prévision | D-09/D-10/D-11/D-12/D-15 | **Non implémentés** — seuls Redis (image, conteneur, sans code applicatif) et MongoDB sont déployés ; rien n'est présenté comme opérationnel |

### A.2 Clôture définitive D-01 à D-16 (sans condition externe)

- **D-03/D-13** : closes sur **critères techniques** (Option A Java MapReduce natif Parquet, implémentée et exécutée en Mission 009). **T008** est close et sans objet décisionnel ; aucune mention active de « condition académique D-03 » ne subsiste dans les documents actifs.
- **Toute contrainte pédagogique externe incompatible**, si elle était notifiée, ferait l'objet d'une **nouvelle décision documentée**, sans invalider l'état technique actuel. Les mentions factuelles Redis « exigence du professeur » (D-10) sont conservées car elles documentent le besoin de démonstration.
- **ADR-002** reste volontairement `Proposed` (cadrage conceptuel « demande observée vs non satisfaite », hors D-01..D-16) — non fermée mécaniquement.
- **Alternatives non inventées** : les ADR, le registre et les specs ne décrivent que les alternatives réellement considérées (Option A/B/composite, cache Redis vs sans Redis, etc.).

### A.3 Limites architecturales actuelles

- Le Lab B est un cluster logique multi-conteneurs sur **un seul hôte physique** (RF=2 logique, 2 DataNodes LIVE, 2 NodeManagers RUNNING) : les mesures de performance ne sont pas des mesures de montée en charge multi-machines.
- `median_duration_min = null` est le comportement contractuel retenu (D-07), pas un défaut.
- `forecast_hourly_zone` est différée avec la prévision D-11.
- La revalidation `explain("executionStats")` sur les requêtes réelles de l'API reste à faire (les 8 requêtes représentatives Mission 009 sont valides mais ne remplacent pas ce contrôle).

---

## B. Code

### B.0 Organisation du dépôt et structure cible

**Constat (arborescence réelle inspectée, pas seulement les rapports précédents) :**

| Responsabilité attendue | Emplacement réel | Verdict |
|---|---|---|
| Ingestion | `src/ingestion/` (`contracts.py`, `hdfs_utils.py`, `ingest_hdfs.py`, `verify_hdfs.py`) | Adapté, conservé ; constantes partagées centralisées dans `contracts.py` |
| Qualité / préparation | `src/quality/` (socle, `policy.py`, `prepare_production.py`, `prepare_batches.py`, `hdfs_layout.py`) | Adapté, conservé ; `prepare_batches.py` documenté comme outil d'échantillon (catégorie C) |
| Jobs Hadoop | `jobs/analytics-mapreduce/` (Maven, sources Java) ; PoC dans `poc/` | Adapté : le code Java analytique hors `src/` est explicite dans `src/README.md` |
| Orchestration / validation / publication MongoDB | `src/analytics/` (`run_analytics.py`, `validate_outputs.py`, `publish_mongodb.py`) | Adapté ; pas de paquet `src/mongodb/` séparé (pas de besoin démontré) |
| Infrastructure et configuration | `docker/`, `docker-compose.dev.yml`, `docker-compose.lab-multinode.yml`, `.github/workflows/ci.yml` | Adapté ; deux profils Compose distincts (dev vs Lab B) intentionnellement séparés |
| Contrats et schémas | `specs/001-core-analytics/contracts/`, `specs/.../data-model.md`, `docs/04`, `docs/06` | Adapté ; contrats MapReduce/MongoDB/Redis/API inchangés par la mission (hors alignements de statut) |
| Tests | `tests/unit/`, `tests/fixtures/`, `tests/conftest.py` ; `tests/integration/`, `tests/contract/`, `tests/e2e/` absents | Adapté à l'existant ; manques documentés (T029/T035) |
| Documentation | `README.md`, `docs/` (01–15, `adr/`, `reviews/`), `diagrams/`, `reports/` | Adapté ; index unique `docs/README.md` + `docs/reviews/README.md` + `reports/README.md` |
| Rapports et preuves | `docs/reviews/` (rapports datés bannerisés), `reports/` (`data-profile-*`, `evidence/mission*`) | Conservé intégralement ; aucun rapport historique supprimé |

- **Fichiers générés/suivis** : aucun artefact généré n'est suivi par Git (`git ls-files` : pas de `target/`, `__pycache__`, `.pytest_cache`, `data/raw/`, `.archify/`, `.venv/`). `.gitignore` couvre ces chemins et le `src/ingestion/contracts.py` est la seule source des constantes partagées ; `data/reference/taxi_zone_lookup.csv` reste non suivi (décision explicite à prendre avant commit).
- **Doublons / conventions** : noms de collections et de layers HDFS identiques dans validation et publication (pas de valeur contradictoire) ; constantes dupliquées (racine HDFS ×6, version de dataset ×3, fuseau ×3) corrigées en §D.4 ; noms de fichiers/répertoires homogènes (`snake_case` Python, `PascalCase` Java, préfixes `missionNNN_*` pour les preuves).
- **Structure cible retenue** : conserver cette organisation (aucun déplacement de masse) ; les futurs modules API/cache/prévision/dashboard sont prévus dans `src/api/`, `src/cache/`, `src/forecasting/`, `src/dashboard/` (documentés dans `src/README.md`) et ne sont pas créés dans cette mission. Aucun répertoire superflu n'a été introduit.

### B.1 Audit du code et code mort

- Points d'entrée Python (`src/ingestion`, `src/quality`, `src/analytics`, `scripts/profile_data.py`) : imports et CLI vérifiés (voir F) ; analyse AST des imports inutilisés et des définitions non référencées effectuée en complément (hors `tests/`, `scripts/`, `poc/`).
- Code Java : `jobs/analytics-mapreduce/` (Job A/Job B, clés, agrégats), `poc/parquet-hadoop/`, `poc/wordcount/` ; compilation vérifiée (voir F).
- Aucun fichier supprimé au seul motif qu'il n'est pas importé. Classification appliquée :

| Catégorie | Éléments | Traitement |
|---|---|---|
| **A — nécessaires au fonctionnement actuel** | `src/ingestion/*`, `src/quality/*` (sauf outil d'échantillon), `src/analytics/*`, `jobs/analytics-mapreduce/*`, `docker/*`, compose, `.github/workflows/ci.yml`, `scripts/profile_data.py` (profilage reproductible documenté) | Conservés |
| **B — utilisés indirectement / évolution déjà planifiée** | `poc/parquet-hadoop/` (validation de la lecture native), `poc/wordcount/` (job pilote T019a), dépendance `redis==5.2.1` (cache D-10 planifié), `src/quality/prepare_batches.py` (échantillon borné et tests), `src/quality/hdfs_layout.py` (référence de layout) | Conservés |
| **C — outils de développement / diagnostic / expérimentation** | `scripts/profile_data.py`, `poc/*`, fixtures `tests/fixtures/`, `tests/unit/`, `.archify` (ignoré), documents historiques `docs/reviews/*` | Conservés (preuves/reproduction), jamais supprimés par simple absence d'import |
| **D — réellement obsolètes/redondants (supprimés ou corrigés)** | Imports morts (`policy.py`, `validate_outputs.py`, `verify_hdfs.py`, `run_analytics.py`) ; `parse_ts` mort dans `poc/parquet-hadoop/generate_fixture.py` ; expression `a == b == a` dans `ingest_hdfs.py` ; constructeurs inutilisés `HourZoneKey`/`DayOdKey` (Java) ; helper `HdfsClient.hdfs_stat_mtime_ms` (0 référence dans code/tests/docs) supprimé | Supprimés après vérification de toutes les références |

- Les fonctions définies et appelées une fois (fonctions internes) restent légitimes ; aucune autre définition n'a été trouvée sans référence. Les fichiers de configuration et scripts documentés (compose, entrypoints, CI, `scripts/profile_data.py`, commandes README) n'ont pas été supprimés même s'ils sortent du chemin métier.


### B.2 Corrections appliquées

| Fichier | Correction | Justification |
|---|---|---|
| `src/analytics/publish_mongodb.py` | `redact_mongo_uri()` : URI MongoDB sensible absente/redactée dans les manifestes ; `main()` gère un manifeste malformé avec échec structuré | Éviter toute fuite d'identifiants dans les preuves/rapports ; robustesse CLI |
| `src/quality/prepare_production.py` | Refus d'écraser une sortie locale existante non vide sauf `--overwrite-local-output` ; refus si `--local-output` est égal ou ancêtre de `--input-dir` ; `output_root=None` + gardes `finally` ; rejet mois absent/doublon ; `mkstemp` fermé ; empreinte complétée (existence vérifiée) ; échec `persist_manifest` → statut `FAILED` + manifeste local | Prévenir pertes de données et faux succès |
| `src/quality/policy.py` | Imports/fonctions morts supprimés | Maintenabilité |
| `src/analytics/validate_outputs.py` | Imports morts supprimés ; durée/distance/vitesse non finies → `ValidationError` ; `HdfsFileSource.lines()` fusionne stderr et ne masque plus l'exception ; OD unpartitioned scanné une seule fois ; parent du rapport créé | Exactitude de la validation et diagnostics fiables |
| `src/analytics/run_analytics.py` | `--job-timeout-seconds` (défaut 7200 s) ; erreur de soumission enregistrée dans `manifest["jobs"]` ; `--log-dir` privé par défaut (`mkdtemp`) ; suffixe uuid au `run_id` ; manifeste temporaire `mkstemp` nettoyé ; imports morts ; conteneur via `NYC_HDFS_CONTAINER` | Éviter blocage, collision de `run_id`, fichiers temporaires prévisibles ou permissions indues |
| `src/ingestion/hdfs_utils.py` | `_cleanup_container_dir` ne masque plus l'erreur d'origine ; ajout de `validate_run_id`, `validate_dataset_version`, `validate_hdfs_path` (liste blanche `[A-Za-z0-9_.-]`, refus de `..`, chemins relatifs, `/./`, `//`, espaces et métacaractères) | Diagnostic fiable ; S-09 corrigé |
| `src/ingestion/{ingest_hdfs,verify_hdfs}.py`, `src/quality/{prepare_production,prepare_batches}.py`, `src/analytics/{run_analytics,validate_outputs,publish_mongodb}.py` | Application des validateurs `run_id` / `dataset_version` / chemins HDFS avant tout usage (HDFS, MongoDB, manifestes) | Défense en profondeur S-09, coût nul sur les runs réels |
| `src/quality/prepare_production.py` | `DEFAULT_WORKDIR` portable (`<tmp>/nyc-mobility-m009`) au lieu d'un chemin absolu personnel | Suppression d'un chemin local absolu codé en dur |
| `src/quality/prepare_batches.py` | Messages « D-05/D-06/D-14 non validées » remplacés par un renvoi à `prepare_production.py` ; `classification` = `NOT_RUN_BOUNDED_SAMPLE_ONLY` ; `DEFAULT_WORKDIR` portable | Alignement sur l'état décidé/implémenté |
| `src/quality/partition.py` | Docstring alignée : règles D-05/D-06/D-14 dans `policy.py` | Documentation de code exacte |
| `src/ingestion/contracts.py` | Ajout de `DEFAULT_HDFS_ROOT` et `TIMEZONE` (en plus de `DATASET_VERSION`) ; importés par les 8 modules concernés ; suppression des copies locales (6 copies de la racine HDFS, 2 de la version de dataset, 3 du fuseau) | Éviter les valeurs contradictoires ; centralisation minimale (pas de système de configuration) |
| `src/ingestion/hdfs_utils.py` | Suppression du helper non référencé `hdfs_stat_mtime_ms()` | Code mort vérifié (0 référence code/tests/docs) |
| `src/ingestion/ingest_hdfs.py` | Suppression de `a == b == a` ; `--container` par défaut via `NYC_HDFS_CONTAINER` ; import `os` | Nettoyage/cohérence |
| `src/ingestion/verify_hdfs.py` | Imports morts ; `--container` via `NYC_HDFS_CONTAINER` ; JSON invalide géré ; filtre `ACCEPTED_STATUSES` | Robustesse |
| `scripts/profile_data.py` | Validation/échappement de `memory_limit` et `temp_dir` | Empêcher une injection de paramètres dans le SQL DuckDB |
| `poc/parquet-hadoop/{verify_poc,generate_fixture,benchmark_conversion}.py` | `with open`, création des parents, `parse_ts` mort supprimé, garde row group | Petites corrections de robustesse |
| `jobs/analytics-mapreduce/.../{HourZoneKey,DayOdKey}.java` | Constructeurs inutilisés supprimés | Code mort (sans changement de comportement ni de format de sortie) |
| `docker/hadoop/entrypoint.sh`, `docker/hadoop-multinode/entrypoint.sh` | Trap SIGTERM/SIGINT installé avant le démarrage de `sshd`/démons ; ajout de `trap - TERM INT` en tête de `cleanup` et `wait` du processus enfant | Éviter une fenêtre sans gestion de signal et un double arrêt concurrent ; aucun changement de logique de démarrage/arrêt, images non reconstruites |

### B.3 Tests

- **6 nouveaux tests de régression** ajoutés : refus d'écrasement / `overwrite`, mois inconnu ou dupliqué, échec précoce non masqué, distance non finie rejetée, OD unpartitioned non double-compté, manifeste MongoDB malformé.
- **39 tests paramétrés** ajoutés en clôture de mission (`tests/unit/test_hdfs_utils.py`) pour `validate_run_id`, `validate_dataset_version` et `validate_hdfs_path` (S-09) : composants sûrs acceptés, `..`, chemins relatifs, `/./`, `//`, espaces, métacaractères, longueurs excessives et types non texte rejetés.
- **80 tests unitaires passent** (`80 passed`, 11–32 s selon charge hôte), répartition par fichier : `test_hdfs_utils.py` 39, `test_quality_production_policy.py` 8, `test_publish_mongodb.py` 8, `test_quality_batches.py` 6, `test_analytics_validation.py` 7, `test_quality_cli_and_layout.py` 5, `test_quality_canonical.py` 3, `test_quality_partition.py` 3, `test_quality_profile.py` 1.
- **Limites** : pas de tests Java/JUnit dédiés, pas de `tests/integration/` automatisés HDFS/MongoDB, pas de test de charge. Les validations réelles Mission 009 (preuves archivées) restent la référence d'exécution.

### B.4 Points non corrigés (documentés)

- `validate_outputs.py` : le contrôle des clés dupliquées inter-partitions (`prev_key` réinitialisé par fichier) reste imparfait ; non corrigé pour ne pas modifier la logique de validation en fin de mission, à traiter avec le test d'intégration correspondant.
- `hdfs_df_bytes` : format de sortie `hdfs dfs -df` format-dépendant ; acceptable pour l'environnement maîtrisé, à durcir si l'outil est réutilisé ailleurs.

---

## C. Sécurité

### C.1 Méthode et limites

Audit **manuel** proportionné (revue du code, des Dockerfiles, des compose, des workflows CI), **sans** outil automatique de scan : `pip-audit`, `trivy`, `semgrep`, `ruff`, `mypy` ne sont pas installés sur l'hôte. Aucun scan automatique n'est donc revendiqué. Aucun secret n'est recopié dans ce rapport.

### C.2 Registre des vulnérabilités et points de sécurité

| ID | Composant | Description | Gravité | Preuve | Impact | Correction | Statut |
|---|---|---|---|---|---|---|---|
| S-01 | `src/analytics/publish_mongodb.py` | URI MongoDB (potentiellement avec identifiants) écrite en clair dans les manifestes de publication | Moyenne | Diff `publish_mongodb.py` ; test `test_mongo_uri_is_redacted_in_manifests` | Fuite d'identifiants si manifeste partagé/commité | `redact_mongo_uri()` appliqué au manifeste + test de régression ; preuves Mission 009 restent en local non suivies | **Corrigé** |
| S-02 | `.github/workflows/ci.yml` | Credentials persistés par `actions/checkout` ; permissions non bornées ; dépendances installées hors `pyproject.toml` | Moyenne | Workflow avant/après | Portée de jeton CI trop large, dérive entre deps testées et deps déclarées | `permissions: contents: read`, `persist-credentials: false`, installation depuis `pyproject.toml`, limites de concurrence | **Corrigé** (workflow non encore exécuté sur GitHub Actions, cf. F) |
| S-03 | `src/analytics/run_analytics.py` | Logs et manifeste temporaires à chemin prévisible / permissions par défaut ; `run_id` non unique en cas d'exécutions rapprochées | Faible | Diff `run_analytics.py` | Collision/lecture locale non autorisée des logs | `mkdtemp` privé, `mkstemp` fermé et nettoyé, suffixe uuid | **Corrigé** |
| S-04 | `scripts/profile_data.py` | `memory_limit` et `temp_dir` interpolés dans une requête DuckDB sans validation | Moyenne | Diff `profile_data.py` | Injection SQL locale via argument CLI | Validation/échappement ajouté | **Corrigé** |
| S-05 | `src/analytics/validate_outputs.py`, `src/ingestion/hdfs_utils.py` | Exception d'origine masquée par les helpers (stderr non remonté, nettoyage écrasant l'erreur, durée/distance/vitesse non finies acceptées) | Faible | Diff + tests de régression | Diagnostic trompeur, validation trop permissive | Fusion stderr + propagation, levée `ValidationError` sur non-fini, test dédié | **Corrigé** |
| S-06 | `docker/hadoop/Dockerfile` | Clé SSH statique sans passphrase, autorisation `authorized_keys`, `NOPASSWD:ALL`, `StrictHostKeyChecking no` ; port 22 **non publié** (réseau Docker interne, stack dev uniquement) | Faible (contexte dev/local) | Dockerfile l.10-17 ; compose sans mapping 22 | Compromission d'un conteneur = accès SSH/sudo interne | Accepté en l'état pour le développement local (D-15) ; recommandation : documenter explicitement l'interdit d'exposition externe ou durcir en Mission 011 | **Accepté (limite documentée)** |
| S-07 | MongoDB, Redis, UIs Hadoop/YARN | Pas d'authentification applicative ; ports publiés uniquement sur `127.0.0.1` | Faible (local) | `docker-compose*.yml` ports `127.0.0.1:*` ; D-15 | Accès local non authentifié | Accepté par D-15 (sécurité locale) ; auth à prévoir si exposition réseau ou déploiement non local | **Accepté (D-15)** |
| S-08 | Images et actions | Tags mutables (`apache/hadoop:3.5.0`, `mongodb:8.0`, `redis:8.8`, `actions/*@v4/v5`) | Faible | Dockerfiles, compose, CI | Dépendance à une image/action mise à jour silencieusement | Recommandation : épingler par digest en conteneurisation de prod ; non bloquant localement | **Ouvert (accepté local)** |
| S-09 | `run_analytics.py`, `ingest_hdfs.py`, `verify_hdfs.py`, `validate_outputs.py`, `publish_mongodb.py`, `prepare_production.py`, `prepare_batches.py` | `run_id`, `dataset_version` et chemins HDFS non validés contre `../` (entrées CLI ou manifestes) | Faible | Revue code ; diff `hdfs_utils.py` | Écriture HDFS hors préfixe si entrée malveillante | `validate_run_id`, `validate_dataset_version`, `validate_hdfs_path` appliqués avant tout usage (liste blanche, refus de `..`, chemins relatifs, `/./`, `//`, espaces, métacaractères) ; 39 tests `test_hdfs_utils.py` | **Corrigé (Mission 010)** |
| S-10 | Images `docker/hadoop-multinode/` et `docker/hadoop/` | `curl`/`jq` utilisés par les healthchecks non installés explicitement dans l'image (dépendance de l'image de base) | Faible | Revue Dockerfile/healthchecks | Healthcheck cassé si l'image de base change | `curl` et `jq` rendus explicites dans les deux Dockerfiles (addendum H.3) ; image runtime non reconstruite | **Corrigé (addendum H.3, image à reconstruire)** |
| S-11 | Chaîne de dépendances Python/Java | Aucun scan CVE (pip-audit/Trivy) réalisé lors de l'audit initial ; versions épinglées dans `pyproject.toml` et poms | Information | Absence d'outils sur l'hôte | Vulnérabilité transitive inconnue | Scans réalisés (addendum H.3) : Python 0 vuln (upgrades pyarrow 23.0.1, pymongo 4.18.3, pytest 9.0.3) ; poms/jars 0 HIGH/CRITICAL/MEDIUM après upgrades snappy-java 1.1.10.9/aircompressor 0.27 ; secrets 0 ; misconfig LOW. Limite assumée : `snappy-java 1.1.10.4` dans l'image Hadoop runtime non reconstruite ; scan à ajouter en CI | **Corrigé code/jars (limite runtime documentée)** |
| S-12 | `poc/wordcount/WordCount.java` | Accumulation en `int` (débordement possible sur très gros comptages) | Faible | Revue code PoC | Comportement incorrect hors PoC | Accumulation passée en `long` et testée au-delà d'`Integer.MAX_VALUE` (`WordCountTest`, addendum H.2) | **Corrigé (addendum H.2)** |
| S-13 | Documentation de sécurité | Le PDF `docs/cahier-des-charges.pdf` (v1.5) était antérieur au Markdown v1.7 | Faible | Comparaison versions | Information obsolète dans le PDF | PDF régénéré depuis le Markdown v1.8 (addendum H.4 ; 27 pages A4, vérifié `pdfinfo`/`pdftotext`) | **Corrigé (addendum H.4)** |
| S-14 | `docker/hadoop/entrypoint.sh` | Trap SIGTERM/SIGINT installé après `sshd`/`start-dfs`/`start-yarn` (fenêtre sans gestion de signal au démarrage) ; `cleanup` sans `trap - TERM INT` (double invocation possible) | Faible | Revue code ; diff entrypoints | Arrêt non propre si signal pendant le démarrage ou signaux répétés | Trap installé en tête, `trap - TERM INT` dans `cleanup` et `wait` de l'enfant ; même garde dans l'entrypoint Lab B ; `bash -n` OK ; images non reconstruites (les conteneurs en cours utilisent l'image existante) | **Corrigé (Mission 010)** |

Aucune vulnérabilité critique ou élevée non traitée n'a été identifiée dans le périmètre local actuel. Les risques résiduels sont concentrés sur le développement local (D-15) et l'absence d'outils de scan automatique.

---

## D. Dépendances, infrastructure et CI

### D.1 Python

- `pyproject.toml` : ajout de **`numpy==2.5.5`**, utilisé par `src/quality/policy.py`, `src/quality/prepare_production.py` et `src/analytics/validate_outputs.py`, mais absent des dépendances déclarées — incohérence corrigée. Versions conservées sans saut majeur : `pyarrow==17.0.0`, `pymongo==4.10.1`, `redis==5.2.1`, dev `pytest==8.3.4`.
- `duckdb==2.0.1` (utilisé par `scripts/profile_data.py` uniquement, version mesurée le 2026-12-22) est déclaré dans l'extra optionnel **`profile`** de `pyproject.toml` (hors dépendances runtime et CI) ; commande documentée : `pip install -e ".[profile]"` ou `uv run --extra profile python scripts/profile_data.py ...`.
- `redis==5.2.1` est déclaré pour le cache applicatif planifié (D-10, Mission 011) ; aucun code Python ne l'importe aujourd'hui (non utilisé tant que l'API n'existe pas, conservé car décidé).
- Aucune mise à jour majeure de dépendance effectuée.

### D.2 Java / Maven

- `jobs/analytics-mapreduce/pom.xml` et `poc/parquet-hadoop/pom.xml` : `parquet-hadoop 1.15.2`, Hadoop 3.5.0, JDK 17 ; `poc/wordcount` séparé. Aucun changement de version.
- Suppression des constructeurs inutilisés de `HourZoneKey`/`DayOdKey` ; compilation `javac` vérifiée dans le conteneur maître (12 classes produites). Les jars `target/` (ignorés par Git) n'ont pas été reconstruits par Maven sur l'hôte (Maven/JDK absents de l'hôte) ; aucun changement de comportement.
- CI : ajout d'un job `java` (JDK 17 Temurin, cache Maven) qui construit les trois modules (`mvn -B -q package -DskipTests`), aligné sur les constructions Mission 002/004/009.

### D.3 Docker / infrastructure

- `docker compose -f docker-compose.dev.yml config --quiet` et `docker compose -f docker-compose.lab-multinode.yml config --quiet` : rc=0.
- Images inchangées (`nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `redis:8.8`, `nyc-mobility-hadoop-lab:3.5.0`) ; aucun volume, aucune donnée HDFS/MongoDB touchée.
- Lab B permanent laissé healthy : `nyc-mobility-lab-master`, `worker1`, `worker2` healthy, `nyc-mobility-mongodb` healthy ; `nyc-mobility-hadoop` et `nyc-mobility-redis` restent arrêtés (`Exited (0)`).
- CI réécrite : `compileall`, `pytest`, `bash -n` sur `docker/hadoop/entrypoint.sh` et `docker/hadoop-multinode/entrypoint.sh`, vérification des liens README, validation des deux compose, job Maven. **Non exécutée sur GitHub Actions après réécriture** (pas de push) — validation locale uniquement ; syntaxe YAML du workflow vérifiée localement.

### D.4 Configuration centralisée

- **Centralisé** dans `src/ingestion/contracts.py` (module de contrats existant, aucune nouvelle abstraction) : `DATASET_VERSION = "yellow_2025_v001"` (3 copies avant → 1), `DEFAULT_HDFS_ROOT = "/data/nyc_mobility"` (6 copies avant → 1), `TIMEZONE = "America/New_York"` (3 copies Python avant → 1). Tous les modules (`ingest_hdfs`, `verify_hdfs`, `hdfs_layout`, `prepare_production`, `policy`, `validate_outputs`, `run_analytics`, `publish_mongodb`) importent désormais la source unique ; aucun changement de valeur ni de comportement.
- **Volontairement local** (pas centralisé, pas de besoin partagé) : seuils de qualité dans `QualityPolicy` (`policy.py`) et consignés dans le manifeste ; noms de collections/layers vérifiés cohérents entre validation et publication ; ressources Hadoop dans `docker/hadoop*/conf` et les compose ; paramètres de logs par conteneur ; le fuseau côté Java reste dans `JsonUtil.TIMEZONE` (langage distinct, valeur contractuelle identique `America/New_York`).
- **Secrets** : aucun secret dans le dépôt ; `.env`/`.env.*` ignorés (`.gitignore`), les défauts locaux sont loopback uniquement (`127.0.0.1`) et `MONGO_URI`/`NYC_WEBHDFS_URL`/`NYC_HDFS_CONTAINER` passent par l'environnement.

---

## E. Documentation

### E.0 Points d'entrée par besoin (structure demandée)

Le lecteur trouve chaque volet sans parcourir les rapports chronologiques :

| Besoin | Point d'entrée principal | Compléments |
|---|---|---|
| 1. Vision, objectifs, fonctionnalités, stack, démarrage | [`README.md`](../../README.md) | `docs/01`, `docs/cahier-des-charges.md` |
| 2. Architecture | [`docs/05-architecture.md`](../05-architecture.md) | `docs/14` (pipeline A–F), `docs/02` |
| 3. ADR et justifications | [`docs/adr/README.md`](../adr/README.md) | `docs/10-open-decisions-and-risks.md` |
| 4. Data contracts | [`docs/04-data-plan-and-contracts.md`](../04-data-plan-and-contracts.md), [`docs/06`](../06-data-schemas-and-api.md) | `specs/001-core-analytics/contracts/`, `specs/.../data-model.md` |
| 5. Pipeline et exécution | [`docs/14`](../14-analytical-pipeline-architecture.md) | `src/*/README.md`, `specs/.../quickstart.md` |
| 6. Infrastructure | [`docs/12-docker-environment.md`](../12-docker-environment.md) | `docs/15` (Lab B), compose Docker |
| 7. Testing | [`docs/09-testing-and-validation-criteria.md`](../09-testing-and-validation-criteria.md) | `tests/README.md`, `reports/evidence/` |
| 8. Operations | README (démarrage/commandes), `docs/12` §3.5–3.6 (exploitation, sauvegarde), `docs/15` (reprise Lab B) | `src/*/README.md`, `docs/reviews/mission009-production-pipeline-report.md` |
| 9. Reports | [`docs/reviews/README.md`](README.md), [`reports/README.md`](../../reports/README.md) | `reports/evidence/*`, `reports/data-profile-*.md` |

Ces 9 points d'entrée sont également récapitulés dans `docs/README.md` (§1, tableau « Points d'entrée par besoin »).

### E.1 Index et points d'entrée

- `docs/README.md` réécrit : carte du projet, **index académique par volet de futur rapport**, règles de lecture, journal des révisions.
- `docs/reviews/README.md` créé : index des 17 rapports historiques + Mission 010 ; chaque rapport antérieur porte une **bannière « Rapport daté — historique »** sans suppression de contenu ni de preuves.
- `tests/README.md` réécrit (80 tests, comptes par fichier vérifiés par collecte).
- `reports/README.md` complété (section Mission 010).
- `README.md` mis à jour (statuts Mission 010, clôture D-03/D-13/T008, 80 tests, CI réel, dépendances, limites).

### E.2 Alignement documentaire

- Patchés pour retirer toute condition académique externe et aligner l'état Mission 009/010 : `docs/01-project-charter.md`, `03-data-feasibility-report.md`, `04-data-plan-and-contracts.md`, `05-architecture.md`, `07-implementation-plan.md`, `08-roadmap.md`, `09-testing-and-validation-criteria.md`, `12-docker-environment.md`, `13-processing-and-parquet-analysis.md`, `14-analytical-pipeline-architecture.md`, `15-lab-b-reference-and-experimentation.md`, `docs/cahier-des-charges.md` (v1.7), `diagrams/README.md`, ADR-003/004/005/006/009 + `docs/adr/README.md`, specs `001-core-analytics/**`.
- Vérification `grep` final : les seules occurrences restantes de « professeur » sont factuelles et légitimes (exigence Redis de démonstration, D-10) ; « T008 » n'apparaît que comme **close** ; plus aucune « condition académique D-03 » active ; mentions historiques conservées dans les journaux datés et rapports historiques bannerisés.
- `diagrams/README.md` : clarifié — les SVG sont des **exports de conception datés (2026-12-15 à 2026-12-25), non régénérés** en Mission 010 ; la documentation Markdown fait foi. Aucun SVG modifié.
- Alignement de clôture : `docs/README.md` (tableau « Points d'entrée par besoin » couvrant les 9 volets demandés : README, architecture, ADR, data contracts, pipeline, infrastructure, testing, operations, reports), `data/README.md` (seuils D-05/D-06/D-14 décidés/implémentés, statut du lookup non suivi), `src/README.md` (état réel des modules, modules non implémentés, constantes centralisées), `src/ingestion/README.md`, `docs/01-project-charter.md` §11 (responsabilités : le professeur ne valide pas les décisions techniques), `docs/04` §11 (rappel de mise en œuvre T026–T028), `docs/14` §4.E.3 (comportement versionné réellement implémenté dans `publish_mongodb.py` : refus d'un autre `run_id` sur version publiée sauf option, réexécution idempotente du même `run_id`) ; comptes de tests portés à 80 dans les documents actifs.
- **Limites** : le PDF `docs/cahier-des-charges.pdf` reste en v1.5 (outils de génération absents de l'hôte) ; les diagrammes ne reflètent pas encore l'exécution Mission 009 ; le rapport final académique n'est pas rédigé (hors périmètre), l'index est prêt.

---

## F. Validation

Commandes exécutées après corrections (hôte, dépôt local) :

| Vérification | Commande | Résultat |
|---|---|---|
| Syntaxe Python | `.venv/bin/python -m compileall -q scripts src poc` | rc=0 |
| Tests unitaires | `.venv/bin/python -m pytest -q` | **80 passed** (11,3 s puis 31,9 s selon charge hôte) ; `--collect-only` : 80 tests (comptes par fichier dans `tests/README.md`) |
| Syntaxe shell | `bash -n docker/hadoop/entrypoint.sh` et `bash -n docker/hadoop-multinode/entrypoint.sh` | rc=0 (après correction S-14 ; images non reconstruites) |
| Compose dev | `docker compose -f docker-compose.dev.yml config --quiet` | rc=0 |
| Compose Lab B | `docker compose -f docker-compose.lab-multinode.yml config --quiet` | rc=0 |
| Liens README | `.venv/bin/python .github/scripts/check_readme_links.py` | `All local README links point to existing paths.` |
| Points d'entrée Python | `PYTHONPATH=. .venv/bin/python -m <module> --help` pour `src.ingestion.{ingest_hdfs,verify_hdfs}`, `src.quality.{prepare_production,prepare_batches,hdfs_layout}`, `src.analytics.{run_analytics,validate_outputs,publish_mongodb}` | **8/8 OK** (modules avec CLI) |
| Workflow CI | `.github/workflows/ci.yml` parsé en YAML (`yaml.safe_load` Python et Ruby) | OK ; non exécuté sur GitHub Actions (pas de push) |
| `scripts/profile_data.py --help` | `.venv/bin/python scripts/profile_data.py --help` | Échoue sur `ModuleNotFoundError: duckdb` (dépendance hors runtime ; installer l'extra `profile` : `pip install -e ".[profile]"` ou `uv run --extra profile`) |
| Compilation Java | copie de `jobs/analytics-mapreduce/src/main/java` dans le conteneur maître, `javac -proc:none -cp "$(hadoop classpath):/tmp/nyc-mobility-parquet-poc.jar"` (re-vérifié le 2026-12-30) | **OK — 12 classes** (`AdditiveStats`, `DayOdKey`, `HourZoneKey`, `JobA`+3 internes, `JobB`+3 internes, `JsonUtil`) ; temporaires `/tmp/m010-*` supprimés |
| Diff | `git diff --check` | rc=0 (un espace de fin corrigé dans `specs/001-core-analytics/data-model.md`) |
| État infra | `docker ps` | master + 2 workers healthy, MongoDB healthy ; Hadoop/Redis dev arrêtés |
| Non-régression données | Aucun rerun des 48,7 M lignes, aucune écriture HDFS/MongoDB, volumes et identité NameNode intacts | Conforme au cadrage |

Non exécutés (et non revendiqués) : GitHub Actions après réécriture (pas de push), build Maven complet sur l'hôte (absent), rerun pipeline, scan CVE, tests d'intégration HDFS/JUnit.

---

## G. État final

### G.1 Prêt pour la Mission 011 (API FastAPI / dashboard / cache / prévision)

- **Socle de données stable et versionné** : MongoDB `nyc_mobility` contient les agrégats validés (`demand`, `performance`, `od_flows`, `zones`, `pipeline_runs`) avec index et `explain` IXSCAN documentés ; contrats `docs/contracts` / `specs/001-core-analytics/contracts/` alignés.
- **Code Python testé** (80 tests) avec garde-fous de sécurité/robustesse sur les scripts de production ; **les modules Java compilent** et la CI couvre désormais le build Maven.
- **Documentation prête à l'emploi** : `docs/README.md` (index académique), `docs/10-open-decisions-and-risks.md` (D-01..D-16 closes), specs/ADR/contrats cohérents, rapports historiques clairement identifiés, preuves Mission 009 indexées.
- **Contraintes de squelette à respecter pour l'API** : cache-aside Redis TTL 300 s avec clé `dataset_version`/`run_id` et fallback MongoDB (D-10), `explain("executionStats")` à rejouer sur les requêtes réelles (D-08), sécurité locale loopback (D-15), pas de modification des résultats métier.

### G.2 Restes ouverts

- API FastAPI, dashboard React/TypeScript/Recharts, cache Redis applicatif, prévision 24 h (D-11), règle de variation (D-12), collection `forecast_hourly_zone`.
- T029/T035/T040/T042/T043 partielles ; absence de tests d'intégration HDFS, de tests JUnit et de `tests/integration/` automatisés.
- Revalidation `explain` sur requêtes API réelles ; benchmark Redis avec l'API réelle.
- Points code non corrigés (documentés) : contrôle des clés dupliquées inter-partitions dans `validate_outputs.py`, parsing `hdfs_df_bytes`.
- Documentation : PDF v1.5 antérieur, SVG non régénérés, pas de diagrammes à jour Mission 009/010.
- Hygiène Git : `data/reference/taxi_zone_lookup.csv` non suivi (le `.gitignore` l'exclut explicitement via `!data/reference/taxi_zone_lookup.csv` mais il reste untracked à décider) ; aucun commit/push effectué.

### G.3 Risques

| Risque | Probabilité | Impact | Mitigation |
|---|---|---|---|
| Dérive doc ↔ preuves après Mission 011 | Moyenne | Moyen | Mettre à jour `docs/README.md`/`tests/README.md`/`reports/README.md` à chaque mission |
| Absence de scan CVE et de tests d'intégration automatisés | Moyenne | Moyen | Ajouter `pip-audit`/tests HDFS en CI (Mission 011) |
| Confusion sécurité locale vs déploiement | Faible | Élevé si exposition | Interdire toute publication de ports hors loopback ; auth avant exposition |
| Non-reproductibilité Archify/PDF | Certaine localement | Faible | Conserver les SVG/exports datés et le Markdown v1.7 comme source de vérité |
| Cluster Lab B mono-hôte | Certaine | Moyen (capacité) | Ne pas extrapoler les performances ; documenter la limite |

### G.4 Recommandations Mission 011

1. Démarrer l'API FastAPI en lecture seule sur `nyc_mobility` avec contrats existants, puis cache Redis (TTL 300 s, invalidation par `run_id`, fallback MongoDB) et benchmark réel.
2. Rejouer `explain("executionStats")` sur les requêtes API effectives et ajouter les tests d'intégration HDFS + JUnit Java.
3. Durcir la CI : scan CVE, épinglage par digest des images, exécution effective du workflow après push autorisé.
4. Traiter le point code restant (`validate_outputs.py` clés inter-partitions, parsing `hdfs_df_bytes`) et installer l'extra `profile` (`duckdb==2.0.1`) si le script de profilage doit être rejoué.
5. Régénérer les diagrammes et le PDF du cahier des charges dans un environnement outillé, puis ouvrir le dashboard React/TypeScript/Recharts et la prévision D-11.
6. Décider explicitement du suivi Git de `data/reference/` et commiter Mission 010 uniquement après autorisation.

---

## H. Addendum post-audit (2026-12-30, après push `0a9b122`)

Cette section remplace les statuts « restant à faire » de la section G pour les points traités après l'audit initial.

### H.1 Limites de code corrigées (avec tests de régression réels)

| Point G | Correction | Vérification |
|---|---|---|
| Clés dupliquées inter-partitions non détectées dans `src/analytics/validate_outputs.py` (`prev_key` réinitialisé par partition) | Fusion k-way triée des partitions Job A (heure, zone) et Job B (jour, origine, destination) : toute clé présente dans deux partitions ou deux fois dans la même partition lève `ValidationError` ; les partitions disjointes dont les plages se recouvrent restent acceptées | 3 nouveaux tests dans `tests/unit/test_analytics_validation.py` (`_write_two_partition_tree`, acceptation de partitions disjointes, rejet doublon Job A, rejet doublon OD) |
| `parse_hdfs_df_output` / `hdfs_df_bytes` ne comprenait pas le format réel Hadoop 3.5.0 (pas de colonne « Mounted on ») | Parseur tolérant au format réel (2 ou 3 colonnes finales) et à l'ordre des colonnes, ignorant les chiffres contenus dans le filesystem/point de montage, refusant les sorties malformées | 4 nouveaux tests dans `tests/unit/test_hdfs_utils.py` ; découverte par le test d'intégration réel `test_hdfs_df_bytes_reports_coherent_cluster_capacity` |

### H.2 Tests ajoutés et exécutés

- **Python** : **87 passed** (`.venv/bin/python -m pytest -q`) ; +4 `test_hdfs_utils.py`, +3 `test_analytics_validation.py`. Les 5 tests d'intégration restent ignorés par défaut sans `NYC_RUN_INTEGRATION=1`.
- **JUnit Java** (Maven installé/executé localement via `mise exec java@temurin-17 maven@3.9 -- mvn -B verify`) : **37 tests** — 35 dans `jobs/analytics-mapreduce` (`AdditiveStatsTest` 3, `JobAComponentsTest` 11, `JobBComponentsTest` 6, `JsonUtilTest` 7, `WritableKeysTest` 8) et 2 dans `poc/wordcount` (`WordCountTest`). Mappers/combiners testés avec de vraies lignes Parquet `SimpleGroup` ; clés `WritableComparable` testées en aller-retour binaire et en ordre ; WordCount testé au-delà d'`Integer.MAX_VALUE` (accumulation `long`). Build `verify` vert et jars shaded reconstruits. **Maven est donc devenu nécessaire** pour compiler/tester et reconstruire les jars après modification du code Java.
- **Intégration HDFS** (`tests/integration/test_hdfs_lab_integration.py`, opt-in, Lab B réel `nyc-mobility-lab-master` + WebHDFS `127.0.0.1:19870`) : **5 passed** (~4 min) dans `/tmp/nyc-mobility-it-<uuid>` nettoyé : layout idempotent, roundtrip `docker cp`/`hdfs dfs -put`/WebHDFS/`-get` avec SHA-256 identique, refus d'écrasement, cohérence absent/status/list/delete, `hdfs dfs -df` réel cohérent. Le test a réellement échoué d'abord sur une différence de format du cluster, puis le parseur a été corrigé et le test est passé.

### H.3 Scans CVE, sécurité et dépendances

- **Python** : `uv pip compile pyproject.toml --extra dev --all-extras` puis `pip-audit` dans un venv Python 3.12 → **0 vulnérabilité** après upgrade `pyarrow 17.0.0 → 23.0.1`, `pymongo 4.10.1 → 4.18.3`, `pytest 8.3.4 → 9.0.3` (tests et compilation verts).
- **Java** : Trivy sur poms puis jars shaded → vulnérabilités `aircompressor 2.0.2` et `snappy-java 1.1.10.7` corrigées par exclusion/upgrade (`snappy-java 1.1.10.9`, `aircompressor 0.27` en scope test/PoC selon module) dans `jobs/analytics-mapreduce/pom.xml` et `poc/parquet-hadoop/pom.xml` ; build `verify` et tests verts, jars reconstruits, scan jars → **0 vulnérabilité HIGH/CRITICAL/MEDIUM**. Limite assumée : l'image `nyc-mobility-hadoop:3.5.0` embarque toujours `snappy-java 1.1.10.4` (CVE runtime non corrigée, snapshot TLC non auditable en détail, image non reconstruite) ; action dédiée si image reconstruite.
- **Trivy config / secrets** : secrets → 0 ; misconfigurations → LOW uniquement (Dockerfiles/Compose, contexte local documenté) ; `curl` et `jq` rendus explicites dans `docker/hadoop/Dockerfile` et `docker/hadoop-multinode/Dockerfile` (S-10 corrigé documentairement, image runtime non reconstruite).
- **S-11** passe de « ouvert non vérifié » à **corrigé pour le code Python et les dépendances/jars Java**, avec la limite runtime ci-dessus.

### H.4 Diagrammes et PDF

- `diagrams/sources/{architecture,dataflow,mongodb-collections,cache-aside-sequence}.candidate.json` mis à jour (pipeline A–D exécuté, Job A/B Java natif Parquet, MongoDB publié, API/cache/prévision « à implémenter », `forecast_hourly_zone` différée, WordCount pilote) puis **régénérés avec Archify 3.3.5 et Chromium headless** : validate/deliver/check/browser-check **PASS** pour les 4 ; SVG lumière réexportés. `mongodb-collections` en qualité `standard`, les trois autres en `showcase`.
- `diagrams/hadoop-processing.svg` et `diagrams/docker-deployment.svg` réécrits directement (Java natif Parquet, validation/publication, Lab B permanent 1 master + 2 workers healthy, services futurs marqués) ; XML validé.
- **Aucune revue visuelle perceptuelle** n'est revendiquée : seuls les gates automatisés et la cohérence textuelle SVG/JSON ont été vérifiés.
- `docs/cahier-des-charges.md` passe en **v1.8** et `docs/cahier-des-charges.pdf` est **régénéré** depuis cette version (Chromium headless `--print-to-pdf`, 27 pages A4, 1,2 Mo, titre « Cahier des charges v1.8 » vérifié par `pdfinfo`/`pdftotext`, aucune formulation obsolète « Redis optionnel / non indispensable / 3 mappers »).

### H.5 Statuts résiduels après addendum

- **Corrigés** : limites code, T029/T035 (tests de données/transformation et JUnit dédiés), tests d'intégration HDFS, S-10 documentaire, S-11 code/dépendances, diagrammes, PDF, documentation.
- **Encore ouverts** : tests d'intégration MongoDB/Redis/API automatisés, tests d'orchestration YARN/WebHDFS, tests de contrat C complets, API/dashboard/cache applicatif/prévision, benchmark Redis réel, revalidation `explain` sur requêtes API réelles, image Hadoop runtime (snappy-java 1.1.10.4) et tags par digest (S-08), revue visuelle humaine des SVG, hygiène Git de `data/reference/taxi_zone_lookup.csv`.
- **CI** : le run `0a9b122` déjà poussé était `success` ; les compléments post-audit ont été validés localement (pytest, Maven `verify`, intégration HDFS, scans, XML/SVG, PDF) et ne seront couverts par GitHub Actions qu'après commit/push (le workflow exécute déjà pytest + Maven `verify`, mais pas l'intégration HDFS opt-in).

---

## Annexes

- **Fichiers modifiés** : `.github/workflows/ci.yml`, `.gitignore`, `README.md`, `diagrams/README.md`, `docs/**` (charte, faisabilité, plan de données, architecture, plan, roadmap, critères de validation, décisions/risques, environnement Docker, analyse Parquet, architecture pipeline, Lab B, cahier des charges v1.7, ADR 003/004/005/006/009 + index, `docs/README.md`, `docs/reviews/*` bannerisés), `specs/001-core-analytics/**`, `src/{ingestion,quality,analytics}/**`, `poc/parquet-hadoop/**`, `scripts/profile_data.py`, `jobs/analytics-mapreduce/.../{HourZoneKey,DayOdKey}.java`, `tests/unit/**`, `pyproject.toml`, `reports/README.md`, `tests/README.md`.
- **Créés** : `docs/reviews/README.md`, `docs/reviews/mission010-global-audit-report.md`, `tests/unit/test_hdfs_utils.py`.
- **Complétés en clôture** : `data/README.md`, `src/README.md`, `src/ingestion/README.md`, `src/ingestion/hdfs_utils.py`, `src/ingestion/{ingest_hdfs,verify_hdfs}.py`, `src/quality/{prepare_production,prepare_batches,partition}.py`, `src/analytics/{run_analytics,validate_outputs,publish_mongodb}.py`, `scripts/README.md`, `docs/01-project-charter.md`, `docs/04-data-plan-and-contracts.md`, `docs/14-analytical-pipeline-architecture.md`, `specs/001-core-analytics/quickstart.md`, `tests/README.md`.
- **Non suivis / ignorés** : `data/reference/taxi_zone_lookup.csv` (untracked), `.venv/`, `data/raw/`, `target/`, `.archify/`, `.freebuff/`, `.opencode/`, `.specify/`, `.github/modernize/`, `.vscode/`, caches.
- **Preuves Mission 009 inchangées** : `reports/evidence/mission009_*`.
