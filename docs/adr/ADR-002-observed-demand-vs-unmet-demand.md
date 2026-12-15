# ADR-002 — Demande observée vs demande réelle / non satisfaite

- **Status:** Proposed
- **Date:** 2026-12-15

## Contexte

Le projet parle de « demande » et de « prévision de la demande ». Les données Yellow Taxi ne contiennent que les trajets effectivement enregistrés. Confondre ces trajets avec la demande totale ou non satisfaite conduirait à des conclusions fausses (p. ex. interpréter une baisse de courses comme une baisse de besoin de déplacement, ou une vitesse faible comme une preuve de congestion).

## Décision proposée

1. Nommer explicitement les KPI **observed pickups / observed trips** et définir la demande observée comme le nombre de courses enregistrées valides.
2. Ne jamais présenter la demande non satisfaite, la demande latente ou la disponibilité des taxis comme mesurées ou estimées par le pipeline.
3. Afficher un avertissement d'interprétation dans l'API et le dashboard : « volumes = courses enregistrées ; pas de mesure de la demande non satisfaite ».
4. Documenter les limites dans le rapport, la spécification et la soutenance.
5. Toute extension future visant la demande non satisfaite exigerait des sources externes hors périmètre (enquêtes, données d'application, trafic, etc.).

## Justification

- Aucun champ TLC ne décrit les tentatives non abouties ni les véhicules inoccupés.
- Une variation de courses observées peut refléter offre, demande, météo, événements, grèves ou lacunes d'enregistrement ; la source seule ne permet pas de départager.
- L'honnêteté interprétative est un critère explicite du projet et de la constitution.

## Conséquences

- Les titres des graphiques et endpoints utilisent « observed » / « observé ».
- La cible de prévision est `count(valid trips)` par zone × heure, pas une demande latente.
- Les conclusions du dashboard sont formulées comme des associations descriptives.
- Les limites sont testables : présence de l'avertissement dans les réponses API et l'UI.

## Alternatives

- Estimer la demande non satisfaite par un proxy (ex. écart avec une moyenne) : rejeté, non identifiable et trompeur avec cette source.
- Ajouter des données de trafic ou de disponibilité : hors périmètre initial et complexité accrue.

## Questions ouvertes

Aucune décision bloquante. Voir les limites dans `docs/02-problem-and-metrics.md`.
