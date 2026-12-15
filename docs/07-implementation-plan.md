# Plan d'implémentation

> Ce plan décrit l'implémentation **future**. Aucune phase de pipeline n'a été exécutée à ce stade. Les IDs de tâches renvoient à `specs/001-core-analytics/tasks.md`.

## Phase 0 — Validation, faisabilité et cadrage (partiellement fait)

**Objectif :** verrouiller le périmètre, la période, l'environnement et les exigences du barème.

Déjà réalisé :
- Vérification de disponibilité des 48 fichiers Yellow Taxi 2022–2025, volumes, lignes, variantes de schéma, lookup et échantillons qualité (2026-12-15).
- Initialisation de Spec Kit CLI 1.1.0 dans le dépôt.
- Documentation de cadrage, architecture, ADRs et spécifications.

À faire :
- confirmer les exigences exactes du professeur (notamment 3 mappers + reducer, D-03) ;
- choisir l'environnement d'exécution (cluster école ou Docker, D-02) et inventorier CPU/RAM/disque/nœuds ;
- valider la période (D-01) et les décisions ouvertes bloquantes ;
- profiler les 48 fichiers (ou la période retenue) et produire le rapport de profilage complet.

**Critères de sortie :** rapport de faisabilité validé, période et environnement confirmés, décisions D-01/D-02/D-03 tranchées, plan de profilage exécuté.

## Phase 1 — Ingestion et qualité

- Créer la structure HDFS (`raw/`, `reference/`, `staging/`, `clean/`, `quarantine/`, `features/`, `aggregates/`, `runs/`).
- Charger les fichiers bruts et le lookup sans modification.
- Implémenter le profilage reproductible et le manifest de run.
- Harmoniser les 3 variantes de schéma vers le schéma canonique.
- Implémenter les règles qualité, flags et quarantaine avec comptages.
- Produire les features temporelles et de trajet de base.

**Critères de sortie :** ingestion rejouable ; `raw_rows = valid_rows + rejected_rows` ; rapport qualité par fichier ; quarantaine motivée ; données canoniques disponibles pour Hadoop Streaming.

## Phase 2 — Features et Hadoop MapReduce/Streaming

- Définir et geler les contrats d'échange mapper/reducer (format D-13).
- Implémenter les trois responsabilités logiques :
  - Demand mapper ;
  - Performance mapper ;
  - OD mapper.
- Implémenter le(s) reducer(s) et l'orchestration retenue (D-03).
- Écrire les tests unitaires sur fixtures et le test d'intégration Hadoop Streaming.
- Réconcilier les comptages avec un échantillon de référence (calcul local indépendant).

**Critères de sortie :** agrégats déterministes ; comptages réconciliés ; contrats respectés ; logs et manifest par run ; aucun recours à une médiane approximative non déclarée.

## Phase 3 — MongoDB

- Créer les collections et index validés (D-08).
- Charger les agrégats de manière idempotente (upsert) et versionnée.
- Implémenter les requêtes et pipelines d'agrégation nécessaires au dashboard.
- Tester filtres, pagination, bornes et réponses d'erreur.

**Critères de sortie :** collections peuplées avec `run_id`/`dataset_version` ; requêtes du dashboard servies par MongoDB ; ré-exécution sans doublons ; `explain` des requêtes principales documenté.

## Phase 4 — Redis et API

- Choisir le framework API (D-09) et définir les endpoints.
- Implémenter la validation des paramètres et l'enveloppe de réponse.
- Implémenter le cache-aside Redis avec clés versionnées, TTL et fallback (D-10).
- Mesurer hit/miss et latence sans/avec cache sur un workload répétable.

**Critères de sortie :** cache miss puis hit vérifiés ; invalidation/contournement par version ; fallback MongoDB ; bénéfice mesuré documenté (ou absence de bénéfice constatée honnêtement).

## Phase 5 — Prévision

- Construire les séries horaires par zone à partir des agrégats de demande observée.
- Implémenter la baseline naïve et le split chronologique.
- Sélectionner et entraîner un modèle candidat (D-11).
- Évaluer MAE/RMSE globales et par zone ; vérifier l'absence de leakage.
- Publier les prévisions avec `model_version`.

**Critères de sortie :** baseline et modèle évalués sur le même holdout temporel ; résultats comparés ; limites documentées ; prévisions publiées dans MongoDB.

## Phase 6 — Dashboard et démonstration

- Construire les pages Overview, Demand Intelligence, Operational Performance, Forecast & Decision Support (framework D-09).
- Ajouter filtres date/zone/borough, état des données, période, `run_id`/`dataset_version`, mention des limites.
- Préparer un scénario de démonstration complet : question métier → filtre → indicateur → décision.

**Critères de sortie :** parcours utilisateur complet ; KPI définis et cohérents avec les agrégats ; temps de réponse affichés ; mention « demande observée » visible.

## Phase 7 — Validation finale et livraison

- Tests unitaires, intégration, end-to-end, réconciliation.
- Vérifier Redis (TTL, invalidation, fallback), MongoDB (idempotence, index).
- Mesurer temps et ressources ; documenter la méthodologie.
- Compléter le rapport technique, le README d'installation et la présentation.
- Mettre à jour les ADRs (Proposed → Accepted) et le registre des décisions.

**Critères de sortie :** critères de `09-testing-and-validation-criteria.md` satisfaits ; documentation cohérente ; démo reproductible ; limites et travaux futurs explicites.

## Dépendances critiques

```text
Phase 0 (décisions + profilage)
   ├──► Phase 1 (ingestion/qualité)
   │        └──► Phase 2 (Hadoop Streaming)
   │                 └──► Phase 3 (MongoDB)
   │                          ├──► Phase 4 (Redis/API) ──► Phase 6 (Dashboard)
   │                          └──► Phase 5 (Forecast) ────► Phase 6
   └──────────────────────────────────────────────────────► Phase 7
```

Ne pas démarrer la Phase 2 avant d'avoir tranché D-03 et D-05 (au moins les règles bloquantes). Ne pas figer le dimensionnement HDFS avant l'inventaire cluster (D-02/D-04).
