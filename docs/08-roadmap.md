# Roadmap indicative

> Planning relatif à ajuster selon la date de remise, le barème et les résultats du profilage. Aucune date absolue n'est fixée. Les IDs de tâches renvoient à `specs/001-core-analytics/tasks.md`. Périmètre actif : **Yellow Taxi 2025 uniquement** (D-01/D-16) ; 2022–2024, 2026 et autres types de taxi hors MVP. **Décisions D-01 à D-16 closes définitivement (Mission 010, 2026-12-30)** : la roadmap décrit les travaux restants (tests E2E complets en CI, charge concurrente, orchestration YARN/WebHDFS, durcissement avant exposition publique) après les Missions 011–014 (API FastAPI, cache Redis, dashboard 5 vues, prévision D-11 publiée). La migration Kiri (URL publique de démonstration en classe) est planifiée comme évolution à venir (`docs/17`).

| Sprint | Focus | Livrables / tâches clés | Critère de sortie |
|---|---|---|---|
| **S0** | Cadrage + faisabilité + décisions | Charter, rapport de faisabilité, Spec Kit init, ADRs, registre des décisions ; inventaire Docker et convention `nyc-mobility-*` ; analyse Parquet/jobs ; **profilage 2025** ; **clôture documentaire D-01 à D-16 (Mission 008-A, 2026-12-29)** | **Décisions D-01 à D-16 closes** : D-01/D-16 2025 uniquement, D-02 Docker Compose, D-03/D-13 Option A Java native Parquet, D-04 deux configs, D-05/D-06/D-14 règles/fuseau/provenance, D-07/D-08 grains/MongoDB, D-09 FastAPI/React, D-10 Redis TTL 300 s, D-11/D-12 prévision/variation, D-15 sécurité locale ; **D-03/D-13 closes techniquement (Mission 010)** |
| **S1** | Docker + ingestion + HDFS + WordCount pilote (+ cluster labo B) | **Fait les 2026-12-23 et 2026-12-25 :** compose dev (`nyc-mobility-hadoop`, `nyc-mobility-mongodb`, `nyc-mobility-redis` avec `redis:8.8` volatile), démarrage/persistance HDFS-MongoDB réels, audit/stabilisation et 10 tests réels Mission 001 (rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`), preuves archivées ; **Mission 002 (2026-12-25) : étude + PoC Java map-only de lecture Parquet exécuté sur YARN** (fixture 120 lignes + échantillon réel limité 100 000 lignes ; `docs/reviews/parquet-hadoop-ingestion-study.md`). **Mission 004 (2026-12-25) :** structure HDFS `raw/`/`reference/`/`runs/`, chargement des 12 fichiers Parquet 2025 + lookup (48 722 602 lignes, 829 973 299 octets), manifeste `SUCCEEDED` vérifié indépendamment, idempotence/refus d'écrasement, et job pilote **WordCount Java** compilé et exécuté sur YARN/HDFS (`application_1798188482141_0008` `SUCCEEDED`, sortie conforme ; rapport `docs/reviews/mission004-hdfs-ingestion-report.md`) — **S1 terminé** ; **Mission 005 (2026-12-28) :** socle B par lots sans règles de production (`src/quality/`, 18 tests unitaires, échantillon HDFS borné 100 000 lignes) et répertoires `staging/`, `clean/`, `quarantine/`, `features/exchange/`, `aggregates/` créés **vides** (rapport `docs/reviews/mission005-batch-quality-report.md`) ; **Mission 008 (2026-12-28) :** cluster labo B multi-nœuds validé (distinct de la configuration métier/dev, D-04) ; **Mission 008-B (2026-12-29) :** Lab B rendu **permanent en double profil HDFS** (profil A métier 128 MiB/RF=2 par défaut, profil B expérimental 1 MiB/RF=2 par surcharge explicite par fichier ; validations HDFS/YARN/WordCount/redémarrage/persistance, `docs/15-lab-b-reference-and-experimentation.md`) ; restent les règles qualité de production, l'écriture HDFS dérivée et les features (S2) | Stack Docker opérationnelle avec preuves (fait) + ingestion 2025 rejouable + WordCount Java exécuté sur YARN/HDFS avec sortie observée + socle B testé sur échantillon borné |
| **S2** | Qualité + features (B de production) | Schéma canonique (variante C active, A/B pour extension différée), définitions harmonisé/valide/rejeté/feature, **règles qualité décidées (D-05/D-06/D-14 : rejet minimal, flags, `America/New_York` avec fall-back fusionné, provenance `source_file + source_row_number`, hash candidat doublon)**, quarantaine, features ; **aucune conversion texte de production (D-13 : lecture directe Parquet)** ; **socle B par lots fait par la Mission 005 (2026-12-28)** : harmonisation variante C 25 colonnes, profilage, mécanique de partition/réconciliation, 18 tests unitaires, répertoires HDFS dérivés créés vides — **fait par la Mission 009 (2026-12-29)** : `src/quality/policy.py`, `prepare_production.py`, 48 722 602 lus / 48 720 153 valides / 2 449 rejetés / 13 710 295 flaggés, staging/clean/quarantine HDFS, manifeste et réconciliation ; **S2 terminé** | Comptages réconciliés (`raw_rows = valid_rows + rejected_rows`), rejets motivés, flags testés, `clean/` Parquet prêt pour la lecture directe Java — **vérifié sur le run réel 2025** |
| **S3** | Hadoop MapReduce Java natif Parquet (D-03/D-13) | **Option A retenue** : Job A Demande+Performance `(hour_start, pickup_location_id)` et Job B OD `(period_grain, period_start, origin, destination)`, lecture directe Parquet via `ParquetInputFormat`, nombre de mappers/reducers non figé, `median_duration_min=null` (D-07), sorties structurées compatibles Python (JSONL possible), orchestration Python ; le job pilote WordCount Java reste une preuve technique distincte ; **fait par la Mission 009 (2026-12-29)** : `jobs/analytics-mapreduce/` Job A (`application_1798566101940_0001`, 496,0 s, 1 430 167 clés) et Job B (`application_1798566101940_0002`, 342,4 s, 4 349 888 clés OD), réconciliation `sum=48 720 153`, contrôle indépendant Python/PyArrow sur 2025-01 ; **S3 terminé (D-03/D-13 closes définitivement, Mission 010)** | Agrégats réconciliés et validés en flux sur les 48 720 153 lignes valides ; architecture Java native exécutée décrite sans ambiguïté |
| **S4** | MongoDB | Collections, index (`explain`), publication idempotente versionnée, requêtes dashboard ; **publication et index faits par la Mission 009 (2026-12-29)** : base `nyc_mobility`, 1 430 167 demand / 1 430 167 performance / 4 349 888 od_flows / 265 zones, `pipeline_runs` SUCCEEDED, réexécution idempotente ; `explain("executionStats")` exécuté sur 8 requêtes représentatives (IXSCAN), **revalidé sur 9 requêtes API réelles (Mission 011)** et 3 requêtes forecast (Mission 014) ; `forecast_hourly_zone` créée/publiée en Mission 014 (6 288 docs, 3 index) | Publication idempotente vérifiée (re-run sans doublon) ; requêtes principales validées avec l'API |
| **S5** | API FastAPI + cache Redis (obligatoire en démonstration) | **D-09 : FastAPI** ; endpoints, validation, enveloppe/métadonnées, règle de variation D-12 (période précédente, référence nulle → `null`, référence < 20 pickups → pourcentage masqué) ; **D-10** : cache-aside Redis, TTL initial 300 s, clé `dataset_version` + `run_id` actif + endpoint + paramètres normalisés, fallback MongoDB ; benchmark avec l'API réelle ; sécurité locale D-15. **Fait en Missions 011–012 (2026-12-30/31)** : 7 endpoints GET, 21 tests unitaires API, cache Redis `src/cache/` + orchestration, 21 tests cache/API, 6 intégrations Redis réelles isolées, benchmark réel 5 catégories × 4 modes (`reports/evidence/mission012-redis-benchmark.json`) | Validation API testée ; cache miss/hit, TTL 300 s, invalidation/versionnement et fallback vérifiés ; benchmark documenté honnêtement — **S5 terminé** |
| **S6** | Forecasting (D-11) | Prévision horaire par zone à 24 h ; séries horaires, examen (trous, saisonnalités), **baselines naïve (t-24 h) et saisonnière (t-168 h)**, split chronologique sans fuite, modèle complexe seulement si justifié, évaluation. **Fait en Mission 014 (2026-12-31)** : `src/forecasting/`, modèle `seasonal_blend_v1`, évaluation MAE/RMSE, 9 contrôles anti-leakage, publication `forecast_hourly_zone` 6 288 docs rétrospectifs 2025, endpoint `/forecast`, vue Forecast — **S6 terminé** | MAE/RMSE vs baselines sur holdout temporel (VAL 7,926 vs B 9,837 ; TEST 11,022 vs 12,987), absence de leakage vérifiée (`all_passed=true`) |
| **S7** | Dashboard (D-09) | **React/TypeScript + Recharts** (Streamlit exclu) : Overview, Demand, Performance, OD Flows, Forecast, filtres, métadonnées, avertissements. **Fait en Missions 013–014 (2026-12-31)** : 5 vues, 45 tests frontend, vérification réelle 25/25 — **S7 terminé** | Parcours de démonstration complet local ; migration Kiri (URL publique) à venir (`docs/17`) |
| **S8** | Hardening + soutenance | Tests E2E complets en CI, charge concurrente, orchestration YARN/WebHDFS, rapport, démo locale, **migration Kiri à venir pour l'URL publique de démonstration** (`docs/17-migration-kiri-demonstration-publique.md`) | Tous les critères de validation satisfaits, preuves réelles ; revue D-15 avant exposition publique |

## Priorisation MoSCoW

### Must-have
- Data feasibility et profilage complet de la période retenue (**2025 fait le 2026-12-22**).
- Environnement Docker stabilisé et validé (2026-12-25) avec persistance HDFS/MongoDB et Redis volatile.
- Job pilote **WordCount Java** compilé et exécuté sur YARN/HDFS (`nyc-mobility-wordcount.jar`, sortie observée).
- HDFS et pipeline d'ingestion/qualité ; **D-03/D-13 : lecture directe Parquet en Java MapReduce natif** (pas de conversion texte de production).
- Hadoop MapReduce Java natif (Job A Demande+Performance, Job B OD) exécuté (Mission 009 : 12 maps / 2 reduces mesurés), D-03/D-13 closes définitivement.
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
4. Les décisions D-01 à D-16 sont closes définitivement (Mission 010) ; les **conditions résiduelles de mesure** doivent être traitées avant le sprint concerné : `explain("executionStats")` D-08 rejoué sur 9 requêtes API réelles (Mission 011), benchmark Redis réel D-10 exécuté (Mission 012), évaluation des baselines D-11 en S6, tests d'intégration/JUnit complétés (dashboard/e2e et charge restants en S8).
5. Ne pas présenter Docker/Hadoop/HDFS/MongoDB/Redis comme opérationnels sans test réel.

## Jalons de validation

| Jalon | Moment | Preuve attendue |
|---|---|---|
| J0 — Faisabilité et environnement | Fin S0/S1 | Rapport de faisabilité + décisions + preuves de démarrage Docker/persistance |
| J1 — Données propres | Fin S2 | Rapport de profilage + réconciliation raw/clean/quarantine + `clean/` Parquet prêt pour la lecture directe Java (D-13) |
| J2 — Agrégats distribués | Fin S3 | Sorties Hadoop comparées à un calcul de référence |
| J3 — Service analytique | Fin S5 | Requêtes MongoDB + API testée + cache Redis (Docker) mesuré |
| J4 — Prédiction | Fin S6 | MAE/RMSE baseline vs modèle sur holdout temporel |
| J5 — Démo | Fin S8 | Scénario complet + documentation finale |
