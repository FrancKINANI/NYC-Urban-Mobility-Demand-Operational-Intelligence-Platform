# Plan d'implémentation

> Ce plan décrit l'implémentation **future pour les phases de qualité, d'agrégation, d'API et de dashboard**. **Toutes les décisions D-01 à D-16 sont décidées (2026-12-29, Mission 008-A) et ne bloquent plus le plan** ; elles ne sont pas pour autant implémentées (conditions résiduelles d'implémentation/mesure : API/cache/prévision/dashboard, revalidation `explain` D-08, benchmark Redis D-10, tests d'intégration/JUnit). Ont été exécutés à ce jour : l'infrastructure Docker (Mission 001), le **PoC de lecture Parquet map-only** (Mission 002, 2026-12-25, non analytique), la **Mission 003** (étude/conception du pipeline complet : [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md)), la **Mission 004** (2026-12-25 : ingestion HDFS de l'étape A — 12 fichiers 2025 + lookup, manifeste, idempotence, vérification indépendante — et job pilote WordCount Java T019a exécuté sur YARN/HDFS), le **socle B de préparation/qualité par lots** (Mission 005, 2026-12-28 : sans règles de production — harmonisation variante C 25 colonnes, profilage, réconciliation mécanique, 18 tests unitaires, échantillon HDFS borné 100 000 lignes, 5 répertoires HDFS dérivés créés et vides) et le **cluster labo B** (Mission 008, validé puis arrêté), puis **Lab B permanent en double profil HDFS** (Mission 008-B, 2026-12-29 : profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB/RF=2 par surcharge explicite par fichier ; validations HDFS/YARN/WordCount/redémarrage/persistance, référence `docs/15-lab-b-reference-and-experimentation.md`). **Mission 009 (2026-12-29) : préparation B de production, jobs analytiques Job A/Job B Java MapReduce natifs Parquet et première publication MongoDB implémentés, exécutés, réconciliés et testés sur les 48 722 602 lignes 2025** (48 720 153 valides, 2 449 rejetés, 13 710 295 flaggés ; 1 430 167 clés heure×zone, 4 349 888 clés OD ; base `nyc_mobility` ; rapport `docs/reviews/mission009-production-pipeline-report.md`). **Mission 011 (2026-12-30)** : API FastAPI lecture seule, validation/bornage/D-12, erreurs structurées, tests unitaires API et intégration MongoDB/API réelle sur base isolée, `explain` revalidé sur requêtes API réelles (`docs/reviews/mission011-api-foundation-report.md`). Les IDs de tâches renvoient à `specs/001-core-analytics/tasks.md`.

## Phase 0 — Validation, faisabilité et cadrage (partiellement fait)

**Objectif :** verrouiller le périmètre, la période, l'environnement et les exigences du barème.

Déjà réalisé :
- Vérification de disponibilité des fichiers Yellow Taxi (contrôle des 48 URL 2022–2025 le 2026-12-15 ; sous-ensemble actif **12 fichiers 2025**), volumes, lignes, variante de schéma C, lookup et échantillons qualité.
- **Profilage complet 2025** exécuté le 2026-12-22 hors pipeline (DuckDB, aucun échantillonnage) : 12 fichiers, 48 722 602 lignes, `reports/data-profile-2026-12-22.md` et `reports/evidence/data_profile_2026-12-22.json`.
- **Mission 002 — étude et PoC de lecture Parquet** (2026-12-25) : Option A Java MapReduce native (`ParquetInputFormat`/`parquet-hadoop 1.15.2`) validée sur YARN/Hadoop 3.5.0 sur fixture 120 lignes + échantillon réel limité 100 000 lignes (types exacts, projection -9,4 % d'octets lus) ; Option B mesurée sur 100 000 lignes (TSV 6,10× / CSV 6,03× / JSONL 23,31× ; pas de Streaming) ; rapport `docs/reviews/parquet-hadoop-ingestion-study.md`, preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt`, code `poc/parquet-hadoop/` ; aucune décision D-03/D-13 tranchée.
- **Mission 003 — architecture complète du pipeline analytique** (2026-12-25) : étapes A–F, comparaison Java/YARN vs Python/PyArrow, formats, erreurs, performances/mémoire, recommandations soumises à validation, prochaines étapes (`docs/14-analytical-pipeline-architecture.md`) ; aucune nouvelle décision tranchée (D-10 reste partielle), aucune implémentation.
- **Mission 004 — ingestion HDFS 2025 et job pilote WordCount Java** (2026-12-25) : 12 fichiers Parquet + Taxi Zone Lookup chargés sous `/data/nyc_mobility/raw/` et `reference/` (48 722 602 lignes, 829 973 299 octets, SHA-256 source = HDFS), manifeste `SUCCEEDED` vérifié indépendamment (31 checks PASS), idempotence `ALREADY_INGESTED` et refus d'écrasement testés, mesures temps/mémoire/espace documentées ; T019a compilé et exécuté sur YARN (`application_1798188482141_0008`, `SUCCEEDED`, sortie conforme). Code `src/ingestion/` et `poc/wordcount/` ; rapport `docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`. Décisions D-03/D-04/D-05/D-06/D-13/D-14 inchangées.
- **Mission 005 — socle B de préparation/qualité par lots (sans règles de production)** (2026-12-28) : `pyproject.toml` (Python 3.12, `pyarrow==17.0.0`, `pymongo==4.10.1`, `redis==5.2.1`, dev `pytest==8.3.4`), `.python-version`, `src/quality/` (harmonisation variante C → `canonical_v1` 25 colonnes, profilage par lots, lecture/écriture bornée, partition/réconciliation pilotée par masques explicites, CLI d'échantillon borné avec `--max-rows` obligatoire en HDFS, layout HDFS dérivé idempotent), fixtures `tests/fixtures/build_fixtures.py` et 18 tests unitaires (`18 passed`) ; 5 répertoires HDFS dérivés créés et vides ; échantillon local fixtures 8 lignes (0,041 s, 78,52 MiB) et échantillon HDFS borné 100 000 lignes / 2 lots (`raw == staged`, 4,411 s, pic RSS 144,07 MiB, sortie locale 2 140 942 o) ; **aucune règle D-05/D-06/D-14, aucun `trip_id`/features, aucune écriture HDFS `staging/`/`clean/`/`quarantine/`, aucun traitement B de production, aucun job C** ; rapport `docs/reviews/mission005-batch-quality-report.md`, preuves `reports/evidence/mission005_batch_quality_2026-12-28.txt` (+ 3 JSON). Décisions D-03 à D-15 inchangées.
- Inventaire des bases Docker locales (2026-12-15) et convention de nommage projet `nyc-mobility-*` : bases Hadoop 3.5.0 et MongoDB 8.0 (`mongo:8.0`) ; **stack de développement construite le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25** : `nyc-mobility-hadoop:3.5.0` reconstruite (`docker/hadoop/Dockerfile` + entrypoint SIGTERM/garde NameNode), `nyc-mobility-mongodb:8.0` taguée, `nyc-mobility-redis` via `redis:8.8` (cache volatile), `docker-compose.dev.yml` ; persistance HDFS/MongoDB vérifiée, Redis volatile attendu (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`).
- Inventaire hôte du 2026-12-20 : 4 vCPU, ~15,5 GiB RAM, ~139 Go libres sur `/home`.
- Initialisation de Spec Kit CLI 1.1.0 dans le dépôt.
- Documentation de cadrage, architecture, ADRs, specs et analyse Parquet/jobs.

Décisions prises (toutes enregistrées dans `docs/10-open-decisions-and-risks.md`, Mission 008-A du 2026-12-29) :
- **D-01/D-16 : Yellow Taxi 2025 uniquement** (12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C) ; 2022–2024, 2026 et autres types de taxi hors MVP, non rouverts sans justification explicite.
- **D-02 : Docker Compose** retenu pour le développement et l'exécution locale.
- **D-03/D-13 : Option A Java MapReduce natif** avec lecture directe Parquet via `ParquetInputFormat` (pas de conversion systématique textuelle) ; **Job A Demande+Performance** clé `(hour_start, pickup_location_id)`, **Job B OD** clé `(period_grain, period_start, origin, destination)` ; 12 maps / 2 reduces mesurés en Mission 009 ; **D-03/D-13 closes définitivement (Mission 010, 2026-12-30)** ; sorties structurées/documentées compatibles validation/publication Python, JSONL possible pour agrégats intermédiaires.
- **D-04** : deux configurations explicites — métier/dev blocksize 128 MiB, RF selon environnement (RF=1 stack dev mono-nœud ; RF=2 sur Lab B à 2 DataNodes, capacité suffisante) ; profil B expérimental 1 MiB par surcharge explicite par fichier (`-D dfs.blocksize=1048576`) pour petit corpus synthétique, jamais défaut du pipeline TLC ; ne pas confondre block size, splits et reducers ; **pas de prétention de tolérance aux pannes physiques sur un seul hôte** (RF=2 logique sur 2 conteneurs). Politique RF, topologie et méthodologie de comparaison documentées dans `docs/15` (Mission 008-B).
- **D-05** : rejet minimal (timestamps obligatoires invalides, `dropoff < pickup`, durée/distance négative, zones invalides, pickup hors période) ; anomalies suspectes conservées avec flags (durées longues, distances/vitesses extrêmes, montants négatifs, valeurs nulles, zones inconnues) ; métriques avec leurs propres sous-ensembles valides ; seuils configurables justifiés par profilage.
- **D-06** : fuseau métier `America/New_York`, timestamps naïfs conservés, buckets horaires locaux, fusion des deux occurrences de l'heure répétée d'hiver dans le même bucket mural, pas de reconstruction d'instant UTC exact.
- **D-07** : Demande+Performance heure × zone pickup ; OD jour × origine × destination ; sommes/comptages publiés ; moyennes = sommes/comptages ; `median_duration_min = null` dans le MVP.
- **D-08** : collections `pipeline_runs`, `zones`, `demand_hourly_zone`, `performance_hourly_zone`, `od_flows`, `forecast_hourly_zone` ; clés/index alignés contrats et versionnement sans inventer de champs ; index ciblés puis `explain("executionStats")` (index créés et `explain` exécuté sur 8 requêtes représentatives par la Mission 009 ; revalidation API faite en Mission 011 sur 9 requêtes réelles).
- **D-09** : FastAPI + React/TypeScript + Recharts ; Streamlit exclu.
- **D-10** : cache-aside Redis, TTL initial 300 s, clés `dataset_version` + `run_id` actif + endpoint + paramètres normalisés, MongoDB source de vérité, fallback MongoDB, Redis dérivé/volatil/non critique ; benchmark différé avec API/requêtes réelles.
- **D-11** : prévision horaire des pickups par zone à 24 h ; baselines naïve (t-24 h) et saisonnière (t-168 h), évaluation chronologique sans fuite, modèle complexe seulement si justifié.
- **D-12** : période précédente de même durée ; référence nulle → variation `null` ; référence < 20 pickups → pourcentage masqué, valeurs absolues conservées ; seuil 20 = règle initiale d'affichage.
- **D-14** : provenance `source_file + source_row_number` ; hash = détection de candidats doublons seulement, pas de suppression automatique sans règle métier ; ingestion/publication idempotentes.
- **D-15** : MVP local sans auth, API/frontend sur `127.0.0.1`, MongoDB/Redis non exposés, secrets hors Git, CORS limité, aucun endpoint navigateur de lancement arbitraire de jobs Hadoop/commandes admin ; revue avant déploiement partagé/public.
- Job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) retenu pour valider Java/YARN/HDFS, distinct des agrégats analytiques.

À faire (conditions résiduelles et implémentation) :
- **D-03/D-13 closes définitivement (Mission 010, 2026-12-30)**, T008 close techniquement, aucune validation externe requise ;
- ~~mesurer les couches dérivées complètes~~ **fait en Mission 009** (staging 1,06 GB, clean 1,51 GB, quarantine 2,17 MB, agrégats 1,86 GB ; politique RF dans `docs/15`) ;
- ~~implémenter les règles B de production D-05/D-06/D-14 et les jobs C Java natifs Parquet~~ **fait en Mission 009** ; ~~publier MongoDB D-08~~ **fait en Mission 009** ;
- **fait en Mission 011 (2026-12-30)** : API FastAPI lecture seule (D-09), validation/bornage, règle D-12, sécurité locale/CORS (D-15), tests unitaires API + intégration MongoDB/API réelle isolée, `explain("executionStats")` sur 9 requêtes API réelles (D-08) ;
- **restent à faire** : dashboard React/TypeScript/Recharts (D-09), cache Redis TTL 300 s + fallback et benchmark réel avec l'API (D-10), prévision 24 h (D-11), affichage D-12 dans le dashboard, tests Redis/dashboard/e2e.

**Critères de sortie :** rapport de faisabilité validé, déploiement Docker vérifié par exécution, D-01 à D-16 enregistrées (fait le 2026-12-29), profilage 2025 exploité par les règles D-05/D-06/D-14 implémentées.

## Phase 1 — Environnement Docker, ingestion et qualité

- Mettre en place le compose Docker de développement : **fait le 2026-12-23, stabilisé et validé le 2026-12-25** (`docker-compose.dev.yml`) avec `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` (`redis:8.8`, cache volatile, service obligatoire en démonstration), réseau `nyc-mob-net`, volumes nommés, ports loopback, healthchecks HDFS+YARN/MongoDB/Redis, `restart: unless-stopped`, limites mémoire ; `nyc-mobility-api:dev` future, configuration de démonstration non encore créée.
- **Lab B permanent (Mission 008-B, 2026-12-29)** : `docker-compose.lab-multinode.yml` (profil `b` : master NameNode+ResourceManager + worker1/worker2 DataNode+NodeManager, 10 volumes `lab_*`) configuré en double profil — **A métier : `dfs.blocksize=134217728` (128 MiB) + `dfs.replication=2` par défaut ; B expérimental : surcharge `-D dfs.blocksize=1048576` par fichier** ; `split.maxsize=128 MiB`, `split.minsize=1 MiB`. Validé par exécution réelle : 2 DataNodes LIVE, 2 NodeManagers RUNNING, HDFS HEALTHY, fichier profil A 130 MiB (2 blocs 128 MiB+queue, RF=2, SHA-256), fichier profil B 4 MiB (4 blocs 1 MiB, RF=2), WordCount Java réussi sur les deux profils, redémarrage contrôlé sans suppression de volumes (identité NameNode et SHA-256 identiques, 27 fichiers/32 blocs, aucun OOM). Référence `docs/15`, rapport `docs/reviews/mission008b-lab-b-permanent-dual-profile-report.md`, preuves `reports/evidence/mission008b-lab-b-validation.txt`. Limites : hôte physique unique, RF=2 logique, pas de HA ; les 12 fichiers/15 blocs historiques 1 MiB sont conservés tels quels.
- **Vérifier réellement** : démarrage HDFS/YARN, accès `hdfs dfs`, persistance après recréation des conteneurs, MongoDB ping/écriture, arrêt/redémarrage. *(Fait les 2026-12-23 et 2026-12-25 : 10 tests réels Mission 001, y compris persistance HDFS/MongoDB et Redis indisponible ; voir `reports/evidence/mission001_docker_2026-12-25.txt`.)*
- Compiler le job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`), charger un corpus texte dans HDFS et le soumettre via `hadoop jar ... org.nycmobility.WordCount <input> <output>` ; journaliser commande et sortie réelles (sortie attendue du comptage, statut YARN). *(Fait le 2026-12-25, Mission 004 : JDK 17/Maven hors conteneur, jar 5,2 Ko, `application_1798188482141_0008` `SUCCEEDED`, sortie `hadoop 4`, `hdfs 2`, `java 1`, `mapreduce 2`, `mobility 1`, `nyc 1`, `wordcount 1`, `yarn 2` ; code `poc/wordcount/`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`.)*
- Créer la structure HDFS (`raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`) selon ADR-003. *(Fait — Mission 004 a créé `raw/`, `reference/`, `runs/` et `validation/wordcount/` ; Mission 005 a créé et vérifié vides `staging/yellow_taxi`, `clean/yellow_taxi`, `quarantine/yellow_taxi`, `features/exchange` et `aggregates` par `src/quality/hdfs_layout.py` (idempotent) ; aucune donnée dans les couches dérivées.)*
- Charger les **12 fichiers 2025** et le lookup sans modification (les fichiers 2022–2024 restent différés), selon l'étape A de `docs/14` : contrôles de taille/schéma/lignes, SHA-256, dépôt temporaire puis renommage, refus d'écrasement, manifeste. *(Fait le 2026-12-25, Mission 004 : 12 fichiers + lookup dans HDFS, 48 722 602 lignes, 829 973 299 octets, vérification indépendante 31/31, idempotence `ALREADY_INGESTED`, refus d'écrasement ; code `src/ingestion/`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`.)*
- Implémenter le profilage reproductible et le manifest de run (`run_id`, `dataset_version`, `schema_version`). *(Manifeste d'ingestion A implémenté le 2026-12-25, Mission 004 ; le profilage reproductible local existe depuis le 2026-12-22 et le manifeste de préparation B reste à faire.)*
- Harmoniser la variante C (2025) vers le schéma canonique (le mapping des variantes A/B reste défini pour l'extension différée) ; distinguer harmonisé / valide / rejeté / feature. Préparation/qualité recommandée en Python/PyArrow **par lots** (un fichier/row group/lot à la fois, jamais 48,7 M de lignes en RAM ; étape B de `docs/14` §4.B), sans trancher D-03. *(Socle fait le 2026-12-28, Mission 005 : harmonisation variante C → `canonical_v1` 20 champs + 5 provenance = 25 colonnes, `source_row_number` base 0, sans filtrage ; mapping A/B non implémenté ; pas d'écriture HDFS `staging/`.)*
- Implémenter les règles qualité, flags et quarantaine avec comptages selon **D-05/D-06/D-14 (décidées le 2026-12-29)** : rejet minimal, flags sur anomalies suspectes, sous-ensembles valides par métrique, provenance `source_file + source_row_number`, flag doublon par hash sans suppression automatique ; vérifier `raw_rows = valid_rows + rejected_rows` ; `clean/` est l'unique entrée des jobs analytiques. *(Fait en Mission 009 : règles de production implémentées et exécutées ; `valid_rows=48 720 153`, `rejected_rows=2 449`, `flagged_rows=13 710 295`.)*
- Produire les features temporelles et de trajet de base selon **D-06** : fuseau métier `America/New_York`, buckets horaires en heure locale, fusion des deux occurrences du fall-back dans le même bucket mural, aucune reconstruction d'instant UTC exact. *(Décidé ; à implémenter ; features exclues du staging Mission 005.)*
- **Lecture directe Parquet par Java MapReduce natif** (D-03/D-13, Option A retenue) : aucune conversion texte systématique des 48,7 M de lignes ; prévoir l'articulation qualité/quarantaine (`clean/` Parquet unique entrée de C). Le flux `features/exchange/` reste vide/inutilisé dans le MVP.

**Critères de sortie :** environnement Docker opérationnel **prouvé par sorties observées** (dont job pilote WordCount Java exécuté avec succès sur YARN/HDFS) ; ingestion rejouable ; égalité de réconciliation vérifiée par run ; rapport qualité par fichier ; quarantaine motivée ; `clean/` Parquet prêt pour la lecture directe Java (aucun flux texte requis dans le MVP).

## Phase 2 — Hadoop MapReduce / Streaming

- Le job pilote **WordCount Java** a été compilé et exécuté en Phase 1 ; il reste une preuve technique de Java/YARN/HDFS et ne fait pas partie des agrégats analytiques.
- Implémenter **Option A Java MapReduce natif** (D-03/D-13) : lecture directe Parquet via `ParquetInputFormat` sur `clean/`, sans conversion texte ; **Job A Demande+Performance** clé `(hour_start, pickup_location_id)` et **Job B OD** clé `(period_grain, period_start, origin, destination)` avec grain `day` (D-07). **Fait en Mission 009** ; D-03/D-13 closes définitivement (Mission 010).
- Implémenter les transformations logiques conformément au contrat `specs/001-core-analytics/contracts/mapper-reducer-contracts.md` ; le nombre de mappers/reducers reste un paramètre d'exécution dimensionné par mesures réelles (`docs/14` §4.C.4 et §10.3), sans valeur arbitraire ; Python soumet et surveille YARN mais n'exécute pas MapReduce.
- Écrire les tests unitaires sur fixtures et un test d'intégration Hadoop sur échantillon avec résultat réellement journalisé (statut YARN, compteurs, sortie).
- Réconcilier les agrégats avec un calcul local indépendant (comptages, sommes, moyennes) ; `median_duration_min = null` dans le MVP (D-07), aucune médiane approximative.

**Critères de sortie :** agrégats déterministes (tolérance numérique documentée) ; comptages réconciliés ; contrats respectés ; logs et manifest par run ; `median_duration_min = null` ; architecture Java native réellement exécutée décrite sans ambiguïté.

## Phase 3 — MongoDB

- Créer les collections et index validés (D-08).
- Charger les agrégats de manière idempotente (upsert) et versionnée (`run_id`, `dataset_version`).
- Implémenter les requêtes et pipelines d'agrégation nécessaires au dashboard (rollups par sommes/counts, jamais moyenne de moyennes).
- Tester filtres, pagination, bornes et réponses d'erreur ; documenter les `explain`.

**Critères de sortie :** collections peuplées avec `run_id`/`dataset_version` ; requêtes du dashboard servies par MongoDB ; ré-exécution sans doublons ; `explain` des requêtes principales documenté.

## Phase 4 — Redis et API

- **Fait (Mission 011, 2026-12-30)** : API **FastAPI** lecture seule (`src/api/`, 7 endpoints GET, `forecast` non implémenté → 404), validation/bornage des paramètres, enveloppe de réponse (provenance, avertissements, pagination), règle **D-12** (période précédente de même durée, référence nulle → `null`, référence < 20 pickups → pourcentage masqué, valeurs absolues conservées), sécurité locale D-15 (loopback, CORS restreint, sans auth), tests unitaires (20) et intégration MongoDB/API réelle isolée (11).
- **Reste à faire** : dashboard **React/TypeScript + Recharts** (D-09, Streamlit exclu).
- Service Redis déployé dans Docker (`redis:8.8`, **cache volatile sans persistance**, vérifié les 2026-12-23 et 2026-12-25) ; **reste à implémenter** le cache-aside avec clés `dataset_version` + `run_id` actif + endpoint + paramètres normalisés, **TTL initial 300 s** (D-10) et fallback MongoDB (l'API Mission 011 fonctionne sans Redis avec `meta.cached=false`).
- Mesurer hit/miss et latence sans/avec cache sur un workload répétable avec l'API et des requêtes réelles (benchmark différé D-10).

**Critères de sortie :** Redis déployé et démontré ; cache miss puis hit vérifiés ; invalidation/contournement par version ; fallback MongoDB ; benchmark documenté honnêtement (même si le bénéfice est faible). L'API reste fonctionnelle sans Redis pour la disponibilité des données.

## Phase 5 — Prévision

- Construire les séries horaires par zone à partir des agrégats de demande observée (D-11 : horizon **24 h**).
- Examiner les séries (saisonnalité, trous, zones à faible volume) et mesurer trous/saisonnalités.
- Implémenter et comparer la **baseline naïve** (même heure jour précédent, t-24 h) et la **baseline saisonnière** (même heure semaine précédente, t-168 h) avec split chronologique strict sans fuite.
- Ne retenir un modèle complexe que s'il est justifié par l'évaluation par rapport aux baselines (D-11).
- Évaluer MAE/RMSE globales et par zone ; vérifier l'absence de leakage.
- Publier les prévisions avec `model_version`.

**Critères de sortie :** baseline et modèle évalués sur le même holdout temporel ; résultats comparés ; limites documentées ; prévisions publiées dans MongoDB.

## Phase 6 — Dashboard et démonstration

- Construire les pages Overview, Demand Intelligence, Operational Performance, Forecast & Decision Support avec **React/TypeScript + Recharts** (D-09, Streamlit exclu).
- Ajouter filtres date/zone/borough, état des données, période, `run_id`/`dataset_version`, mention des limites, règle de variation D-12 et sécurité locale D-15 (API/frontend `127.0.0.1`, CORS limité, aucun lancement de job depuis le navigateur).
- Préparer un scénario de démonstration complet : question métier → filtre → indicateur → décision.

**Critères de sortie :** parcours utilisateur complet ; KPI définis et cohérents avec les agrégats ; temps de réponse affichés ; mention « demande observée » visible.

## Phase 7 — Validation finale et livraison

- Tests unitaires, intégration, end-to-end, réconciliation.
- Vérifier Docker (redémarrage/persistance : fait le 2026-12-25 pour l'infrastructure), Redis (miss/hit, TTL 300 s, invalidation par `run_id`/version, fallback applicatif, benchmark : reste à faire avec l'API), MongoDB (idempotence, index et `explain("executionStats")` : idempotence/index validés Mission 009, `explain` revalidé sur requêtes API réelles Mission 011).
- Mesurer temps et ressources ; documenter la méthodologie.
- Compléter le rapport technique, le README d'installation et la présentation.
- Maintenir les ADRs et le registre des décisions à jour (statuts `Accepted` enregistrés le 2026-12-29 ; toute nouvelle décision documentée).

**Critères de sortie :** critères de `09-testing-and-validation-criteria.md` satisfaits ; documentation cohérente ; démo reproductible ; limites et travaux futurs explicites.

## Dépendances critiques

```text
Phase 0 (décisions D-01..D-16 closes 2026-12-29 + profilage)
   ├──► Phase 1 (Docker + ingestion + qualité B production)
   │        └──► Phase 2 (Java MapReduce natif Parquet, Job A/B)
   │                 └──► Phase 3 (MongoDB, index + explain)
   │                          ├──► Phase 4 (FastAPI + Redis TTL 300 s) ──► Phase 6 (React/TS/Recharts)
   │                          └──► Phase 5 (Prévision 24 h, baselines) ──► Phase 6
   └──────────────────────────────────────────────────────────────────────► Phase 7
```

Les décisions D-01 à D-16 sont closes (2026-12-29) et ne bloquent plus le plan ; restent des conditions résiduelles d'implémentation et de mesure (revalidation `explain("executionStats")` sur requêtes API réelles pour D-08, benchmark Redis pour D-10, API/cache/prévision/dashboard, tests d'intégration/JUnit). Ne pas présenter Docker ou Hadoop comme opérationnels avant un test réel ; les preuves Missions 001/004/005/008/008-B restent la référence ; le **Lab B permanent double profil** est validé (`docs/15`) et la politique RF est documentée. **Mission 009 réalisée (2026-12-29)** : B de production, C (Job A/Job B) et première publication E MongoDB exécutés sur les données réelles TLC. Mission 011 réalisée (2026-12-30) : API FastAPI lecture seule, D-12, tests unitaires/intégration MongoDB-API, `explain` sur requêtes API réelles. Prochaine étape : dashboard React/TypeScript/Recharts, cache Redis avec fallback et benchmark réel, prévision 24 h ; ne pas relancer d'expérimentations d'infrastructure non indispensables.
