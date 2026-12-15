# Diagrammes et schémas

**Mis à jour :** 2026-12-15

Le projet comporte **six diagrammes** cohérents avec la documentation :

| Diagramme | Type | SVG versionné | Source éditable | Statut |
|---|---|---|---|---|
| Architecture logique cible | Archify `architecture` | [`architecture.svg`](architecture.svg) | `.archify/architecture-system-20261215-185313/candidate.json` (local, ignoré) | Archify validé ; libellés mis à jour (plus de « 3 mappers ») |
| Flux de données du pipeline | Archify `dataflow` | [`dataflow.svg`](dataflow.svg) | `.archify/dataflow-pipeline-20261215-185313/candidate.json` (local, ignoré) | Archify validé ; libellés mis à jour |
| Traitement Hadoop (architecture candidate) | SVG éditable direct | [`hadoop-processing.svg`](hadoop-processing.svg) | Le SVG lui-même (éditable) | **Nouveau** — conception candidate, D-03 ouverte |
| Modèle MongoDB (collections) | Archify `erd` | [`mongodb-collections.svg`](mongodb-collections.svg) | `.archify/erd-mongodb-collections-20261215-185313/candidate.json` (local, ignoré) | Archify validé |
| Séquence cache-aside Redis | Archify `sequence` | [`cache-aside-sequence.svg`](cache-aside-sequence.svg) | `.archify/sequence-cache-aside-20261215-185313/candidate.json` (local, ignoré) | Archify validé ; Redis = optionnel |
| Déploiement Docker (envisagé) | SVG éditable direct | [`docker-deployment.svg`](docker-deployment.svg) | Le SVG lui-même (éditable) | **Nouveau** — images inspectées, stack non testée |

> Les dossiers `.specify/`, `.archify/` et `.opencode/` sont ignorés par Git : les sources JSON et HTML interactifs Archify sont locaux. Seuls les SVG de `diagrams/` sont versionnés. Pour les diagrammes Archify, le `candidate.json` local a été mis à jour en parallèle des SVG ; une régénération Archify n'a pas été relancée lors de la finalisation (les SVG ont été synchronisés par remplacement ciblé des libellés).

## Aperçus

### Architecture

![Architecture logique cible](architecture.svg)

### Flux de données

![Flux de données du pipeline](dataflow.svg)

### Traitement Hadoop (candidat)

![Traitement Hadoop candidat](hadoop-processing.svg)

### Modèle MongoDB

![Modèle documentaire MongoDB](mongodb-collections.svg)

### Séquence cache-aside

![Séquence cache-aside Redis](cache-aside-sequence.svg)

### Déploiement Docker (envisagé)

![Déploiement Docker envisagé](docker-deployment.svg)

## Syncchronisation sources / exports

- Pour les diagrammes Archify, la source éditable est `candidate.json` (locaux). Toute modification future du candidat doit être régénérée vers le SVG via Archify pour éviter une dérive entre HTML, JSON et SVG.
- Pour `hadoop-processing.svg` et `docker-deployment.svg`, le SVG est directement la source éditable (pas de conversion intermédiaire) ; il est autonome et lisible dans un navigateur.
- La synchronisation de contenu entre diagrammes et documents est vérifiée par revue croisée (traitées dans `docs/reviews/documentation-finalization-2026-12-15.md`).

## Vérification et limites

- Les quatre artefacts Archify initiaux ont franchi les portes automatisées `finalize` d'Archify (`validate`, `deliver`, `check`, `browser-check` Chromium headless) le 2026-12-15 ; reçus locaux dans chaque dossier `.archify/`.
- **Aucune revue visuelle perceptuelle** n'a été demandée ni réalisée (`visualReview: "not-requested"`). Recommandations automatisées initiales conservées pour mémoire :
  - `dataflow` : relation `quality → exchange` routée avec 4 coudes (aucune traversée de nœud) ; après remplacement du libellé « jobs selon analyse », la mise en page est inchangée.
  - `erd` : 4 relations avec détours mesurés sans traversée de nœud (`performance_run`, `forecast_run`, `performance_zone`, `forecast_zone`).
- Les libellés sont en français ; le catalogue de traduction Archify `fr` couvre 513/542 clés du Viewer (29 libellés internes restent en anglais).
- Les diagrammes décrivent la **conception proposée** : le pipeline n'est pas implémenté ; D-02 Docker est retenue mais non testée ; D-03, D-04, D-06, D-07, D-08, D-09, D-10, D-11, D-13 restent ouvertes.
- Le diagramme Hadoop ne reproduit pas l'ancien modèle « 3 mappers » : il présente l'architecture candidate issue de l'analyse (jobs demand/performance et OD, option composite, incertitudes D-03/D-13).
- Le diagramme Docker distingue les images réellement présentes localement (`tp-hadoop:3.5.0`, `mongo:8.0`), les volumes/healthchecks à mettre en œuvre, et les composants prévus/à confirmer (Redis absent localement, API/dashboard D-09).

## Régénération Archify (pour mémoire)

Archify n'était pas sur le `PATH` lors de la finalisation ; les commandes ci-dessous documentent la procédure utilisée initialement. Ne pas prétendre les avoir relancées lors de cette passe.

```bash
ARCHIFY_CHROME=/chemin/vers/chromium \
node <chemin-vers-archify>/bin/archify.mjs finalize <type> \
  .archify/<dossier>/candidate.json .archify/<dossier>/<nom>.html \
  --quality <showcase|standard> --json
```

Puis export SVG :

```bash
node <chemin-vers-archify>/bin/export-svg.mjs \
  .archify/<dossier>/<nom>.html diagrams/<nom>.svg light
```
