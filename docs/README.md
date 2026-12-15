# Documentation — carte du projet

| Document | Rôle | Statut |
|---|---|---|
| `01-project-charter.md` | Contexte, périmètre, objectifs, limites, risques | Draft — à valider |
| `02-problem-and-metrics.md` | Questions analytiques, KPI, demande observée vs non satisfaite | Draft |
| `03-data-feasibility-report.md` | Vérifications réelles des données TLC (2026-12-15) et limites | Vérifié sur métadonnées + 3 fichiers échantillons |
| `04-data-plan-and-contracts.md` | Plan de données, schéma canonique, qualité, couches HDFS | Draft — seuils `TBD` |
| `05-architecture.md` | Architecture logique, responsabilités des composants, flux | Proposed |
| `06-data-schemas-and-api.md` | Schémas MongoDB, clés Redis, contrat API | Proposed |
| `07-implementation-plan.md` | Phases d'implémentation et critères de sortie | Draft |
| `08-roadmap.md` | Roadmap par sprints et priorisation | Indicative |
| `09-testing-and-validation-criteria.md` | Tests, réconciliation, benchmarks, critères d'acceptation | Draft |
| `10-open-decisions-and-risks.md` | Décisions ouvertes, risques, journal des vérifications | À mettre à jour |
| `11-glossary.md` | Définitions partagées | Référence |
| `adr/` | ADR-001 à ADR-009, statut `Proposed` | À valider |
| `../specs/001-core-analytics/` | Spécification, plan, data model, contrats, tâches | Draft Spec Kit |
| `../diagrams/` | Diagrammes Mermaid et PlantUML sources | Draft |

## Règles de lecture

- **Fait vérifié** : mesuré le 2026-12-15 et reproductible via les commandes décrites dans le rapport de faisabilité.
- **Hypothèse** : explicitement marquée comme telle, à confirmer.
- **`TBD` / `Proposed`** : décision ouverte, ne pas traiter comme acquise.
- **Demande observée** : nombre de courses enregistrées. Ce n'est pas la demande réelle ou non satisfaite.

## Incohérences corrigées par rapport au brouillon initial

1. Nom de collection performance : le brouillon utilisait `performance_hourly_zone` dans le texte et `PERFORMANCE_PERIOD_ZONE` dans le diagramme. Nom canonique retenu pour la proposition : **`performance_hourly_zone`** (grain horaire, aligné avec la demande). Voir ADR-006.
2. Le brouillon listait `2022–2025` comme périmètre inclus tout en marquant la période `TBD`. Statut clarifié : **hypothèse de travail vérifiée disponible**, période finale à valider (D-01).
3. Le brouillon affirmait que Spec Kit était « compatible » sans preuve d'initialisation. Ici, Spec Kit CLI `1.1.0` a réellement été initialisé dans le dépôt ; les commandes interactives `/speckit.*` n'ont pas été exécutées.
4. Les mentions de rendu « Archify » ont été retirées : aucun outil Archify n'a été identifié ou exécuté. Les diagrammes sont des sources Mermaid/PlantUML éditables.
