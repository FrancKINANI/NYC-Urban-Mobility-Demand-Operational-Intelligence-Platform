# Specifications — workflow Spec Kit

## État réel de l'outil

- **Spec Kit CLI `1.1.0`** est installé sur la machine.
- La commande `specify init --here --non-interactive --integration opencode` a été **réellement exécutée** le 2026-12-15 dans le dossier du projet.
- Les templates et scripts `.specify/` ainsi que les commandes `/speckit.*` dans `.opencode/commands/` proviennent de cette initialisation.
- Les fichiers de ce dossier ont été **rédigés à partir des templates Spec Kit**. Les commandes interactives `/speckit.specify`, `/speckit.clarify`, `/speckit.plan`, `/speckit.tasks`, `/speckit.analyze` **n'ont pas été exécutées** dans cette livraison. Ne pas présenter le contraire.

## Workflow recommandé après validation

1. Relire `001-core-analytics/spec.md` et résoudre les points `NEEDS CLARIFICATION` / décisions ouvertes.
2. Utiliser `/speckit.clarify` (ou une revue manuelle) pour trancher les décisions D-01 à D-16 listées dans `docs/10-open-decisions-and-risks.md`.
3. Compléter `plan.md` avec les choix réellement arrêtés (environnement, orchestration mappers, schémas/index, framework API).
4. Utiliser `/speckit.tasks` pour affiner `tasks.md` si nécessaire, puis `/speckit.analyze` pour vérifier la cohérence.
5. Implémenter seulement après validation de la Phase 0 (faisabilité/profilage complet, exigences du professeur).

## Structure

```text
specs/
├── README.md
└── 001-core-analytics/
    ├── spec.md
    ├── plan.md
    ├── research.md
    ├── data-model.md
    ├── quickstart.md
    ├── tasks.md
    ├── checklists/
    │   └── requirements.md
    └── contracts/
        ├── README.md
        ├── mapper-reducer-contracts.md
        ├── mongodb-collections.md
        ├── redis-cache.md
        └── api.md
```
