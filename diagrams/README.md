# Diagrammes et schémas (Archify)

Les diagrammes de ce projet sont générés et validés avec **Archify 3.3.5**. Chaque artefact dispose :
- d'une source éditable `candidate.json` ;
- d'une version interactive HTML autonome (thèmes clair/sombre, export) ;
- d'un export SVG statique pour les documents et le dépôt ;
- de reçus de validation (`*.finalize-summary.json`, `*.browser-check.json`).

## Artéfacts

| Diagramme | Type Archify | SVG (aperçu dépôt) | HTML interactif | Source |
|---|---|---|---|---|
| Architecture logique cible | `architecture` | [`architecture.svg`](architecture.svg) | [`.archify/architecture-system-20261215-185313/architecture.html`](../.archify/architecture-system-20261215-185313/architecture.html) | [`candidate.json`](../.archify/architecture-system-20261215-185313/candidate.json) |
| Flux de données du pipeline | `dataflow` | [`dataflow.svg`](dataflow.svg) | [`.archify/dataflow-pipeline-20261215-185313/dataflow.html`](../.archify/dataflow-pipeline-20261215-185313/dataflow.html) | [`candidate.json`](../.archify/dataflow-pipeline-20261215-185313/candidate.json) |
| Modèle MongoDB (collections) | `erd` | [`mongodb-collections.svg`](mongodb-collections.svg) | [`.archify/erd-mongodb-collections-20261215-185313/mongodb-collections.html`](../.archify/erd-mongodb-collections-20261215-185313/mongodb-collections.html) | [`candidate.json`](../.archify/erd-mongodb-collections-20261215-185313/candidate.json) |
| Séquence cache-aside Redis | `sequence` | [`cache-aside-sequence.svg`](cache-aside-sequence.svg) | [`.archify/sequence-cache-aside-20261215-185313/cache-sequence.html`](../.archify/sequence-cache-aside-20261215-185313/cache-sequence.html) | [`candidate.json`](../.archify/sequence-cache-aside-20261215-185313/candidate.json) |

## Aperçus

### Architecture

![Architecture logique cible](architecture.svg)

### Flux de données

![Flux de données du pipeline](dataflow.svg)

### Modèle MongoDB

![Modèle documentaire MongoDB](mongodb-collections.svg)

### Séquence cache-aside

![Séquence cache-aside Redis](cache-aside-sequence.svg)

## Vérification et limites

- Les quatre artefacts ont franchi les portes automatisées `finalize` d'Archify (validation de schéma/géométrie, livraison, `check`, `browser-check` Chromium headless) le 2026-12-15. Voir les reçus dans chaque dossier `.archify/`.
- **Aucune revue visuelle perceptuelle** n'a été demandée ni réalisée (`visualReview: "not-requested"`). Les recommandations automatisées suivantes sont donc consignées sans être masquées :
  - `dataflow` : la relation `quality → exchange` (« trajets valides + flags ») est routée avec 4 coudes et un facteur d'étirement de 1,698 autour du nœud `quarantine` (conseil de lisibilité, aucune traversée de nœud) ;
  - `erd` : 4 relations ont un routage avec détours mesuré par Archify sans traversée de nœud : `performance_run` (4 coudes), `forecast_run` (6 coudes, étirement 2,183), `performance_zone` (4 coudes), `forecast_zone` (3 coudes).
- Les libellés et textes sont en français. Le catalogue de traduction Archify `fr` couvre 513/542 clés du Viewer ; 29 libellés internes de diagnostic/diagnostic de code restent en anglais dans l'interface du Viewer. Les SVG exportés ne contiennent que le diagramme et ses libellés.
- Aucun outil de rendu Mermaid/PlantUML n'est utilisé : les anciens fichiers `.mmd` et `.puml` ont été remplacés par les artefacts Archify.
- Les diagrammes décrivent la **conception proposée** ; le pipeline n'est pas implémenté et les décisions ouvertes (D-03, D-06, D-07, D-09, D-10, D-11, D-13) restent explicitement marquées.

## Régénération

Pour régénérer un artefact après modification du `candidate.json` :

```bash
ARCHIFY_CHROME=/chemin/vers/chromium \
node <chemin-vers-archify>/bin/archify.mjs finalize <type> \
  .archify/<dossier>/candidate.json .archify/<dossier>/<nom>.html \
  --quality <showcase|standard> --json
```

Puis exporter le SVG :

```bash
node <chemin-vers-archify>/bin/export-svg.mjs \
  .archify/<dossier>/<nom>.html diagrams/<nom>.svg light
```
