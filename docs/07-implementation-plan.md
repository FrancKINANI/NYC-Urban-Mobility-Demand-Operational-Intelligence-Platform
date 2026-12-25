# Plan d'implémentation

> Ce plan décrit l'implémentation **future pour les phases de qualité, d'agrégation, d'API et de dashboard**. Ont été exécutés à ce jour : l'infrastructure Docker (Mission 001), le **PoC de lecture Parquet map-only** (Mission 002, 2026-12-25, non analytique), la **Mission 003** (étude/conception du pipeline complet : [`14-analytical-pipeline-architecture.md`](14-analytical-pipeline-architecture.md)), puis la **Mission 004** (2026-12-25 : ingestion HDFS de l'étape A — 12 fichiers 2025 + lookup, manifeste, idempotence, vérification indépendante — et job pilote WordCount Java T019a exécuté sur YARN/HDFS). Aucun job analytique ni aucune règle qualité n'a été exécuté. Les IDs de tâches renvoient à `specs/001-core-analytics/tasks.md`.

## Phase 0 — Validation, faisabilité et cadrage (partiellement fait)

**Objectif :** verrouiller le périmètre, la période, l'environnement et les exigences du barème.

Déjà réalisé :
- Vérification de disponibilité des fichiers Yellow Taxi (contrôle des 48 URL 2022–2025 le 2026-12-15 ; sous-ensemble actif **12 fichiers 2025**), volumes, lignes, variante de schéma C, lookup et échantillons qualité.
- **Profilage complet 2025** exécuté le 2026-12-22 hors pipeline (DuckDB, aucun échantillonnage) : 12 fichiers, 48 722 602 lignes, `reports/data-profile-2026-12-22.md` et `reports/evidence/data_profile_2026-12-22.json`.
- **Mission 002 — étude et PoC de lecture Parquet** (2026-12-25) : Option A Java MapReduce native (`ParquetInputFormat`/`parquet-hadoop 1.15.2`) validée sur YARN/Hadoop 3.5.0 sur fixture 120 lignes + échantillon réel limité 100 000 lignes (types exacts, projection -9,4 % d'octets lus) ; Option B mesurée sur 100 000 lignes (TSV 6,10× / CSV 6,03× / JSONL 23,31× ; pas de Streaming) ; rapport `docs/reviews/parquet-hadoop-ingestion-study.md`, preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt`, code `poc/parquet-hadoop/` ; aucune décision D-03/D-13 tranchée.
- **Mission 003 — architecture complète du pipeline analytique** (2026-12-25) : étapes A–F, comparaison Java/YARN vs Python/PyArrow, formats, erreurs, performances/mémoire, recommandations soumises à validation, prochaines étapes (`docs/14-analytical-pipeline-architecture.md`) ; aucune nouvelle décision tranchée (D-10 reste partielle), aucune implémentation.
- **Mission 004 — ingestion HDFS 2025 et job pilote WordCount Java** (2026-12-25) : 12 fichiers Parquet + Taxi Zone Lookup chargés sous `/data/nyc_mobility/raw/` et `reference/` (48 722 602 lignes, 829 973 299 octets, SHA-256 source = HDFS), manifeste `SUCCEEDED` vérifié indépendamment (31 checks PASS), idempotence `ALREADY_INGESTED` et refus d'écrasement testés, mesures temps/mémoire/espace documentées ; T019a compilé et exécuté sur YARN (`application_1798188482141_0008`, `SUCCEEDED`, sortie conforme). Code `src/ingestion/` et `poc/wordcount/` ; rapport `docs/reviews/mission004-hdfs-ingestion-report.md`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`. Décisions D-03/D-04/D-05/D-06/D-13/D-14 inchangées.
- Inventaire des bases Docker locales (2026-12-15) et convention de nommage projet `nyc-mobility-*` : bases Hadoop 3.5.0 et MongoDB 8.0 (`mongo:8.0`) ; **stack de développement construite le 2026-12-23, puis auditée, stabilisée et validée par 10 tests réels le 2026-12-25** : `nyc-mobility-hadoop:3.5.0` reconstruite (`docker/hadoop/Dockerfile` + entrypoint SIGTERM/garde NameNode), `nyc-mobility-mongodb:8.0` taguée, `nyc-mobility-redis` via `redis:8.8` (cache volatile), `docker-compose.dev.yml` ; persistance HDFS/MongoDB vérifiée, Redis volatile attendu (`reports/evidence/mission001_docker_2026-12-25.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`).
- Inventaire hôte du 2026-12-20 : 4 vCPU, ~15,5 GiB RAM, ~139 Go libres sur `/home`.
- Initialisation de Spec Kit CLI 1.1.0 dans le dépôt.
- Documentation de cadrage, architecture, ADRs, specs et analyse Parquet/jobs.

Décisions prises :
- **D-01 : périmètre 2025 uniquement** (12 fichiers, 48 722 602 lignes, 0,83 GB compressés, variante C) ; **2022–2024 différé**.
- **D-02 : Docker** retenu pour le développement/exécution ; la configuration de déploiement, le dimensionnement et la validation d'exécution restent en attente.
- **D-10 (partiel)** : Redis est obligatoire pour la démonstration (exigence du professeur) et déployé via Docker ; TTL/invalidation/benchmark restent à définir.
- Job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) retenu pour valider Java/YARN/HDFS, distinct des agrégats Streaming.

À faire :
- clarifier avec le professeur la contrainte éventuelle sur les jobs/mappers/reducers (D-03) sans l'inventer ;
- écrire et **exécuter** la configuration Docker (compose, réseau, volumes, healthchecks) et produire les preuves de démarrage ; compléter D-04 ;
- trancher les décisions ouvertes bloquantes (D-05/D-06/D-14 à partir du profilage 2025 ; D-03 après clarification du professeur ; D-13 après benchmark) ;
- valider humainement la recommandation Mission 002 (Option A Java native si Java MapReduce est accepté ; sinon Option B avec TSV) et les recommandations Mission 003 (`docs/14` §12 : séparation B/C, publication activée après validation, adaptateur HDFS étroit, aucun débit/mapper figé) puis compléter le benchmark de parsing Streaming ;
- benchmarker le format d'échange Parquet→Streaming (D-13) — conversion locale déjà mesurée par la Mission 002, parsing Streaming restant à mesurer.

**Critères de sortie :** rapport de faisabilité validé, déploiement Docker vérifié par exécution, D-01 actée (fait) et D-03 tranchée (ou contrainte professeur documentée), profilage 2025 exploité pour figer D-05/D-06/D-14.

## Phase 1 — Environnement Docker, ingestion et qualité

- Mettre en place le compose Docker de développement : **fait le 2026-12-23, stabilisé et validé le 2026-12-25** (`docker-compose.dev.yml`) avec `nyc-mobility-hadoop:3.5.0`, `nyc-mobility-mongodb:8.0`, `nyc-mobility-redis` (`redis:8.8`, cache volatile, service obligatoire en démonstration), réseau `nyc-mob-net`, volumes nommés, ports loopback, healthchecks HDFS+YARN/MongoDB/Redis, `restart: unless-stopped`, limites mémoire ; `nyc-mobility-api:dev` future, configuration de démonstration non encore créée.
- **Vérifier réellement** : démarrage HDFS/YARN, accès `hdfs dfs`, persistance après recréation des conteneurs, MongoDB ping/écriture, arrêt/redémarrage. *(Fait les 2026-12-23 et 2026-12-25 : 10 tests réels Mission 001, y compris persistance HDFS/MongoDB et Redis indisponible ; voir `reports/evidence/mission001_docker_2026-12-25.txt`.)*
- Compiler le job pilote **WordCount Java** (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`), charger un corpus texte dans HDFS et le soumettre via `hadoop jar ... org.nycmobility.WordCount <input> <output>` ; journaliser commande et sortie réelles (sortie attendue du comptage, statut YARN). *(Fait le 2026-12-25, Mission 004 : JDK 17/Maven hors conteneur, jar 5,2 Ko, `application_1798188482141_0008` `SUCCEEDED`, sortie `hadoop 4`, `hdfs 2`, `java 1`, `mapreduce 2`, `mobility 1`, `nyc 1`, `wordcount 1`, `yarn 2` ; code `poc/wordcount/`, preuves `reports/evidence/mission004_hdfs_ingestion_2025.txt`.)*
- Créer la structure HDFS (`raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`) selon ADR-003. *(Partiel — Mission 004 a créé `raw/`, `reference/`, `runs/` et `validation/wordcount/` ; `staging/`, `clean/`, `quarantine/`, `features/` et `aggregates/` restent à créer avec l'étape B/C.)*
- Charger les **12 fichiers 2025** et le lookup sans modification (les fichiers 2022–2024 restent différés), selon l'étape A de `docs/14` : contrôles de taille/schéma/lignes, SHA-256, dépôt temporaire puis renommage, refus d'écrasement, manifeste. *(Fait le 2026-12-25, Mission 004 : 12 fichiers + lookup dans HDFS, 48 722 602 lignes, 829 973 299 octets, vérification indépendante 31/31, idempotence `ALREADY_INGESTED`, refus d'écrasement ; code `src/ingestion/`, rapport `docs/reviews/mission004-hdfs-ingestion-report.md`.)*
- Implémenter le profilage reproductible et le manifest de run (`run_id`, `dataset_version`, `schema_version`). *(Manifeste d'ingestion A implémenté le 2026-12-25, Mission 004 ; le profilage reproductible local existe depuis le 2026-12-22 et le manifeste de préparation B reste à faire.)*
- Harmoniser la variante C (2025) vers le schéma canonique (le mapping des variantes A/B reste défini pour l'extension différée) ; distinguer harmonisé / valide / rejeté / feature. Préparation/qualité recommandée en Python/PyArrow **par lots** (un fichier/row group/lot à la fois, jamais 48,7 M de lignes en RAM ; étape B de `docs/14` §4.B), sans trancher D-03.
- Implémenter les règles qualité, flags et quarantaine avec comptages ; vérifier `raw_rows = valid_rows + rejected_rows` selon les conditions documentées ; `clean/` est l'unique entrée des jobs analytiques.
- Produire les features temporelles et de trajet de base.
- **Convertir Parquet → format d'échange texte** (D-13) avec comptage et tests de contrat — uniquement si Hadoop Streaming/Option B est retenu ; si Option A Java MapReduce native est validée, prévoir la lecture directe Parquet et l'articulation qualité/quarantaine (Python ou Java).

**Critères de sortie :** environnement Docker opérationnel **prouvé par sorties observées** (dont job pilote WordCount Java exécuté avec succès sur YARN/HDFS) ; ingestion rejouable ; égalité de réconciliation vérifiée par run ; rapport qualité par fichier ; quarantaine motivée ; flux d'échange produit depuis Parquet avec `exchange_rows` comptés.

## Phase 2 — Hadoop MapReduce / Streaming

- Le job pilote **WordCount Java** a été compilé et exécuté en Phase 1 ; il reste une preuve technique de Java/YARN/HDFS et ne fait pas partie des agrégats analytiques.
- Finaliser la conception des jobs à partir de `docs/13-processing-and-parquet-analysis.md`, de l'architecture complète `docs/14` (étapes C/D/E) et des mesures de profilage (D-03) ; si le professeur impose une contrainte, l'intégrer explicitement.
- Implémenter les transformations logiques retenues (Demande, Performance, OD) conformément aux contrats de `contracts/mapper-reducer-contracts.md`, indépendamment du nombre de jobs ; architecture candidate dans `docs/14` §4.C (Job A Demande+Performance, Job B OD, composite si contrainte).
- Implémenter le(s) job(s)/reducer(s) et l'orchestration retenue ; le nombre de tâches reducer est un paramètre d'exécution. Dimensionner mappers/reducers par mesures réelles (`docs/14` §4.C.4 et §10.3), sans valeur arbitraire ; Python soumet et surveille YARN mais n'exécute pas MapReduce.
- Compléter le benchmark du format d'échange (volume, temps de parsing dans Streaming, taille) — conversion locale déjà mesurée par la Mission 002 — puis figer D-13 ou choisir l'Option A Java native sans échange.
- Écrire les tests unitaires sur fixtures et un test d'intégration Hadoop Streaming sur échantillon avec résultat réellement journalisé.
- Réconcilier les agrégats avec un calcul local indépendant (comptages, sommes, moyennes) et vérifier la médiane (omettre explicitement ou calcul exact selon D-07).

**Critères de sortie :** agrégats déterministes (tolérance numérique documentée) ; comptages réconciliés ; contrats respectés ; logs et manifest par run ; aucun recours à une médiane approximative non déclarée ; mode d'orchestration réellement exécuté décrit sans ambiguïté.

## Phase 3 — MongoDB

- Créer les collections et index validés (D-08).
- Charger les agrégats de manière idempotente (upsert) et versionnée (`run_id`, `dataset_version`).
- Implémenter les requêtes et pipelines d'agrégation nécessaires au dashboard (rollups par sommes/counts, jamais moyenne de moyennes).
- Tester filtres, pagination, bornes et réponses d'erreur ; documenter les `explain`.

**Critères de sortie :** collections peuplées avec `run_id`/`dataset_version` ; requêtes du dashboard servies par MongoDB ; ré-exécution sans doublons ; `explain` des requêtes principales documenté.

## Phase 4 — Redis et API

- Choisir le framework API (D-09) et définir les endpoints.
- Implémenter la validation des paramètres et l'enveloppe de réponse (provenance, avertissements, pagination).
- Service Redis déployé dans Docker (`redis:8.8`, **cache volatile sans persistance**, vérifié les 2026-12-23 et 2026-12-25) ; implémenter ensuite le cache-aside avec clés versionnées, TTL configurable (D-10) et fallback MongoDB (non testable sans API).
- Mesurer hit/miss et latence sans/avec cache sur un workload répétable.

**Critères de sortie :** Redis déployé et démontré ; cache miss puis hit vérifiés ; invalidation/contournement par version ; fallback MongoDB ; benchmark documenté honnêtement (même si le bénéfice est faible). L'API reste fonctionnelle sans Redis pour la disponibilité des données.

## Phase 5 — Prévision

- Construire les séries horaires par zone à partir des agrégats de demande observée.
- Examiner les séries (saisonnalité, trous, zones à faible volume) avant de choisir un modèle.
- Implémenter la baseline naïve et le split chronologique strict.
- Sélectionner et entraîner un modèle candidat après baseline (D-11).
- Évaluer MAE/RMSE globales et par zone ; vérifier l'absence de leakage.
- Publier les prévisions avec `model_version`.

**Critères de sortie :** baseline et modèle évalués sur le même holdout temporel ; résultats comparés ; limites documentées ; prévisions publiées dans MongoDB.

## Phase 6 — Dashboard et démonstration

- Construire les pages Overview, Demand Intelligence, Operational Performance, Forecast & Decision Support (framework D-09 ouvert).
- Ajouter filtres date/zone/borough, état des données, période, `run_id`/`dataset_version`, mention des limites.
- Préparer un scénario de démonstration complet : question métier → filtre → indicateur → décision.

**Critères de sortie :** parcours utilisateur complet ; KPI définis et cohérents avec les agrégats ; temps de réponse affichés ; mention « demande observée » visible.

## Phase 7 — Validation finale et livraison

- Tests unitaires, intégration, end-to-end, réconciliation.
- Vérifier Docker (redémarrage/persistance : fait le 2026-12-25 pour l'infrastructure), Redis (miss/hit, TTL, invalidation, fallback applicatif, benchmark : reste à faire avec l'API), MongoDB (idempotence, index : reste à faire).
- Mesurer temps et ressources ; documenter la méthodologie.
- Compléter le rapport technique, le README d'installation et la présentation.
- Mettre à jour les ADRs (Proposed → Accepted après validation explicite) et le registre des décisions.

**Critères de sortie :** critères de `09-testing-and-validation-criteria.md` satisfaits ; documentation cohérente ; démo reproductible ; limites et travaux futurs explicites.

## Dépendances critiques

```text
Phase 0 (décisions + profilage + D-03/D-13)
   ├──► Phase 1 (Docker + ingestion/qualité + conversion Parquet)
   │        └──► Phase 2 (Hadoop MapReduce/Streaming)
   │                 └──► Phase 3 (MongoDB)
   │                          ├──► Phase 4 (API + cache Redis) ──► Phase 6 (Dashboard)
   │                          └──► Phase 5 (Forecast) ──────────────► Phase 6
   └─────────────────────────────────────────────────────────────────► Phase 7
```

Ne pas démarrer la Phase 2 avant d'avoir tranché D-03 (analyse/profiling/contrainte professeur), D-05 (règles bloquantes) et D-13 (benchmark format). Ne pas figer le dimensionnement HDFS avant l'inventaire des ressources Docker (D-04). Ne pas présenter Docker ou Hadoop comme opérationnels avant un test réel. La Mission 003 (`docs/14`) a fourni l'architecture cible et les recommandations à valider ; la **Mission 004** (2026-12-25) a réalisé l'ingestion HDFS (A) et le job pilote WordCount Java (T019a) avec mesures et preuves. La prochaine mission recommandée est le **socle de préparation/qualité par lots (B)** avec mesures réelles et fixtures de réconciliation, sans règles de production non validées (D-05/D-06/D-14) et sans traitement analytique complet tant que les décisions bloquantes ne sont pas prises.
