# Architecture Decision Records (ADR)

**Mis à jour :** 2026-12-31 (Mission 012). **Les décisions D-01 à D-16 sont closes définitivement** ; les ADR-001, 003, 004, 005, 006, 007, 008 et 009 sont `Accepted` (révisions datées 2026-12-29, 2026-12-30 et 2026-12-31), avec des **conditions résiduelles d'implémentation/mesure** qui ne sont pas des décisions ouvertes. **ADR-002** reste `Proposed` : c'est un cadrage conceptuel (demande observée vs non satisfaite) non tranché par D-01..D-16. **D-03 et D-13 sont définitivement closes sur critères techniques** (Mission 010) et T008 est close ; aucune validation externe ne conditionne ces décisions. Les décisions sont distinctes de l'implémentation : B, C, D et E sont implémentés/exécutés en Mission 009 ; API FastAPI (Mission 011) et cache Redis avec fallback/benchmark (Mission 012) sont implémentés/testés ; dashboard et prévision restent à faire.

| ADR | Sujet | Statut | Décision(s) |
|---|---|---|---|
| ADR-001 | Source, périmètre et période | **Accepted** (D-01 le 2026-12-22 ; D-16 confirmée le 2026-12-29 : Yellow Taxi 2025 conservé) | D-01, D-16 |
| ADR-002 | Demande observée vs demande non satisfaite | Proposed (cadrage conceptuel) | — |
| ADR-003 | Organisation HDFS, persistance Docker et réplication | **Accepted** (2026-12-29 : D-04 deux configurations, D-13 lecture directe Parquet) | D-04, D-13 |
| ADR-004 | Traitements Hadoop MapReduce Java natif Parquet (+ job pilote WordCount Java) | **Accepted** (2026-12-29 : Option A Java native, Job A/B, médiane nulle ; **Mission 009 : implémenté/exécuté** ; **Mission 010 : clôture technique définitive, T008 close**) | D-03, D-07, D-13 |
| ADR-005 | Schéma canonique, évolution et traçabilité | **Accepted** (2026-12-29 : D-05/D-06/D-14 ; **règles implémentées/exécutées Mission 009**) | D-05, D-06, D-14 |
| ADR-006 | MongoDB pour les agrégats analytiques | **Accepted** (2026-12-29 : 6 collections, index ciblés ; Mission 009 : 5 collections peuplées, index créés, `explain` représentatif IXSCAN, `forecast_hourly_zone` à créer) | D-07, D-08, D-09, D-15 |
| ADR-007 | Redis comme cache de lecture obligatoire en démonstration | **Accepted** (2026-12-15 principe ; 2026-12-29 D-10 : cache-aside, TTL 300 s, clé `run_id` actif, fallback MongoDB ; **2026-12-31 Mission 012 : implémenté, testé et benchmarké**) | D-10 |
| ADR-008 | Prévision de la demande observée | **Accepted** (2026-12-29 : horizon 24 h, baselines t-24 h/t-168 h, évaluation chronologique) | D-11 |
| ADR-009 | Environnement d'exécution Docker et orchestration | **Accepted** (2026-12-15 Docker ; 2026-12-29 : Docker Compose, D-04, D-09 FastAPI/React, D-15 sécurité locale ; Mission 010 : audit) | D-01, D-02, D-04, D-09, D-15 |

## Format

Chaque ADR contient : contexte, décision proposée (ou décision), justification, conséquences, alternatives, questions ouvertes. Une ADR passée `Accepted` ne doit être modifiée que par une nouvelle ADR ou une révision datée documentée.

Voir aussi :
- Registre central des décisions : [`../10-open-decisions-and-risks.md`](../10-open-decisions-and-risks.md)
- Environnement Docker : [`../12-docker-environment.md`](../12-docker-environment.md)
- Analyse Parquet et jobs Hadoop : [`../13-processing-and-parquet-analysis.md`](../13-processing-and-parquet-analysis.md)
- Étude et PoC de lecture Parquet (Mission 002) : [`../reviews/parquet-hadoop-ingestion-study.md`](../reviews/parquet-hadoop-ingestion-study.md)
