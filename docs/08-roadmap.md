# Roadmap indicative

> Planning relatif à ajuster selon la date de remise, le barème et les résultats du profilage. Aucune date absolue n'est fixée. Les IDs de tâches renvoient à `specs/001-core-analytics/tasks.md`. Périmètre actif : **2025 uniquement** (D-01) ; 2022–2024 différé.

| Sprint | Focus | Livrables / tâches clés | Critère de sortie |
|---|---|---|---|
| **S0** | Cadrage + faisabilité + décisions | Charter, rapport de faisabilité, Spec Kit init, ADRs, registre des décisions ; inventaire Docker et convention `nyc-mobility-*` ; analyse Parquet/jobs ; **profilage 2025** ; clarification D-03 | **D-01 tranchée (2025 uniquement)**, D-02 Docker retenu ; décisions bloquantes restantes prises ou plan de validation daté |
| **S1** | Docker + ingestion + HDFS + WordCount pilote | **Fait les 2026-12-23 et 2026-12-25 :** compose dev (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` avec `redis:8.8` volatile), démarrage/persistance HDFS-MongoDB réels, audit/stabilisation et 10 tests réels Mission 001 (rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`), preuves archivées ; **Mission 002 (2026-12-25) : étude + PoC Java map-only de lecture Parquet exécuté sur YARN** (fixture 120 lignes + échantillon réel limité 100 000 lignes ; `docs/reviews/parquet-hadoop-ingestion-study.md`). **Mission 004 (2026-12-25) :** structure HDFS `raw/`/`reference/`/`runs/`, chargement des 12 fichiers Parquet 2025 + lookup (48 722 602 lignes, 829 973 299 octets), manifeste `SUCCEEDED` vérifié indépendamment, idempotence/refus d'écrasement, et job pilote **WordCount Java** compilé et exécuté sur YARN/HDFS (`application_1798188482141_0008` `SUCCEEDED`, sortie conforme ; rapport `docs/reviews/mission004-hdfs-ingestion-report.md`) — **S1 terminé** ; **Mission 005 (2026-12-28) :** socle B par lots sans règles de production (`src/quality/`, 18 tests unitaires, échantillon HDFS borné 100 000 lignes) et répertoires `staging/`, `clean/`, `quarantine/`, `features/exchange/`, `aggregates/` créés **vides** (rapport `docs/reviews/mission005-batch-quality-report.md`) ; restent les règles qualité de production, l'écriture HDFS dérivée et les features (S2) | Stack Docker opérationnelle avec preuves (fait) + ingestion 2025 rejouable + WordCount Java exécuté sur YARN/HDFS avec sortie observée + socle B testé sur échantillon borné |
| **S2** | Qualité + features + lecture/conversion Parquet | Schéma canonique (variante C active, A/B pour extension différée), définitions harmonisé/valide/rejeté/feature, règles qualité (D-05/D-06/D-14 issues du profilage 2025), quarantaine, features, **lecture native Parquet (Option A) ou conversion Parquet → échange texte (Option B)** selon D-03/D-13 ; conversion locale déjà mesurée sur 100 000 lignes par la Mission 002 (TSV recommandé si Streaming) ; **socle B par lots fait par la Mission 005 (2026-12-28)** : harmonisation variante C 25 colonnes, profilage, mécanique de partition/réconciliation, 18 tests unitaires, répertoires HDFS dérivés créés vides — restent règles qualité de production, écriture HDFS dérivée, features, `trip_id`/manifeste de préparation et conversion | Comptages réconciliés (`raw_rows = valid_rows + rejected_rows`), rejets motivés, flux d'échange compté et testé ou lecture native validée |
| **S3** | Hadoop MapReduce/Streaming | Conception finale des jobs (D-03) après validation humaine (Streaming Python vs Java MapReduce), transformations logiques Demande/Performance/OD, reducer(s) et orchestration retenue, tests, intégration (le job pilote WordCount Java, déjà exécuté en S1, reste une preuve technique distincte) | Agrégats déterministes et réconciliés sur échantillon ; architecture exécutée décrite sans ambiguïté |
| **S4** | MongoDB | Collections, index (`explain`), publication idempotente versionnée, requêtes dashboard | Requêtes principales servies et testées, re-run sans doublon |
| **S5** | API + cache Redis (obligatoire en démonstration) | Endpoints, validation, enveloppe/métadonnées ; Redis dans Docker et cache-aside ; benchmark | Validation API testée ; cache miss/hit, TTL/invalidation et fallback vérifiés ; benchmark documenté honnêtement |
| **S6** | Forecasting | Séries horaires, examen des séries, baseline naïve, split chronologique, modèle candidat, évaluation | MAE/RMSE vs baseline sur split temporel, absence de leakage |
| **S7** | Dashboard | Overview, Demand, Performance, Forecast, filtres, métadonnées (framework D-09 ouvert) | Parcours de démonstration complet |
| **S8** | Hardening + soutenance | Tests E2E, benchmarks, rapport, démo, mise à jour ADRs et registre des décisions | Tous les critères de validation satisfaits, preuves réelles |

## Priorisation MoSCoW

### Must-have
- Data feasibility et profilage complet de la période retenue (**2025 fait le 2026-12-22**).
- Environnement Docker stabilisé et validé (2026-12-25) avec persistance HDFS/MongoDB et Redis volatile.
- Job pilote **WordCount Java** compilé et exécuté sur YARN/HDFS (`nyc-mobility-wordcount.jar`, sortie observée).
- HDFS et pipeline d'ingestion/qualité ; lecture native Parquet validée par PoC ou conversion Parquet → échange Streaming (D-03/D-13).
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
- Extension 2026 ou 2022–2024 (différé, hors périmètre actuel).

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
| J1 — Données propres | Fin S2 | Rapport de profilage + réconciliation raw/clean/quarantine + lecture Parquet native ou conversion testée (selon D-03/D-13) |
| J2 — Agrégats distribués | Fin S3 | Sorties Hadoop comparées à un calcul de référence |
| J3 — Service analytique | Fin S5 | Requêtes MongoDB + API testée + cache Redis (Docker) mesuré |
| J4 — Prédiction | Fin S6 | MAE/RMSE baseline vs modèle sur holdout temporel |
| J5 — Démo | Fin S8 | Scénario complet + documentation finale |
