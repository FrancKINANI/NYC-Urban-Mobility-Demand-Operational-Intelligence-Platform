# Documentation — carte du projet

**Dernière mise à jour :** 2026-12-25

| Document | Rôle | Statut |
|---|---|---|
| [`cahier-des-charges.md`](cahier-des-charges.md) · PDF `cahier-des-charges.pdf` | **Cahier des charges à livrer au professeur** : synthèse consolidée du cadrage, des exigences, de l'architecture, des décisions ouvertes et des critères de validation | Markdown mis à jour le 2026-12-25 (v1.3 : Missions 001 Docker validée et 002 étude/PoC Parquet ; périmètre 2025 ; WordCount Java) ; **PDF (v1.2) à régénérer puis vérifier** |
| [`01-project-charter.md`](01-project-charter.md) | Contexte, périmètre, objectifs, limites, risques | Draft — périmètre 2025 acté (D-01), à valider |
| [`02-problem-and-metrics.md`](02-problem-and-metrics.md) | Questions analytiques, KPI, demande observée vs non satisfaite | Draft |
| [`03-data-feasibility-report.md`](03-data-feasibility-report.md) | Vérifications réelles des données TLC (2026-12-15) et profilage 2025 (2026-12-22) | Vérifié sur 2025 : 12 fichiers, 48 722 602 lignes ; profilage complet `reports/data-profile-2026-12-22.md` ; 2022–2024 différé |
| [`04-data-plan-and-contracts.md`](04-data-plan-and-contracts.md) | Plan de données, schéma canonique, couches, qualité, traçabilité, échange | Draft — seuils `TBD` (D-05/D-06/D-13/D-14) |
| [`05-architecture.md`](05-architecture.md) | Architecture logique, responsabilités des composants, flux | Proposed — Docker retenu, stack dev validée le 2026-12-25, D-03 ouverte ; Mission 002 : Option A Java native validée par PoC vs Option B conversion ; job pilote WordCount Java |
| [`06-data-schemas-and-api.md`](06-data-schemas-and-api.md) | Schémas MongoDB, clés Redis, contrat API | Proposed |
| [`07-implementation-plan.md`](07-implementation-plan.md) | Phases d'implémentation et critères de sortie | Draft |
| [`08-roadmap.md`](08-roadmap.md) | Roadmap par sprints et priorisation | Indicative |
| [`09-testing-and-validation-criteria.md`](09-testing-and-validation-criteria.md) | Tests, réconciliation, benchmarks, critères d'acceptation | Draft — WordCount Java et V-02 2025 intégrés |
| [`10-open-decisions-and-risks.md`](10-open-decisions-and-risks.md) | **Registre central des décisions**, risques, journal des vérifications | Mis à jour 2026-12-25 (Mission 001 : audit, stabilisation et validation Docker ; Mission 002 : étude/PoC lecture Parquet ; D-02/D-10 précisées ; D-03/D-13 ouvertes ; journal et risques) |
| [`11-glossary.md`](11-glossary.md) | Définitions partagées | Référence |
| [`12-docker-environment.md`](12-docker-environment.md) | Convention de nommage, inventaire des bases Docker locales, ressources hôte, architecture, exploitation, diagnostic 255, sauvegarde/restauration et vérification de la stack, WordCount Java | Stack dev auditée, stabilisée et validée par 10 tests réels le 2026-12-25 ; PoC lecture Parquet Mission 002 exécuté sur YARN (révisé 2026-12-25) |
| [`13-processing-and-parquet-analysis.md`](13-processing-and-parquet-analysis.md) | Parquet vs Hadoop Streaming, traitements candidats, options d'architecture Hadoop, job pilote WordCount Java | Analyse — D-03/D-13 ouvertes ; étude et PoC lecture Parquet Mission 002 réalisés (recommandation non tranchée) |
| [`adr/README.md`](adr/README.md) | Index des ADR-001 à ADR-009 | ADR-001 Accepted (2025 uniquement), ADR-009 Accepted (choix Docker), ADR-007 Accepted pour le principe Redis obligatoire en démonstration, autres Proposed |
| [`reviews/audit-infrastructure-docker-2026-12-25.md`](reviews/audit-infrastructure-docker-2026-12-25.md) | **Rapport Mission 001** : audit, cause racine arrêt Hadoop 255, stabilisation, 10 tests réels, limites et recommandations | Livrable 2026-12-25 (preuves `reports/evidence/mission001_docker_2026-12-25.txt`) |
| [`reviews/parquet-hadoop-ingestion-study.md`](reviews/parquet-hadoop-ingestion-study.md) | **Rapport Mission 002** : étude comparative A (Java MapReduce natif Parquet) / B (conversion préalable) / C (autres), PoC YARN réel, mesures Option B, recommandation soumise à validation | Livrable 2026-12-25 (preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt`, code `poc/parquet-hadoop/`) |
| [`reviews/documentation-finalization-2026-12-15.md`](reviews/documentation-finalization-2026-12-15.md) | Rapport de revue et de finalisation documentaire | Livrable 2026-12-15 (trace historique) |
| [`reviews/documentation-consistency-pass-2026-12-15.md`](reviews/documentation-consistency-pass-2026-12-15.md) | Passe de cohérence ciblée (Redis obligatoire, Docker, T019, sources Archify) | Livrable 2026-12-15 (trace historique) |
| [`reviews/documentation-fixes-2026-12-15.md`](reviews/documentation-fixes-2026-12-15.md) | Corrections ciblées d'incohérences documentaires et régénération du PDF | Livrable 2026-12-15 (trace historique) |
| [`../specs/001-core-analytics/spec.md`](../specs/001-core-analytics/spec.md) | Spécification, plan, data model, contrats, tâches | Draft Spec Kit — recentré 2025, stack Docker dev validée le 2026-12-25, WordCount Java non implémenté |
| [`../specs/001-core-analytics/analysis.md`](../specs/001-core-analytics/analysis.md) | Analyse de cohérence | Rapport daté (à relire après mise à jour) |
| [`../diagrams/README.md`](../diagrams/README.md) | Diagrammes (6 diagrammes, SVG + sources) | Mis à jour 2026-12-25 (déploiement Docker) |

## Règles de lecture

- **Fait vérifié** : mesuré le 2026-12-15 (faisabilité), le 2026-12-20 (profilage étendu différé), le 2026-12-22 (profilage 2025), le 2026-12-23 (première mise en service Docker) ou le 2026-12-25 (Mission 001 : 10 tests réels HDFS/YARN, MongoDB, Redis volatile, persistance après recréation ; Mission 002 : PoC lecture Parquet YARN sur fixture 120 lignes + échantillon réel limité 100 000 lignes, conversion Option B mesurée localement) et reproductible via les commandes décrites dans le rapport de faisabilité, l'inventaire Docker ou les preuves de mission.
- **Hypothèse** : explicitement marquée comme telle, à confirmer.
- **`TBD` / `Proposed` / `Ouvert`** : décision non prise, à ne pas traiter comme acquise.
- **Demande observée** : nombre de courses enregistrées. Ce n'est pas la demande réelle ou non satisfaite.
- **Environnement Docker** : stack de développement `nyc-mobility-hadoop`/`nyc-mobility-mongodb`/`nyc-mobility-redis` **auditée, stabilisée et validée par 10 tests réels le 2026-12-25** (preuves dans `reports/evidence/mission001_docker_2026-12-25.txt`, historique `reports/evidence/docker_stack_2026-12-23.txt`, rapport `docs/reviews/audit-infrastructure-docker-2026-12-25.md`) ; Redis est un cache volatile sans persistance ; données 2025 pas encore chargées dans HDFS, WordCount Java non exécuté.
- **Périmètre actif** : **2025 uniquement** (12 fichiers). Toute mention de 2022–2024 est marquée « différé ».
- **WordCount Java** : job pilote conçu (`nyc-mobility-wordcount.jar`, `org.nycmobility.WordCount`) pour valider Java/YARN/HDFS ; non compilé/exécuté, distinct des agrégats Streaming.

## Décisions de cadrage retenues à ce stade

1. **D-01 — Périmètre 2025 uniquement** : 12 fichiers 2025 (48 722 602 lignes, 0,83 GB compressés, variante C) ; 2022–2024 différés (`03-data-feasibility-report.md`, ADR-001).
2. **D-02 — Docker** : environnement tranché ; convention de nommage projet `nyc-mobility-*` ; stack de développement auditée, stabilisée et validée le 2026-12-25 (10 tests réels) ; dimensionnement HDFS D-04 et configuration de démonstration restent ouverts (`12-docker-environment.md`, ADR-009).
3. **D-03 — Architecture MapReduce** : aucun nombre fixe de mappers, reducers ou jobs ; conception issue de l'analyse (`13-processing-and-parquet-analysis.md`, ADR-004), décision finale ouverte. Job pilote **WordCount Java** prévu séparément pour valider la chaîne Java/YARN/HDFS.
4. **Parquet → Hadoop** : si Hadoop Streaming Python est conservé, conversion explicite nécessaire (D-13 ouverte) ; la Mission 002 (2026-12-25) a validé un PoC Java MapReduce natif lisant directement Parquet sur YARN/Hadoop 3.5.0 (Option A) et mesuré la conversion sur 100 000 lignes (Option B : TSV recommandé parmi les formats mesurés) ; recommandation soumise à validation humaine, aucune décision tranchée (`reviews/parquet-hadoop-ingestion-study.md`).
5. **MongoDB** : persistance analytique de service ; nom canonique `performance_hourly_zone` conservé.
6. **Redis** : **obligatoire pour la démonstration** (exigence du professeur), déployé via Docker (`redis:8.8`, conteneur `nyc-mobility-redis` vérifié les 2026-12-23 et 2026-12-25) en **cache volatile sans persistance AOF/RDB** (volume historique `redis_data` conservé non monté). Jamais source de vérité, non critique pour la disponibilité des données ; fallback applicatif et politique TTL/invalidation/benchmark à implémenter/tester (D-10, ADR-007).
7. **Dashboard** : framework ouvert (D-09), ne pas verrouiller prématurément.

## Incohérences corrigées par rapport aux versions antérieures

Voir le détail et la liste complète dans [`reviews/documentation-finalization-2026-12-15.md`](reviews/documentation-finalization-2026-12-15.md). Principales corrections :
- suppression de l'architecture figée « 3 mappers + reducer » dans README, docs, ADR, spec, contrats, tâches et diagrammes ;
- clarification du fait que Hadoop Streaming ne lit pas directement Parquet ;
- D-02 mise à jour (Docker retenu) au lieu de « cluster école ou Docker à décider » ;
- ajout des distinctions brut/harmonisé/valide/rejeté/feature et des conditions de vérification de la réconciliation ;
- ajout des diagrammes Hadoop et Docker et des documents `12-docker-environment.md` et `13-processing-and-parquet-analysis.md` ;
- clarification du rôle de Redis (obligatoire en démonstration via Docker, non critique pour la disponibilité des données) et de l'ouverture du framework dashboard ;
- correction de l'affirmation erronée sur l'absence totale de données locales (`data/raw/` contient des téléchargements locaux non versionnés).

Révision du **2026-12-22** : périmètre recentré sur 2025 uniquement (D-01 tranchée, 2022–2024 différé) ; chiffres et profilages 2025 ; noms d'images/conteneurs projet `nyc-mobility-*` ; ajout du job pilote WordCount Java. Révision du **2026-12-23** : stack Docker de développement construite, démarrée et vérifiée (`reports/evidence/docker_stack_2026-12-23.txt`). Révision du **2026-12-25** : Mission 001 — audit, stabilisation (entrypoint SIGTERM + garde NameNode, restart policy, limites mémoire, Redis volatile, healthcheck HDFS+YARN) et validation par 10 tests réels (`reports/evidence/mission001_docker_2026-12-25.txt`, `docs/reviews/audit-infrastructure-docker-2026-12-25.md`) ; Mission 002 — étude comparative et PoC de lecture Parquet sur YARN (Option A Java native validée, Option B mesurée sur 100 000 lignes), rapport `docs/reviews/parquet-hadoop-ingestion-study.md`, preuves `reports/evidence/mission002_parquet_poc_2026-12-25.txt`, code `poc/parquet-hadoop/`, D-03/D-13 inchangées.
