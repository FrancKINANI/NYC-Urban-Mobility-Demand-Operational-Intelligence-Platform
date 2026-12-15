# Plan d'implémentation

> Ce plan décrit l'implémentation **future**. Aucune phase de pipeline n'a été exécutée à ce stade. Les IDs de tâches renvoient à `specs/001-core-analytics/tasks.md`.

## Phase 0 — Validation, faisabilité et cadrage (partiellement fait)

**Objectif :** verrouiller le périmètre, la période, l'environnement et les exigences du barème.

Déjà réalisé :
- Vérification de disponibilité des 48 fichiers Yellow Taxi 2022–2025, volumes, lignes, variantes de schéma, lookup et échantillons qualité (2026-12-15).
- Inventaire des images Docker locales (2026-12-15) : `tp-hadoop:3.5.0` (Hadoop 3.5.0), `mongo:8.0`/`tp04-mongodb:8.0`, pas d'image Redis (image officielle à tirer ; Redis est obligatoire en démonstration).
- Initialisation de Spec Kit CLI 1.1.0 dans le dépôt.
- Documentation de cadrage, architecture, ADRs, specs et analyse Parquet/jobs.

Décisions prises :
- **D-02 : Docker** retenu pour le développement/exécution ; la configuration de déploiement, le dimensionnement et la validation d'exécution restent en attente.
- **D-10 (partiel)** : Redis est obligatoire pour la démonstration (exigence du professeur) et déployé via Docker ; TTL/invalidation/benchmark restent à définir.

À faire :
- clarifier avec le professeur la contrainte éventuelle sur les jobs/mappers/reducers (D-03) sans l'inventer ;
- écrire et **exécuter** la configuration Docker (compose, réseau, volumes, healthchecks) et produire les preuves de démarrage ; compléter D-04 ;
- valider la période (D-01) et les décisions ouvertes bloquantes ;
- profiler les 48 fichiers (ou la période retenue) et produire le rapport de profilage complet ;
- benchmarker le format d'échange Parquet→Streaming (D-13).

**Critères de sortie :** rapport de faisabilité validé, période et déploiement Docker vérifiés par exécution, décisions D-01/D-03 tranchées (ou contrainte professeur documentée), profilage complet exécuté.

## Phase 1 — Environnement Docker, ingestion et qualité

- Mettre en place le compose Docker de développement : `tp-hadoop:3.5.0`, `mongo:8.0`, Redis (image officielle à tirer, service obligatoire en démonstration), réseau dédié, volumes NameNode/DataNode/MongoDB, ports loopback, healthchecks.
- **Vérifier réellement** : démarrage HDFS/YARN, accès `hdfs dfs`, persistance après recréation des conteneurs, MongoDB ping/écriture, arrêt/redémarrage.
- Créer la structure HDFS (`raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`).
- Charger les fichiers bruts et le lookup sans modification.
- Implémenter le profilage reproductible et le manifest de run (`run_id`, `dataset_version`, `schema_version`).
- Harmoniser les 3 variantes de schéma vers le schéma canonique ; distinguer harmonisé / valide / rejeté / feature.
- Implémenter les règles qualité, flags et quarantaine avec comptages ; vérifier `raw_rows = valid_rows + rejected_rows` selon les conditions documentées.
- Produire les features temporelles et de trajet de base.
- **Convertir Parquet → format d'échange texte** (D-13) avec comptage et tests de contrat.

**Critères de sortie :** environnement Docker opérationnel **prouvé par sorties observées** ; ingestion rejouable ;égalité de réconciliation vérifiée par run ; rapport qualité par fichier ; quarantaine motivée ; flux d'échange produit depuis Parquet avec `exchange_rows` comptés.

## Phase 2 — Hadoop MapReduce / Streaming

- Finaliser la conception des jobs à partir de l'analyse de `docs/13-processing-and-parquet-analysis.md` et des mesures de profilage (D-03) ; si le professeur impose une contrainte, l'intégrer explicitement.
- Implémenter les transformations logiques retenues (Demande, Performance, OD) conformément aux contrats de `contracts/mapper-reducer-contracts.md`, indépendamment du nombre de jobs.
- Implémenter le(s) job(s)/reducer(s) et l'orchestration retenue ; le nombre de tâches reducer est un paramètre d'exécution.
- Réaliser un benchmark du format d'échange (volume, temps de parsing, taille) et figer D-13.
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
- Déployer Redis dans Docker (image officielle à tirer) et implémenter le cache-aside avec clés versionnées, TTL configurable (D-10) et fallback MongoDB.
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
- Vérifier Docker (redémarrage/persistance), Redis (miss/hit, TTL, invalidation, fallback, benchmark), MongoDB (idempotence, index).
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

Ne pas démarrer la Phase 2 avant d'avoir tranché D-03 (analyse/profiling/contrainte professeur), D-05 (règles bloquantes) et D-13 (benchmark format). Ne pas figer le dimensionnement HDFS avant l'inventaire des ressources Docker (D-04). Ne pas présenter Docker ou Hadoop comme opérationnels avant un test réel.
