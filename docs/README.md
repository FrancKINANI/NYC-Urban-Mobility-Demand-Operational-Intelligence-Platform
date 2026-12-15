# Documentation — carte du projet

**Dernière mise à jour :** 2026-12-15

| Document | Rôle | Statut |
|---|---|---|
| [`cahier-des-charges.md`](cahier-des-charges.md) · PDF `cahier-des-charges.pdf` | **Cahier des charges à livrer au professeur** : synthèse consolidée du cadrage, des exigences, de l'architecture, des décisions ouvertes et des critères de validation | Markdown mis à jour le 2026-12-15 (passe de cohérence + corrections) ; **PDF régénéré le 2026-12-15** après corrections et vérifié |
| [`01-project-charter.md`](01-project-charter.md) | Contexte, périmètre, objectifs, limites, risques | Draft — à valider |
| [`02-problem-and-metrics.md`](02-problem-and-metrics.md) | Questions analytiques, KPI, demande observée vs non satisfaite | Draft |
| [`03-data-feasibility-report.md`](03-data-feasibility-report.md) | Vérifications réelles des données TLC (2026-12-15) et limites | Vérifié sur métadonnées + 3 fichiers échantillons |
| [`04-data-plan-and-contracts.md`](04-data-plan-and-contracts.md) | Plan de données, schéma canonique, couches, qualité, traçabilité, échange | Draft — seuils `TBD` |
| [`05-architecture.md`](05-architecture.md) | Architecture logique, responsabilités des composants, flux | Proposed — Docker retenu, D-03 ouverte |
| [`06-data-schemas-and-api.md`](06-data-schemas-and-api.md) | Schémas MongoDB, clés Redis, contrat API | Proposed |
| [`07-implementation-plan.md`](07-implementation-plan.md) | Phases d'implémentation et critères de sortie | Draft |
| [`08-roadmap.md`](08-roadmap.md) | Roadmap par sprints et priorisation | Indicative |
| [`09-testing-and-validation-criteria.md`](09-testing-and-validation-criteria.md) | Tests, réconciliation, benchmarks, critères d'acceptation | Draft |
| [`10-open-decisions-and-risks.md`](10-open-decisions-and-risks.md) | **Registre central des décisions**, risques, journal des vérifications | Mis à jour 2026-12-15 |
| [`11-glossary.md`](11-glossary.md) | Définitions partagées | Référence |
| [`12-docker-environment.md`](12-docker-environment.md) | Inventaire des images Docker, architecture envisagée, volumes, healthchecks | Conception — non testé en exécution |
| [`13-processing-and-parquet-analysis.md`](13-processing-and-parquet-analysis.md) | Parquet vs Hadoop Streaming, traitements candidats, options d'architecture Hadoop | Analyse — D-03/D-13 ouvertes |
| [`adr/README.md`](adr/README.md) | Index des ADR-001 à ADR-009 | ADR-009 Accepted (choix Docker), ADR-007 Accepted pour le principe Redis obligatoire en démonstration, autres Proposed |
| [`reviews/documentation-finalization-2026-12-15.md`](reviews/documentation-finalization-2026-12-15.md) | Rapport de revue et de finalisation documentaire | Livrable 2026-12-15 |
| [`reviews/documentation-consistency-pass-2026-12-15.md`](reviews/documentation-consistency-pass-2026-12-15.md) | Passe de cohérence ciblée (Redis obligatoire, Docker, T019, sources Archify) | Livrable 2026-12-15 |
| [`reviews/documentation-fixes-2026-12-15.md`](reviews/documentation-fixes-2026-12-15.md) | Corrections ciblées d'incohérences documentaires et régénération du PDF | Livrable 2026-12-15 |
| [`../specs/001-core-analytics/spec.md`](../specs/001-core-analytics/spec.md) | Spécification, plan, data model, contrats, tâches | Draft Spec Kit |
| [`../specs/001-core-analytics/analysis.md`](../specs/001-core-analytics/analysis.md) | Analyse de cohérence | Rapport daté (à relire après mise à jour) |
| [`../diagrams/README.md`](../diagrams/README.md) | Diagrammes (6 diagrammes, SVG + sources) | Mis à jour 2026-12-15 |

## Règles de lecture

- **Fait vérifié** : mesuré le 2026-12-15 et reproductible via les commandes décrites dans le rapport de faisabilité ou l'inventaire Docker.
- **Hypothèse** : explicitement marquée comme telle, à confirmer.
- **`TBD` / `Proposed` / `Ouvert`** : décision non prise, à ne pas traiter comme acquise.
- **Demande observée** : nombre de courses enregistrées. Ce n'est pas la demande réelle ou non satisfaite.
- **Environnement Docker** : décrit mais **non vérifié en exécution** ; ne pas le déclarer opérationnel.

## Décisions de cadrage retenues à ce stade

1. **D-02 — Docker** : environnement tranché ; configuration de déploiement, dimensionnement et validation d'exécution à vérifier (`12-docker-environment.md`, ADR-009).
2. **D-03 — Architecture MapReduce** : aucun nombre fixe de mappers, reducers ou jobs ; conception issue de l'analyse (`13-processing-and-parquet-analysis.md`, ADR-004), décision finale ouverte.
3. **Parquet → Hadoop Streaming** : conversion explicite nécessaire ; format d'échange ouvert (D-13).
4. **MongoDB** : persistance analytique de service ; nom canonique `performance_hourly_zone` conservé.
5. **Redis** : **obligatoire pour la démonstration** (exigence du professeur) et déployé via Docker ; aucune image locale au 2026-12-15 (image officielle à tirer). Cache-aside jamais source de vérité, non critique pour la disponibilité des données ; TTL/invalidation/benchmark ouverts (D-10, ADR-007).
6. **Dashboard** : framework ouvert (D-09), ne pas verrouiller prématurément.

## Incohérences corrigées par rapport aux versions antérieures

Voir le détail et la liste complète dans [`reviews/documentation-finalization-2026-12-15.md`](reviews/documentation-finalization-2026-12-15.md). Principales corrections :
- suppression de l'architecture figée « 3 mappers + reducer » dans README, docs, ADR, spec, contrats, tâches et diagrammes ;
- clarification du fait que Hadoop Streaming ne lit pas directement Parquet ;
- D-02 mise à jour (Docker retenu) au lieu de « cluster école ou Docker à décider » ;
- ajout des distinctions brut/harmonisé/valide/rejeté/feature et des conditions de vérification de la réconciliation ;
- ajout des diagrammes Hadoop et Docker et des documents `12-docker-environment.md` et `13-processing-and-parquet-analysis.md` ;
- clarification du rôle de Redis (obligatoire en démonstration via Docker, non critique pour la disponibilité des données) et de l'ouverture du framework dashboard ;
- correction de l'affirmation erronée sur l'absence totale de données locales (`data/raw/` contient des téléchargements locaux non versionnés).
