# Roadmap indicative

> Planning relatif à ajuster selon la date de remise, le barème et les résultats du profilage. Aucune date absolue n'est fixée. Les IDs de tâches renvoient à `specs/001-core-analytics/tasks.md`.

| Sprint | Focus | Livrables / tâches clés | Critère de sortie |
|---|---|---|---|
| **S0** | Cadrage + faisabilité + décisions | Charter, rapport de faisabilité, Spec Kit init, ADRs, registre des décisions ; inventaire Docker ; analyse Parquet/jobs ; clarification D-03 et validation D-01 | Décisions bloquantes prises ou plan de validation daté ; **D-02 Docker retenu** |
| **S1** | Docker + ingestion + HDFS | Compose dev (tp-hadoop, MongoDB, Redis — service obligatoire en démonstration, image officielle à tirer), test réel de démarrage/persistance, structure HDFS, chargement raw/reference, manifest de run, profilage complet | Stack Docker opérationnelle avec preuves + ingestion rejouable + rapport de profilage complet |
| **S2** | Qualité + features + conversion Parquet | Schéma canonique, définitions harmonisé/valide/rejeté/feature, règles qualité, quarantaine, features, **conversion Parquet → échange texte** (D-13) | Comptages réconciliés (`raw_rows = valid_rows + rejected_rows`), rejets motivés, flux d'échange compté et testé |
| **S3** | Hadoop MapReduce/Streaming | Conception finale des jobs (D-03), transformations logiques Demande/Performance/OD, reducer(s) et orchestration retenue, tests, intégration | Agrégats déterministes et réconciliés sur échantillon ; architecture exécutée décrite sans ambiguïté |
| **S4** | MongoDB | Collections, index (`explain`), publication idempotente versionnée, requêtes dashboard | Requêtes principales servies et testées, re-run sans doublon |
| **S5** | API + cache Redis (obligatoire en démonstration) | Endpoints, validation, enveloppe/métadonnées ; Redis dans Docker et cache-aside ; benchmark | Validation API testée ; cache miss/hit, TTL/invalidation et fallback vérifiés ; benchmark documenté honnêtement |
| **S6** | Forecasting | Séries horaires, examen des séries, baseline naïve, split chronologique, modèle candidat, évaluation | MAE/RMSE vs baseline sur split temporel, absence de leakage |
| **S7** | Dashboard | Overview, Demand, Performance, Forecast, filtres, métadonnées (framework D-09 ouvert) | Parcours de démonstration complet |
| **S8** | Hardening + soutenance | Tests E2E, benchmarks, rapport, démo, mise à jour ADRs et registre des décisions | Tous les critères de validation satisfaits, preuves réelles |

## Priorisation MoSCoW

### Must-have
- Data feasibility et profilage complet de la période retenue.
- Environnement Docker testé avec persistance HDFS/MongoDB.
- HDFS et pipeline d'ingestion/qualité ; conversion Parquet → échange Streaming.
- Hadoop MapReduce/Streaming avec architecture justifiée par l'analyse (D-03, sans nombre de jobs/mappers/reducers présupposé).
- MongoDB avec collections, index, publication idempotente.
- Redis déployé via Docker et démontré (obligatoire en démonstration) avec mesure réelle ; l'API ne doit pas dépendre de Redis pour la disponibilité des données.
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
2. Ne pas ajouter une technologie non justifiée ; Redis est exigé par le professeur pour la démonstration mais n'est pas requis pour la disponibilité des données ni pour toutes les requêtes.
3. Un sprint ne se termine pas sur une affirmation non vérifiée : les critères de sortie doivent être démontrés par une commande ou une observation.
4. Les décisions ouvertes bloquantes doivent être résolues avant le sprint concerné : D-13 et D-03 avant S3, D-05/D-06 avant S2, D-08 avant S4, D-10 avant S5, D-11 avant S6.
5. Ne pas présenter Docker/Hadoop/HDFS/MongoDB/Redis comme opérationnels sans test réel.

## Jalons de validation

| Jalon | Moment | Preuve attendue |
|---|---|---|
| J0 — Faisabilité et environnement | Fin S0/S1 | Rapport de faisabilité + décisions + preuves de démarrage Docker/persistance |
| J1 — Données propres | Fin S2 | Rapport de profilage + réconciliation raw/clean/quarantine + conversion Parquet testée |
| J2 — Agrégats distribués | Fin S3 | Sorties Hadoop comparées à un calcul de référence |
| J3 — Service analytique | Fin S5 | Requêtes MongoDB + API testée + cache Redis (Docker) mesuré |
| J4 — Prédiction | Fin S6 | MAE/RMSE baseline vs modèle sur holdout temporel |
| J5 — Démo | Fin S8 | Scénario complet + documentation finale |
