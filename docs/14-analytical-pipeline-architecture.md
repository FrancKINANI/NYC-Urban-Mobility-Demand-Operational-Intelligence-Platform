# Architecture complète du pipeline analytique Hadoop

**Date :** 2026-12-25
**Mission :** Mission 003 — étude et conception de l'architecture complète du pipeline analytique Hadoop (mise à jour Mission 004 : étape A réalisée ; mise à jour Mission 005 : socle B par lots réalisé sans règles de production)
**Statut :** **architecture décidée D-01 à D-16 et clôturée techniquement (Mission 010, 2026-12-30) ; étapes A (Mission 004), B (production), C (Job A/Job B), D (validation/réconciliation) et E (publication MongoDB) implémentées et exécutées par la Mission 009 (2026-12-29) ; API FastAPI (Mission 011), cache-aside Redis avec fallback et benchmark réel (Mission 012), dashboard React/TypeScript/Recharts 5 vues (Missions 013–014) et prévision horaire 24 h par zone D-11 avec publication `forecast_hourly_zone` et vue Forecast (Mission 014) implémentés et testés ; Mission 014.1 : E2E déterministes en CI (run `53087975299` vert) et benchmark concurrent 2 100 requêtes ; restent l'orchestration YARN/WebHDFS (R-031), les tests HDFS opt-in hors CI (R-012) et la restauration de volumes HDFS (R-015b `OPEN`, Mission 014.2)** ; **mise à jour Mission 004 (2026-12-25) : l'étape A (ingestion HDFS) est désormais implémentée, exécutée et vérifiée — 12 fichiers Parquet 2025 + Taxi Zone Lookup chargés dans HDFS, SHA-256 source = HDFS, manifeste `SUCCEEDED` vérifié indépendamment (`docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`) ; le job pilote WordCount Java (T019a) est compilé et exécuté avec succès sur YARN/HDFS. Mise à jour Mission 005 (2026-12-28) : socle B par lots (`src/quality/`) implémenté et testé sur fixtures et échantillon HDFS borné de 100 000 lignes (harmonisation variante C 25 colonnes, profilage, réconciliation mécanique, partition pilotée par masques, fixtures, 18 tests), 5 répertoires HDFS dérivés créés et vides — sans règles qualité de production (D-05/D-06/D-14), sans écriture HDFS `staging/`/`clean/`/`quarantine/`, sans features, sans `trip_id` et sans manifeste de préparation (`docs/reviews/mission005-batch-quality-report.md`, preuves `reports/evidence/mission005_batch_quality_2026-12-28.txt`).** Jusqu'à la Mission 008-B, aucun pipeline de production, aucun job analytique, aucun traitement complet des 48 722 602 lignes 2025 et aucune analyse métier n'avaient été développés ou lancés. **Mise à jour Mission 009 (2026-12-29) : pipeline B/C/D/E exécuté sur les 48 722 602 lignes 2025, sorties réconciliées et publiées dans MongoDB ; `explain("executionStats")` exécuté sur 8 requêtes représentatives (IXSCAN). Mise à jour Mission 011 (2026-12-30) : API FastAPI lecture seule implémentée/testée (7 endpoints GET, D-12, erreurs structurées, sans Redis), `explain` revalidé sur 9 requêtes API réelles. Mise à jour Mission 012 (2026-12-31) : cache-aside Redis D-10 implémenté/testé (clés `dataset_version`+`run_id`, TTL 300 s, fallback MongoDB, entrées invalides récupérées, métriques/logs, `/health` `redis: ok|unavailable`) et benchmark réel exécuté (`reports/evidence/mission012-redis-benchmark.json`, `docs/reviews/mission012-redis-cache-report.md`) ; dashboard et prévision restent à implémenter.** Les décisions D-03 à D-15 restent en vigueur ; D-03/D-13 closes définitivement (Mission 010), conditions résiduelles uniquement de mesure (tests E2E complets en CI, charge concurrente, orchestration YARN/WebHDFS, revue D-15 avant exposition publique). Dashboard 5 vues et prévision D-11 implémentés/testés en Missions 013–014 ; migration Kiri à venir (`docs/17`).
**Mise à jour Mission 005 — volet cluster multi-nœuds (2026-12-28) :** l'étude et la conception d'un laboratoire Hadoop multi-conteneurs avec Docker (audit de l'existant, topologies A/B/C, HDFS/YARN, budget RAM/CPU, architecture Compose isolée, programme d'expérimentation E1–E10, limites de la simulation) sont dans `docs/reviews/mission005-multinode-hadoop-study.md` ; cluster labo B ensuite validé (Mission 008, 2026-12-28) puis rendu **permanent en double profil HDFS** en Mission 008-B (2026-12-29) — référence `docs/15-lab-b-reference-and-experimentation.md`.
**Mise à jour Mission 008-A — clôture des décisions (2026-12-29 ; D-03/D-13 et T008 closes définitivement en Mission 010) :** les décisions **D-01 à D-16 sont décidées par le propriétaire** et enregistrées dans `docs/10-open-decisions-and-risks.md`. Pour ce document : **D-03/D-13 retiennent l'Option A Java MapReduce natif avec lecture directe Parquet** (Job A Demande+Performance, Job B OD ; nombre de tâches non figé ; **clôture technique Mission 010**), **D-04** fixe deux configurations explicites (métier/dev 128 MiB + RF selon environnement ; Lab B 1 MiB petit corpus synthétique), **D-05/D-06/D-14** fixent rejet minimal/flags, fuseau `America/New_York` et provenance/hash candidat doublon, **D-07** fixe les grains heure×zone pickup et jour×OD avec `median_duration_min=null`, **D-08** fixe les six collections et index ciblés, validés par `explain("executionStats")` sur requêtes représentatives (Mission 009), **D-09** fixe FastAPI + React/TypeScript + Recharts (Streamlit exclu), **D-10** fixe cache-aside TTL 300 s avec `run_id` actif et fallback MongoDB, **D-11** fixe l'horizon 24 h et les baselines naïve/saisonnière, **D-12** fixe période précédente de même durée et seuil 20, **D-15** fixe le MVP local sans auth sur `127.0.0.1`. **Les recommandations RD/R de ce document sont donc reprises comme décisions lorsqu'elles correspondent à D-01..D-16 ; le reste (détails d'implémentation, mesures) constitue des conditions résiduelles d'implémentation/mesure, pas des décisions ouvertes. Une décision approuvée n'est pas une fonctionnalité implémentée : les étapes B (production) à F restaient non implémentées et non exécutées à la clôture 008-A. **Mise à jour Mission 009 (2026-12-29) : les étapes B de production, C (Job A + Job B Java natifs Parquet) et E (publication MongoDB validée/idempotente) sont implémentées et exécutées sur les 48 722 602 lignes 2025 dans le Lab B ; depuis, l'API FastAPI (Mission 011) et le cache applicatif Redis avec fallback et benchmark réel (Mission 012) sont implémentés/testés ; le dashboard 5 vues et la prévision D-11 publiée sont implémentés/testés en Missions 013–014 (rapport `docs/reviews/mission014-forecasting-report.md`).****
**Périmètre actif :** Yellow Taxi **2025 uniquement** (D-01/D-16) — 12 fichiers Parquet, 48 722 602 lignes, 829 973 299 octets compressés, 1 292 228 587 octets non compressés, variante C (20 colonnes) ; 2022–2024, 2026 et autres types de taxi hors MVP (non rouverts sans justification explicite).
**Documents liés :** [`04-data-plan-and-contracts.md`](04-data-plan-and-contracts.md), [`05-architecture.md`](05-architecture.md), [`06-data-schemas-and-api.md`](06-data-schemas-and-api.md), [`07-implementation-plan.md`](07-implementation-plan.md), [`10-open-decisions-and-risks.md`](10-open-decisions-and-risks.md), [`12-docker-environment.md`](12-docker-environment.md), [`13-processing-and-parquet-analysis.md`](13-processing-and-parquet-analysis.md), `docs/adr/ADR-003..009`, `docs/reviews/parquet-hadoop-ingestion-study.md`, `specs/001-core-analytics/contracts/`.

---

## 1. Résumé exécutif

Ce document formalise l'architecture complète du pipeline analytique Hadoop, de l'ingestion des 12 fichiers Parquet 2025 dans HDFS jusqu'au dashboard, en distinguant strictement **conception**, **preuves déjà disponibles** (stack Docker validée Mission 001, PoC de lecture Parquet Mission 002, profilage 2025) et **travaux restant à réaliser**.

L'architecture recommandée est découpée en six étapes nommées A à F :

- **A — Ingestion HDFS** : charger les 12 Parquet 2025 et le référentiel des zones sans modifier les originaux, avec contrôles de taille, de schéma, de comptage et d'empreintes, et un manifeste de run.
- **B — Préparation et qualité** : harmoniser la variante C vers le schéma canonique, appliquer les règles qualité décidées (D-05/D-06/D-14 : rejet minimal, flags, `America/New_York`, provenance `source_file + source_row_number`, hash candidat doublon), produire `staging/`, `clean/` et `quarantine/` avec comptages réconciliables. Le traitement se fait **par lots bornés** (fichier, row group, lots PyArrow), jamais en chargeant les 48 722 602 lignes en RAM.
- **C — Jobs analytiques Hadoop** : produire les agrégats Demande, Performance et flux OD sur les trajets valides. **D-03/D-13 (closes définitivement, Mission 010) retiennent l'Option A : Java MapReduce natif lisant directement les Parquet propres** (Job A Demande+Performance clé `(hour_start, pickup_location_id)`, Job B OD clé `(period_grain, period_start, origin, destination)`), exécutée en Mission 009. L'Option B (conversion TSV + Hadoop Streaming Python) reste une étude historique de repli non retenue.
- **D — Rôle de Python** : orchestrer (sans exécuter MapReduce), soumettre les jobs et suivre YARN, gérer timeouts et échecs, lire et valider les sorties HDFS, publier dans MongoDB, exécuter les analyses complémentaires et la prévision, préparer l'application. Python ne remplace pas Hadoop pour les agrégats distribués.
- **E — Publication HDFS → MongoDB** : publier de façon idempotente et versionnée dans les collections analytiques, activer un run uniquement après validation complète, tracer les échecs et les résultats partiels, et ne jamais dépendre de Redis pour la persistance.
- **F — Flux jusqu'au frontend** : l'API lit Redis (cache-aside) puis MongoDB ; le dashboard ne consomme que l'API et **ne déclenche jamais de MapReduce lourd** lors d'une interaction.

**Décisions principales retenues (Mission 008-A, 2026-12-29) ; la mise en œuvre reste à faire :**

| # | Décision retenue | Décision concernée |
|---|---|---|
| R-01 | **Option A retenue et exécutée** : Java MapReduce natif Parquet pour les jobs analytiques (aucun échange texte) et **Python/PyArrow par lots** pour B, l'orchestration, la publication et la prévision. L'Option B avec TSV est le repli historique non retenu. | D-03, D-13 |
| R-02 | Séparer la qualité (B) des jobs analytiques (C) : une seule définition de la validité, quarantaine motivée, réexécution indépendante et réconciliation. Les calculs propres au grain analytique (troncature horaire, période OD) restent dans les mappers. | D-03 |
| R-03 | Retenir **Job A Demande + Performance** (clé `(hour_start, pickup_location_id)`) et **Job B OD** (clé `(period_grain, period_start, origin, dest)`, `period_grain=day`), sans figer le nombre de mappers/reducers. | D-03, D-07 |
| R-04 | **Ne fixer aucun nombre de mappers/reducers** avant mesure : les splits dépendent des fichiers HDFS/Parquet et de la configuration ; les ressources YARN sont 4096 Mo et 2 vCores. Seules les mesures Mission 002 sont disponibles (1 split, pic map ~319 MiB sur 100 000 lignes). | D-03, D-04 |
| R-05 | Orchestrer depuis Python avec un adaptateur HDFS étroit : **WebHDFS** pour les métadonnées, statuts et lectures bornées de sorties, **CLI `hdfs`/`hadoop` via le conteneur** pour le chargement en masse et la soumission des jars, sans imposer `libhdfs` dans un premier temps. Le client retenu devra être mesuré. | Choix d'implémentation détaillé en §4.D |
| R-06 | Publier dans MongoDB par upsert idempotent après validation complète des sorties HDFS ; n'activer/en exposer un run qu'une fois `SUCCEEDED`. Un échec de job ou de publication ne doit jamais produire de résultats partiels visibles comme complets. Redis reste un cache dérivé (D-10 : cache-aside, TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB) : son indisponibilité ne bloque ni la publication ni la lecture API. | D-08, D-10 |
| R-07 | Garder `median_duration_min = null` dans le MVP (D-07) ; ne jamais publier de moyenne de moyennes ni d'approximation silencieuse. | D-07 |
| R-08 | Ne pas introduire Spark/Hive et ne pas modifier l'infrastructure Docker stabilisée (Mission 001) pour ce pipeline ; DuckDB reste un outil local de profilage/contrôle. | D-02, D-03 |
| R-09 | **D-04** : deux configurations explicites — métier/dev : blocksize 128 MiB, RF selon environnement (politique documentée) ; Lab B : 1 MiB petit corpus synthétique ; block size ≠ splits ≠ reducers ; pas de tolérance aux pannes physiques sur un seul hôte. | D-04 |

Ces recommandations sont alignées sur les décisions D-03/D-13 (Option A Java native), D-04 (deux configurations), D-05/D-06/D-14 (règles qualité, fuseau, provenance), D-07 (grains, médiane nulle), D-08 (collections/index), D-09 (FastAPI/React), D-10 (Redis TTL 300 s) et D-15 (sécurité locale). **D-03/D-13 sont closes définitivement (Mission 010, 2026-12-30)** ; aucune validation externe n'est requise. Toute contrainte externe incompatible notifiée ferait l'objet d'une nouvelle décision documentée.

---

## 2. Objectifs et contraintes

### 2.1 Objectifs de la conception

1. Décrire un pipeline batch reproductible et traçable de bout en bout : source TLC → HDFS → agrégats → MongoDB → API/dashboard.
2. Préserver les fichiers bruts, distinguer explicitement brut, harmonisé, valide, rejeté et agrégé, et garantir la réconciliation (`raw_rows = valid_rows + rejected_rows`, puis agrégats = `valid_rows` lorsque toutes les lignes valides sont émises).
3. Exploiter Hadoop/HDFS/YARN pour le stockage distribué et les agrégats, tout en gardant Python pour l'orchestration, la préparation, la validation et l'exploitation.
4. Tenir dans les ressources réelles : 16 Go de RAM hôte, processeur Intel i7-6600U (4 vCPU visibles), pas de GPU NVIDIA, conteneur Hadoop limité à 8 Go (YARN 4096 Mo / 2 vCores), MongoDB 2 Go, Redis 512 Mo, un seul DataNode.
5. Ne pas confondre cette stack **mono-conteneur pseudo-distribuée** avec un cluster distribué tolérant aux pannes.
6. Documenter les mesures disponibles et les mesures manquantes, sans extrapoler ni inventer de benchmarks.

### 2.2 Contraintes matérielles et logicielles

| Élément | Valeur ou constat | Conséquence de conception |
|---|---|---|
| Hôte | 4 vCPU, 15,5 GiB RAM (16 Go annoncés), ~125 Go libres sur `/home` au 2026-12-25, pas de GPU NVIDIA | Pas d'entraînement lourd ni de parallélisme massif ; priorité à la mémoire bornée et aux traitements séquentiels par lots |
| Processeur | Intel i7-6600U (2 cœurs physiques / 4 threads côté hôte) | Le parallélisme utile est limité ; le surcoût YARN peut dominer sur les petits volumes (observé en Mission 002) |
| Conteneur Hadoop | `nyc-mobility-hadoop:3.5.0`, limite 8 Go, Hadoop 3.5.0, JDK 17, YARN 4096 Mo / 2 vCores, 1 NameNode + 1 DataNode + 1 NodeManager, `RF=1`, blocs 128 MiB, WebHDFS activé ; **D-04 : configuration métier/dev 128 MiB + RF selon environnement (politique documentée) ; Lab B 1 MiB + RF=2 sur petit corpus synthétique** | Un seul nœud en dev : lecture locale des blocs et concurrence plafonnée par YARN ; pas de tolérance aux pannes physiques ; block size ≠ input splits ≠ nombre de reducers |
| MongoDB | `nyc-mobility-mongodb`, limite 2 Go, cache WiredTiger 1 Go, MongoDB 8.0.38 | Stocker des agrégats, pas les 48,7 M de lignes brutes ; surveiller la taille des collections et les index |
| Redis | `nyc-mobility-redis`, limite 512 Mo, `redis:8.8`, volatile (`--save "" --appendonly no`) | Cache dérivable uniquement ; jamais source de vérité ; fallback MongoDB obligatoire |
| Docker | Stack de développement validée le 2026-12-25 (10 tests réels) ; pas de Maven ni jars Parquet dans l'image, pas d'accès Maven Central | Le jar Java (shaded, `parquet-hadoop 1.15.2`) est compilé hors conteneur puis copié ; toute évolution devra être testée |
| Données 2025 | 12 fichiers, 48 722 602 lignes, 829 973 299 octets compressés, 1 292 228 587 octets non compressés, variante C | Traiter fichier par fichier et par lots ; ne jamais charger tout le corpus en RAM ; mesurer les couches dérivées |
| 2022–2024 | Différé (D-01) | Aucune conception active pour ces années ; le mapping A/B reste documenté pour une extension future |
| Périmètre de la mission | Étude et documentation uniquement | Aucun code pipeline, aucun job analytique, aucun chargement HDFS 2025, aucun commit/push |

### 2.3 Contraintes de conception

- **Données brutes immuables** : `raw/` n'est jamais modifié ni converti sur place.
- **Séparation des responsabilités** : HDFS stocke et Hadoop exécute les agrégats ; Python orchestre, prépare, valide, publie et prévoit ; MongoDB sert les données analytiques ; Redis accélère ; l'API expose ; le dashboard affiche.
- **I/O bornées en mémoire** : lecture/écriture par fichier, row group et lot ; pas de `pandas.read_parquet` global sur 48,7 M de lignes ; pas de collecte complète d'une collection MongoDB en RAM.
- **Contrats explicites et versionnés** : `run_id`, `dataset_version`, `schema_version`, manifeste de run, comptages, hash de configuration.
- **Idempotence** : réécritures contrôlées dans HDFS (répertoire temporaire puis renommage), upserts MongoDB sur clé logique, clés Redis versionnées.
- **Aucune dépendance inutile** : pas de Spark/Hive/HBase, pas de nouveau service permanent sans besoin démontré.
- **Honnêteté des preuves** : distinguer mesuré, déduit de la configuration, hypothèse et non mesuré.

---

## 3. Architecture globale

### 3.1 Vue logique

Le pipeline est un **batch en six étapes**. **D-03/D-13 (2026-12-29) retiennent une seule branche pour le MVP** :

- **Branche retenue (Option A)** : `clean/` Parquet valide → Hadoop MapReduce Java lisant directement Parquet (`ParquetInputFormat`) → agrégats ; aucun passage texte de production.
- **Branche historique de repli (Option B, non retenue)** : conversion explicite en TSV dans `features/exchange/` → Hadoop Streaming Python, si une contrainte externe future l'imposait (décision documentée requise).

```text
TLC 12 Parquet 2025 + Taxi Zone Lookup (locaux, non versionnés)
        │
        ▼  [A] Ingestion Python → HDFS
  HDFS raw/ (Parquet originaux immuables) + reference/ + runs/{run_id}/ingestion manifest
        │
        ▼  [B] Préparation/qualité Python/PyArrow PAR LOTS (fichier / row group / lots)
  HDFS staging/ (harmonisé) ──► clean/ (valide + flags + features, Parquet)
        │                         └──► quarantine/ (rejeté + motifs + provenance)
        │
        ├── Option A retenue (D-03/D-13) : Java MapReduce natif Parquet
        │       clean/ Parquet valide ──► Job A Demande+Performance
        │                                 Job B OD                  ──► [C] YARN/HDFS
        │
        └── (historique de repli non retenu : conversion TSV
            ──► features/exchange/ ──► Hadoop Streaming Python)
        │
        ▼  agrégats HDFS aggregates/{dataset_version}/ + runs/{run_id}/manifest
        │
        ▼  [D/E] Python : contrôle, réconciliation, lecture par lots, publication idempotente
  MongoDB (source de vérité analytique : pipeline_runs, zones, demand_hourly_zone,
           performance_hourly_zone, od_flows, forecast_hourly_zone)
        │
        ├──► [D] Python prévision (lecture des agrégats validés) ──► forecast_hourly_zone
        │
        ▼  [F] API FastAPI (D-09) ◄──► Redis (cache-aside dérivé, TTL 300 s, clé run actif, D-10)
        │
        ▼
  Dashboard web (lecture API uniquement ; aucun job MapReduce déclenché par une interaction)
```

### 3.2 Principes de circulation des données

1. **HDFS reste le stockage de référence du pipeline** : brut, harmonisé, valide, quarantaine, éventuel échange texte, agrégats et manifestes. MongoDB ne reçoit pas les lignes brutes.
2. **Un seul chemin de vérité pour la validité** : seules les lignes `is_valid=true` de `clean/` alimentent les agrégats ; le flux d'échange (Option B) ne contient jamais de ligne invalide.
3. **Python orchestre mais n'exécute pas Hadoop** : l'orchestrateur lance des commandes `hadoop jar` (Option A Java native, D-03), attend la fin des applications YARN, valide les sorties et publie. Le calcul distribué reste dans les conteneurs YARN.
4. **La publication est une étape contrôlée** : un run n'est publiable qu'avec un manifeste complet, des compteurs cohérents et des sorties relues/validées. Les échecs restent visibles dans les journaux/manifestes et ne sont pas exposés comme résultats finaux.
5. **Le service est séparé du batch** : l'API ne lit que MongoDB/Redis ; une interaction dashboard ne déclenche jamais un job Hadoop.

### 3.3 Modes d'exécution et frontière de décision

| Mode | Déclencheur | Traitement | Publication |
|---|---|---|---|
| Batch d'ingestion/préparation (A, B) | Commande manuelle ou orchestrateur | Python/PyArrow par lots sur HDFS | Manifeste HDFS ; pas de MongoDB |
| Batch analytique (C) | Orchestrateur Python après B | YARN MapReduce Java natif Parquet (Option A, D-03/D-13) | Agrégats HDFS |
| Publication (E) | Orchestrateur Python après C et contrôles | Lecture HDFS par lots + upserts MongoDB | Collections MongoDB versionnées |
| Prévision | Orchestrateur Python après agrégats validés | Python (séries, baseline, modèle candidat) | `forecast_hourly_zone` |
| Service (F) | Requêtes API/dashboard | Redis/MongoDB uniquement | Aucun job lourd |

Le découpage est **décidé (D-03)** et exécuté (Mission 009) : Job A Demande+Performance et Job B OD, 12 maps / 2 reduces mesurés ; **D-13** retient la lecture directe Parquet Java. D-03/D-13 sont closes définitivement (Mission 010). La suite du document décrit les étapes ; les mentions historiques d'options ouvertes sont conservées comme contexte de conception mais ne sont plus des décisions en attente.

---

## 4. Description détaillée de chaque étape

### 4.A — Ingestion des données 2025 dans HDFS

**Objectif :** disposer dans HDFS de copies **exactes et immuables** des 12 fichiers Parquet 2025 et du référentiel des zones, avec une preuve d'intégrité et de provenance exploitable par toutes les étapes suivantes.

**Entrées :**

- 12 fichiers mensuels Yellow Taxi 2025 (`yellow_tripdata_2025-01.parquet` … `yellow_tripdata_2025-12.parquet`), éventuellement stockés localement dans `data/raw/yellow_taxi/` (non versionnés) ;
- `taxi_zone_lookup.csv` (265 lignes, identifiants 1..265) ;
- métadonnées de référence du profilage 2025 (nombre de lignes par fichier, tailles, schéma variante C) pour comparaison.

**Sorties et organisation HDFS (ADR-003) :**

| Couche | Chemin cible | Contenu | Format |
|---|---|---|---|
| Raw | `/data/nyc_mobility/raw/yellow_taxi/year=2025/month=MM/` | Fichier(s) original(aux) du mois, nom d'origine conservé | Parquet original, non modifié |
| Reference | `/data/nyc_mobility/reference/taxi_zone_lookup/` | Référentiel des zones | CSV original, non modifié |
| Runs | `/data/nyc_mobility/runs/{run_id}/ingestion_manifest.json` | Manifeste d'ingestion | JSON |

**Procédure proposée :**

1. Créer les répertoires HDFS nécessaires (sans toucher à un éventuel contenu existant) et vérifier que les 12 fichiers locaux et le lookup sont présents, lisibles et non vides.
2. Calculer localement les métadonnées de chaque fichier : nom logique, taille en octets, SHA-256, schéma Parquet, nombre de lignes (via le footer Parquet), nombre de row groups. Comparer aux métadonnées 2025 connues (12 fichiers, 48 722 602 lignes, variante C) ; toute divergence inattendue est signalée avant chargement.
3. Charger chaque fichier dans un répertoire temporaire HDFS dédié au run (par exemple sous `runs/{run_id}/tmp_ingestion/`), puis **renommer** vers le chemin final après vérification. Ne jamais écraser un fichier `raw/` existant : si un fichier de même nom existe avec le même SHA-256, l'ingestion est idempotente (ignorée) ; s'il diffère, l'ingestion échoue explicitement et exige un diagnostic humain.
4. Vérifier côté HDFS la présence, la taille, le nombre de blocs et l'empreinte de blocs (`hdfs dfs -checksum` fournit les CRC HDFS, pas le SHA-256 local). Pour une preuve d'intégrité forte, optionnellement relire le fichier en flux et recalculer le SHA-256 ; ce contrôle doit être mesuré (il ajoute une lecture complète des ~0,83 Go).
5. Charger le lookup dans `reference/` avec les mêmes contrôles de taille (265 lignes attendues) et d'empreinte, sans le transformer.
6. Écrire le manifeste d'ingestion avec : `run_id`, `dataset_version`, `schema_version`, date/heure, liste des fichiers (nom source, chemin HDFS, taille, SHA-256, lignes, schéma), empreintes du lookup, statut, paramètres de configuration et hash de configuration.
7. Vérifier la réconciliation d'ingestion : nombre de fichiers chargés = 12, somme des lignes des footers = 48 722 602, tailles totales = 829 973 299 octets compressés (valeurs de référence 2025). Toute différence bloque la suite du run.

**Contrôles obligatoires :** présence des 12 fichiers, schéma compatible variante C (20 colonnes), cohérence tailles/nombre de lignes avec les métadonnées de référence, checksums enregistrés, absence de modification des originaux, absence de doublon de chemin, lookup complet (265 lignes, IDs 1..265).

**Erreurs :** fichier manquant, taille ou nombre de lignes incohérent, schéma inattendu, checksum différent, conflit de nom dans `raw/` → échec explicite du run, aucun manifeste `SUCCEEDED`, nettoyage ou conservation contrôlée du répertoire temporaire, aucune publication aval. Aucune ligne invalide n'est rejetée au stade A : l'ingestion ne juge pas la qualité métier.

**Mise à jour Mission 004 (2026-12-25) — étape A réalisée :** l'ingestion a été implémentée dans `src/ingestion/` et exécutée sur les 12 fichiers + le lookup. Résultats mesurés : `run_20261225T225052Z_3b7f14` `SUCCEEDED`, durée totale 424,52 s, transferts `docker cp` + `hdfs dfs -put` 84,22 s (débit moyen 9,85 Mo/s, min 7,40 / max 13,54 Mo/s), vérification HDFS avant publication 93,52 s, renommages 68,22 s, pic RSS Python 57,72 MiB ; HDFS utilisé +836 515 519 o (~797,8 MiB), 12 fichiers `raw/` + lookup, 48 722 602 lignes, 829 973 299 octets, manifeste `runs/run_20261225T225052Z_3b7f14/ingestion_manifest.json` ; vérification indépendante `verify_hdfs.py` : 110,61 s, 31 checks PASS ; seconde exécution `ALREADY_INGESTED` (89,82 s, 0 transfert, mtimes HDFS inchangés) ; conflit dans `raw/` refusé (`OverwriteConflictError`). Détails : `docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`. Limites restantes : voir rapport §6/§8 (démarrage JVM par commande CLI, pas de persistance après recréation retestée dans cette mission).

**Mise à jour Mission 005 (2026-12-28) — socle B par lots, sans règles de production :** `src/quality/` implémente l'harmonisation variante C → `canonical_v1` (20 champs canoniques nullables + 5 champs de provenance = 25 colonnes, `source_row_number` base 0), le profilage incrémental par lots (nulls, bornes, zones 264/265), la lecture/écriture bornée PyArrow (ZSTD), le téléchargement HDFS avec suppression systématique, la mécanique de partition/réconciliation pilotée par masques explicites (`raw_rows = valid_rows + rejected_rows`), une CLI d'échantillon borné (`--max-rows` obligatoire en HDFS) et la création idempotente des 5 répertoires HDFS dérivés (vides). Fixtures déterministes 12 lignes / 2 row groups et 18 tests unitaires (`18 passed`) ; échantillon HDFS borné 100 000 lignes / 2 lots (100 000 lues = 100 000 écrites localement, mur 4,411 s, pic RSS 144,07 MiB). **Aucun traitement B de production** : pas de règles D-05/D-06/D-14, pas de `trip_id`/features, pas d'écriture HDFS `staging/`/`clean/`/`quarantine/`, pas de manifeste `preparation_manifest.json`, pas de mesure des couches dérivées complètes (D-04 décidée le 2026-12-29 : deux configurations explicites, mesures restant à faire). Détails : `docs/reviews/mission005-batch-quality-report.md`, preuves `reports/evidence/mission005_batch_quality_2026-12-28.txt` (+ 3 JSON).

---

### 4.B — Préparation, harmonisation et qualité (par lots)

**Objectif :** transformer les originaux en enregistrements canoniques classés une et une seule fois en **valide** (avec flags éventuels) ou **rejeté** (avec motifs), produire les features de base et les comptages réconciliés, sans jamais charger les 48 722 602 lignes en RAM.

**Mise à jour Mission 009 (2026-12-29) — 4.B implémenté et exécuté :** politique `src/quality/policy.py` (D-05/D-06/D-14 : rejet minimal, flags, features, hash doublon) et CLI `src/quality/prepare_production.py` (lecture HDFS par fichier, lots 65 536 lignes, hash doublon en 2 passes/buckets disque bornés, publication temporaire puis renommage HDFS). Run `run_20261229T181713Z_m009_b` : 48 722 602 lus, 48 722 602 harmonisés, 48 720 153 valides, 2 449 rejetés, 13 710 295 valides flaggés, `staging`/`clean`/`quarantine` HDFS écrits (12 fichiers chacune), réconciliation complète, 813,1 s, pic RSS 247,6 MiB. Preuves : `reports/evidence/mission009_preparation_manifest.json`. Détails : `docs/reviews/mission009-production-pipeline-report.md`.

#### 4.B.1 Comparaison Java MapReduce sur HDFS vs Python/PyArrow par lots

| Critère | Java MapReduce sur HDFS | Python/PyArrow lisant/écrivant HDFS par lots |
|---|---|---|
| Lecture/écriture Parquet | Native via `parquet-hadoop` (PoC validé), fichiers HDFS lus par splits | PyArrow lit/écrit Parquet avec types exacts ; intégration HDFS à assurer via client/CLI/WebHDFS ou conteneur dédié (non validée à l'échelle) |
| Exécution | Distribuée sur YARN (mais limitée ici à 1 nœud, 2 vCores) | Processus Python unique (hôte ou conteneur pipeline), vectorisé par lot Arrow ; pas de distribution multi-nœuds |
| Règles qualité et quarantaine | Réécriture en Java des règles, sorties multiples (valides/rejets) plus lourdes à organiser, itérations plus coûteuses | Règles exprimables et testables rapidement, filtrage/classification et sorties séparées faciles ; nécessite de concevoir des opérations vectorisées ou des lots bornés |
| Mémoire | Bornée par split/row group et mémoire conteneur JVM ; mesurée ~319 MiB pour 1 map sur 100 000 lignes (PoC lecture seule) | Bornée si un seul fichier/row group/lot est traité à la fois et si les sorties sont écrites en continu ; **non mesurée** à l'échelle 2025 |
| Complexité | Build Maven hors image, jar shaded, code Java, schéma/évolutions plus rigides | Pipeline Python plus direct pour la qualité, les flags, les tests et la prévision ; risque de boucles ligne à ligne lentes si mal implémenté (préférer PyArrow/Arrow compute par lots) |
| Cohérence avec l'architecture | Intègre la préparation dans Hadoop/YARN | Cohérente avec le rôle Python d'orchestration/qualité et avec la préparation des formats (Option B) |
| Recommandation | Alternative valable si l'objectif est de tout exécuter dans Hadoop, ou si le volume futur dépasse la capacité d'un seul processus | **Retenue par D-03/D-13** : préparation/qualité Python/PyArrow par fichiers/row groups/lots, sortie `clean/` Parquet relue directement par Java MapReduce (Option A) |

**Pourquoi Python/PyArrow a été retenu pour B (D-03/D-13) :** la qualité est un traitement **ligne par ligne classifiant** avec de nombreuses règles évolutives (D-05/D-06/D-14), deux sorties (valide/rejeté) et des flags ; PyArrow permet de lire les colonnes typées et d'écrire du Parquet sans détour texte, avec des lots bornés. Hadoop reste indispensable pour les agrégats distribués (C) et pour démontrer l'écosystème demandé. Si l'Option A Java est retenue, Python écrit `clean/` en Parquet et Java le relit directement : il n'y a **pas** de conversion texte.

#### 4.B.2 Traitement par lots et maîtrise de la mémoire

Le corpus 2025 représente 48,7 M de lignes mais seulement 829 973 299 octets compressés (1 292 228 587 octets non compressés) : la difficulté est le **nombre de lignes** et la multiplicité des règles, pas un volume de plusieurs téraoctets. La règle est néanmoins absolue : **ne jamais matérialiser les 48,7 M de lignes en RAM**.

Approche proposée :

1. Itérer sur **un fichier source à la fois** (partition mensuelle), puis sur ses **row groups** ou des lots de taille bornée avec PyArrow (`ParquetFile.iter_batches(batch_size=...)` ou lecture d'un row group). La taille de lot est un paramètre à mesurer, pas une valeur figée dans cette étude.
2. Appliquer l'harmonisation et les règles avec des opérations colonnaires/vectorisées (PyArrow compute ou équivalent) sur chaque lot ; éviter les boucles Python ligne par ligne sur 48,7 M de lignes.
3. Écrire les sorties au fil de l'eau dans des fichiers Parquet partitionnés par mois/fichier et par type (`staging/`, `clean/`, `quarantine/`) via un répertoire temporaire puis renommage, ou en streaming HDFS selon le client retenu. Ne pas accumuler 12 mois en mémoire ni concaténer tous les lots avant écriture.
4. Conserver des compteurs incrémentaux par fichier, par motif de rejet et par flag, puis les recouper avec les métadonnées des Parquet produits et le manifeste.
5. Si un contrôle d'intégrité de sortie ou une lecture de validation est nécessaire, le faire en flux ou par lots, jamais par chargement complet d'une collection.

**Point d'attention HDFS :** l'écriture PyArrow directe vers HDFS nécessite un client compatible (`pyarrow.fs`/libhdfs) ou un passage par l'API WebHDFS/CLI via fichiers temporaires locaux. Cette intégration n'est pas encore testée dans le projet ; elle doit être choisie et mesurée (voir §4.D). Les fichiers d'un mois dérivé peuvent être plus volumineux que l'original compressé : prévoir de mesurer l'espace dans HDFS (D-04) et un pic disque local borné.

#### 4.B.3 Transformations de préparation

Les règles détaillées sont dans `docs/04-data-plan-and-contracts.md` ; **D-05, D-06 et D-14 sont décidées le 2026-12-29 et implémentées par la Mission 009** (rejet minimal, flags, `America/New_York`, provenance/hash candidat doublon). Le pipeline doit prévoir les opérations suivantes :

| Opération | Détail | Statut / décision |
|---|---|---|
| Harmonisation du schéma | Renommage des colonnes vers le schéma canonique (dont `Airport_fee` → `airport_fee`), typage int32/int64/double/string/timestamp, conservation des valeurs brutes, ajout de `schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version` | Conception ADR-005/`data-model.md` ; variante C seule active en 2025 |
| Politique temporelle | Fuseau métier `America/New_York` ; timestamps naïfs conservés tels quels ; buckets horaires en heure locale ; les deux occurrences de l'heure répétée du fall-back (11 687 pickups observés en 2025) sont **fusionnées dans le même bucket mural** ; 0 spring-forward observé ; pas de reconstruction d'instant UTC exact | **D-06 décidée** ; limite documentée |
| Nulls et domaines | Ne pas confondre null et zéro ; `passenger_count` nullable (11 611 894 nulls 2025, liés à `payment_type=0`), `dropoff_location_id` requis, IDs dans 1..265 ; anomalies nulles conservées avec flag, zones inconnues 264/265 flaguées | **D-05 implémentée en Mission 009** (`src/quality/policy.py`, `prepare_production.py`) |
| Statut des valeurs | Rejet minimal uniquement (timestamps obligatoires absents/invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période) ; anomalies suspectes (durées longues, distances/vitesses extrêmes, montants négatifs, valeurs nulles, zones inconnues) conservées avec flags ; chaque métrique a son propre sous-ensemble valide | **D-05 décidée** ; seuils configurables justifiés par profilage ; un flag n'est pas une preuve d'erreur |
| Features temporelles | `pickup_hour`/`hour_start`, `pickup_date`, `pickup_dow`, `pickup_month` en heure locale `America/New_York` (fall-back fusionné dans le bucket mural) | **D-06 implémentée en Mission 009** |
| Features de trajet | `duration_minutes = (dropoff - pickup)` en minutes ; `estimated_speed_mph = distance / (duration/60)` seulement si `duration_minutes > 0` et distance définie > 0, sinon `null` | Calcul déterministe ; seuils de flag D-05 configurables |
| `trip_id` / doublons | Provenance `source_file + source_row_number` ; hash déterministe = **détection de candidats doublons seulement**, aucune suppression automatique sans règle métier (1 doublon strict et 2 sur clé réduite observés en 2025) | **D-14 décidée** ; ingestion/publication idempotentes |
| Classification finale | Chaque ligne est classée **exactement une fois** : `is_valid=true` (avec `quality_flags` éventuels) ou `is_valid=false` avec au moins un motif dans `quarantine_reasons` | Contrat `docs/04` §5 |

**Sorties produites :**

- `staging/` : enregistrements harmonisés (toutes les lignes lues, avec provenance), avant ou avec décision de validité selon implémentation ; nécessaire à l'audit et à la reprise ;
- `clean/` : uniquement `is_valid=true`, avec features, flags et provenance ;
- `quarantine/` : uniquement `is_valid=false`, avec motifs, provenance et valeurs harmonisées (format Parquet recommandé, ou JSONL documenté) ;
- `runs/{run_id}/preparation_manifest.json` : paramètres, règles (versions/hash de configuration), comptages par fichier et par motif, comptages de sortie, réconciliation, statut.

#### 4.B.4 Une étape de séparation est-elle nécessaire ?

**Recommandation : oui, conserver une étape B distincte des jobs analytiques C (soumise à validation).** Justification :

1. **Définition unique de la validité** : Demande, Performance et OD doivent porter sur exactement le même ensemble `valid_rows` ; si chaque job appliquait ses propres règles, les comptages divergeraient et la réconciliation serait impossible.
2. **Quarantaine motivée** : une ligne rejetée doit être conservée avec ses motifs et sa provenance, jamais agrégée ; mieux vaut une seule sortie qualité qu'une logique de rejet dupliquée dans chaque mapper.
3. **Rejeu et audit** : on peut rejouer B avec une nouvelle version de règles, recompter, puis relancer C sans modifier le code des agrégats.
4. **Indépendance du choix Option A/B** : les contrats logiques d'entrée de C restent « trajets valides canoniques » ; seule la matérialisation change (Parquet propre pour A, TSV pour B).
5. **Réconciliation** : `raw_rows = valid_rows + rejected_rows` est produit et vérifié au niveau de B, puis `sum(agrégats) = valid_rows` au niveau de C.

**Contrôles qui peuvent rester dans les jobs C sans dupliquer la qualité :** troncature au grain analytique (`hour_start`, `period_start`), émission des valeurs additives (`trip_count=1`, sommes, compteurs), validation défensive de format des entrées (une ligne d'entrée mal formée ou non conforme au contrat doit faire échouer la tâche ou incrémenter un compteur d'anomalie, pas être ignorée silencieusement). Les règles bloquantes et les flags restent en B.

**Flux d'échange (historique de repli non retenu) :** **D-13** — aucune conversion texte de production dans le MVP. Si une contrainte externe future imposait Hadoop Streaming (nouvelle décision), une étape distincte de **conversion explicite Parquet → texte** écrirait `features/exchange/` à partir de `clean/` uniquement, avec comptage `exchange_rows`, format TSV recommandé par la Mission 002 (6,10× le Parquet sur 100 000 lignes, `\N` pour NULL). En Option A Java native retenue, cette étape n'existe pas.

---

### 4.C — Jobs analytiques Hadoop (Java MapReduce natif Parquet, Option A retenue)

**Objectif :** calculer les agrégats analytiques à partir des seuls trajets valides, sur Hadoop/YARN, selon des contrats logiques stables. **D-03/D-13 retiennent l'Option A Java MapReduce natif** (lecture directe Parquet via `ParquetInputFormat`, Job A Demande+Performance, Job B OD, 12 maps / 2 reduces mesurés en Mission 009) ; **closes définitivement (Mission 010)**, aucune condition externe. L'Option B est conservée comme contexte historique de repli.

**Mise à jour Mission 009 (2026-12-29) — 4.C implémenté et exécuté :** `jobs/analytics-mapreduce/` (Java 17, `parquet-hadoop 1.15.2`, `ParquetInputFormat` + projection) ; Job A `JobA` et Job B `JobB`, combiner additif, 2 reducers demandés (12 splits/maps par job). Run `run_20261229T1842Z_m009_c` : Job A `application_1798566101940_0001` SUCCEEDED 496,0 s, 1 430 167 clés, `sum(pickup_count)=sum(trip_count)=48 720 153` ; Job B `application_1798566101940_0002` SUCCEEDED 342,4 s, 4 349 888 clés OD, `sum(trip_count)=48 720 153` ; sorties JSONL 1 857 189 355 o. Validation en flux et contrôle indépendant Python/PyArrow réussis (tolérances flottantes documentées). Détails : `docs/reviews/mission009-production-pipeline-report.md`.

#### 4.C.1 Entrées et principes communs

- **Option A retenue (D-03/D-13)** : entrée = `clean/` Parquet valide, lue directement par `ParquetInputFormat`/`ReadSupport` avec projection des seules colonnes nécessaires. Le PoC Mission 002 a validé ce mécanisme sur YARN/Hadoop 3.5.0 (fixture 120 lignes + 100 000 lignes réelles, types et doubles exacts, projection 11/20 colonnes = -9,4 % d'octets lus). Les jobs analytiques Java sont **implémentés et exécutés (Mission 009)** dans `jobs/analytics-mapreduce/` ; les sorties analytiques sont structurées et documentées en JSONL, validées et publiées par Python.
- **Option B (repli historique non retenu)** : entrée = `features/exchange/` TSV produite depuis `clean/` ; les mappers Python recevraient une ligne texte par trajet valide. Hors MVP.
- Dans les deux cas, le contrat logique d'entrée est identique : uniquement les enregistrements `is_valid=true`, avec `pickup_datetime`, `dropoff_datetime`, `pickup_location_id`, `dropoff_location_id`, `duration_minutes`, `trip_distance_mi`, `estimated_speed_mph`, `quality_flags`. Les identifiants hors 1..265 et les champs requis manquants sont déjà en quarantaine.
- Chaque job vérifie défensivement le format de ses entrées : une ligne non conforme au contrat fait échouer la tâche ou incrémente un compteur d'anomalie ; elle n'est jamais ignorée en silence.

#### 4.C.2 Architecture retenue des transformations (D-03/D-07)

**Job A (retenu) — Demande observée + Performance**

| Élément | Proposition |
|---|---|
| Entrée | Trajets valides de `clean/` en Parquet, lus directement par `ParquetInputFormat` (Option A, D-13) |
| Clé | `(hour_start, pickup_location_id)` — `hour_start` = pickup tronqué au début d'heure en heure locale `America/New_York` (D-06 : fall-back fusionné dans le bucket mural) |
| Valeur intermédiaire | Compteurs et sommes additifs : `pickup_count=1`, `trip_count=1`, `sum_duration_min`, `sum_distance_mi`, `speed_valid_count` (1 si vitesse définie), `sum_speed_mph`, `flagged_count` (1 si `quality_flags` non vide) |
| Mapper | Pour chaque trajet valide, calcule `hour_start`, extrait les champs et émet une valeur additive. N'émet **jamais** de moyenne ni de médiane |
| Combiner | Candidat : somme des champs additifs uniquement ; ne change pas le contrat de sortie ; à tester/mesurer avant activation par défaut |
| Reducer | Somme tous les champs additifs par clé, puis calcule `mean_duration_min = sum_duration_min / trip_count`, `mean_distance_mi = sum_distance_mi / trip_count`, `mean_speed_mph = sum_speed_mph / speed_valid_count` (ou `null` si `speed_valid_count=0`) |
| Sorties logiques | Un document `demand_hourly_zone` et un document `performance_hourly_zone` par clé (deux sorties logiques distinctes ; le reducer peut écrire les deux) |
| Médiane | `median_duration_min=null` dans le MVP (D-07) ; jamais d'approximation silencieuse |
| Invariant | Pour chaque clé, `demand.pickup_count == performance.trip_count` ; somme des `trip_count` = `valid_rows` si toutes les lignes valides sont émises |

La clé étant identique, Demande et Performance sont calculées dans le **même Job A** (D-03) : le mapper émet une valeur composite additive et le reducer écrit les deux agrégats. Aucune variante à clés préfixées n'est retenue dans le MVP ; elle ne serait considérée que si le barème imposait une contrainte contraire (escalade D-03).

**Job B (retenu) — Flux origine-destination**

| Élément | Proposition |
|---|---|
| Entrée | Trajets valides de `clean/` en Parquet (même source que Job A, D-13) |
| Clé | `(period_grain, period_start, pickup_location_id, dropoff_location_id)` ; `period_grain=day` **décidé par D-07** |
| Valeur intermédiaire | `{"trip_count": 1}` |
| Mapper | Tronque le pickup au début de la période retenue et émet un compteur par couple origine-destination |
| Combiner | Candidat : somme des `trip_count` |
| Reducer | Somme des `trip_count` par clé ; émet un document `od_flows` |
| Contraintes | Cardinalité potentiellement élevée et skew sur les paires fréquentes ; ne pas supposer que cette clé doit partager le partitionnement des clés horaires ; nombre de reducers à mesurer |

**Variante composite (non retenue par D-03 ; toute révision relèverait d'une nouvelle décision documentée).** Un job unique à clés préfixées `D|`, `P|`, `O|` pourrait regrouper les trois sorties logiques dans un seul job ; il concentrerait toutes les clés (dont les clés OD très cardinales) dans le même espace de partitionnement. Les contrats logiques et les sorties resteraient inchangés. Son adoption éventuelle exigerait une contrainte académique confirmée et une nouvelle décision documentée.

**Job pilote WordCount Java (hors analytics).** `org.nycmobility.WordCount`, jar `nyc-mobility-wordcount.jar`, corpus texte HDFS, validation Java/YARN/HDFS uniquement. Il ne produit aucun agrégat ; **implémenté, compilé et exécuté le 2026-12-25 (Mission 004, T019a : `application_1798188482141_0008` `SUCCEEDED`, sortie conforme sous `/data/nyc_mobility/validation/wordcount/`)**.

**Médiane exacte (hors MVP, D-07).** Non additive, elle exigerait de regrouper les durées par clé (shuffle supplémentaire ou job dédié). **D-07 décide `median_duration_min = null` dans le MVP** ; aucune approximation silencieuse.

#### 4.C.3 Format de sortie des jobs (D-13)

- Écrire dans HDFS sous `/data/nyc_mobility/aggregates/{dataset_version}/{run_id}/<collection>/` (ou sous-répertoire équivalent par run/attempt, conformément à ADR-003 « agrégats par run ») ; ne jamais écraser une sortie réussie d'un autre run.
- **D-13 décide** des sorties analytiques **structurées et documentées, compatibles avec la validation/publication Python** ; **JSON Lines UTF-8** (un document par ligne, sans tableau englobant, plus simple à lire par lots et à valider ligne par ligne) est possible pour les agrégats intermédiaires si les contrats existants le prévoient. Les champs et clés logiques sont ceux de `docs/04-data-plan-and-contracts.md` et `docs/06-data-schemas-and-api.md` ; chaque document porte `run_id`, `dataset_version` et, pour les dates/heures, le format ISO et `timezone` cohérents avec D-06 (`America/New_York`, heure locale sans offset).
- Un marqueur `_SUCCESS` Hadoop et un comptage de lignes par fichier sont exigés ; les fichiers `part-*` sont listés dans le manifeste de run. Un format binaire (Parquet) reste possible si un besoin de performance est mesuré, mais JSONL reste le candidat le plus simple pour l'étape de publication.
- Précision numérique : format décimal fixe documenté pour les flottants ; les sommes de flottants n'étant pas strictement associatives, une tolérance de réconciliation ou une représentation déterministe (arrondi/micro-unités) doit être fixée avant de promettre un déterminisme à l'octet.
- Compteurs Hadoop à collecter : lignes lues, lignes valides émises, lignes mal formées, octets lus/écrits, temps CPU/mémoire par tâche, nombre de mappers/reducers, clés traitées, taille de sortie.

#### 4.C.4 Dimensionnement des mappers et reducers : méthode et mesures

**Principe : aucun nombre n'est figé a priori** (D-03/D-04). Les nombres de tâches découlent des splits Hadoop, de la configuration YARN, de mesures de mémoire/temps, de la cardinalité et du skew. Le nombre de **fonctions logiques** (Demande, Performance, OD) n'est pas le nombre de **tâches** Hadoop.

**Mesures réellement disponibles (Mission 002, PoC de lecture map-only — pas un job analytique) :**

| Mesure | Fixture 120 lignes | Échantillon réel 100 000 lignes |
|---|---:|---:|
| Splits / map tasks | 1 / 1 | 1 / 1 |
| Lignes lues / sorties | 120 / 120 | 100 000 / 100 000 |
| Octets Parquet lus (`parquet.bytesread`) | 11 194 → 7 815 avec projection (-30,2 %) | 1 953 372 → 1 769 605 avec projection (-9,4 %) |
| Mémoire physique pic map | ~226 MiB (236 695 552 o) | ~319 MiB (334 680 064 o) |
| CPU map cumulé | 4 320 ms | 8 220 ms |
| Temps mural du job (incl. démarrage YARN) | 48,3 s | 46,8 s |

Lecture honnête : ces mesures valident la lecture Parquet native et donnent un ordre de grandeur de la mémoire d'une JVM map sur **un seul split** ; le temps mural est dominé par l'ordonnancement YARN et n'est pas extrapolable aux 48,7 M de lignes. Aucune mesure n'existe pour un job avec shuffle/reduce, pour un répertoire de 12 fichiers, pour plusieurs splits ou pour plusieurs tâches concurrentes.

**Facteurs de dimensionnement :**

1. **Nombre de tâches mapper (indicatif, déduit de la configuration, non mesuré)** : Hadoop découpe l'entrée par splits déterminés par les blocs HDFS (128 MiB ici) et le format d'entrée. Les 12 fichiers 2025 font 56,4–74,2 MiB, donc chacun tient dans un bloc de 128 MiB : avec la configuration par défaut, on peut s'attendre à environ **1 split par fichier, soit jusqu'à 12 map tasks** pour un job lisant les 12 fichiers en une soumission (valeur déduite des tailles et de `dfs.blocksize`, pas d'une exécution réelle). Un job peut aussi être lancé par mois/fichier pour borner le périmètre. Le nombre exact dépendra du format d'entrée, des row groups, de `mapreduce.input.fileinputformat.split.maxsize` et de la stratégie d'entrée ; il devra être observé sur le compteur `Launched map tasks`. Ne pas confondre 12 fichiers avec 12 mappers « obligatoires ».
2. **Parallélisme réel** : YARN est configuré avec **4096 Mo et 2 vCores** sur un seul NodeManager. Au plus 2 conteneurs consomment du CPU simultanément (voir contraintes D-04). Les 12 map tasks éventuelles s'exécutent donc en vagues ; le coût de démarrage YARN (observé ~47–48 s sur les deux jobs PoC) peut représenter une part importante du temps sur de petits volumes. Il faudra mesurer l'effet du découpage (par mois vs annuel, tâches plus ou moins nombreuses) avant de conclure.
3. **Mémoire des mappers** : la mémoire d'une map doit être fixée à partir du pic mesuré sur un volume représentatif (fichier complet, plusieurs row groups) avec une marge pour le conteneur/JVM, et non à partir des seuls 319 MiB du PoC. La valeur `mapreduce.map.memory.mb` et le heap JVM associé sont des paramètres à déterminer par mesure ; le nombre de maps concurrentes est alors borné par `min(2 vCores, floor(4096 Mo / mémoire par conteneur))`, sans surallocation.
4. **Mémoire des reducers** : le reducer agrège une clé à la fois en mode flux (accumulateurs constants), mais la mémoire peut augmenter avec les buffers de sortie, le combiner en mémoire s'il est personnalisé, et la taille des valeurs. Pour OD, la cardinalité et le skew sont les risques principaux ; il faut mesurer le pic des reduce tasks sur les données réelles (ou un échantillon représentatif) avant de fixer `mapreduce.reduce.memory.mb`.
5. **Nombre de tâches reducer** : `mapreduce.job.reduces` est un paramètre d'exécution. Sans réglage, Hadoop utilise une tâche par défaut ; ce n'est pas une décision de conception. Avec 2 vCores, un protocole expérimental minimal doit comparer 1 et 2 tâches reducer (les deux seules valeurs correspondant aux emplacements CPU disponibles) puis n'augmenter que si un problème mesuré de skew/volume le justifie ; chaque essai doit relever temps mural, temps par tâche, mémoire, taille de sortie et compteurs. Le gain éventuel de plus de 2 reducers (réduction de la taille des partitions) doit être démontré, pas supposé.
6. **Combiner** : réduire le shuffle peut aider, mais son activation doit être testée (cohérence des sorties, temps). Il ne remplace pas le reducer logique.
7. **Partitionnement et skew** : le partitionneur par défaut (hash) répartit les clés ; un partitionneur personnalisé n'est justifié que si les métriques montrent une tâche reducer anormalement lente ou volumineuse. Les zones très actives et paires OD majeures devront être observées sur les compteurs par tâche.

**Protocole de mesure requis avant de fixer les paramètres (non exécuté) :** (a) fixtures unitaires ; (b) échantillon borné (par ex. 100 000 lignes déjà utilisable pour les tests de contrat) ; (c) un fichier mensuel complet ; (d) les 12 fichiers ; mesurer temps mural, CPU, pic mémoire map/reduce, octets HDFS lus/écrits, compteurs de lignes, taille des sorties et durée de chaque phase ; répéter dans les mêmes conditions et rapporter la variabilité. Aucune extrapolation ne doit être présentée comme une mesure. Si les mesures montrent qu'un seul nœud avec 2 vCores ne justifie pas plus d'une tâche reducer, ce sera une conclusion mesurée, pas une règle arbitraire.

---

### 4.D — Rôle de Python : orchestration, HDFS, validation, exploitation

**Principe directeur :** Python **orchestre** le pipeline ; Hadoop/YARN **exécute** les agrégats. Soumettre un job avec `hadoop jar` ou `hadoop streaming` ne signifie pas que Python exécute le MapReduce : le calcul est réalisé dans les conteneurs YARN, par la JVM Hadoop (Option A) ou les processus Streaming (Option B). Python ne doit ni recalculer les agrégats en local pour remplacer Hadoop, ni déclencher un job Hadoop pendant une requête API.

**Responsabilités de Python :**

| Responsabilité | Détail | Ce que Python ne fait pas |
|---|---|---|
| Ingestion (A) | Vérifier les fichiers locaux, calculer tailles/SHA-256, copier dans HDFS, écrire le manifeste | Modifier les fichiers bruts |
| Préparation/qualité (B) | Lire les Parquet par lots, harmoniser, classifier valide/rejeté, écrire `staging/`, `clean/`, `quarantine/`, features et comptages | Charger 48,7 M de lignes en RAM |
| Conversion échange (repli historique non retenu) | Non utilisée dans le MVP (D-13 : lecture directe Parquet) ; ne serait implémentée que par nouvelle décision documentée | Convertir les 48,7 M de lignes en texte ou laisser Streaming lire Parquet en production |
| Orchestration des jobs (C) | Créer les répertoires HDFS, préparer les arguments, soumettre le job, suivre YARN, collecter logs/compteurs, gérer timeouts et échecs | Allouer elle-même les conteneurs (c'est YARN) ou calculer les agrégats |
| Lecture/validation HDFS | Lister les sorties, vérifier `_SUCCESS`, tailles, compteurs, lignes JSONL, réconciliation | Charger une sortie complète en RAM si elle est volumineuse |
| Publication (E) | Lire les agrégats par lots, valider les clés, upsert idempotent MongoDB, mettre à jour `pipeline_runs` | Faire de MongoDB la source des lignes brutes |
| Prévision (Phase 5) | Construire les séries depuis les agrégats de demande validés, baseline, split chronologique, modèle candidat, évaluation | Relire les 48,7 M de lignes brutes ou utiliser des données futures |
| Préparation applicative | Charger le référentiel `zones`, préparer les métadonnées et paramètres de l'application | Exécuter MapReduce à la demande du dashboard |

#### 4.D.1 Accès HDFS depuis Python : comparaison des clients

| Approche | Fonctionnement | Avantages | Limites / coûts | Usage recommandé |
|---|---|---|---|---|
| **WebHDFS (REST HTTP)** | API HTTP du NameNode/DataNode sur le port 9870 (loopback), activée dans `docker/hadoop/conf` ; opérations `GETFILESTATUS`, `LISTSTATUS`, `OPEN`, `CREATE`, `RENAME`, `GETFILECHECKSUM`, etc. | Aucune bibliothèque native/JVM ; utilisable depuis Python hôte avec `urllib`/`requests` ou un client HTTP ; adapté aux métadonnées, statuts et lectures en flux de petits fichiers ; le client peut suivre les redirections DataNode | Latence HTTP par appel ; le débit sur gros fichiers et les écritures multi-blocs ne sont pas mesurés ici ; création de fichier en deux étapes (redirection) ; pas d'authentification en profil local | **Par défaut pour les métadonnées, statuts YARN/HDFS et lectures bornées des sorties d'agrégats** ; à mesurer avant d'utiliser pour de gros volumes |
| **Client HDFS natif / CLI (`hdfs dfs`)** | Commandes `hdfs dfs -put/-get/-cat/-ls/-checksum/-mkdir/-mv` exécutées dans le conteneur Hadoop (`docker exec nyc-mobility-hadoop ...`) ; équivalent d'un client Java HDFS | Débit natif et comportement identique à Hadoop ; adapté aux transferts en masse des 12 fichiers et aux opérations de renommage/checksum ; pas de dépendance Python supplémentaire | Nécessite l'accès Docker au conteneur ; coût de démarrage JVM par commande (constaté jusqu'à 9–24 s par appel lors des anciens healthchecks `hdfs dfs`/`hdfs dfsadmin` de la Mission 001) ; à ne pas appeler en boucle par ligne/lot | **Chargements en masse (raw/reference), vérifications/renommages HDFS et copie des jars** ; regrouper les commandes pour amortir la JVM |
| **`libhdfs` / client HDFS Python (PyArrow `HadoopFileSystem`, bibliothèques tierces)** | Liaison native JVM/libhdfs ou bibliothèque Python s'appuyant sur Hadoop | Lecture/écriture directe depuis PyArrow, débit potentiellement élevé | Dépendance native à installer et maintenir (hors hôte/venv actuel), compatibilité versions Hadoop/Java à vérifier, non testé dans le projet ; risque de complexité inutile | **Non retenu par défaut** ; à évaluer seulement si un besoin de débit démontré le justifie |
| **Autres (Java API directe, NFS/passerelle HDFS, scripts shell)** | Client Java hors Python, montage NFS, scripts shell | Peuvent être utiles à un autre niveau | Ajout de service/dépendance ou perte de portabilité ; Java API n'est pas Python | Non retenus pour l'orchestration Python |

**Recommandation de conception (choix d'implémentation, non tranché par D-01..D-16) :** encapsuler les accès HDFS dans un **adaptateur étroit** (liste/statut, lecture en flux, création/upload, renommage, checksum, suppression contrôlée) et combiner WebHDFS (métadonnées/lecture bornée) avec le CLI HDFS dans le conteneur (transferts en masse/soumission) sans introduire `libhdfs`. Ce choix évite une nouvelle dépendance et reste compatible avec la stack Docker stabilisée ; ses performances réelles (débit WebHDFS vs CLI, temps de démarrage JVM) devront être mesurées avant de traiter les 12 fichiers. Un futur conteneur pipeline dédié (avec PyArrow et client HDFS) pourrait regrouper ces dépendances, mais il ne doit pas être ajouté sans décision et sans test.

#### 4.D.2 Soumission, allocation et suivi des jobs

1. **Soumission** : l'orchestrateur copie le jar shaded (ou les scripts Streaming) dans le conteneur si nécessaire, puis soumet via `docker exec nyc-mobility-hadoop hadoop jar ...` (ou commande Streaming). La commande retourne un identifiant d'application YARN (`application_...`) et/ou un job ID (`job_...`).
2. **Allocation** : l'orchestrateur choisit les paramètres de configuration (mémoire demandée, nombre de reducers, chemins, éventuelle file YARN) ; **YARN alloue effectivement les conteneurs** selon ses 4096 Mo / 2 vCores et la politique du scheduler. Python ne « répartit » pas les données et ne lance pas de tâches à la place du ResourceManager.
3. **Suivi** : interroger l'API REST du ResourceManager (`http://127.0.0.1:8088/ws/v1/cluster/apps/{app_id}`) ou `yarn application -status` avec une fréquence raisonnable et un timeout global ; enregistrer l'état (`RUNNING`, `ACCEPTED`, `FINISHED`), la durée et l'état final. En cas de succès, vérifier en plus le marqueur `_SUCCESS` et les fichiers de sortie.
4. **Échecs** : si l'application échoue, est tuée ou dépasse le timeout, récupérer les diagnostics (`yarn logs -applicationId ...`, compteurs, stderr), les archiver sous `runs/{run_id}/logs/`, marquer le run `FAILED`, ne pas publier. Les tâches Hadoop peuvent être retentées par YARN pour des échecs transitoires (comportement standard) ; l'orchestrateur ne doit pas masquer un échec définitif.
5. **Relance** : une relance crée un nouveau répertoire de sortie (run ou tentative différents) ; ne jamais écraser une sortie réussie. Le nombre de tentatives de l'orchestrateur est borné et explicite ; une relance après correction de code ou de configuration est un nouveau run/une nouvelle version publiée. Ne pas réutiliser un répertoire de sortie HDFS existant.
6. **Idempotence** : un run déjà `SUCCEEDED` avec sorties et manifeste valides n'est pas relancé implicitement ; si aucun fichier n'a changé et que la même version est demandée, le pipeline peut constater le résultat existant et l'ignorer proprement.

#### 4.D.3 Analyses complémentaires, prévision et préparation applicative

- **Contrôles indépendants** : sur un échantillon borné, Python peut recalculer les comptages/sommes/moyennes avec DuckDB/Pandas local pour réconcilier les sorties Hadoop (outil de test, pas substitut au job). DuckDB reste l'outil de profilage/validation locale.
- **Prévision (implémentée en Mission 014)** : séries horaires par zone depuis `demand_hourly_zone` (MongoDB, run actif), pas depuis les 48,7 M de lignes brutes ; grille murale `America/New_York` avec DST, heure absente = `NaN` jamais zéro ; split chronologique strict train 2025-01→2025-08 / validation 2025-09→2025-10 / test 2025-11→2025-12 ; horizon 24 h ; baselines naïve (t-24 h) et saisonnière (t-168 h) évaluées sur le même masque commun ; modèle `seasonal_blend_v1` (`seasonal_profile_blend`, profil zone×heure×jour lissé + lag hebdomadaire poids 0,3) sélectionné sur validation uniquement ; contrôles anti-leakage 9/9 ; publication versionnée/idempotente dans `forecast_hourly_zone` (6 288 documents, origine 2025-10-31T23:00, cibles 2025-11-01, prévision rétrospective 2025 — aucune prévision 2026) ; API `/api/v1/analytics/forecast` + vue Forecast. Détails : `docs/reviews/mission014-forecasting-report.md`.
- **Préparation applicative** : charger le référentiel `zones` (265 lignes) dans MongoDB, préparer les métadonnées de run et les paramètres d'affichage ; aucune agrégation lourde n'est déléguée au dashboard.
- **Séparation des rôles** : l'orchestration Python peut planifier et relancer des jobs batch (manuellement ou via un ordonnanceur), mais l'interaction utilisateur ne déclenche que des lectures API. Le pipeline n'a pas de composant de streaming temps réel.

---

### 4.E — Publication des agrégats HDFS vers MongoDB

**Objectif :** publier les agrégats validés dans MongoDB, source de vérité analytique de service, de manière idempotente, versionnée et sans exposer de résultats partiels ou issus d'un job échoué.

**Mise à jour Mission 009 (2026-12-29) — 4.E implémenté et exécuté :** `src/analytics/publish_mongodb.py` refuse tout manifeste non `SUCCEEDED`/non réconcilié, crée les index D-08, charge `zones` (265), streame les JSONL HDFS validés et upsert par `_id` logique stable ; `pipeline_runs` passe `RUNNING` puis `SUCCEEDED` après vérification des comptages par collection/version ; un autre run pour une version déjà publiée est refusé par défaut. Première publication `run_20261229T1842Z_m009_c` dans `nyc_mobility` : 1 430 167 demand, 1 430 167 performance, 4 349 888 od_flows, 265 zones, réexécution idempotente vérifiée. Détails et limites : `docs/reviews/mission009-production-pipeline-report.md`.

#### 4.E.1 Entrées et contrôles avant écriture

1. **Manifeste et statut** : vérifier que le run C est `SUCCEEDED`, que les marqueurs `_SUCCESS` existent pour chaque sortie et que les compteurs du manifeste sont présents.
2. **Validation des sorties HDFS** : lire les fichiers JSONL en flux (WebHDFS/CLI), vérifier le format de chaque ligne, les champs obligatoires, les types, l'unicité des clés logiques dans le fichier, l'absence de valeurs impossibles (comptages négatifs, moyennes incohérentes) et les comptages totaux. Cette validation se fait avant toute écriture MongoDB.
3. **Réconciliation** : `sum(demand.pickup_count) = sum(performance.trip_count) = sum(od_flows.trip_count) = valid_rows` lorsque tous les traitements émettent toutes les lignes valides ; `raw_rows = valid_rows + rejected_rows` vérifié depuis B ; toute différence non expliquée bloque la publication.
4. **Référentiel** : publier/actualiser `zones` depuis `reference/taxi_zone_lookup/` (upsert par `location_id`), ou vérifier qu'il est déjà à jour pour la version.

#### 4.E.2 Collections et documents (rappel des contrats)

Les schémas détaillés et exemples sont dans `docs/06-data-schemas-and-api.md` et `contracts/mongodb-collections.md`. Aucun schéma nouveau n'est décidé ici.

| Collection | Clé logique / `_id` | Contenu principal | Versionnement |
|---|---|---|---|
| `pipeline_runs` | `run_id` | `dataset_version`, statut, dates, versions code/config, comptages, métriques par étape, erreurs | Un document par exécution |
| `zones` | `location_id` | `borough`, `zone`, `service_zone` | Référentiel partagé, mis à jour par upsert |
| `demand_hourly_zone` | `dataset_version\|hour_start\|pickup_location_id` | `pickup_count`, `timezone`, `run_id`, `dataset_version` | Upsert par clé logique |
| `performance_hourly_zone` | `dataset_version\|hour_start\|pickup_location_id` | compteurs/sommes/moyennes, `median_duration_min=null` dans le MVP (D-07), `flagged_count`, `run_id`, `dataset_version` | Upsert par clé logique |
| `od_flows` | `dataset_version\|period_grain\|period_start\|pickup\|dropoff` | `trip_count`, `period_grain`, `run_id`, `dataset_version` | Upsert par clé logique |
| `forecast_hourly_zone` | `dataset_version\|model_version\|target_hour\|pickup_location_id` | `predicted_pickups`, `model_version`, `model_type`, `forecast_origin`, `forecast_timestamp`, `horizon_hour`, `generated_at`, `training_start`, `training_end`, `model_params`, `run_id`, `dataset_version` | Insert/noop/refus si conflit (remplacement explicite seulement), clé logique unique + index de lecture |

Index ciblés : ceux de `docs/06` §1.3 (unicité des clés, filtres `dataset_version`/zone/temps), alignés sur les contrats existants, créés par la Mission 009 et validés par `explain("executionStats")` sur 8 requêtes représentatives (toutes IXSCAN) ; revalidation faite en Mission 011 sur 9 requêtes API réelles (`reports/evidence/mission011_mongodb_explain.json`) ; index `forecast_hourly_zone` créés et validés en Mission 014 (`forecast_unique_logical_key`, `forecast_query_by_run_target`, `forecast_latest_model`, `explain` IXSCAN, `reports/evidence/mission014/forecast-publication-manifest.json`). Aucune ligne brute n'est copiée dans MongoDB.

#### 4.E.3 Modes d'écriture et activation d'un run

- **Lecture HDFS par lots** puis **upserts groupés** (par exemple par paquets bornés de documents, taille à mesurer) : ne pas charger une collection entière en mémoire ; réessayer les lots échoués de façon idempotente.
- **Ordre** : créer/mettre à jour `pipeline_runs` en statut `RUNNING` avec les compteurs d'étapes, publier les collections analytiques, vérifier les comptages MongoDB (`count_documents` filtré par version/run, échantillons, agrégations de contrôle), puis passer le run à `SUCCEEDED` et l'activer.
- **Versionnement et résultats partiels (implémenté en Mission 009, `publish_mongodb.py`)** : ne jamais écraser une version déjà active. Chaque publication qui peut modifier les données doit utiliser un **nouveau `dataset_version` (ou une version de publication dédiée)** ; les documents d'un run échoué restent marqués par leur `dataset_version`/`run_id` non active et ne sont pas servis. L'API détermine le run actif comme le dernier run `SUCCEEDED` (index `{status: 1, started_at: -1}`) et filtre les collections par la version correspondante. En pratique, le publisher **refuse d'écrire un autre `run_id` pour une `dataset_version` déjà publiée avec succès** (`--allow-new-run-same-version` permet de l'autoriser explicitement) ; une **réexécution du même `run_id` est autorisée et idempotente** (upserts sur `_id` logique, comptages revérifiés) — vérifié par la réexécution Mission 009. Après validation complète des sorties HDFS puis en cas de crash pendant l'upsert, relancer la même publication restaure l'état. Une alternative plus lourde (collections temporaires puis bascule) n'est justifiée que si le besoin d'écraser une version active est démontré.
- **Job échoué** : aucun passage à `SUCCEEDED`, aucune activation ; si des écritures partielles ont eu lieu dans une version non active, elles restent invisibles et peuvent être conservées pour diagnostic ou nettoyées lors d'un run ultérieur. Le manifeste HDFS et les logs YARN sont conservés.
- **Publication interrompue** : relancer la publication (même run ou nouvelle tentative) est idempotent grâce aux upserts sur clé logique ; les comptages sont revérifiés avant l'activation. Ne jamais marquer `SUCCEEDED` avant la fin de toutes les collections.
- **MongoDB indisponible** : la publication échoue proprement (statut `FAILED` non activé), avec réessais bornés/backoff ; les agrégats restent dans HDFS et pourront être republiés sans relancer Hadoop si les sorties sont valides.

#### 4.E.4 Comportement vis-à-vis de Redis

- La publication écrit **d'abord MongoDB**. Redis n'est jamais une étape obligatoire de la publication : si Redis est indisponible, l'orchestrateur journalise l'avertissement, poursuit la publication MongoDB et n'échoue pas le run pour cette raison.
- Après activation d'une nouvelle version, les nouvelles clés Redis sont naturellement distinctes par `dataset_version` et **`run_id` actif** (D-10 : clé `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}`, TTL initial 300 s). Si une même version active est corrigée (cas à éviter, voir ci-dessus), un nouveau `run_id` actif produit de nouvelles clés ; les anciennes expirent par TTL ou peuvent être supprimées à la publication.
- Lorsque Redis revient, les premières requêtes de la nouvelle version sont des **miss** puis sont recalculées depuis MongoDB ; le cache se repeuple paresseusement. Aucune donnée critique ne doit dépendre d'une clé Redis.

---

### 4.F — Flux complet jusqu'au frontend

#### 4.F.1 Séquence de lecture API / cache / dashboard

```text
Dashboard
   │  GET /api/v1/analytics/... (filtres validés côté API)
   ▼
API backend
   │  1. résoudre dataset_version/run actif (pipeline_runs SUCCEEDED)
   │  2. construire la clé normalisée nyc-mob:{dataset_version}:{run_id}:{endpoint}:{params} (D-10)
   ▼
Redis (cache-aside)
   ├── HIT  : retourner le payload + meta.cached=true
   └── MISS : lire MongoDB (filtre dataset_version actif, agrégations légères)
              ├── succès : écrire Redis avec TTL initial 300 s (best effort), retourner cached=false
              └── Redis indisponible/erreur : ignorer le cache, servir MongoDB,
                  cached=false ; jamais d'erreur 5xx due à Redis seul
   │
   ▼
MongoDB indisponible → 503 structuré ; sinon réponse JSON avec meta (dataset_version,
run_id, timezone, data_period, cached, warnings « demande observée »)
```

#### 4.F.2 Règles de service

1. **Aucun MapReduce lourd à l'interaction** : le dashboard ne lit que l'API ; l'API ne lit que Redis et MongoDB. Les agrégats et prévisions sont calculés par le pipeline batch en amont, pas à la demande.
2. **Agrégations légères uniquement** : les filtres par période/zone/borough et les rollups s'appuient sur les sommes et comptages stockés (`sum / count`, jamais moyenne de moyennes) ; les index sont validés par `explain` (D-08). Les filtres sont bornés et validés (dates, zones 1..265, pagination).
3. **Provenance et honnêteté** : chaque réponse porte `dataset_version`, `run_id`, `timezone`, `data_period`, `cached` et les avertissements, notamment « demande observée » (ADR-002).
4. **Dégradation contrôlée** : Redis indisponible → fallback MongoDB, `cached=false` ; MongoDB indisponible → 503 structuré ; les erreurs de validation → 400 ; zone inexistante → 404 ; aucune prévision publiée → 404 `FORECAST_NOT_FOUND` (prévision disponible uniquement pour la fenêtre publiée, ex. 2025-11-01, avec avertissement obligatoire 2025≠2026).
5. **Fraîcheur** : la mise à jour des données se fait par un nouveau run batch et une nouvelle publication activée ; le dashboard affiche la version/le run actif. Il n'y a pas de promesse temps réel.
6. **Cache obligatoire en démonstration** : Redis est requis pour la démonstration et **montre depuis la Mission 012** miss/hit, TTL 300 s, invalidation/versionnement par `run_id` et fallback MongoDB ; son bénéfice réel a été mesuré avec l'API et des requêtes réelles (D-10, `reports/evidence/mission012-redis-benchmark.json`) : gain médian de 22,7 % à 95,1 % selon l'endpoint, sans gain sur les requêtes très courtes (`demand`/`performance` zone, coût des métadonnées run actif et référentiel zones avant lecture cache) — consigné honnêtement, aucun gain simulé.

---

## 5. Diagramme du pipeline

Vue Mermaid de bout en bout (les nœuds Option B/échange sont conservés comme contexte historique de repli ; **D-03/D-13 retiennent l'Option A Java native**, seule branche exécutée dans le MVP) :

```mermaid
flowchart TB
    subgraph SRC["Sources locales non versionnées"]
        PARQUET["12 fichiers Parquet 2025<br/>48 722 602 lignes · variante C"]
        LOOKUP["Taxi Zone Lookup CSV<br/>265 zones"]
    end

    subgraph ING["A — Ingestion HDFS (Python)"]
        CTRL["Contrôles<br/>taille · schéma · lignes · SHA-256"]
    end

    subgraph HDFS1["HDFS — couches de préparation"]
        RAW["raw/ Parquet originaux immuables<br/>reference/ lookup"]
        STAGING["staging/ harmonisé (Parquet)"]
        CLEAN["clean/ valide + flags + features (Parquet)"]
        QUAR["quarantine/ rejeté + motifs (Parquet/JSONL)"]
    end

    subgraph PREP["B — Préparation & qualité (Python/PyArrow par lots)"]
        QUAL["Harmonisation + règles qualité<br/>un fichier / row group / lot à la fois"]
    end

    subgraph C["C — Agrégats Hadoop/YARN (D-03/D-13 : Option A Java native retenue)"]
        OPTA["Option A retenue et exécutée — Java MapReduce natif Parquet<br/>(D-03/D-13 closes Mission 010)"]
        EXCH["Option B — conversion TSV<br/>features/exchange/ (repli historique)"]
        OPTB["Option B — Hadoop Streaming Python (repli)"]
        EXCH -.-> OPTB
        JOBA["Job A retenu<br/>Demande + Performance"]
        JOBB["Job B retenu<br/>Flux OD"]
        OPTA -.-> JOBA
        OPTA -.-> JOBB
        OPTB -.-> JOBA
        OPTB -.-> JOBB
    end

    subgraph OUT["HDFS — sorties & traçabilité"]
        AGG["aggregates/{dataset_version}/{run_id}/<br/>sorties structurées (JSONL possible, D-13)"]
        RUNS["runs/{run_id}/ manifestes · logs · compteurs"]
    end

    subgraph PUB["D/E — Python : validation & publication"]
        VALID["Contrôles sorties HDFS<br/>_SUCCESS · réconciliation"]
        PUBLISH["Publication idempotente MongoDB<br/>upserts par lots · activation du run"]
        FC["Prévision Python<br/>baseline / modèle candidat"]
    end

    subgraph DATA["Persistance analytique de service"]
        MONGO[("MongoDB<br/>source de vérité analytique")]
    end

    subgraph SERV["F — Service de lecture"]
        REDIS[("Redis<br/>cache-aside volatile")]
        API["API FastAPI (D-09)<br/>validation · agrégations légères"]
        DASH["Dashboard web"]
    end

    PARQUET --> CTRL
    LOOKUP --> CTRL
    CTRL --> RAW
    RAW --> QUAL
    QUAL --> STAGING
    QUAL --> CLEAN
    QUAL --> QUAR
    CLEAN --> OPTA
    CLEAN --> EXCH
    JOBA --> AGG
    JOBB --> AGG
    AGG --> VALID
    RUNS -.-> VALID
    VALID --> PUBLISH
    PUBLISH --> MONGO
    PUBLISH -.-> FC
    FC --> MONGO
    API <--> REDIS
    API --> MONGO
    DASH --> API
```

**Lecture du diagramme :**

- **A** s'exécute une fois par dataset/version et n'écrit que `raw/`, `reference/`, le manifeste et les journaux de run.
- **B** lit `raw/` par lots et produit `staging/`, `clean/` (valide) et `quarantine/` (rejeté). Seul `clean/` alimente C.
- **C** applique **D-03/D-13 : Option A Java MapReduce natif** lisant directement les Parquet de `clean/` ; l'Option B (conversion TSV puis Streaming Python) n'est qu'un repli historique non retenu. Les jobs retenus A et B écrivent des agrégats structurés (JSONL possible) dans HDFS, sans publier directement dans MongoDB.
- **D** couvre l'orchestration Python (soumission, suivi YARN, collecte des logs/compteurs) et l'exploitation (validation, prévision, préparation applicative). Python n'exécute pas les agrégats Hadoop.
- **E** contrôle les sorties HDFS et publie dans MongoDB par upserts versionnés ; l'activation n'a lieu qu'après validation complète.
- **F** expose uniquement des lectures API ; Redis est un cache dérivé et MongoDB la source de vérité.
- Les numéros de tâches Hadoop, le nombre de fichiers `part-*` et la stratégie exacte de publication restent des paramètres d'implémentation à mesurer ou tester ; le format des agrégats est structuré/documenté avec JSONL possible (D-13). Ce diagramme ne fige aucun nombre de mappers/reducers.

---

## 6. Responsabilités Java / Python / Hadoop / MongoDB / Redis

| Composant | Responsabilités | Ne doit pas / ne fait pas |
|---|---|---|
| **Java MapReduce** (Option A retenue, D-03/D-13) | Lire les Parquet valides de `clean/` via `ParquetInputFormat` avec projection ; mapper chaque trajet valide vers les clés et valeurs additives ; combiner éventuel ; réduire pour produire Demande+Performance (Job A) et OD (Job B) ; écrire des sorties structurées (JSONL possible) et compteurs dans HDFS ; échouer explicitement sur entrée non conforme | Orchestrer le run global, gérer les manifestes de bout en bout, publier dans MongoDB, lire Redis, servir l'API, dupliquer les règles qualité bloquantes de B, déclencher des jobs depuis le dashboard |
| **Python** | Ingestion/contrôles HDFS, préparation et qualité par lots (PyArrow), orchestration/soumission/suivi YARN, lecture/validation HDFS, publication MongoDB, prévision, préparation applicative, tests et réconciliation ; conversion échange uniquement en repli Option B si Streaming imposé | Exécuter les agrégats MapReduce à la place de Hadoop, convertir systématiquement les 48,7 M de lignes en texte, charger 48,7 M de lignes en RAM, modifier `raw/`, être la source de vérité, servir le dashboard sans passer par l'API |
| **Hadoop / HDFS** | Stocker les couches immuables et dérivées ; gérer blocs, réplication (D-04 : métier/dev 128 MiB + RF selon environnement, Lab B 1 MiB/RF=2 ; mono-hôte non HA), checksums HDFS, permissions locales ; persister les données via volumes Docker | Servir directement l'API/dashboard, remplacer MongoDB comme source de service, être présenté comme un cluster multi-nœuds tolérant aux pannes physiques |
| **Hadoop / YARN / MapReduce** | Allouer les conteneurs selon 4096 Mo / 2 vCores, ordonnancer les tâches, exécuter mapper/combiner/reducer, gérer shuffle/sort, retries de tâches, produire logs et compteurs | Décider du schéma métier, publier dans MongoDB, garantir un résultat si le job échoue ou si le nœud unique tombe |
| **MongoDB** | Source de vérité analytique de service ; stocker `pipeline_runs`, `zones`, agrégats Demande/Performance/OD et prévisions ; index ciblés validés par `explain("executionStats")` (D-08), upserts idempotents ; servir les requêtes API | Stocker les lignes brutes des 48,7 M de lignes, exécuter MapReduce lourd, être contourné par le dashboard, être remplacé par Redis en cas de perte |
| **Redis** | Cache-aside dérivé, volatile, clés versionnées `dataset_version` + `run_id` actif + endpoint + paramètres normalisés, TTL initial 300 s (D-10) ; accélérer les lectures API répétées ; **implémenté et testé Mission 012** (miss/hit, TTL, versionnement par `run_id`, fallback MongoDB, récupération d'entrée corrompue) | Être source de vérité, être requis pour la publication ou la disponibilité des données, conserver des données critiques après redémarrage, être exposé publiquement |
| **API backend** (FastAPI, D-09, **implémentée Mission 011, cache Redis Mission 012**) | Valider et borner les filtres ; résoudre le run/version actif ; lire Redis puis MongoDB (fallback MongoDB si Redis indisponible, `meta.cached` dynamique) ; agréger légèrement à partir de sommes/comptages ; renvoyer l'enveloppe de provenance, les avertissements et la règle de variation D-12 | Accéder directement à HDFS/YARN, lancer un job Hadoop/MapReduce, renvoyer des moyennes de moyennes, masquer une indisponibilité MongoDB, exposer un endpoint d'administration Redis |
| **Dashboard** (React/TypeScript/Recharts, D-09, **implémenté Missions 013–014, 5 vues**) | Afficher Overview, Demand, Performance, OD Flows, Forecast ; consommer uniquement l'API ; montrer période, version/run, avertissement « demande observée » et mention 2025≠2026 | Lire MongoDB/Redis/HDFS directement, déclencher un traitement lourd à l'interaction, présenter la demande observée comme la demande totale |

**Séparation des responsabilités vis-à-vis de la validation qualité :** Java/YARN ne doit pas réimplémenter les règles bloquantes si B les a déjà appliquées ; les mappers restent défensifs (format d'entrée, bornes de comptage) et signalent toute anomalie. Inversement, Python ne doit pas recalculer les agrégats Hadoop ; il peut seulement les contrôler sur échantillon avec un outil local de référence.

---

## 7. Comparaison des options A et B

### 7.1 Comparaison sur les critères demandés

| Critère | **Option A — Java MapReduce natif** | **Option B — Python/PyArrow + intégration HDFS (+ Streaming si retenu)** |
|---|---|---|
| **Lecture Parquet** | Lecture native HDFS via `ParquetInputFormat`/`parquet-hadoop 1.15.2` ; **validée par PoC** sur 100 000 lignes et fixture 120 lignes (YARN/Hadoop 3.5.0) ; projection 11/20 colonnes = -9,4 % d'octets lus sur l'échantillon | Conversion préalable obligatoire pour Hadoop Streaming : pyarrow lit les Parquet et écrit un texte (TSV mesuré 6,10× le Parquet sur 100 000 lignes) ; Streaming ne lit pas Parquet directement. Si Python reste hors Streaming (préparation), PyArrow lit/écrit Parquet nativement mais l'intégration HDFS reste à valider |
| **Traitement principal** | Map/combine/reduce Java sur YARN pour Demande, Performance et OD ; lecture des Parquet valides sans couche texte ; qualité laissée à B (Python) ou portée en Java (alternative) | Deux variantes : (B-Streaming) mappers/reducers Python Streaming sur texte TSV ; (B-Préparation) qualité/harmonisation Python/PyArrow par lots. Le calcul analytique distribué via Streaming n'a pas été mesuré |
| **Exécution** | Conteneur YARN, JVM Java, `hadoop jar` ; architecture Hadoop native ; compilation Maven hors image requise (pas de Maven/jars Parquet dans l'image) | Streams Python lancés par Hadoop Streaming ; pas de compilation Java ; dépend de `pyarrow` et d'un client HDFS pour la conversion ; le parsing Streaming n'a pas été exécuté/benchmarké |
| **Mémoire (à mesurer)** | **Mesuré (PoC lecture seule, 1 split)** : pic map ~226 MiB (fixture 120 lignes) et ~319 MiB (100 000 lignes, 1 split). **Non mesuré** : job analytique avec shuffle/reduce, 12 fichiers, plusieurs splits, concurrence | **Non mesuré à l'échelle** : mémoire de conversion pyarrow par lot (à borner explicitement) ; mémoire des mappers Streaming par ligne attendue faible mais non mesurée ; conversion complète 2025 non exécutée |
| **Intégration HDFS** | Native et validée pour la lecture Parquet (Hadoop InputFormat lit directement HDFS) ; sorties HDFS via OutputFormat ; pas de transfert supplémentaire | PyArrow ne lit/écrit pas HDFS sans client adapté (WebHDFS/CLI/`libhdfs`) ; la conversion lit les Parquet et écrit le texte dans HDFS, puis Streaming relit HDFS : deux passages et stockage intermédiaire à mesurer |
| **Complexité** | Élevée : build Maven/JDK hors conteneur, jar shaded 15 Mo, gouvernance des dépendances (snappy/zstd/jackson), code Java à maintenir, test de compatibilité à chaque mise à jour ; avantage : pas de format d'échange, types exacts | Moyenne à élevée : conversion + conventions de sérialisation (`\N`, ISO micros, `repr` décimal), parseurs stricts à écrire/tester, risque d'ambiguïté CSV/vide, stockage 6–23× le Parquet ; pipeline Python plus homogène avec B/publication |
| **Volume intermédiaire** | **Nul** : lecture directe du Parquet (pas de couche texte) | TSV : 6,10× le Parquet sur 100 000 lignes ; extrapolation indicative non mesurée 2025 ~5,1 GB (CSV ~5,0 GB, JSONL ~19,3 GB) |
| **Précision / types** | Exacte sur le PoC : NULL, timestamps micros, 400 000 doubles vérifiés bit à bit ; projection typée | Round-trip exact démontré localement sous conventions explicites ; CSV ambigu vide/NULL ; TSV `\N` robuste ; JSONL lourd ; parsing consommateur à garantir |
| **Déploiement Docker** | Aucun changement d'image nécessaire pour exécuter le jar (copie + `hadoop jar`) ; build hors conteneur | `pyarrow` requis côté conversion (venv/hôte ou futur conteneur) ; Streaming déjà fourni par l'image ; pas de Maven |
| **État / statut** | **Retenue par D-03/D-13 et exécutée (Mission 009)** ; closes définitivement (Mission 010) | **Repli historique non retenu** : conversion locale mesurée partiellement ; Streaming non testé ; écartée du MVP par D-13 |

### 7.2 Pourquoi une architecture hybride Java + Python ? (décision D-03/D-13)

L'architecture **retenue par D-03/D-13** combine **Python/PyArrow pour A, B, l'orchestration, la publication et la prévision** avec **Java MapReduce pour C** (lecture directe des Parquet valides, Option A). Le repli Option B n'est envisagé que si une contrainte externe future imposait Hadoop Streaming (nouvelle décision documentée). Les raisons de l'architecture hybride retenue sont :

1. **Adéquation technique démontrée** : Java MapReduce lit directement les Parquet sur HDFS/YARN avec les types exacts et la projection, supprimant la couche texte 6,10× et le double transfert HDFS. Ce n'est pas une préférence de langage mais une conséquence de la contrainte « Streaming ne lit pas Parquet » et du PoC réussi.
2. **Adéquation à la qualité et aux règles évolutives** : la préparation/qualité est un traitement de classification par ligne avec de nombreuses règles candidates (D-05/D-06/D-14), des flags et une quarantaine motivée ; Python/PyArrow par lots permet de les écrire, les tester et les faire évoluer plus vite, avec des sorties Parquet propres relues par Java.
3. **Séparation claire des rôles** : Java ne fait que les transformations additives distribuées ; Python orchestre et publie ; MongoDB sert ; Redis accélère. Chaque langage est utilisé là où son coût de développement et son adéquation à la tâche sont les plus faibles.
4. **Limites de l'hybride, assumées** : deux langages et deux chaînes d'exécution à maintenir (Python + Maven/JDK hors image), gestion des versions du jar et des dépendances Parquet, nécessité de tester l'interface `clean/` Parquet entre Python et Java. Cette complexité n'est acceptable que si **Java MapReduce est permis** par le cadre pédagogique et si l'équipe assume le build hors conteneur.

**Conditions qui rouvriraient D-03/D-13 (escalade documentée, pas décision implicite) :**

- Si une contrainte externe future imposait **Hadoop Streaming avec scripts Python** : une nouvelle décision documentée serait requise, retenant l'Option B (conversion TSV après `clean/`, Streaming Python) et compléter le benchmark de parsing Streaming (T018/T019). Le pipeline resterait Python de bout en bout, au prix du volume texte et des conventions de sérialisation.
- Si le build Java/Maven hors image ou les dépendances `parquet-hadoop`/`zstd` s'avéraient fragiles sur Hadoop 3.5.0 à l'échelle des 12 fichiers, l'Option B redeviendrait un repli raisonnable **sous réserve** de mesurer le parsing Streaming et d'une nouvelle décision.
- Si l'on exigeait que toute la préparation/qualité s'exécute aussi dans Hadoop/YARN, une variante Java de B serait possible mais augmenterait fortement le code Java et la complexité des sorties valide/quarantaine ; elle n'est pas retenue sans exigence explicite.
- Si un autre moteur (Spark/Hive) devenait nécessaire pour un besoin non couvert, il faudrait une étude/ADR dédiée ; il n'est **pas** justifié par les volumes actuels (0,83 GB compressés) et la contrainte mono-nœud.

**Conclusion de la comparaison :** **D-03/D-13 retiennent l'Option A** (Java MapReduce natif Parquet, Job A/B, 12 maps / 2 reduces mesurés), **close définitivement (Mission 010)** sans condition externe. L'Option B avec TSV reste l'étude historique de repli non retenue.

---

## 8. Formats et structures envisagés

### 8.1 Couches HDFS

| Couche | Chemin envisagé | Format proposé | Contenu / clés | Statut |
|---|---|---|---|---|
| Raw | `/data/nyc_mobility/raw/yellow_taxi/year=2025/month=MM/` | Parquet original (ZSTD), non modifié | Fichiers TLC tels que publiés | ADR-003 ; chemin contrat |
| Reference | `/data/nyc_mobility/reference/taxi_zone_lookup/` | CSV original | 265 zones | ADR-003 ; chemin contrat |
| Staging | `/data/nyc_mobility/staging/yellow_taxi/` | Parquet | Ligne harmonisée, schéma canonique, provenance (`source_file`, `source_row_number`, `run_id`, `schema_version`, `dataset_version`) | Proposé |
| Clean | `/data/nyc_mobility/clean/yellow_taxi/` | Parquet | Lignes `is_valid=true` + `quality_flags` + features | Proposé ; entrée unique de C |
| Quarantine | `/data/nyc_mobility/quarantine/yellow_taxi/` | **Parquet recommandé** (JSONL possible) | Lignes `is_valid=false` + `quarantine_reasons` + provenance | Recommandé ; format exact non figé par D-13 (qui porte sur l'échange Streaming) ; D-04 |
| Exchange (repli historique seulement) | `/data/nyc_mobility/features/exchange/` | Non utilisé dans le MVP (lecture directe Parquet, D-13) ; TSV seulement si Streaming imposé | Un trajet valide par ligne, champs du contrat | **D-13 : pas de conversion de production** ; 6,10× le Parquet sur 100 000 lignes (étude historique) |
| Aggregates | `/data/nyc_mobility/aggregates/{dataset_version}/{run_id}/<collection>/` (sous-répertoire par run à préciser) | **Sorties structurées/documentées** (JSONL possible, D-13), un document par ligne | Sorties Demande, Performance, OD ; `_SUCCESS` et comptage par fichier | **D-13 décidée** ; ADR-003 prévoit des agrégats par version/run |
| Runs | `/data/nyc_mobility/runs/{run_id}/` | JSON + logs texte | Manifestes A/B/C/E, paramètres, compteurs, logs, erreurs | Proposé |
| Validation WordCount | `/data/nyc_mobility/validation/wordcount/` (optionnel) | Texte + sortie texte | Corpus/sortie du job pilote uniquement | Hors couches analytiques |

**Pourquoi Parquet pour `staging/clean/quarantine` :** conservation des types (timestamps microsecondes, doubles), compression, lecture colonnaire, compatibilité avec l'Option A Java retenue (`parquet-hadoop`) et avec PyArrow en B ; pas de sérialisation texte ambiguë pour les couches de données principales. La quarantaine doit rester lisible et auditable ; Parquet conserve types et motifs, JSONL reste possible si l'audit humain primait. La compression exacte des couches dérivées (ZSTD/Snappy) devra être testée avec le jar Java ; ne pas supposer qu'un codec non embarqué est disponible.

### 8.2 Schéma canonique et sémantique des champs

Le schéma de référence reste `docs/04-data-plan-and-contracts.md` §3 et `specs/001-core-analytics/data-model.md` : 20 champs sources harmonisés, champs techniques (`schema_version`, `source_file`, `source_row_number`, `run_id`, `dataset_version` ; **D-14 : provenance `source_file + source_row_number`, hash = détection de candidats doublons seulement, pas de suppression automatique**), features (`pickup_hour`, `pickup_date`, `pickup_dow`, `pickup_month`, `duration_minutes`, `estimated_speed_mph`), `quality_flags`, `is_valid`, `quarantine_reasons`. Règles de représentation proposées :

- **Timestamps** : type Parquet timestamp microsecondes, sérialisation ISO `YYYY-MM-DDTHH:MM:SS[.ffffff]` ; pas d'offset implicite dans la chaîne, `timezone` explicite (`America/New_York`) dans les documents de service et les agrégats. **D-06** : timestamps naïfs conservés tels quels, buckets horaires en heure locale, les deux occurrences de l'heure répétée d'hiver (fall-back) sont fusionnées dans le même bucket mural ; limite documentée, aucune reconstruction d'instant UTC exact. Format ISO microsecondes strict pour un éventuel texte Streaming (repli).
- **Doubles** : IEEE 754, sérialisation texte avec précision complète (`repr` côté Python ; format décimal fixe documenté si arrondi) ; pas de troncature silencieuse ; séparateur décimal point, locale indépendante.
- **NULL** : `null` en JSON, `\N` en TSV (`D-13`), null Parquet en colonne `optional` ; ne jamais confondre null et chaîne vide ou zéro.
- **Clés composées** : séparateur `|` pour les clés textualisées (contrats existants), ordre des champs documenté ; les `_id` MongoDB reprennent la clé logique avec `dataset_version` en préfixe.
- **Tri et déterminisme** : sorties JSONL triées par clé (ordre lexicographique stable sur la clé textualisée) ou ordre déterministe documenté ; pas d'itération sur dictionnaire non ordonné ; tolérance numérique de réconciliation à fixer.

### 8.3 Exemples de documents agrégés (format JSONL proposé)

```json
{"dataset_version":"yellow_2025_v001","run_id":"run_20261225_001","hour_start":"2025-01-01T08:00:00","timezone":"America/New_York","pickup_location_id":161,"pickup_count":1234}
{"dataset_version":"yellow_2025_v001","run_id":"run_20261225_001","hour_start":"2025-01-01T08:00:00","timezone":"America/New_York","pickup_location_id":161,"trip_count":1200,"sum_duration_min":18000.0,"mean_duration_min":15.0,"median_duration_min":null,"sum_distance_mi":3600.0,"mean_distance_mi":3.0,"speed_valid_count":1150,"sum_speed_mph":13800.0,"mean_speed_mph":12.0,"flagged_count":12}
{"dataset_version":"yellow_2025_v001","run_id":"run_20261225_001","period_grain":"day","period_start":"2025-01-01T00:00:00","timezone":"America/New_York","pickup_location_id":161,"dropoff_location_id":236,"trip_count":321}
```

Ces exemples illustrent la forme, pas des résultats calculés : les valeurs sont fictives/illustratives. **D-07** : `median_duration_min = null` dans le MVP ; aucune approximation silencieuse. Les prévisions suivront le contrat `forecast_hourly_zone` (`target_hour`, `timezone`, `pickup_location_id`, `predicted_pickups`, `model_version`, `run_id`, `dataset_version`).

### 8.4 Manifestes et métadonnées de run

Un manifeste JSON par run (dans `runs/{run_id}/`) et un document `pipeline_runs` dans MongoDB doivent contenir au minimum : `run_id`, `dataset_version`, `schema_version`, `status`, dates de début/fin, version de code/commit, hash de configuration, règles et paramètres de qualité, fichiers source (chemins, tailles, SHA-256, lignes), nombres lus/harmonisés/valides/flaggés/rejetés par fichier et total, `exchange_rows` si Option B, compteurs des jobs Hadoop (lignes lues/émises, lignes mal formées, application/job ID, nombre de maps/reducers, mémoire/temps), chemins et tailles des sorties HDFS, comptages publiés par collection, erreurs et logs. Le manifeste est la source de vérité de l'exécution ; MongoDB `pipeline_runs` en est le reflet de service pour l'API.

### 8.5 MongoDB et Redis

- **MongoDB** : collections et champs conformes à `docs/06-data-schemas-and-api.md` et `contracts/mongodb-collections.md` ; **D-08** : six collections (`pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone`), documents analytiques versionnés par `dataset_version` et `run_id`, index ciblés alignés sur les contrats puis validés par `explain("executionStats")` (condition résiduelle d'implémentation). Les documents ne contiennent pas les lignes brutes.
- **Redis** : **D-10** : clés `{NYC_REDIS_KEY_PREFIX}:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` (défaut `nyc-mob:...`, run actif), valeur JSON `{cached_at, dataset_version, run_id, payload}`, **TTL initial 300 s** configurable, fallback MongoDB si Redis indisponible ; un nouveau run actif produit de nouvelles clés. Redis est volatil et ne doit contenir que des données recalculables depuis MongoDB. **Implémentation Mission 012** : `src/cache/keys.py`, `src/cache/redis_cache.py`, orchestration `AnalyticsService._cache_or_compute`, endpoints cachés `overview`/`demand`/`performance`/`od-flows` ; `payload.meta.cached=false` stocké, `meta.cached=true` forcé à la lecture ; entrée corrompue supprimée puis recalculée ; métriques `CacheMetrics` en mémoire et logs structurés sans secrets ; benchmark `reports/evidence/mission012-redis-benchmark.json`.

### 8.6 Traçabilité

La traçabilité complète s'appuie sur : (i) la provenance ligne à ligne dans `staging/`, `clean/` et `quarantine/` (`source_file`, `source_row_number`, `run_id`, `schema_version`) ; (ii) les agrégats qui portent `run_id` et `dataset_version` ; (iii) les manifestes qui relient un run à ses fichiers sources, ses règles et ses comptages. Les agrégats ne dupliquent pas chaque ligne source ; la vérification d'un agrégat vers ses lignes sources se fait par le run, les comptages et un échantillonnage depuis `clean/`. Si une exigence plus forte de traçabilité ligne à ligne des agrégats apparaît, elle devra être ajoutée explicitement au contrat plutôt que supposée.

---

## 9. Stratégie de gestion des erreurs

### 9.1 Principes

- **Séparer erreur de données et panne d'infrastructure** : une ligne métier invalide est un **rejet qualité normal** (quarantaine, comptage, poursuite) ; un fichier corrompu, un schéma incompatible ou une panne YARN/HDFS est une **erreur de run** (échec explicite, pas de publication silencieuse).
- **Aucune perte silencieuse** : toute ligne est classée valide ou rejetée ; toute anomalie d'entrée d'un job fait échouer la tâche ou incrémente un compteur d'anomalie visible ; aucune ligne n'est ignorée sans trace.
- **Fail fast sur l'intégrité** : checksum, nombre de lignes, schéma, réconciliation et format des sorties bloquent la suite avant publication.
- **Idempotence et reprise** : répertoires temporaires puis renommage dans HDFS, sorties par run/tentative non écrasées, upserts MongoDB sur clé logique, clés Redis versionnées.
- **Résultats partiels invisibles** : un run non `SUCCEEDED` n'est jamais activé ; l'API ne sert que le run/la version active.
- **Dégradation contrôlée du cache uniquement** : Redis indisponible ne fait échouer ni la publication ni la requête API ; MongoDB indisponible fait échouer la publication (avec reprise) et renvoie 503 côté API.

### 9.2 Matrice par étape

| Étape | Erreur / cas | Détection | Comportement | Reprise / preuve |
|---|---|---|---|---|
| A Ingestion | Fichier local manquant, taille/lignes different des métadonnées, schéma non C, SHA-256 différent, conflit dans `raw/` | Contrôles locaux + footer Parquet + HDFS | Échec du run, aucun manifeste `SUCCEEDED`, aucune suite aval | Corriger la source ; relancer dans un nouveau run/temp ; logs et manifeste `FAILED` |
| A Ingestion | HDFS/YARN ou disque indisponible | Erreur client/CLI/WebHDFS | Échec explicite ; répertoire temporaire non renommé ; pas de raw partiel visible | Relancer après rétablissement ; vérifier espace et santé HDFS |
| B Préparation/qualité | Ligne invalide (dropoff < pickup, timestamp manquant, zone hors référentiel, etc.) | Règle qualité | Ligne écrite en `quarantine/` avec motif(s), comptage incrémenté ; le lot continue | Rejeu avec nouvelle version de règles ; comparaison des comptages |
| B Préparation/qualité | Fichier corrompu, erreur de lecture Parquet, lot impossible à décoder | Exception PyArrow / contrôle de lot | Échec du run B, aucune sortie partielle visible comme complète ; sorties temporaires conservées pour diagnostic ou supprimées selon politique | Relancer après diagnostic ; ne pas publier |
| B Préparation/qualité | Écart de réconciliation `raw_rows != valid_rows + rejected_rows` | Recoupement compteurs lots + métadonnées Parquet | Échec bloquant avant C ; rapport d'écart | Corriger code/règles ; rejouer B ; aucun job C déclenché |
| B → Option B (repli historique) | Conversion TSV incomplète, ligne invalide dans le flux, échappement incorrect, `exchange_rows` incohérent | Comptage + tests de contrat + parsing | Échec de la conversion ; flux non utilisé par C ; pas de format ambigu toléré | Corriger conversion ; rejouer ; comparer `exchange_rows = valid_rows` |
| C Hadoop | Application YARN `FAILED`/`KILLED`, timeout, tâche échouée, conteneur OOM, entrée mal formée | Suivi RM REST/CLI, compteurs, logs, absence de `_SUCCESS` | Run marqué `FAILED` ; aucune publication ; sorties partielles dans un répertoire de tentative non activé | Diagnostic logs ; corriger code/config/ressources ; nouvelle tentative/run avec sortie neuve ; ne pas écraser un succès |
| C Hadoop | Skew / tâche reducer très lente ou volumineuse | Compteurs par tâche, temps par phase | Mesurer et ajuster partitionnement/nombre de reducers/combiner après preuve ; pas de changement aveugle | Benchmark répété ; documentation des paramètres réellement utilisés |
| C Hadoop | Écart de réconciliation des agrégats (`sum(count) != valid_rows`, `demand != performance`) | Contrôles de sortie | Échec bloquant avant publication ; compteurs et échantillon conservés | Corriger le job ; relancer ; ne pas publier de résultat incohérent |
| E Publication | MongoDB indisponible / erreur d'écriture / lot partiel | Driver MongoDB, timeouts | Run non activé (`FAILED`), réessais bornés/backoff ; données HDFS conservées | Republier ultérieurement sans relancer Hadoop si sorties valides ; upserts idempotents |
| E Publication | Doublon de clé, document invalide, comptage Mongo incohérent | Validation avant/après upsert | Bloquer l'activation ; corriger le lot ; ne pas marquer `SUCCEEDED` | Réessai idempotent ; contrôle final des comptages |
| E Publication | Redis indisponible ou erreur | Exception/timeout client Redis | **Avertissement seulement** : publication MongoDB se poursuit ; invalidation/cache différée | Repeuplement paresseux au retour ; requêtes API en fallback `cached=false` |
| F API | Redis indisponible | Timeout/exception client | Fallback MongoDB, `cached=false`, pas de 5xx lié à Redis | Mesurer et journaliser ; rétablir Redis |
| F API | MongoDB indisponible | Driver MongoDB | Réponse 503 structurée ; pas de données inventées | Rétablir MongoDB ; healthcheck |
| F API | Paramètres invalides / zone inexistante | Validation | 400 / 404 structurés | — |

### 9.3 Résultats partiels et jobs échoués

- Les sorties Hadoop sont écrites dans un répertoire de run/tentative dédié ; un job échoué peut laisser des fichiers partiels, jamais marqués `_SUCCESS`, jamais publiés. Le manifeste indique `FAILED`, l'application/job ID et les logs.
- La publication ne commence qu'après validation complète des sorties HDFS ; si elle est interrompue, les upserts sont rejouables sur la même version non active, et l'activation n'a lieu qu'après contrôle final. Une version déjà active n'est pas écrasée (recommandation §4.E.3).
- Les erreurs sont consignées dans `runs/{run_id}/logs/` et `pipeline_runs` avec un message exploitable (étape, application ID, tâche, compteur, cause), sans exposer de secrets ni vider des données brutes dans les logs.

### 9.4 Redis indisponible : comportement détaillé

| Moment | Si Redis est indisponible |
|---|---|
| Publication E | La publication MongoDB réussit ; l'invalidation ou le préchauffage du cache est ignoré/journalisé ; le run peut être `SUCCEEDED` |
| Première requête API après publication | Cache miss forcé (ou fallback immédiat) → lecture MongoDB → réponse `cached=false` ; tentative d'écriture cache ignorée |
| Requêtes suivantes | Tant que Redis est indisponible, toutes les requêtes passent par MongoDB (latence mesurée, pas de 5xx) |
| Retour de Redis | Les clés expirées/absentes sont recréées par cache-aside ; les anciennes clés d'une autre version ne sont pas utilisées grâce au versionnement des clés |
| Redis disponible mais clé corrompue/invalide | Traiter comme un miss, lire MongoDB et réécrire la clé ; ne jamais servir une valeur non désérialisable |

**Implémentation vérifiée (Mission 012)** : `GET` en erreur → statut `fallback`, compteurs `cache_error`/`cache_fallback`, pas de `SET` dans la même requête, réponse MongoDB `meta.cached=false`, aucune exception exposée ; retour de Redis → miss puis hit (test d'intégration réel) ; entrée JSON corrompue ou schéma Pydantic invalide → suppression ciblée, `cache_error`+`cache_miss`, recalcul MongoDB, remplacement avec TTL ; `NYC_REDIS_URL=""` → cache désactivé sans compteur d'erreur, `/health` `redis="unavailable"`.

---

## 10. Performances et mémoire

### 10.1 Ce qui est réellement mesuré (et ce qui ne l'est pas)

| Élément | Valeur mesurée | Portée / limites |
|---|---|---|
| Données 2025 | 12 fichiers, 48 722 602 lignes, 829 973 299 o compressés, 1 292 228 587 o non compressés, 56,4–74,2 MiB/fichier | Métadonnées/footers ; aucune exécution complète du pipeline |
| Hôte | 4 vCPU, 15,5 GiB RAM, ~125 Go libres `/home` au 2026-12-25 | Charges externes élevées observées pendant certains tests ; pas de GPU NVIDIA |
| Stack Docker | Limites 8 Gi Hadoop, 2 Gi MongoDB, 512 Mi Redis ; YARN 4096 Mo / 2 vCores ; 1 DataNode | Mono-conteneur pseudo-distribué, pas un cluster |
| Lab B permanent (Mission 008-B, 2026-12-29) | 1 master (NN+RM, 1536 MiB/1 CPU) + 2 workers (DN+NM, 2048 MiB/1 CPU chacun), 2 DataNodes LIVE / 2 NodeManagers RUNNING, réseau `nyc-mob-lab-net`, 10 volumes `lab_*` ; YARN 1024 Mo/2 vCores par worker ; profil A `dfs.blocksize=128 MiB` + RF=2 ; profil B `-D dfs.blocksize=1048576` par fichier + RF=2 ; état final `fsck /` : 27 fichiers, 32 blocs, RF moyen 2.0 (dont 12 fichiers/15 blocs historiques 1 MiB conservés) ; preuves `reports/evidence/mission008b-lab-b-validation.txt` | Hôte physique unique (4 vCPU / 15,5 GiB), RF=2 logique sur 2 conteneurs, pas de tolérance aux pannes physique ni HA ; validations sur corpus synthétiques (130 MiB profil A, 4 MiB profil B) et WordCount, pas sur les 48,7 M lignes |
| PoC Option A (Java map-only, lecture seule) | Fixture 120 lignes : 1 split, pic map ~226 MiB, CPU 4 320 ms, mural 48,3 s ; échantillon 100 000 lignes : 1 split, pic map ~319 MiB, CPU 8 220 ms, mural 46,8 s | **Pas un job analytique** ; 1 fichier, 1 split ; temps dominé par YARN ; aucune extrapolation à 48,7 M de lignes |
| Projection Option A | 11/20 colonnes : `parquet.bytesread` 1 953 372 → 1 769 605 (-9,4 %) sur 100 000 lignes | Réduction effective des octets lus ; débit global non mesuré |
| Option B (conversion locale, pas Streaming) | 100 000 lignes : TSV 11 989 761 o (6,10×, médiane 2,26 s, ~44 200 l/s) ; CSV 11 839 762 o (6,03×, 2,68 s, ~37 300 l/s) ; JSONL 45 789 473 o (23,31×, 2,69 s, ~37 100 l/s) ; Parquet référence 1 964 369 o, lecture 0,53 s | Conversion mesurée sur l'hôte, hors HDFS/Streaming ; variabilité observée 3,97–5,11 s selon charge ; parsing Streaming non mesuré ; mémoire de conversion à l'échelle non mesurée |
| Extrapolation 2025 (Option B) | CSV ~5,0 Go ; TSV ~5,1 Go ; JSONL ~19,3 Go | **Indicative, non mesurée**, suppose un ratio constant et aucun autre facteur |
| Profilage 2025 | DuckDB local, 178,2 s (hors pipeline) | Ne mesure ni le pipeline Hadoop ni la préparation Python par lots |
| Jobs analytiques, préparation complète, publication | **Mesurés en Mission 009** (voir rapports `mission009_*`) | 48 722 602 lignes ; durées et volumes dans `docs/reviews/mission009-production-pipeline-report.md` |
| Benchmark API + MongoDB + Redis (Mission 012, 2026-12-31) | 5 catégories × 4 modes (`no_cache`, `miss`, `hits`, `fallback`), 30 répétitions mesurées + pré-chauffage/warm-up séparés, API Uvicorn réelle, MongoDB `nyc_mobility` réelle (run `run_20261229T1842Z_m009_c`), Redis local réel ; médianes `hits` vs `no_cache` : `overview` semaine 4,19 ms vs 85,43 ms (×20,4, -95,1 %), `demand` toutes zones jour 15,80 vs 30,48 ms (×1,93, -48,2 %), `od-flows` paginé 7,78 vs 91,71 ms (×11,8, -91,5 %), `demand` zone semaine 8,01 vs 10,36 ms (×1,29, -22,7 %), `performance` zone 9,35 vs 11,89 ms (×1,27, -21,4 %) | Latences client HTTP (connexion persistante), p95 nearest-rank, réponses métier identiques (SHA-256) dans les 4 modes, `meta.cached` conforme ; coût résiduel des lectures MongoDB `pipeline_runs`/`zones` avant cache sur les endpoints courts ; **pas de test de charge concurrente** ; résultats complets `reports/evidence/mission012-redis-benchmark.json` |

### 10.2 Budget mémoire et règles d'exécution

- **Hôte** : 16 Go annoncés / 15,5 GiB observés. Limites cumulées des conteneurs de la stack dev : 8 + 2 + 0,5 = **10,5 GiB** ; limites Lab B : 1,5 + 2 + 2 = **5,5 GiB** pour 3 conteneurs (à ne pas cumuler avec une stack dev lancée en parallèle). La mémoire disponible hôte doit être vérifiée par le préflight Mission 007 avant tout démarrage/charge lourde (`MemAvailable >= 7,5 GiB` GO ; BORDERLINE 6,5–7,5 GiB à réévaluer ; NO-GO < 6,5 GiB). La marge est plus faible si d'autres applications tournent : ne pas lancer simultanément une préparation Python lourde et un job Hadoop complet sur les 48,7 M de lignes. L'ordre séquentiel A → B → C → E est recommandé sur cette machine (les étapes indépendantes comme le job pilote WordCount ou les tests sur fixtures peuvent être menées séparément).
- **Hadoop** : le conteneur est limité à 8 Gi, mais YARN ne peut allouer que **4096 Mo** aux conteneurs de tâches ; le reste couvre NameNode, DataNode, ResourceManager, NodeManager et la JVM. Ne pas raisonner comme si 8 Gi étaient disponibles pour les mappers/reducers. Nombre de conteneurs simultanés ≤ `min(2 vCores, floor(4096 Mo / mémoire demandée par conteneur))`.
- **Préparation Python/PyArrow (B)** : traiter **un fichier source à la fois**, en flux par row group/lot ; écrire les sorties au fur et à mesure ; ne jamais concaténer les 12 fichiers ni les 48,7 M de lignes en RAM. La taille de lot et le nombre de fichiers ouverts simultanément doivent être fixés par mesure du RSS et du temps ; aucune valeur n'est fixée ici. Surveiller aussi le pic disque local si un fichier temporaire est utilisé avant upload HDFS.
- **Mappers Java (C)** : la mémoire d'une map dépend du split/row group, de la JVM et des allocations Parquet. Le pic observé ~319 MiB sur 100 000 lignes est une **borne basse de travail**, pas une demande de conteneur suffisante : mesurer sur un fichier mensuel complet puis sur 12 fichiers, avec marge pour l'overhead JVM/conteneur, avant de fixer `mapreduce.map.memory.mb`. Les valeurs de heap doivent rester cohérentes avec la demande conteneur.
- **Reducers (C)** : une réduction en flux par clé garde des accumulateurs de taille constante, mais les buffers de sortie, le combiner en mémoire et la cardinalité OD peuvent augmenter le pic. Mesurer le pic des reduce tasks sur un volume représentatif avant de fixer `mapreduce.reduce.memory.mb` ; ne pas activer un combiner personnalisé qui accumulerait toutes les clés en RAM sans mesure.
- **Publication (E)** : lire les JSONL en flux et upsert par lots bornés ; ne jamais charger une collection complète en RAM. MongoDB est limité à 2 Go (cache WiredTiger 1 Go) : surveiller la taille des collections et des index ; les agrégats 2025 ne doivent pas être dupliqués en lignes brutes.
- **Prévision** : construire les séries par zone/période en mémoire bornée ; ne pas charger les 48,7 M de lignes brutes ni matérialiser une matrice dense zones × heures × features sans mesure.

### 10.3 Dimensionnement des tâches : calculs déduits, pas décisions

| Paramètre | Ce qui est connu | Ce qui doit être mesuré avant de fixer |
|---|---|---|
| Taille des splits / nombre de maps | 12 fichiers de 56,4–74,2 MiB < bloc HDFS 128 MiB → environ 1 split par fichier, soit jusqu'à 12 map tasks pour un job lisant les 12 fichiers (déduction de configuration, non mesurée) | Nombre réel de splits (`Launched map tasks`), effet de la granularité (job annuel vs mensuel), temps de démarrage YARN par vague, débit |
| Mémoire map | Pic PoC ~319 MiB sur 100 000 lignes (1 split) | Pic sur un fichier complet et sur 12 fichiers, overhead conteneur/JVM, valeur de `mapreduce.map.memory.mb` et heap |
| Nombre de maps concurrentes | 2 vCores et 4096 Mo YARN → au plus 2 conteneurs CPU simultanés ; borne mémoire selon la demande | Demande mémoire réelle ; choisir un nombre compatible sans surallocation |
| Nombre de reducers | Paramètre d'exécution ; défaut Hadoop non décisionnel ; 2 vCores disponibles | Comparer au minimum 1 et 2 tâches (emplacements CPU), mesurer temps, mémoire, skew et taille de sortie ; ne justifier plus de tâches que par une mesure |
| Mémoire reducer | Agrégats par clé ; OD à cardinalité élevée | Pic sur données réelles, buffers, skew, valeur de `mapreduce.reduce.memory.mb` |
| Combiner | Additif et commutatif (aux flottants près) | Gain de shuffle vs surcoût CPU/mémoire ; cohérence des sorties |
| Stockage des couches dérivées | Brut 0,83 Go compressé ; couches dérivées non mesurées ; Option B ~5,1 Go indicatif TSV | Taille réelle de `staging/`, `clean/`, `quarantine/`, exchange, agrégats ; ajustement D-04 |
| Publication MongoDB | Agrégats horaires/OD de taille inconnue à ce stade ; limite conteneur 2 Go | Nombre de documents, taille des index, temps d'upsert par lots, `explain` (D-08) |

**Protocole de benchmark à exécuter lors de l'implémentation :** mêmes fixtures et mêmes commandes reproductibles ; mesurer (1) temps mural par étape A/B/C/E, (2) CPU et pic RSS/mémoire conteneur, (3) octets HDFS lus/écrits, (4) compteurs Hadoop (lignes, maps/reducers, shuffle), (5) tailles des couches et collections, (6) variabilité sur au moins deux exécutions dans des conditions notées. Les résultats seront consignés dans `reports/evidence/` avec la configuration exacte (image, limites, paramètres YARN, version du code). Aucun chiffre de performance ne doit être annoncé pour 2025 avant ces mesures. **Métriques comparatives et méthodologie complètes (baseline, une variable à la fois, répétitions, résultats fonctionnels identiques, métriques système/HDFS/YARN/applicatives, `not measured`/`not available` si non mesuré, limites de validité) : `docs/15-lab-b-reference-and-experimentation.md` (§6) — le Lab B permanent est la plateforme de comparaison, avec profil A métier 128 MiB par défaut et profil B 1 MiB réservé aux expériences synthétiques ciblées.**

---

## 11. Risques et limites

| Risque / limite | Probabilité | Impact | Mitigation / point de vigilance |
|---|---|---|---|
| Environnement multi-conteneurs sur un **hôte physique unique** (stack dev : 1 DataNode/RF=1 ; Lab B permanent : 2 DataNodes/RF=2 logiques, NameNode unique sans HA) présenté à tort comme un cluster distribué tolérant aux pannes | Moyenne | Élevé (crédibilité et interprétation) | Documenter partout la limite (topologie et limites matérielles : `docs/15`) ; ne pas promettre tolérance aux pannes physique ni scalabilité multi-machine ; RF=2 distribue logiquement les blocs entre 2 conteneurs du même hôte/disque ; benchmarks limités à cette plateforme |
| D-03/D-13 — option historique Streaming non retenue | Faible | Faible | **D-03/D-13 closes définitivement (Mission 010) : Option A Java native exécutée (Mission 009)** ; contrats logiques indépendants du découpage |
| Règles D-05/D-06/D-14 (seuils, DST, doublons) | Faible | Faible | **Implémentées, testées et exécutées en Mission 009** (rejet minimal/flags, `America/New_York`, provenance/hash candidat ; 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés) |
| Volume réel et temps des 48,7 M de lignes non mesurés ; PoC limité à 100 000 lignes et 1 fichier | Élevée | Moyen/Élevé | Benchmark par paliers (fixtures → 100k → 1 fichier → 12 fichiers) ; mesurer mémoire, temps, tailles ; ne pas extrapoler les 47 s du PoC |
| Contention hôte 16 Go / 4 vCPU entre Python, Hadoop, MongoDB et OS | Moyenne | Moyen | Exécuter les étapes lourdes séquentiellement ; surveiller RSS et `docker stats` ; limiter les lots Python ; ne pas surdimensionner YARN |
| Build Java hors image (Maven/JDK temporaires), dépendances Parquet/zstd/snappy/jackson | Moyenne | Moyen | Gouverner versions et empreintes ; tester sur Hadoop 3.5.0 ; documenter procédure reproductible ; toute bascule vers l'Option B exigerait une escalade et une nouvelle décision (D-03/D-13) |
| Option B (repli historique non retenu) : volume texte 6,10× (TSV), double I/O HDFS, ambiguïté CSV, parsing Streaming non mesuré | Faible (hors MVP) | Moyen/Élevé si réactivée | Hors MVP par D-13 ; si une contrainte externe future imposait Streaming, compléter T018/T019 (parsing, débit, mémoire), préférer TSV avec conventions strictes, mesurer l'espace disque et le temps |
| Intégration HDFS depuis Python non validée (WebHDFS vs CLI, débit, latence JVM, absence de `libhdfs` par défaut) | Moyenne | Moyen | Adaptateur étroit et mesuré ; WebHDFS pour métadonnées/petits fichiers, CLI pour transferts en masse ; éviter les appels CLI en boucle ; ne pas ajouter de dépendance native sans besoin |
| Croissance disque des couches dérivées (staging, clean, quarantine, agrégats) | Moyenne | Moyen | Mesurer après chaque étape (condition résiduelle D-04 : politique RF par environnement et mesures) ; nettoyage contrôlé des temporaires uniquement ; ne pas supprimer `raw/` |
| Cardinalité et skew des flux OD (grain journalier proposé) ; médiane non additive | Moyenne | Moyen | Mesurer cardinalité/temps par tâche ; séparer OD des clés horaires ; médiane `null` ou job exact dédié (D-07) ; ne pas approximer silencieusement |
| Non-associativité des flottants et écarts de réconciliation | Moyenne | Faible/Moyen | Documenter la tolérance numérique ou une représentation déterministe ; tester les sommes/moyennes sur fixtures et échantillons |
| Publication partielle ou écrasement d'une version active ; taille MongoDB/index inconnue | Moyenne | Élevé (cohérence de service) | Valider avant écriture ; publier dans une nouvelle version non active puis activer ; upserts idempotents ; contrôles de comptage ; `explain` et suivi de taille (D-08) |
| Redis volatile/TTL/invalidation/fallback applicatif : **implémenté et testé Mission 012** ; bénéfice inégal selon l'endpoint (faible sur requêtes courtes) | Moyenne | Moyen (exigence de démonstration) | **D-10 décidée (TTL initial 300 s, clé avec `run_id` actif, fallback MongoDB)** ; cache-aside, fallback, TTL et récupération d'entrée invalide testés en unitaire et intégration réelle ; benchmark réel versionné (`mission012-redis-benchmark.json`) ; Redis non critique pour la disponibilité ; surveiller le coût résiduel `pipeline_runs`/`zones` si le dashboard intensifie les requêtes courtes |
| Anomalies qualité nombreuses (544 069 durées égales à 0, 1 402 958 distances égales à 0 — 0 `NULL`, 0 négative —, 2 848 620 fares négatifs, 371 657 lignes zones 264/265, etc.) | Élevée (mesuré) | Moyen/Élevé (interprétation) | Règles explicites, flags vs rejets, quarantaine motivée, comptages ; distinguer zéro et `NULL` ; ne pas supprimer silencieusement ; afficher les limites dans l'API |
| Confusion demande observée / demande non satisfaite | Moyenne | Élevé (interprétation) | Nommer les KPI « pickups observés » ; avertissements API/dashboard ; ADR-002 |
| Sécurité locale sans authentification (MongoDB/Redis/HDFS sur loopback) | Faible/Moyenne | Élevé si exposition | **D-15 décidée** : MVP local sans auth, API/frontend sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs/admin ; revoir avant tout déploiement partagé/public |
| Arrêt hôte / override systemd `TimeoutStopSec` non appliqué | Moyenne | Faible/Moyen | Entrypoint SIGTERM, `stop_grace_period: 30s`, `restart: unless-stopped`, garde NameNode ; configuration hôte hors périmètre projet (analyse `docs/12` §3.8, non appliquée) ; vérifier volumes avant/après reboot |
| Dérive documentaire (Markdown/PDF, diagrammes) et absence d'implémentation | Moyenne | Moyen | Mettre à jour docs/specs/ADR/contrats dans le même changement ; ne pas déclarer testé ce qui ne l'est pas ; régénérer le PDF quand les outils seront disponibles |
| Absence de tests end-to-end dashboard et de test de charge concurrente | Moyenne | Moyen | Benchmark Redis/API/MongoDB réel exécuté en Mission 012 (`reports/evidence/mission012-redis-benchmark.json`) et tests d'intégration Redis/MongoDB/API réels en place ; restent les tests e2e dashboard, la prévision et une mesure sous charge concurrente si le dashboard l'exige |

---

## 12. Recommandations retenues comme décisions (Mission 008-A, 2026-12-29)

Les éléments ci-dessous étaient les recommandations de cette étude ; **celles qui correspondent à D-01..D-16 sont reprises comme décisions par le propriétaire le 2026-12-29** (registre `10-open-decisions-and-risks.md`) et les ADR concernées passent `Accepted` (ADR-003/004/005/006/007/008/009). Les détails de mesure et d'implémentation restent des conditions résiduelles, pas des décisions ouvertes. **Aucune fonctionnalité décrite n'est implémentée par cette décision.**

| ID | Décision retenue | Décision(s) | Condition résiduelle |
|---|---|---|---|
| **RD-01** | **Option A retenue et exécutée** : Java MapReduce natif Parquet pour C, Python/PyArrow par lots pour B, l'orchestration, la validation, la publication et la prévision. L'Option B avec TSV est le repli historique non retenu. | D-03, D-13 | Clos définitivement (Mission 010) ; aucune validation externe requise |
| **RD-02** | **Job A Demande + Performance** (clé `(hour_start, pickup_location_id)`) et **Job B OD** (clé `(period_grain, period_start, origin, destination)`, `period_grain=day`), dimensionnement par mesures réelles (12 maps / 2 reduces, Mission 009). Le job composite n'est pas retenu. | D-03, D-07 | Exécuté en Mission 009 ; clos définitivement (Mission 010) |
| **RD-03** | Séparer **B (préparation/qualité)** de **C (agrégats)** : `clean/` est l'unique entrée de C ; les règles bloquantes et la quarantaine ne sont pas dupliquées dans les mappers. Les jobs vérifient défensivement leur format d'entrée. | D-03, D-05, D-06, D-14 | Implémenter et tester les règles qualité de production |
| **RD-04** | **Ne fixer aucun nombre de mappers/reducers** avant mesure ; le nombre de maps dépend des splits et de la configuration ; mémoire et reducers fixés par benchmark, dans la limite YARN 4096 Mo / 2 vCores. | D-03, D-04 | Mesures sur fixtures, 100k, 1 fichier puis 12 fichiers |
| **RD-05** | Orchestrer depuis Python avec un **adaptateur HDFS étroit** : WebHDFS pour métadonnées/statuts/lectures bornées, CLI `hdfs`/`hadoop` via le conteneur pour le chargement en masse et la soumission ; pas de `libhdfs`/dépendance native sans besoin mesuré. | Choix d'implémentation | Mesure du débit WebHDFS/CLI avant traitement complet |
| **RD-06** | Publier dans MongoDB par **upserts idempotents par lots** après validation complète des sorties HDFS ; n'activer un run qu'après `SUCCEEDED` et contrôles de comptage ; ne pas écraser une version active ; Redis indisponible n'empêche ni la publication ni la lecture API. | D-08, D-10 | Tests d'idempotence et de reprise ; sémantique de publication à confirmer à l'implémentation |
| **RD-07** | **`median_duration_min=null` dans le MVP** ; ne jamais publier de moyenne de moyennes ; grain `day` des flux OD retenu. | D-07 | Implémenter jobs et publication |
| **RD-08** | **D-04 : deux configurations explicites** — métier/dev : blocksize 128 MiB, RF adapté à l'environnement (RF=1 stack dev mono-nœud ; RF=2 sur Lab B à 2 DataNodes) ; Lab B permanent : **profil A métier par défaut 128 MiB + RF=2** et **profil B expérimental 1 MiB par surcharge explicite par fichier + RF=2** pour petit corpus synthétique (jamais défaut TLC) ; block size ≠ input splits ≠ nombre de reducers ; pas de tolérance aux pannes physiques sur un seul hôte. Politique RF, topologie et méthodologie documentées dans `docs/15` (Mission 008-B). | D-04 | Mesurer les couches dérivées complètes (politique RF documentée) |
| **RD-09** | Ne pas introduire Spark/Hive/HBase et ne pas modifier l'infrastructure Docker stabilisée de la Mission 001 pour le pipeline ; DuckDB reste un outil local de profilage/contrôle. Le job pilote WordCount Java reste séparé, technique et non analytique. | D-02, D-03 | Toute nouvelle technologie exigerait une étude/ADR dédiée |

**Ce qui n'est pas recommandé :** lancer un traitement des 48 722 602 lignes avant implémentation/test des règles qualité ; figer un nombre de mappers/reducers « au feeling » ; stocker les lignes brutes dans MongoDB ; faire lire Redis comme source de vérité ; déclencher MapReduce depuis le dashboard ; accepter une approximation silencieuse de la médiane ; écraser une version MongoDB active.

---

## 13. État des décisions D-01 à D-16 (closes le 2026-12-29)

**Toutes les décisions D-01 à D-16 sont décidées par le propriétaire le 2026-12-29 (Mission 008-A)** et enregistrées dans `10-open-decisions-and-risks.md`. Ce tableau remplace la liste des « décisions restant ouvertes » de la Mission 003 ; les conditions résiduelles sont des travaux de vérification/mise en œuvre, pas des décisions non prises.

| ID | Statut | Décision retenue | Condition résiduelle |
|---|---|---|---|
| **D-01 / D-16** | Décidé | Yellow Taxi 2025 uniquement (2025-01 → 2025-12) ; 2022–2024, 2026 et autres types de taxi hors MVP, non rouverts sans justification explicite | Aucune |
| **D-02** | Décidé | Docker Compose pour le développement et l'exécution locale | Configuration de démonstration/dimensionnement D-04 |
| **D-03** | Décidé (clos Mission 010) | Option A Java MapReduce natif Parquet ; Job A Demande+Performance `(hour_start, pickup_location_id)`, Job B OD `(period_grain, period_start, origin, destination)` ; 12 maps / 2 reduces mesurés | **Clôture technique définitive ; aucune condition académique externe** |
| **D-04** | Décidé | Métier/dev : blocksize 128 MiB, RF selon environnement (RF=1 dev, RF=2 Lab B) ; Lab B permanent : profil A 128 MiB/RF=2 par défaut, profil B 1 MiB par surcharge explicite par fichier/RF=2 pour petit corpus synthétique (`docs/15`) ; distinguer block size, splits et reducers ; pas de tolérance aux pannes physiques sur un seul hôte | Mesurer les couches dérivées complètes (politique RF documentée en 008-B) |
| **D-05** | Décidé | Rejet minimal + flags sur anomalies suspectes + sous-ensembles valides par métrique + seuils configurables justifiés par profilage | Implémenter et tester les règles (T026) |
| **D-06** | Décidé | `America/New_York` ; timestamps naïfs conservés ; buckets horaires locaux ; fall-back fusionné dans le bucket mural ; pas de reconstruction UTC exacte | Implémenter features (T027) et documenter la limite DST |
| **D-07** | Décidé | Demande+Performance heure × zone pickup ; OD jour × origine × destination ; sommes/comptages publiés ; moyennes = sommes/comptages ; `median_duration_min=null` dans le MVP | Jobs A/B et publication exécutés (Mission 009) ; aucune médiane approximative |
| **D-08** | Décidé | Collections `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone` ; clés/index alignés contrats et versionnement sans champ inventé ; index ciblés puis `explain("executionStats")` | Index créés et `explain` exécuté sur 8 requêtes représentatives (IXSCAN) en Mission 009 ; revalider sur requêtes API réelles et créer `forecast_hourly_zone` avec la prévision |
| **D-09** | Décidé | FastAPI + React/TypeScript + Recharts ; Streamlit exclu | Implémenter API et dashboard |
| **D-10** | Décidé | Cache-aside Redis ; TTL initial 300 s ; clés `dataset_version` + `run_id` actif + endpoint + paramètres normalisés ; MongoDB source de vérité ; fallback MongoDB ; Redis dérivé/volatil/non critique | **Implémenté et testé (Mission 012)** : `src/cache/`, orchestration `AnalyticsService`, fallback/entrées invalides/TTL, métriques/logs, benchmark réel `reports/evidence/mission012-redis-benchmark.json` ; aucune décision modifiée |
| **D-11** | Décidé | Prévision horaire des pickups par zone à 24 h ; inspecter les séries (trous, saisonnalités) ; baselines naïve (t-24 h) et saisonnière (t-168 h) ; évaluation chronologique sans fuite ; modèle complexe seulement si justifié | Évaluer les baselines puis un éventuel modèle candidat |
| **D-12** | Décidé | Période précédente de même durée ; référence nulle → variation `null` ; référence < 20 pickups → pourcentage masqué, valeurs absolues conservées ; seuil 20 = règle initiale d'affichage | Appliquer et tester dans API/dashboard |
| **D-13** | Décidé | Lecture directe Parquet en Java MapReduce ; pas de conversion systématique des 48,7 M de lignes ; sorties analytiques structurées/documentées compatibles validation/publication Python ; JSONL possible pour agrégats intermédiaires si contrats existants | Aucune conversion texte de production ; benchmark Streaming = étude historique |
| **D-14** | Décidé | Provenance `source_file + source_row_number` ; hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier ; ingestion et publication idempotentes | Implémenter et tester le flag doublon (T028) |
| **D-15** | Décidé | MVP local sans authentification ; API/frontend sur `127.0.0.1` ; MongoDB/Redis non exposés ; secrets hors Git ; CORS limité ; aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin ; revoir avant déploiement partagé/public | Appliquer lors de l'implémentation ; réévaluer avant tout déploiement public |

**Points résiduels hors registre D-xx :** sémantique de publication (§4.E.3) **implémentée et vérifiée en Mission 009** (refus d'un autre `run_id` sur une version publiée sauf `--allow-new-run-same-version`, réexécution idempotente du même `run_id`) ; API FastAPI (Mission 011) et cache Redis (Mission 012) **implémentés et testés** ; override systemd `TimeoutStopSec>=60s` non appliqué (configuration système de l'hôte hors périmètre projet, analyse `docs/12` §3.8) ; régénération du PDF du cahier des charges (outils absents de l'hôte) ; **dashboard (5 vues) et prévision D-11 sont implémentés et testés (Missions 013–014)** ; restent tests E2E complets en CI, charge concurrente et orchestration YARN/WebHDFS.

## 14. Prochaines étapes d'implémentation

### 14.1 Ordre recommandé

**Étape 0 — Décisions closes le 2026-12-29 (Mission 008-A) ; conditions résiduelles**

1. **D-03/D-13 closes définitivement (Mission 010)** : Option A Java MapReduce natif Parquet (Job A Demande+Performance, Job B OD), exécutée en Mission 009 (12 maps / 2 reduces). T008 close techniquement ; aucune validation externe requise.
2. **D-05/D-06/D-14 décidées** (rejet minimal/flags/sous-ensembles valides, `America/New_York` + fall-back fusionné, provenance `source_file + source_row_number` + hash candidat doublon) : règles implémentées et exécutées sur 2025 par la Mission 009.
3. Sémantique de publication : la conception §4.E.3 (nouvelle version pour une republication modifiante, activation après validation complète) reste à confirmer à l'implémentation ; les recommandations RD-01 à RD-09 sont reprises comme décisions.
4. **D-04, D-07, D-08, D-10, D-11, D-12, D-15 sont décidées** ; leurs conditions résiduelles (mesures/RF, revalidation `explain` sur requêtes API réelles, benchmark Redis avec l'API, tests des baselines/modèle, règle de variation, application de la sécurité locale) restent à exécuter aux phases correspondantes.

**Étape 1 — Ingestion HDFS (A), indépendante de D-03/D-13**

- Finaliser la configuration Python du projet (version fixée, PyArrow et drivers) et les tests sur fixtures (T020, T029).
- Créer la structure HDFS et implémenter l'ingestion (T021–T023) : contrôles locaux, SHA-256, dépôt temporaire puis renommage, manifeste, idempotence, refus d'écrasement. **Fait pour l'étape A par la Mission 004 (2026-12-25)** : `raw/`, `reference/`, `runs/`, `validation/wordcount/` créés, ingestion T022/T023 implémentée et exécutée. **T021 complétée par la Mission 005 (2026-12-28)** : `staging/yellow_taxi`, `clean/yellow_taxi`, `quarantine/yellow_taxi`, `features/exchange` et `aggregates` créés et vérifiés vides par `src/quality/hdfs_layout.py` (idempotent) ; aucune donnée écrite dans ces couches.
- Tester sur fixtures puis, après autorisation explicite et sans traitement analytique, charger les 12 fichiers 2025 et le lookup ; mesurer tailles, temps et espace HDFS. Vérifier `raw_rows = 48 722 602` au total. **Fait par la Mission 004 le 2026-12-25** : 12 fichiers + lookup dans `/data/nyc_mobility/raw/` et `reference/`, 48 722 602 lignes, 829 973 299 octets, manifeste `run_20261225T225052Z_3b7f14` (`SUCCEEDED`) vérifié indépendamment (31 checks PASS), idempotence `ALREADY_INGESTED` et refus d'écrasement testés ; code `src/ingestion/`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`.
- En parallèle indépendant : implémenter, compiler et exécuter le job pilote **WordCount Java** (`org.nycmobility.WordCount`, T019a) avec sortie observée et statut YARN archivés ; il ne remplace pas un job analytique et ne tranche pas D-03. **Fait par la Mission 004 le 2026-12-25** : code `poc/wordcount/`, jar `nyc-mobility-wordcount.jar` compilé hors conteneur, `application_1798188482141_0008` `SUCCEEDED`, sortie conforme sous `/data/nyc_mobility/validation/wordcount/`.

**Étape 2 — Préparation et qualité par lots (B)**

- Après D-05/D-06/D-14 : implémenter l'harmonisation, les règles, flags, quarantaine et features (T024–T028) avec lecture/écriture par fichiers/row groups/lots.
- Tester sur fixtures couvrant chaque règle et chaque cas limite (durée nulle, distance nulle, vitesse non calculable, zones 264/265, DST, doublons, ligne valide flaggée, ligne rejetée).
- Mesurer RSS, temps, tailles de `staging/`, `clean/`, `quarantine/` sur un fichier puis sur le corpus ; vérifier la réconciliation et l'absence de chargement complet en RAM.
- **D-13** : aucune conversion TSV de production dans le MVP (lecture directe Parquet) ; la conversion `features/exchange/` (T030) et le benchmark Streaming restent une étude historique de repli non retenue (D-03/D-13 closes).

**Étape 3 — Jobs analytiques Hadoop (C), Option A Java MapReduce natif Parquet (D-03/D-13)**

- D-03/D-13 closes définitivement (Mission 010) ; aucune vérification externe requise.
- Implémenter les transformations **Job A Demande+Performance** `(hour_start, pickup_location_id)` et **Job B OD** `(period_grain, period_start, origin, destination)` en Java MapReduce natif lisant les Parquet de `clean/` (T031–T034), avec tests unitaires sur fixtures et tests de contrat ; `median_duration_min=null` (D-07).
- Exécuter d'abord sur fixtures puis sur échantillon borné (100 000 lignes) et sur un fichier mensuel ; mesurer temps, mémoire map/reduce, compteurs, nombre de splits et comportement avec 1 puis 2 reducers ; ne lancer les 12 fichiers complets qu'après validation des résultats intermédiaires et des ressources.
- Réconcilier avec un calcul local indépendant (comptages, sommes, moyennes, tolérance numérique), vérifier le respect des contrats et documenter l'architecture réellement exécutée.

**Étape 4 — Publication et service (E/F), puis prévision**

- Implémenter la validation des sorties HDFS et la publication MongoDB idempotente/versionnée (T040–T044), tester idempotence, reprise après échec partiel et absence de publication d'un run échoué ; créer les index ciblés et documenter `explain("executionStats")` (D-08).
- Implémenter l'API **FastAPI** et le dashboard **React/TypeScript + Recharts** (D-09, Streamlit exclu) ; implémenter le cache Redis cache-aside TTL initial 300 s, clé avec `run_id` actif et fallback MongoDB (D-10), mesurer hit/miss/latence avec l'API réelle ; appliquer la règle de variation D-12 et la sécurité locale D-15 ; ne jamais déclencher Hadoop depuis le navigateur.
- Prévision (T060–T065) après agrégats de demande validés : séries horaires par zone, inspection des trous/saisonnalités, horizon 24 h, baselines naïve (t-24 h) et saisonnière (t-168 h), split chronologique sans fuite, modèle complexe seulement si justifié (D-11). **Fait en Mission 014 (2026-12-31)** : `src/forecasting/`, modèle `seasonal_blend_v1`, publication `forecast_hourly_zone`, endpoint `/api/v1/analytics/forecast`, vue Forecast.

### 14.2 Prochaine mission recommandée

**Mission 008-A réalisée (2026-12-29) — clôture documentaire des décisions D-01 à D-16.** Aucun code applicatif, aucun conteneur, aucun benchmark, aucune modification HDFS/volumes ; rapport `docs/reviews/mission008a-architecture-decision-closure-report.md`.

**Mission 008-B réalisée (2026-12-29) — Lab B permanent double profil HDFS (métier 128 MiB / expérimental 1 MiB).** Adaptation contrôlée de `hdfs-site.xml`/`mapred-site.xml`, image labo reconstruite, volumes `lab_*` et identité NameNode conservés ; validations HDFS/YARN/WordCount/redémarrage/persistance ; référence `docs/15-lab-b-reference-and-experimentation.md`, rapport `docs/reviews/mission008b-lab-b-permanent-dual-profile-report.md`, preuves `reports/evidence/mission008b-lab-b-validation.txt`. Aucun code applicatif ni traitement TLC. **Mission 009 réalisée (2026-12-29) — préparation B de production, jobs C Java MapReduce natif Parquet et première publication MongoDB.** Livrables : `src/quality/policy.py`, `src/quality/prepare_production.py` (run `run_20261229T181713Z_m009_b` : 48 722 602 lus, 48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés, staging/clean/quarantine HDFS, 813,1 s, pic RSS 247,6 MiB) ; `jobs/analytics-mapreduce/` et `src/analytics/{run_analytics,validate_outputs}.py` (run `run_20261229T1842Z_m009_c` : Job A `application_1798566101940_0001` SUCCEEDED 496,0 s, 1 430 167 clés ; Job B `application_1798566101940_0002` SUCCEEDED 342,4 s, 4 349 888 clés OD ; réconciliation `sum=48 720 153`, flagged=13 710 295 ; validation en flux + contrôle indépendant Python/PyArrow 2025-01 ; 1 857 189 355 o JSONL) ; `src/analytics/publish_mongodb.py` (base `nyc_mobility`, 1 430 167 demand / 1 430 167 performance / 4 349 888 od_flows / 265 zones, `pipeline_runs` SUCCEEDED, index D-08, upserts idempotents, réexécution sans doublon) ; 34 tests unitaires ; rapport `docs/reviews/mission009-production-pipeline-report.md`, preuves `reports/evidence/mission009_*`. **Reste à faire** : dashboard React/TypeScript/Recharts, prévision 24 h. **Mission 011 réalisée (2026-12-30)** : API FastAPI lecture seule, 7 endpoints GET, D-12, erreurs structurées, 21 tests unitaires API + 11 tests d'intégration MongoDB/API isolés, `explain("executionStats")` sur 9 requêtes API réelles (`reports/evidence/mission011_mongodb_explain.json`). **Mission 012 réalisée (2026-12-31)** : cache-aside Redis D-10 (TTL 300 s, clés normalisées `dataset_version`+`run_id`, fallback MongoDB, récupération d'entrée corrompue, métriques/logs, `/health` `redis: ok|unavailable`), 21 nouveaux tests unitaires (total 129) + 6 tests d'intégration Redis réel isolés (total 20 intégrations opt-in MongoDB/Redis) + benchmark réel 5 catégories × 4 modes (`reports/evidence/mission012-redis-benchmark.json`, rapport `docs/reviews/mission012-redis-cache-report.md`).

**Mission 004 réalisée (2026-12-25) :** ingestion HDFS 2025 (A) et job pilote WordCount Java (T019a) implémentés, exécutés et vérifiés (voir §4.A et rapport `docs/reviews/mission004-hdfs-ingestion-report.md`).

**Mission 005 réalisée (2026-12-28) — socle de préparation/qualité par lots (B), sans règles de production.** Périmètre réalisé :

1. socle Python/PyArrow par lots (`src/quality/`) : harmonisation variante C → `canonical_v1` (25 colonnes), profilage incrémental, lecture/écriture bornée, téléchargement HDFS nettoyé, mécanique de partition/réconciliation pilotée par masques explicites, CLI d'échantillon borné (`--max-rows` obligatoire en HDFS) ; fixtures et 18 tests unitaires (`18 passed`) ;
2. création idempotente des 5 répertoires HDFS dérivés (vides) ; mesures réelles sur fixtures (8 lignes, 0,041 s, 78,52 MiB) et échantillon HDFS borné 100 000 lignes / 2 lots (`raw == staged`, 4,411 s, 144,07 MiB, sortie locale 2,14 Mo) ; preuves `reports/evidence/mission005_batch_quality_2026-12-28.txt` (+ 3 JSON) ;
3. aucun traitement B de production (pas de règles D-05/D-06/D-14, pas de `trip_id`/features, pas d'écriture HDFS `staging/`/`clean/`/`quarantine/`, pas de manifeste de préparation), aucun job C, aucune analyse métier, aucun commit/push.

**Limites restantes (après clôture 008-A) :** la réconciliation `raw_rows = valid_rows + rejected_rows` n'est démontrée que sur fixtures avec des masques synthétiques `TEST_ONLY_*` (mécanique) ; les couches dérivées de production ne sont pas mesurées (condition résiduelle D-04) ; les règles qualité, features, provenance et manifeste de préparation étaient décidées mais pas encore implémentées à cette date (fait en Mission 009) ; C était décidé (D-03/D-13, Option A Java native) mais pas encore implémenté à cette date (fait en Mission 009 ; D-03/D-13 closes Mission 010). Détails : `docs/reviews/mission005-batch-quality-report.md`.

---

**État final de la Mission 003 (historique, 2026-12-25) :** ce document était le livrable d'étude et de conception ; aucun pipeline, job analytique, chargement HDFS 2025, traitement des 48 722 602 lignes, dashboard, API ou publication MongoDB n'avait été implémenté ou exécuté pendant cette mission ; les décisions D-03 à D-15 étaient alors ouvertes et toute mise en œuvre était subordonnée à leur validation et aux mesures réelles.

**Mise à jour Mission 004 (2026-12-25) :** l'étape A (ingestion HDFS) et le job pilote T019a sont réalisés et vérifiés ; les étapes B à F restent non implémentées (les décisions ont été closes depuis, en Mission 008-A).

**Mise à jour Mission 005 (2026-12-28) :** le socle B par lots est réalisé et testé sur fixtures et échantillon HDFS borné (100 000 lignes) — harmonisation variante C 25 colonnes, profilage, réconciliation mécanique, partition pilotée par masques, 18 tests unitaires, 5 répertoires HDFS dérivés créés et vides — **sans règles qualité de production, sans écriture HDFS dérivée, sans features/provenance/manifeste de préparation et sans job C**.

**Mise à jour Mission 008-A (2026-12-29) :** décisions D-01 à D-16 closes et enregistrées ; **B de production à F restaient non implémentées** (dépassé par Mission 009). Prochaine étape : implémenter les règles D-05/D-06/D-14 et l'écriture HDFS de production (avec manifeste), mesurer les couches dérivées (D-04), puis implémenter C en Java MapReduce natif Parquet (D-03/D-13) — fait en Mission 009, D-03/D-13 closes définitivement (Mission 010).
