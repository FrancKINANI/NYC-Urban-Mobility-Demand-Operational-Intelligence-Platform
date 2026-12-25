# Architecture Decision Records (ADR)

**Mis à jour :** 2026-12-25. Les ADR restent `Proposed` lorsqu'une validation ou expérimentation est encore nécessaire ; **ADR-001 est `Accepted`** (D-01 : périmètre 2025 uniquement, 2022–2024 différés, le 2026-12-22) ; **ADR-009 est `Accepted` pour le choix Docker (D-02)**, la stack de développement étant stabilisée et validée le 2026-12-25 et la garde `ALLOW_NAMENODE_FORMAT=1` approuvée par l'humain le 2026-12-25, l'override systemd `TimeoutStopSec` étant à examiner (`docs/12` §3.8, non appliqué), le dimensionnement D-04 et la configuration de démonstration restant à valider ; **ADR-007 est `Accepted` pour le principe Redis obligatoire en démonstration via Docker** (cache volatile sans persistance, volatilité approuvée par l'humain le 2026-12-25), son fallback applicatif et ses paramètres (TTL/invalidation/benchmark) restant ouverts (D-10). Aucune autre ADR n'est marquée `Accepted` sans validation explicite. **Mission 002 (2026-12-25)** : l'étude et le PoC de lecture Parquet (`docs/reviews/parquet-hadoop-ingestion-study.md`) valident techniquement l'Option A Java native sur YARN/Hadoop 3.5.0 et mesurent l'Option B ; **ADR-004 reste `Proposed`** et D-03/D-13 restent ouvertes jusqu'à validation humaine.

| ADR | Sujet | Statut | Lien décision ouverte |
|---|---|---|---|
| ADR-001 | Source, périmètre et période | **Accepted** (2026-12-22 : 2025 uniquement, 2022–2024 différés) | D-16 |
| ADR-002 | Demande observée vs demande non satisfaite | Proposed | — |
| ADR-003 | Organisation HDFS, persistance Docker et réplication | Proposed | D-04, D-13 |
| ADR-004 | Conception des traitements Hadoop MapReduce / Streaming (+ job pilote WordCount Java) | Proposed | D-03, D-07, D-13 |
| ADR-005 | Schéma canonique, évolution et traçabilité | Proposed | D-05, D-06, D-14 |
| ADR-006 | MongoDB pour les agrégats analytiques | Proposed | D-07, D-08 |
| ADR-007 | Redis comme cache de lecture obligatoire en démonstration | **Accepted** pour le principe (2026-12-15) — cache volatile validé et volatilité approuvée par l'humain 2026-12-25 ; fallback/TTL/invalidation/benchmark à valider | D-10 |
| ADR-008 | Prévision de la demande observée | Proposed | D-11 |
| ADR-009 | Environnement d'exécution Docker et orchestration | **Accepted** (choix Docker, 2026-12-15) — stack dev validée 2026-12-25 ; garde NameNode approuvée par l'humain 2026-12-25 ; override systemd à examiner ; dimensionnement/démonstration à valider | D-04 |

## Format

Chaque ADR contient : contexte, décision proposée (ou décision), justification, conséquences, alternatives, questions ouvertes. Une ADR passée `Accepted` ne doit être modifiée que par une nouvelle ADR ou une révision datée documentée.

Voir aussi :
- Registre central des décisions : [`../10-open-decisions-and-risks.md`](../10-open-decisions-and-risks.md)
- Environnement Docker : [`../12-docker-environment.md`](../12-docker-environment.md)
- Analyse Parquet et jobs Hadoop : [`../13-processing-and-parquet-analysis.md`](../13-processing-and-parquet-analysis.md)
- Étude et PoC de lecture Parquet (Mission 002) : [`../reviews/parquet-hadoop-ingestion-study.md`](../reviews/parquet-hadoop-ingestion-study.md)
