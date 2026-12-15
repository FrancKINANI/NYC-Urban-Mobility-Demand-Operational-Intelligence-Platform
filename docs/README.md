# Documentation — carte du projet

| Document | Rôle | Statut |
|---|---|---|
| [`01-project-charter.md`](01-project-charter.md) | Contexte, périmètre, objectifs, limites, risques | Draft — à valider |
| [`02-problem-and-metrics.md`](02-problem-and-metrics.md) | Questions analytiques, KPI, demande observée vs non satisfaite | Draft |
| [`03-data-feasibility-report.md`](03-data-feasibility-report.md) | Vérifications réelles des données TLC (2026-12-15) et limites | Vérifié sur métadonnées + 3 fichiers échantillons |
| [`04-data-plan-and-contracts.md`](04-data-plan-and-contracts.md) | Plan de données, schéma canonique, qualité, couches HDFS | Draft — seuils `TBD` |
| [`05-architecture.md`](05-architecture.md) | Architecture logique, responsabilités des composants, flux | Proposed |
| [`06-data-schemas-and-api.md`](06-data-schemas-and-api.md) | Schémas MongoDB, clés Redis, contrat API | Proposed |
| [`07-implementation-plan.md`](07-implementation-plan.md) | Phases d'implémentation et critères de sortie | Draft |
| [`08-roadmap.md`](08-roadmap.md) | Roadmap par sprints et priorisation | Indicative |
| [`09-testing-and-validation-criteria.md`](09-testing-and-validation-criteria.md) | Tests, réconciliation, benchmarks, critères d'acceptation | Draft |
| [`10-open-decisions-and-risks.md`](10-open-decisions-and-risks.md) | Décisions ouvertes, risques, journal des vérifications | À mettre à jour |
| [`11-glossary.md`](11-glossary.md) | Définitions partagées | Référence |
| [`adr/README.md`](adr/README.md) | Index des ADR-001 à ADR-009, statut `Proposed` | À valider |
| [`../specs/001-core-analytics/spec.md`](../specs/001-core-analytics/spec.md) | Spécification, plan, data model, contrats, tâches | Draft Spec Kit |
| [`../specs/001-core-analytics/analysis.md`](../specs/001-core-analytics/analysis.md) | Analyse de cohérence `speckit.analyze` | Rapport daté |
| [`../diagrams/README.md`](../diagrams/README.md) | Diagrammes Archify (HTML + SVG + sources JSON) | Validé Archify (hors revue visuelle perceptuelle) |

## Règles de lecture

- **Fait vérifié** : mesuré le 2026-12-15 et reproductible via les commandes décrites dans le rapport de faisabilité.
- **Hypothèse** : explicitement marquée comme telle, à confirmer.
- **`TBD` / `Proposed`** : décision ouverte, ne pas traiter comme acquise.
- **Demande observée** : nombre de courses enregistrées. Ce n'est pas la demande réelle ou non satisfaite.

## Incohérences corrigées par rapport au brouillon initial

1. Nom de collection performance : le brouillon utilisait `performance_hourly_zone` dans le texte et `PERFORMANCE_PERIOD_ZONE` dans le diagramme. Nom canonique retenu pour la proposition : **`performance_hourly_zone`** (grain horaire, aligné avec la demande). Voir ADR-006.
2. Le brouillon listait `2022–2025` comme périmètre inclus tout en marquant la période `TBD`. Statut clarifié : **hypothèse de travail vérifiée disponible**, période finale à valider (D-01).
3. Spec Kit : le CLI `1.1.0` a été initialisé dans le dépôt et les scripts de workflow (`create-new-feature.sh`, `setup-plan.sh`, `setup-tasks.sh`, `check-prerequisites.sh`) ont été exécutés sur la feature `001-core-analytics`. L'analyse `speckit.analyze` est consignée dans `specs/001-core-analytics/analysis.md`. Le workflow autonome complet (`specify workflow run speckit`) n'a pas été lancé.
4. Archify : **Archify `3.3.5`** a été identifié et réellement exécuté le 2026-12-15. Les quatre diagrammes (architecture, dataflow, ERD MongoDB, séquence cache-aside) sont finalisés et validés (portes `validate`, `deliver`, `check`, `browser-check`), exportés en SVG dans `diagrams/` (versionnés) et disponibles en HTML interactif localement dans `.archify/` (ignoré par Git). Les anciennes sources Mermaid/PlantUML ont été supprimées.
5. Visibilité des ADR : le dossier `docs/adr/` existait mais n'était pas lié directement depuis la racine. Le `README.md` racine contient désormais un tableau de liens directs vers ADR-001 à ADR-009 et l'index `docs/adr/README.md` ; la mention obsolète « dépôt distant vide » a été corrigée.
