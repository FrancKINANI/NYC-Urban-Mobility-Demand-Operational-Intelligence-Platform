# NYC Urban Mobility Intelligence

**Plateforme Big Data de mesure, d'analyse et de prévision de la demande observée de taxis à New York**

[![Statut](https://img.shields.io/badge/status-en%20développement-orange)](#etat-du-projet)
[![Périmètre](https://img.shields.io/badge/data-2025-blue)](#perimetre-des-donnees)
[![Stack Docker](https://img.shields.io/badge/docker-validé-success)](#demarrage-rapide)
[![CI](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform/actions/workflows/ci.yml)
[![Hadoop](https://img.shields.io/badge/Hadoop-3.5.0-yellow)](docs/12-docker-environment.md)

---

## Présentation

**NYC Urban Mobility Intelligence** transforme les données publiques Yellow Taxi de la NYC Taxi & Limousine Commission en indicateurs opérationnels exploitables par zone et par période.

Le projet couvre :

- l'ingestion et le profilage des courses Yellow Taxi ;
- l'analyse de la demande enregistrée, des performances de trajet et des flux origine-destination ;
- le stockage des données distribuées dans HDFS ;
- les traitements Hadoop MapReduce Java natif lisant directement Parquet (D-03/D-13) ;
- la publication d'agrégats dans MongoDB ;
- l'accélération des lectures via Redis ;
- la préparation de modèles de prévision horaires par zone ;
- l'exposition des indicateurs via une API FastAPI et un dashboard React/TypeScript.

> **Point essentiel :** le projet mesure la **demande observée**, c'est-à-dire les courses enregistrées. Il ne mesure pas la demande non satisfaite ni la position des taxis disponibles. Les résultats doivent donc être interprétés comme une aide à la décision, et non comme une optimisation automatique de flotte.

---

## Objectifs

| Objectif | Indicateur |
|---|---|
| Mesurer la demande | Courses enregistrées par zone, heure et jour |
| Caractériser les trajets | Distance, durée, vitesse, montant et pourboire |
| Analyser les déplacements | Flux origine-destination |
| Prévoir la demande | Volume horaire futur pour chaque zone |
| Accélérer l'exploitation | Cache Redis devant des agrégats MongoDB |
| Garantir la traçabilité | Couches brut, harmonisé, valide, rejeté, feature et agrégat |

---

## Architecture cible

```mermaid
flowchart LR
    TLC["NYC TLC\nFichiers Yellow Taxi"] --> RAW["Stockage brut\nHDFS"]
    RAW --> QUALITY["Contrôle qualité\n& harmonisation"]
    QUALITY --> VALID["Données valides\n& rejets"]
    VALID --> MR["Hadoop\nMapReduce Java natif Parquet"]
    MR --> AGG["Agrégats analytiques"]
    AGG --> MONGO[(MongoDB)]
    MONGO --> API["API analytique"]
    REDIS[(Redis Cache)] --> API
    API --> DASH["Dashboard\n& indicateurs"]

    MR -. "Benchmarks & tests" .-> REPORTS["Rapports & preuves"]
```

| Composant | Rôle | Statut |
|---|---|---|
| HDFS / YARN | Stockage distribué et exécution Hadoop | Stack Docker opérationnelle ; **12 fichiers 2025 + lookup ingérés et vérifiés dans HDFS (Mission 004)** ; **Lab B permanent** ; couches staging/clean/quarantine et agrégats 2025 produits (Mission 009) |
| Hadoop MapReduce Java natif | Agrégats Demande+Performance et OD, réconciliation | **Jobs A/B implémentés, compilés et exécutés sur les 48 720 153 lignes valides (Mission 009)** : 1 430 167 clés heure×zone, 4 349 888 clés OD, `sum=48 720 153` réconcilié ; lecture Parquet native (D-13) ; D-03/D-13 closes définitivement (Mission 010) |
| MongoDB | Source analytique documentaire des agrégats | Conteneur validé ; **publication versionnée/idempotente (Mission 009)** : base `nyc_mobility` (1 430 167 demand, 1 430 167 performance, 4 349 888 od_flows, 265 zones, **6 288 `forecast_hourly_zone` publiés en Mission 014**) ; index D-08 créés ; 8 `explain("executionStats")` en `IXSCAN` (Mission 009) ; **revalidation sur 9 requêtes API réelles (Mission 011)** et 3 requêtes forecast (Mission 014) |
| Redis | Cache-aside obligatoire de démonstration | Conteneur validé, cache volatile ; **cache-aside implémenté, testé et benchmarké (Mission 012)** : TTL 300 s, clés versionnées, fallback MongoDB, `meta.cached` dynamique, `/health` `redis: ok|unavailable` |
| Python / DuckDB | Profilage, qualité, conversion et préparation | Profilage DuckDB reproductible ; **préparation B de production implémentée et exécutée (Mission 009)** : règles D-05/D-06/D-14 par lots (`src/quality/policy.py`, `prepare_production.py`), staging/clean/quarantine HDFS, 48 722 602 lus / 48 720 153 valides / 2 449 rejetés / 13 710 295 flaggés, manifeste et réconciliation |
| API | Lecture des agrégats et filtres métier | **D-09 : FastAPI — lecture seule implémentée et testée (Missions 011–014)** : 8 endpoints GET (`/health`, `meta/runs`, `zones`, `overview`, `demand`, `performance`, `od-flows`, `forecast`), erreurs structurées 400/404/405/503, D-12, pagination bornée, cache Redis ; guide `src/api/README.md` |
| Dashboard | Visualisation des indicateurs | **D-09 : React/TypeScript + Recharts implémenté (Missions 013–014, renforcé Mission 014.1)** : 5 vues (Overview, Demand Intelligence, Operational Performance, OD Flows, Forecast) consommant l'API en lecture seule, états loading/empty/error/retry, D-12, pagination OD, responsive ; 45 tests frontend, build production, budgets bundle 6/6 PASS (entrée 15,00 kB), E2E déterministe 30/30 local + job CI `e2e` ; guides `frontend/README.md`, `docs/16-frontend-dashboard.md`, rapports `docs/reviews/mission013-dashboard-foundation-report.md`, `docs/reviews/mission014-forecasting-report.md`, `docs/reviews/mission014-1-final-report.md` |
| Prévision | Prévision horaire des pickups par zone à 24 h | **D-11 implémentée et vérifiée (Mission 014, renforcée Mission 014.1)** : séries T060, baselines t-24 h / t-168 h, modèle `seasonal_blend_v1` figé, évaluation chronologique sans fuite + **rolling-origin 32 origines** (blend MAE 8,121 vs B 9,799 et A 13,413 ; `leakage_checks.all_passed=true`), publication `forecast_hourly_zone` 6 288 docs rétrospectifs 2025, endpoint `/forecast` caché Redis, 5e vue Forecast avec mention 2025≠2026 ; rapports `docs/reviews/mission014-forecasting-report.md`, `docs/reviews/mission014-1-final-report.md` |

Une vue détaillée est disponible dans [docs/05-architecture.md](docs/05-architecture.md) et les diagrammes SVG dans [diagrams/](diagrams/README.md).

---

## Périmètre des données

Le périmètre actif est limité aux **12 fichiers Yellow Taxi de l'année 2025**.

| Mesure | Valeur |
|---|---|
| Année active | 2025 |
| Fichiers mensuels | 12 |
| Lignes | 48 722 602 |
| Taille compressée | 829 973 299 octets (~829 Mo) |
| Taille non compressée | 1 292 228 587 octets (~1,29 Go) |
| Schéma | Variante C, 20 colonnes |
| Colonne spécifique | `cbd_congestion_fee` |

Les données 2022 à 2024 sont différées. Les mesures historiques de ces années restent disponibles comme référence, mais elles ne font pas partie du périmètre actif.

Les sources sont les données officielles [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

---

## État du projet

### Livrables vérifiés

- Profilage complet des données 2025, sans échantillonnage ;
- Stack Docker de développement démarrée, auditée et validée ;
- **Ingestion HDFS 2025 validée (Mission 004)** : 12 fichiers Parquet + Taxi Zone Lookup, 48 722 602 lignes, 829 973 299 octets, SHA-256 source = HDFS, manifeste d'ingestion, idempotence et refus d'écrasement vérifiés ;
- **Job pilote WordCount Java (T019a)** compilé et exécuté sur YARN/HDFS (`SUCCEEDED`, sortie conforme) ;
- **Socle de préparation/qualité par lots B (Mission 005)** : harmonisation variante C → `canonical_v1` (20 champs + 5 de provenance = 25 colonnes), profilage par lots, lecture/écriture bornée, mécanique de partition/réconciliation, CLI d'échantillon borné, 5 répertoires HDFS dérivés créés et vides, fixtures ; échantillon HDFS borné 100 000 lignes (2 lots, `raw == staged`, pic RSS 144,07 MiB) ; complété en Mission 009 par les règles de production ;
- **Lab B permanent double profil HDFS (Mission 008-B, 2026-12-29)** : cluster multi-conteneurs 1 master + 2 workers (10 volumes `lab_*`, volumes et identité NameNode conservés), **profil A métier par défaut 128 MiB + RF=2** et **profil B expérimental 1 MiB par surcharge explicite par fichier + RF=2** ; validations réelles HDFS/YARN (2 DataNodes LIVE, 2 NodeManagers RUNNING, `fsck` HEALTHY), WordCount Java réussi sur les deux profils, redémarrage contrôlé sans suppression de volumes (SHA-256 et `VERSION` identiques, 27 fichiers/32 blocs, aucun OOM). Référence `docs/15-lab-b-reference-and-experimentation.md`, rapport `docs/reviews/mission008b-lab-b-permanent-dual-profile-report.md`, preuves `reports/evidence/mission008b-lab-b-validation.txt` ; limites : hôte physique unique, RF=2 logique, pas de HA ni de tolérance aux pannes physique ; 12 fichiers/15 blocs historiques 1 MiB conservés tels quels ;
- **Pipeline de production Yellow Taxi 2025 (Mission 009, 2026-12-29)** : préparation B de production par lots (staging 48 722 602 lignes, clean 48 720 153 valides, quarantine 2 449 rejetés, 13 710 295 lignes valides flaggées ; 813,1 s ; pic RSS 247,6 MiB) ; Job A Demande+Performance (`application_1798566101940_0001`, 496,0 s, 1 430 167 clés) et Job B OD (`application_1798566101940_0002`, 342,4 s, 4 349 888 clés) Java MapReduce natif Parquet réconciliés (`sum=48 720 153`), validation en flux + contrôle indépendant Python/PyArrow sur 2025-01 ; première publication MongoDB validée/idempotente dans `nyc_mobility` ; rapport `docs/reviews/mission009-production-pipeline-report.md`, preuves `reports/evidence/mission009_*` ; **87 tests unitaires Python** (`87 passed`), **37 tests JUnit Java** (`35` analytics, `2` WordCount) et **5 tests d'intégration HDFS** exécutés contre le Lab B après audit Mission 010 (compléments post-audit du 2026-12-30 : détection des doublons inter-partitions, parsing `hdfs dfs -df` robuste, scans CVE, upgrades de dépendances, diagrammes/PDF régénérés) ;
- **Décisions D-01 à D-16 closes définitivement (Mission 010, 2026-12-30)** : clôture technique sans validation externe (D-03/D-13, T008 close), registre `docs/10-open-decisions-and-risks.md`, ADR, specs et contrats alignés ;
- Étude comparative et PoC de lecture Parquet sur YARN/Hadoop 3.5.0 (fixture 120 lignes + échantillon réel limité 100 000 lignes ; conversion Option B mesurée localement) ;
- HDFS, YARN, MongoDB et Redis fonctionnels ;
- Healthchecks et persistance HDFS/MongoDB vérifiés ;
- Architecture documentaire, spécifications, contrats et ADR ;
- Diagrammes d'architecture, de flux, MongoDB, Redis et Docker ;
- Cahier des charges Markdown et PDF ;
- **Mission 014.2 — réconciliation des preuves (2027-01-01)** : R-015 décomposée en **R-015a MongoDB `CLOSED`** (restauration vérifiée en 014.1) et **R-015b HDFS `OPEN`** (restauration de volumes HDFS non démontrée) ; **R-021 remise `OPEN`** après reproduction exacte du split TEST décembre (744 h, masque commun n=97 160 : blend MAE 12,498587 vs naïve t-24 12,185056 ; les fenêtres rolling-origin décembre ne couvraient que 2 jours) ; **R-022 `ACCEPTED`** (sémantique des heures absentes contractuelle : absence ≠ zéro, `connectNulls=false`, prédictions séparées, couverture affichée ; incertitude structurelle conservée) ; documentation Docker réconciliée (dashboard/prévision implémentés, API image non fournie vs application lancée hors Docker, 6 collections avec `forecast_hourly_zone`) ; registre 37 réserves courantes → **20 `CLOSED` / 10 `ACCEPTED` / 5 `DEFERRED` / 2 `OPEN`** ; verdict **GO WITH RESERVATIONS** ; preuves `reports/evidence/mission014-2/`, rapport `docs/reviews/mission014-2-final-report.md` ;
- **Mission 014.1 — clôture des réserves techniques (2026-12-31) et durcissement des images Hadoop (2027-01-01)** : rolling-origin 32 origines à modèle figé, 6 scénarios de fiabilité dont restauration MongoDB vérifiée (`dbHash` identique), benchmark concurrent 2 100 requêtes, E2E déterministe 30/30 + job CI `e2e`, bundle 6/6 budgets PASS + mesure de chargement, `pip-audit` CI, durcissement OS/jars des images Hadoop dev et Lab B (`apt-get -y upgrade`, 63 jars remplacés depuis Maven Central avec SHA-256 vérifié, WAR YARN reconstruit, composants optionnels non utilisés retirés ; scans Trivy avant/après : OS 0 HIGH, jars 0 CRITICAL, Python 0 finding ; R-013 `ACCEPTED` avec résiduels upstream documentés) ; registre R-001..R-036 statué (22 CLOSED / 9 ACCEPTED / 5 DEFERRED) ; run CI GitHub Actions `53087975299` vert le 2027-01-01 (4 jobs dont `e2e` : 22 intégrations opt-in + E2E 30/30, R-001 `CLOSED`, T076 cochée) ; preuves `reports/evidence/mission014-1/`, rapport `docs/reviews/mission014-1-final-report.md`, verdict **GO WITH RESERVATIONS** ;
- Rapports de faisabilité et preuves datées.

> **À venir — migration Kiri :** la démonstration actuelle reste locale sur `127.0.0.1` (D-15). La migration vers **Kiri** pour obtenir une URL publique de démonstration en classe est planifiée et documentée dans [`docs/17-migration-kiri-demonstration-publique.md`](docs/17-migration-kiri-demonstration-publique.md) ; elle n'est pas encore exécutée.

### Statut de l'implémentation

| Composant | Statut |
|---|---|
| Profilage 2025 | Implémenté |
| Stack Docker | Implémenté |
| Chargement HDFS des données 2025 | **Implémenté et vérifié (Mission 004, 2026-12-25)** : 12 fichiers + lookup, 48 722 602 lignes, 829 973 299 octets, manifeste `SUCCEEDED`, vérification indépendante 31/31 ; code `src/ingestion/`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md` |
| PoC lecture Parquet Java (Mission 002) | Validé sur YARN/Hadoop 3.5.0 (fixture 120 lignes + échantillon réel 100 000 lignes ; non analytique) |
| Architecture pipeline analytique (Mission 003) | Conçue et documentée (`docs/14`) ; **étapes A (Mission 004), B de production et C (Mission 009), E publication MongoDB (Mission 009), API FastAPI (Mission 011), cache Redis (Mission 012), dashboard 5 vues (Missions 013–014), prévision D-11 et publication `forecast_hourly_zone` (Mission 014)** réalisées ; **décisions D-01 à D-16 closes (Mission 008-A, 2026-12-29)** |
| Job pilote WordCount Java | **Implémenté, compilé et exécuté sur YARN/HDFS (T019a, 2026-12-25)** : `application_1798188482141_0008` `SUCCEEDED`, sortie conforme, code `poc/wordcount/` |
| Socle B préparation/qualité par lots | **Implémenté et testé (Mission 005, 2026-12-28)** : `src/quality/` (harmonisation variante C 25 colonnes, profilage par lots, lecture/écriture bornée, partition/réconciliation sur masques explicites, CLI borné, layout HDFS dérivé), échantillon HDFS borné 100 000 lignes ; règles de production ajoutées en Mission 009 ; rapport `docs/reviews/mission005-batch-quality-report.md` |
| Règles qualité de production, features, agrégation C Java native Parquet | **Implémentées et exécutées (Mission 009, 2026-12-29)** : `src/quality/policy.py`, `src/quality/prepare_production.py`, `jobs/analytics-mapreduce/` (Job A + Job B), réconciliation complète `sum=48 720 153`, validation indépendante ; D-03/D-13 closes définitivement (Mission 010) ; pas de conversion texte de production (D-13) |
| Lab B permanent Hadoop (Mission 008-B) | **Validé et laissé healthy (2026-12-29)** : 1 master + 2 workers, 2 DataNodes LIVE, 2 NodeManagers RUNNING, 10 volumes `lab_*` ; **profil A métier 128 MiB + RF=2 par défaut**, **profil B expérimental 1 MiB par surcharge explicite + RF=2** ; WordCount Java réussi, redémarrage/persistance vérifiés ; hôte physique unique (pas de tolérance aux pannes physique ni HA) ; référence `docs/15`, rapport `docs/reviews/mission008b-lab-b-permanent-dual-profile-report.md` |
| MongoDB | **Publication implémentée et exécutée (Missions 009 et 014)** : `src/analytics/publish_mongodb.py`, base `nyc_mobility`, collections demand/performance/od/zones/pipeline_runs + `forecast_hourly_zone` (6 288 docs, 3 index, publication idempotente/versionnée), upserts idempotents, index D-08 créés, comptages vérifiés ; `explain("executionStats")` revalidé sur 9 requêtes API réelles (Mission 011) et 3 requêtes forecast (Mission 014) |
| Redis | **Cache-aside implémenté, testé et benchmarké (Mission 012, 2026-12-31)** : `src/cache/` + orchestration `AnalyticsService`, TTL 300 s configurable, clés `dataset_version`+`run_id`+endpoint+paramètres normalisés, fallback MongoDB `cached=false`, entrée corrompue récupérée, métriques/logs, `/health` `redis: ok\|unavailable` ; preuve `reports/evidence/mission012-redis-benchmark.json` |
| API | **D-09 : FastAPI** ; **implémentée en lecture seule (Missions 011–014)** : 8 endpoints GET (`/health`, `meta/runs`, `zones`, `overview`, `demand`, `performance`, `od-flows`, `forecast`), cache Redis ; guide `src/api/README.md` |
| Dashboard | **D-09 : React/TypeScript + Recharts** ; **implémenté et validé contre l'API réelle (Missions 013–014, renforcé Mission 014.1)** : `frontend/` (Vite, TS strict, React Router, TanStack Query), 5 vues Overview / Demand / Performance / OD Flows / Forecast, client API centralisé (`VITE_API_BASE_URL`), états loading/empty/error/retry, D-12, dénominateurs performance, pagination OD bornée, responsive desktop/tablette/mobile ; 45 tests Vitest, lint 0 problème, build production OK, budgets bundle 6/6 PASS (`analyze-bundle.mjs`), mesure de chargement 5 routes, E2E Playwright **30/30** sur fixture déterministe isolée (`reports/evidence/mission014-1/e2e-local/`, 15 captures) + job CI `e2e` (run GitHub `53087975299` vert : 22 intégrations opt-in + E2E 30/30) |
| Prévision | **D-11 implémentée et vérifiée (Mission 014, renforcée Mission 014.1)** : horaire par zone à 24 h, baselines naïve (t-24 h) et saisonnière (t-168 h), modèle `seasonal_blend_v1` **figé**, évaluation chronologique sans fuite + **rolling-origin 32 origines** (masque commun n=97 252, blend MAE 8,121 vs B 9,799 et A 13,413, 4 segments, diagnostics faible volume), publication `forecast_hourly_zone` (6 288 docs rétrospectifs 2025), endpoint `/api/v1/analytics/forecast`, vue Forecast ; rapports `docs/reviews/mission014-forecasting-report.md`, `docs/reviews/mission014-1-final-report.md` |

> Ce README décrit uniquement les capacités vérifiées et les travaux explicitement planifiés. Les commandes ou composants non implémentés ne sont pas présentés comme opérationnels.

---

## Démarrage rapide

### Prérequis

- Docker avec Docker Compose
- Git
- Python 3.12 (`pyproject.toml`, `.python-version`) pour le pipeline Python, l'API et le profilage (dépendances épinglées : `fastapi==0.170.7`, `numpy==2.5.5`, `pydantic==2.14.4`, `pyarrow==23.0.1`, `pymongo==4.18.3`, `redis==5.2.1`, `uvicorn==0.58.0`, dev `httpx==0.29.0`, `pytest==9.0.3` ; extra profil `duckdb==2.0.1`)
- `uv` recommandé pour créer `.venv` et installer les dépendances épinglées (`uv pip install --python .venv/bin/python -e ".[dev]"`)
- JDK 17 + Maven 3.9 pour compiler les modules Java (`jobs/analytics-mapreduce`, `poc/parquet-hadoop`, `poc/wordcount`) et exécuter les tests JUnit + les jars shaded (`mvn -B verify`) — nécessaire pour reconstruire les jars après modification du code Java

### 1. Cloner le dépôt

```bash
git clone https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform.git
cd NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform
```

### 2. Démarrer l'infrastructure de développement

```bash
docker compose -f docker-compose.dev.yml up -d --build
docker compose -f docker-compose.dev.yml ps
```

Les services sont actuellement configurés sur les interfaces locales :

| Service | Accès |
|---|---|
| HDFS NameNode | http://127.0.0.1:9870 |
| YARN ResourceManager | http://127.0.0.1:8088 |
| MongoDB | `127.0.0.1:27017` |
| Redis | `127.0.0.1:6379` |

La stack est mono-nœud : elle convient au développement et à une démonstration locale, pas à une production distribuée tolérante aux pannes.

**Lab B permanent (double profil HDFS)** — environnement Hadoop multi-conteneurs de travail et de comparaison (distinct de la stack dev, volumes `lab_*` à ne jamais supprimer) :

```bash
docker compose --profile b -f docker-compose.lab-multinode.yml up -d --no-build
docker compose --profile b -f docker-compose.lab-multinode.yml ps
# NN UI 127.0.0.1:19870 · RM UI 127.0.0.1:18088 · DN UI 19864/19865 · NM UI 18042/18043
docker compose --profile b -f docker-compose.lab-multinode.yml stop   # jamais de down -v
```

Profil A (défaut) : 128 MiB/RF=2 ; profil B (expérience ciblée) : `hdfs dfs -D dfs.blocksize=1048576 -put ...`. Détails, préflight mémoire et méthodologie : [docs/15-lab-b-reference-and-experimentation.md](docs/15-lab-b-reference-and-experimentation.md).

### 3. Vérifier les services

```bash
docker exec nyc-mobility-hadoop hdfs dfsadmin -report
docker exec nyc-mobility-hadoop hdfs dfs -ls /
docker exec nyc-mobility-mongodb mongosh --quiet --eval "db.adminCommand('ping')"
docker exec nyc-mobility-redis redis-cli ping
```

### 3 bis. Lancer l'API analytique (Mission 011)

MongoDB doit être accessible (`nyc-mobility-mongodb` healthy) ; Redis n'est pas requis. Variables configurables dans `.env.example` (aucun secret versionné), écoute loopback `127.0.0.1:8000` (D-15) :

```bash
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
# autre terminal :
curl -s http://127.0.0.1:8000/health
curl -s 'http://127.0.0.1:8000/api/v1/analytics/overview?from=2025-01-01&to=2025-01-07'
```

Endpoints, paramètres, validation, conventions D-12, erreurs et architecture : [src/api/README.md](src/api/README.md) et [docs/06-data-schemas-and-api.md](docs/06-data-schemas-and-api.md) §3. Le cache Redis cache-aside avec fallback MongoDB est implémenté depuis la Mission 012 ; `forecast` est implémenté depuis la Mission 014 (prévision rétrospective 2025, aucune prévision 2026).

### 3 ter. Lancer le dashboard frontend (Mission 013)

Le dashboard React/TypeScript/Recharts consomme l'API en lecture seule (Node ≥ 22.22 requis ; aucun service frontend/API dans Docker Compose) :

```bash
cd frontend
npm ci
npm run dev
# http://127.0.0.1:5173 — API attendue sur http://127.0.0.1:8000 (VITE_API_BASE_URL)
```

Le serveur Vite reste lié à `127.0.0.1:5173` pour respecter les origines CORS locales de l'API (D-15). Vues : `/overview`, `/demand`, `/performance`, `/od-flows`, `/forecast`. Architecture, filtres, tests et limites : [frontend/README.md](frontend/README.md) et [docs/16-frontend-dashboard.md](docs/16-frontend-dashboard.md). Rapports et captures : [docs/reviews/mission013-dashboard-foundation-report.md](docs/reviews/mission013-dashboard-foundation-report.md), `reports/evidence/mission013/`, `reports/evidence/mission014/`, et pour la Mission 014.1 `reports/evidence/mission014-1/` (E2E 30/30 sur fixture isolée, `reports/evidence/mission014-1/e2e-local/`) — vérification E2E locale reproductible via `scripts/run_e2e_local.sh`.

### 4. Profiler les données locales

Les Parquet actifs sont attendus dans `data/raw/yellow_taxi/`.

```bash
uv run --with duckdb --with pyarrow --python 3.12 \
  python scripts/profile_data.py \
  --data-dir data/raw/yellow_taxi \
  --out-dir reports
```

Le script lit tous les fichiers du répertoire, sans échantillonnage. Il produit :

- `reports/evidence/data_profile_YYYY-MM-DD.json`
- `reports/data-profile-YYYY-MM-DD.md`

L'exécution 2025 de référence est documentée dans [reports/data-profile-2026-12-22.md](reports/data-profile-2026-12-22.md).

### 5. Charger et vérifier l'ingestion HDFS 2025

Préflight sans écriture HDFS, puis ingestion réelle (12 Parquet + lookup) et vérification indépendante :

```bash
uv run --with pyarrow==23.0.1 --python 3.12 \
  python -m src.ingestion.ingest_hdfs --preflight-only

uv run --with pyarrow==23.0.1 --python 3.12 \
  python -m src.ingestion.ingest_hdfs \
  --data-dir data/raw/yellow_taxi \
  --lookup data/reference/taxi_zone_lookup.csv

uv run --with pyarrow==23.0.1 --python 3.12 \
  python -m src.ingestion.verify_hdfs
```

L'ingestion est idempotente (seconde exécution = `ALREADY_INGESTED`, aucun écrasement) et refuse tout fichier final divergent. Elle écrit sous `/data/nyc_mobility/` (ADR-003) : `raw/yellow_taxi/year=2025/month=MM/`, `reference/taxi_zone_lookup/` et `runs/{run_id}/ingestion_manifest.json`. Détails et limites : [src/ingestion/README.md](src/ingestion/README.md) et [rapport Mission 004](docs/reviews/mission004-hdfs-ingestion-report.md).

### 6. Job pilote WordCount Java (T019a)

Compilation hors conteneur (JDK 17 + Maven), puis soumission sur YARN avec un corpus texte contrôlé :

```bash
cd poc/wordcount && mvn -q package && cd ../..
docker cp poc/wordcount/target/nyc-mobility-wordcount.jar nyc-mobility-hadoop:/tmp/nyc-mobility-wordcount.jar
docker cp poc/wordcount/corpus.txt nyc-mobility-hadoop:/tmp/nyc-mobility-wordcount-corpus.txt
docker exec -u ubuntu nyc-mobility-hadoop bash -lc \
  'hdfs dfs -mkdir -p /data/nyc_mobility/validation/wordcount/input && \
   hdfs dfs -put /tmp/nyc-mobility-wordcount-corpus.txt /data/nyc_mobility/validation/wordcount/input/corpus.txt && \
   hadoop jar /tmp/nyc-mobility-wordcount.jar org.nycmobility.WordCount \
     /data/nyc_mobility/validation/wordcount/input /data/nyc_mobility/validation/wordcount/output && \
   hdfs dfs -cat /data/nyc_mobility/validation/wordcount/output/part-r-*'
```

Sortie attendue : `hadoop 4`, `hdfs 2`, `java 1`, `mapreduce 2`, `mobility 1`, `nyc 1`, `wordcount 1`, `yarn 2`. Voir [poc/wordcount/README.md](poc/wordcount/README.md).

### 7. Socle B — tests et échantillons bornés (Mission 005)

Configuration Python 3.12 et dépendances épinglées (`fastapi==0.170.7`, `numpy==2.5.5`, `pydantic==2.14.4`, `pyarrow==23.0.1`, `pymongo==4.18.3`, `redis==5.2.1`, `uvicorn==0.58.0`, dev `httpx==0.29.0`, `pytest==9.0.3`) :

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q

# Tests JUnit Java (JDK 17 + Maven 3.9)
for d in jobs/analytics-mapreduce poc/parquet-hadoop poc/wordcount; do
  (cd "$d" && mvn -B verify)
done

# Tests d'intégration MongoDB/API (opt-in, base éphémère isolée, ~2 s)
NYC_RUN_MONGO_INTEGRATION=1 .venv/bin/python -m pytest -q \
  tests/integration/test_mongodb_api_integration.py -m integration

# Tests d'intégration HDFS contre le Lab B (opt-in, ~4 min)
NYC_RUN_INTEGRATION=1 NYC_HDFS_CONTAINER=nyc-mobility-lab-master \
NYC_WEBHDFS_URL=http://127.0.0.1:19870/webhdfs/v1 \
.venv/bin/python -m pytest tests/integration -q -m integration
```

Résultats observés le 2026-12-31 (Mission 014.1) : **159 tests unitaires Python passed** (dont 28 forecasting/API forecast + 2 rolling-origin ; 25 intégrations opt-in ignorées par défaut, 1 warning), **22 tests d'intégration opt-in passed** (12 MongoDB/API, 6 Redis réel, 4 forecast sur bases éphémères isolées), **45 tests frontend**, **37 tests JUnit Java** (35 analytics + 2 WordCount, via `mise exec java@temurin-17 maven@3.9 -- mvn -B verify`), **5 tests d'intégration HDFS** validés contre le Lab B réel (non relancés), **6 scénarios de fiabilité PASS**, **E2E Playwright 30/30** sur fixture déterministe isolée (`scripts/run_e2e_local.sh`), **benchmark concurrent 2 100 requêtes**, **budgets bundle 6/6 PASS**, `pip-audit` 0 vulnérabilité. Détails et limites : [tests/README.md](tests/README.md).

Échantillon borné depuis HDFS (téléchargement d'un fichier Parquet, lecture plafonnée par `--max-rows` obligatoire, sortie locale optionnelle, aucune écriture HDFS) :

```bash
.venv/bin/python -m src.quality.prepare_batches \
  --hdfs-path /data/nyc_mobility/raw/yellow_taxi/year=2025/month=01/yellow_tripdata_2025-01.parquet \
  --batch-size 50000 --max-rows 100000
```

Les règles qualité de production D-05/D-06/D-14 sont implémentées dans `src/quality/policy.py` et exécutées par `src/quality/prepare_production.py` (Mission 009) ; `prepare_batches` reste l'outil d'échantillon borné sans écriture HDFS. Détails : [src/quality/README.md](src/quality/README.md), [rapport Mission 005](docs/reviews/mission005-batch-quality-report.md).

---

## Structure du dépôt

```text
.
├── README.md
├── docker-compose.dev.yml
├── docker/                     # Image Hadoop, configuration HDFS/YARN
├── data/
│   ├── raw/yellow_taxi/        # Parquet locaux, non versionnés selon .gitignore
│   └── reference/              # Référentiel des zones TLC
├── poc/                        # PoC et jobs pilotes (parquet-hadoop/, wordcount/)
├── scripts/                    # Profilage et outils reproductibles
├── src/                        # Code applicatif (ingestion, qualité, analytics, API FastAPI, cache Redis, core/repositories/services/schemas)
├── tests/                      # Fixtures, 159 tests unitaires, intégrations MongoDB/API, Redis, forecast et HDFS (opt-in), JUnit Java
├── docs/
│   ├── adr/                    # Décisions d'architecture
│   └── reviews/                # Audits et revues documentaires
├── specs/001-core-analytics/   # Spécification fonctionnelle et tâches
├── diagrams/                   # Architecture et vues SVG
└── reports/                    # Rapports et preuves d'exécution
```

---

## Technologies

| Domaine | Technologies |
|---|---|
| Stockage distribué | Apache Hadoop HDFS |
| Calcul distribué | Hadoop MapReduce Java natif Parquet (Job A/Job B) ; Hadoop Streaming étudié en repli historique |
| Base analytique | MongoDB 8.0 |
| Cache | Redis 8.8, cache volatile |
| Analyse locale | Python, DuckDB, PyArrow |
| API | FastAPI, Pydantic, Uvicorn (lecture seule) |
| Conteneurisation | Docker Compose |
| Gouvernance | ADR, Spec Kit |
| Documentation | Markdown, Mermaid, SVG |

---

## Validation et qualité

Les règles de validation sont documentées dans [docs/09-testing-and-validation-criteria.md](docs/09-testing-and-validation-criteria.md).

À chaque pull request et à chaque mise à jour de `main`, GitHub Actions vérifie la compilation Python, la cohérence des dépendances, les tests `pytest`, la syntaxe Bash des entrypoints, la présence des liens locaux du README, la validité des configurations Docker Compose (dev et Lab B) et le cycle Maven `verify` des modules Java (`jobs/analytics-mapreduce`, `poc/parquet-hadoop`, `poc/wordcount`). Ces contrôles ne téléchargent pas les fichiers TLC et ne démarrent pas la stack et n'exécutent pas les tests d'intégration HDFS (opt-in, nécessitent le Lab B). Après la **Mission 014.1 (2026-12-31 ; images Hadoop durcies le 2027-01-01)**, **159 tests unitaires Python** (`pytest`) couvrent le socle B, les règles qualité de production, la validation/réconciliation analytique, la publication MongoDB, HDFS, l'API (validation, D-12, run actif, sérialisation, erreurs, CORS, routes read-only, forecast), le cache Redis et la prévision (séries DST, splits, lags, masque commun, métriques, sélection, anti-leakage, publication, rolling-origin à paramètres figés) ; **22 tests d'intégration opt-in** s'exécutent sur bases éphémères isolées (`NYC_RUN_MONGO_INTEGRATION=1`, `NYC_RUN_REDIS_INTEGRATION=1`, dont 12 MongoDB/API, 6 Redis réel, 4 forecast) ; **45 tests frontend** (6 fichiers Vitest/Testing Library), budgets bundle 6/6 PASS et **E2E Playwright 30/30** sur fixture déterministe isolée (`scripts/run_e2e_local.sh`) ; **37 tests JUnit Java** couvrent mappers/combiners/clés/JSON/WordCount et **5 tests d'intégration HDFS** restent exécutables contre le Lab B réel (hors CI, opt-in). Le workflow CI exécute désormais `pip-audit` (job `checks`), les budgets bundle (job `frontend`) et un job **`e2e`** (services MongoDB 8/Redis 8 éphémères, 22 intégrations opt-in, E2E 30 contrôles, artefacts en échec) — **run GitHub `53087975299` vert sur `main` (commit `ee34254`, job `e2e` inclus) le 2027-01-01** (R-001 `CLOSED`, T076 cochée). Preuves : `reports/evidence/mission012-redis-benchmark.json`, `reports/evidence/mission014/`, `reports/evidence/mission014-1/` (rolling-origin, fiabilité 6 scénarios, benchmark concurrent 2 100 requêtes, E2E 30/30, budgets bundle, mesure chargement, `pip-audit`, scans Trivy avant/après durcissement `security-trivy-hardening.txt` / `security-trivy-dev-final.json` / `security-trivy-lab-final.json`) ; rapports `docs/reviews/mission014-1-final-report.md` (verdict **GO WITH RESERVATIONS**), registre `docs/reviews/technical-debt-and-reservations-register.md` — après Mission 014.2 : 20 `CLOSED` / 10 `ACCEPTED` / 5 `DEFERRED` / 2 `OPEN` sur 37 réserves courantes (R-015a `CLOSED`/R-015b `OPEN`, R-021 `OPEN`, R-022 `ACCEPTED`). Restent ouvertes/différées/acceptées : restauration de volumes HDFS (R-015b `OPEN`), dégradation décembre du modèle (R-021 `OPEN`), tests HDFS hors CI (R-012), vulnérabilités résiduelles upstream de l'image Hadoop durcie (R-013 `ACCEPTED`, condition avant exposition publique/Kiri), tests de contrat C et orchestration YARN/WebHDFS (R-031), revue visuelle des diagrammes (R-029), compose démo API/frontend (R-036). Dernier run GitHub Actions observé : **`success` sur `main` au commit `ee34254` (run `53087975299`, 2027-01-01)**.

Les contrôles prévus couvrent notamment :

- l'intégrité des clés et du schéma ;
- les valeurs nulles, négatives ou hors plages ;
- la réconciliation `lignes brut = lignes valide + rejets` ;
- l'idempotence des publications MongoDB ;
- les latences miss/hit Redis ;
- les comparaisons chronologiques pour les modèles de prévision ;
- les résultats des jobs Hadoop et leurs comptages ;
- la reproductibilité des rapports et preuves.

Les résultats déjà vérifiés sont centralisés dans [reports/](reports/README.md).

---

## Documentation

Le point d'entrée documentaire est [docs/README.md](docs/README.md).

### Documents clés

- [Cahier des charges](docs/cahier-des-charges.md)
- [Charte du projet](docs/01-project-charter.md)
- [Faisabilité des données](docs/03-data-feasibility-report.md)
- [Plan de données](docs/04-data-plan-and-contracts.md)
- [Architecture](docs/05-architecture.md)
- [Schémas et API](docs/06-data-schemas-and-api.md)
- [Environnement Docker](docs/12-docker-environment.md)
- [Analyse Hadoop / Parquet](docs/13-processing-and-parquet-analysis.md)
- [Architecture complète du pipeline analytique (Mission 003)](docs/14-analytical-pipeline-architecture.md)
- [Lab B — référence d'environnement permanent et cadre d'expérimentation](docs/15-lab-b-reference-and-experimentation.md)
- [Guide API FastAPI et cache Redis (Missions 011–012)](src/api/README.md)
- [Rapport cache-aside Redis et benchmark réel (Mission 012)](docs/reviews/mission012-redis-cache-report.md)
- [Rapport prévision horaire 24 h par zone et vue Forecast (Mission 014)](docs/reviews/mission014-forecasting-report.md)
- [Rapport API en lecture seule (Mission 011)](docs/reviews/mission011-api-foundation-report.md)
- [Rapport pipeline de production et analytics Hadoop (Mission 009)](docs/reviews/mission009-production-pipeline-report.md)
- [Rapport Lab B permanent et double profil (Mission 008-B)](docs/reviews/mission008b-lab-b-permanent-dual-profile-report.md)
- [Rapport d'ingestion HDFS 2025 (Mission 004)](docs/reviews/mission004-hdfs-ingestion-report.md)
- [Rapport du socle B par lots (Mission 005)](docs/reviews/mission005-batch-quality-report.md)
- [Étude et PoC de lecture Parquet avec Hadoop (Mission 002)](docs/reviews/parquet-hadoop-ingestion-study.md)
- [Rapport d'audit et de stabilisation Docker (Mission 001)](docs/reviews/audit-infrastructure-docker-2026-12-25.md)
- [Décisions, risques et journal](docs/10-open-decisions-and-risks.md)
- [Rapport de clôture documentaire Mission 008-A](docs/reviews/mission008a-architecture-decision-closure-report.md)
- [Index des ADR](docs/adr/README.md)
- [Spécification Core Analytics](specs/001-core-analytics/spec.md)

---

## Décisions d'architecture

Les ADR permettent de distinguer les décisions retenues de leurs conditions résiduelles de mise en œuvre.

| Décision | Sujet | Statut |
|---|---|---|
| [ADR-001](docs/adr/ADR-001-data-source-and-scope.md) | Périmètre 2025 uniquement | Acceptée (D-01/D-16) |
| [ADR-002](docs/adr/ADR-002-observed-demand-vs-unmet-demand.md) | Demande observée vs demande non satisfaite | Proposée (cadrage conceptuel, non tranchée par D-01..D-16) |
| [ADR-003](docs/adr/ADR-003-hdfs-layout-and-replication.md) | Organisation HDFS et persistance | Acceptée (D-04/D-13) |
| [ADR-004](docs/adr/ADR-004-mapreduce-job-design.md) | Conception des traitements Hadoop | Acceptée (D-03/D-07/D-13 ; implémentée et exécutée) |
| [ADR-005](docs/adr/ADR-005-canonical-schema-and-schema-evolution.md) | Schéma canonique | Acceptée (D-05/D-06/D-14 ; règles implémentées et exécutées) |
| [ADR-006](docs/adr/ADR-006-mongodb-analytical-store.md) | MongoDB comme magasin analytique | Acceptée (D-07/D-08 ; publication et index faits, `explain` représentatif validé) |
| [ADR-007](docs/adr/ADR-007-redis-cache.md) | Redis obligatoire en démonstration | Acceptée (D-10 ; implémentée, testée et benchmarkée Mission 012) |
| [ADR-008](docs/adr/ADR-008-forecasting-scope.md) | Périmètre de la prévision | Acceptée (D-11 ; évaluation à faire) |
| [ADR-009](docs/adr/ADR-009-execution-environment-and-orchestration.md) | Docker comme environnement de développement | Acceptée (D-02/D-04/D-09/D-15) |

Les décisions D-01 à D-16 sont closes définitivement (Mission 010, 2026-12-30) ; la Mission 009 a implémenté et exécuté B de production, C, D et E, avec réexécution idempotente vérifiée et `explain("executionStats")` sur 8 requêtes représentatives (toutes IXSCAN) ; la **Mission 011 (2026-12-30)** a implémenté et testé l'API FastAPI lecture seule, la validation/bornage/D-12, les erreurs structurées, les tests MongoDB/API réels isolés et revalidé `explain` sur 9 requêtes API réelles (`reports/evidence/mission011_mongodb_explain.json`) ; la **Mission 012 (2026-12-31)** a implémenté et testé le cache-aside Redis D-10 (TTL 300 s, clés `dataset_version`+`run_id` normalisées, fallback MongoDB, entrée corrompue récupérée, métriques/logs, `/health` `redis: ok|unavailable`) et exécuté le benchmark réel avec l'API (`reports/evidence/mission012-redis-benchmark.json`, rapport `docs/reviews/mission012-redis-cache-report.md`). Les **Missions 013–014 (2026-12-31)** ont implémenté le dashboard React/TypeScript/Recharts (5 vues) et la prévision horaire 24 h par zone D-11 (séries, baselines t-24 h / t-168 h, modèle `seasonal_blend_v1`, évaluation sans fuite, collection `forecast_hourly_zone` 6 288 docs rétrospectifs 2025, endpoint `forecast` + cache Redis, vue Forecast avec mention 2025≠2026 ; rapport `docs/reviews/mission014-forecasting-report.md`). Les conditions résiduelles sont uniquement des travaux d'implémentation/mesure : E2E complets en CI, charge concurrente, orchestration YARN/WebHDFS. La politique RF de D-04 est documentée en Mission 008-B (`docs/15` : RF=1 stack dev mono-nœud ; RF=2 Lab B ; profil A 128 MiB par défaut, profil B 1 MiB ciblé).

---

## Limites connues

- Le périmètre actif est limité à 2025 ;
- les données 2025 et le lookup sont chargés et vérifiés dans HDFS (Mission 004) et le pipeline B/C/E a été exécuté sur les 48 722 602 lignes (Mission 009, 2026-12-29) : staging/clean/quarantine, agrégats Job A/B et publication MongoDB ; le contrôle indépendant Python/PyArrow porte sur un échantillon borné (mois 2025-01 et 3 jours OD), la validation complète portant sur la forme et la réconciliation des sorties ; API FastAPI lecture seule, cache Redis cache-aside avec fallback, dashboard 5 vues et prévision D-11 disponibles (Missions 011–014) ;
- **D-03/D-13 closes définitivement (Mission 010)** : Option A Java MapReduce natif lisant directement Parquet (PoC Mission 002, exécutée Mission 009), Job A Demande+Performance et Job B OD, 12 maps / 2 reduces mesurés ; aucune conversion texte de production ;
- les 12 fichiers 2025 ont été lus intégralement en Mission 009 (48 722 602 lignes) ; le contrôle indépendant Python/PyArrow porte sur un échantillon borné (2025-01, 3 jours OD), la validation complète portant sur la forme et la réconciliation des sorties ;
- l'API est en lecture seule, sans authentification (MVP local D-15) et avec cache Redis volatile non critique (fallback MongoDB ; gains mesurés de −21 % à −95 % selon l'endpoint, lectures de métadonnées MongoDB résiduelles sur hit) ; le dashboard 5 vues et la prévision D-11 sont disponibles, mais la prévision publiée est **rétrospective 2025** (origine 2025-10-31T23:00, cibles 2025-11-01, 6 288 documents) — **aucune prévision 2026** ;
- la stack Docker de développement est mono-nœud ; le **Lab B permanent** (1 master + 2 workers conteneurisés, RF=2) reste sur **un seul hôte physique** (4 vCPU, 15,5 GiB, un disque) : la répartition des blocs/tâches est logique, sans tolérance aux pannes physique ni HA ; le profil B 1 MiB est réservé aux corpus synthétiques ciblés ; les 48,7 M de lignes TLC ont été traités sur le Lab B en profil A (128 MiB/RF=2, Mission 009) ;
- Redis est un cache volatile : ses données sont perdues au redémarrage ;
- les indicateurs décrivent des trajets enregistrés, pas une demande totale ;
- les décisions D-01 à D-16 sont closes définitivement ; après Mission 014.1 (22 `CLOSED` / 9 `ACCEPTED` / 5 `DEFERRED`) et Mission 014.2 (décomposition R-015a/R-015b, R-021 `OPEN`, R-022 `ACCEPTED`), le registre compte **20 `CLOSED` / 10 `ACCEPTED` / 5 `DEFERRED` / 2 `OPEN` sur 37 réserves courantes** (voir `docs/reviews/technical-debt-and-reservations-register.md`) : job CI `e2e` vert sur GitHub Actions (run `53087975299`, R-001 `CLOSED`, T076 cochée), restauration de volumes HDFS non démontrée (R-015b `OPEN`), décembre du modèle toujours défavorable vs naïve t-24 (R-021 `OPEN`), sémantique des heures absentes encadrée (R-022 `ACCEPTED`), tests HDFS hors CI (R-012), vulnérabilités résiduelles upstream de l'image Hadoop durcie (R-013 `ACCEPTED`, loopback uniquement, condition avant exposition publique/Kiri), tests contrat C/orchestration (R-031), revue visuelle des diagrammes non réalisée (R-029), compose démo API/frontend absent (R-036) ; verdict Mission 014.1 **GO WITH RESERVATIONS** (`docs/reviews/mission014-1-final-report.md`) et Mission 014.2 **GO WITH RESERVATIONS** (`docs/reviews/mission014-2-final-report.md`).

---

## Contributions

Avant toute évolution :

1. consulter les ADR, le registre des décisions et leurs conditions résiduelles ;
2. distinguer les faits vérifiés des propositions ;
3. versionner les scripts reproductibles et leurs résultats ;
4. ajouter les tests associés à toute nouvelle fonctionnalité ;
5. mettre à jour les rapports et la documentation concernée ;
6. ne pas présenter une capacité comme opérationnelle avant validation.

---

## Dépôt

- GitHub : [FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform](https://github.com/FrancKINANI/NYC-Urban-Mobility-Demand-Operational-Intelligence-Platform)
- Branche principale : `main`
