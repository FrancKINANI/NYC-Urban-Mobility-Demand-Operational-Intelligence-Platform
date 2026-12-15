# Roadmap indicative

> Planning relatif à ajuster selon la date de remise, le barème et la disponibilité du cluster. Aucune date absolue n'est fixée. Les IDs de tâches renvoient à `specs/001-core-analytics/tasks.md`.

| Sprint | Focus | Livrables / tâches clés | Critère de sortie |
|---|---|---|---|
| **S0** | Cadrage + faisabilité | Charter, rapport de faisabilité, Spec Kit init, ADRs, décisions D-01/D-02/D-03 | Décisions bloquantes prises ou plan de validation daté |
| **S1** | Ingestion + HDFS | Structure HDFS, chargement raw/reference, manifest de run, profilage complet | Ingestion rejouable et rapport de profilage complet |
| **S2** | Qualité + features | Schéma canonique, règles qualité, quarantaine, features de base | Comptages réconciliés, rejets motivés |
| **S3** | Hadoop Streaming | Contrats mapper/reducer, 3 mappers logiques, reducer, tests, intégration | Agrégats déterministes et réconciliés sur échantillon |
| **S4** | MongoDB | Collections, index, publication idempotente, requêtes dashboard | Requêtes principales servies et testées |
| **S5** | Redis + API | Endpoints, validation, cache-aside, benchmark | Hit/miss et latence mesurés, fallback vérifié |
| **S6** | Forecasting | Séries horaires, baseline, modèle candidat, évaluation | MAE/RMSE vs baseline sur split temporel |
| **S7** | Dashboard | Overview, Demand, Performance, Forecast, filtres, métadonnées | Parcours de démonstration complet |
| **S8** | Hardening + soutenance | Tests E2E, benchmarks, rapport, démo, mise à jour ADRs | Tous les critères de validation satisfaits |

## Priorisation MoSCoW

### Must-have
- Data feasibility et profilage complet de la période retenue.
- HDFS et pipeline d'ingestion/qualité.
- Hadoop Streaming avec trois responsabilités de mapping documentées et un reducer.
- MongoDB avec collections, index, publication idempotente.
- Redis avec preuve d'utilisation et mesure.
- Dashboard demande/performance.
- Qualité, tests et réconciliation.

### Should-have
- Prévision par zone × heure avec baseline et évaluation.
- Carte géographique des zones.
- Benchmark cache détaillé.
- Monitoring des runs (`pipeline_runs`).
- Métadonnées de run exposées dans le dashboard.

### Could-have
- Analyse d'autres types de taxi (Green, FHV).
- Météo/calendrier externe.
- Détection d'anomalies avancée.
- Comparaison de périodes exceptionnelles.
- Extension 2026.

## Règles de priorisation

1. Ne pas démarrer les extensions avant que le pipeline Demand-Performance de bout en bout soit stable.
2. Ne pas ajouter une technologie non justifiée.
3. Un sprint ne se termine pas sur une affirmation non vérifiée : les critères de sortie doivent être démontrés par une commande ou une observation.
4. Les décisions ouvertes bloquantes doivent être résolues avant le sprint concerné : D-03/D-05 avant S2–S3, D-08 avant S4, D-10 avant S5, D-11 avant S6.

## Jalons de validation

| Jalon | Moment | Preuve attendue |
|---|---|---|
| J0 — Faisabilité | Fin S0 | Rapport de faisabilité + décisions D-01/D-02/D-03 |
| J1 — Données propres | Fin S2 | Rapport de profilage + réconciliation raw/clean/quarantine |
| J2 — Agrégats distribués | Fin S3 | Sorties Hadoop comparées à un calcul de référence |
| J3 — Service analytique | Fin S5 | Requêtes MongoDB + cache Redis mesuré |
| J4 — Prédiction | Fin S6 | MAE/RMSE baseline vs modèle sur holdout temporel |
| J5 — Démo | Fin S8 | Scénario complet + documentation finale |
