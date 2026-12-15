# ADR-004 — Organisation des traitements Hadoop Streaming

- **Status:** Proposed
- **Date:** 2026-12-15
- **Décisions liées :** D-03, D-13

## Contexte

Le barème demande trois mappers et un reducer. Un job Hadoop Streaming classique configure un mapper et un reducer par job ; plusieurs mappers logiques nécessitent une orchestration explicite. Les trois mappers ne sont pas trois machines physiques. Le mode d'exécution exact dépend du barème du professeur, non confirmé à ce jour.

## Décision proposée

Concevoir **trois responsabilités logiques de mapping** aux contrats distincts :

1. **Demand mapper** : émet des compteurs de pickups par `(bucket horaire, zone de départ)`.
2. **Performance mapper** : émet des statistiques additives par `(bucket horaire, zone de départ)` : `trip_count`, `sum_duration_min`, `sum_distance_mi`, compteurs de vitesse valide, compteurs de flags/qualité.
3. **OD mapper** : émet des compteurs par `(période, origine, destination)`.

Le reducer agrège par clé de manière déterministe ; les moyennes sont dérivées à partir des sommes et comptages. La médiane exacte n'est pas approximée silencieusement : elle est optionnelle/différée (D-07).

Deux modes d'orchestration candidats :
- **Option A — jobs chaînés :** trois jobs Hadoop Streaming, chacun avec son mapper et son reducer (trois scripts mapper, trois invocations reducer).
- **Option B — job composite unique :** un mapper enveloppe dispatche vers trois modules logiques et émet des clés préfixées (`D|`, `P|`, `O|`), et un reducer unique dispatche selon le préfixe. Les trois modules restent testés séparément.

Le choix entre A et B est **ouvert** (D-03) jusqu'à validation avec le professeur. Le format d'échange (JSON Lines ou TSV) reste également ouvert (D-13).

## Justification

- Responsabilités analytiques non redondantes et testables indépendamment.
- Les sorties ont des clés et valeurs documentées et réconciliables.
- L'option A est plus simple conceptuellement et conforme à Hadoop Streaming standard ; l'option B répond littéralement à « un seul reducer » si le barème l'exige.
- Séparer les préoccupations permet de changer d'orchestration sans réécrire la logique de mapping.

## Conséquences

- Trois contrats de mapper doivent être testés sur fixtures.
- Les comptages des sorties doivent être réconciliés avec les entrées valides.
- Le script reducer doit gérer le tri par clé et un format déterministe.
- La documentation et le rapport final doivent décrire le mode réellement exécuté, sans ambiguïté.

## Alternatives

- Un seul mapper monolithique : simple mais ne satisfait pas l'exigence de trois responsabilités de mapping.
- Trois jobs indépendants sans reducer commun : ne satisfait pas la réduction demandée.
- Traitement local pandas : rejeté pour la démonstration Hadoop.

## Questions ouvertes

D-03 (mode d'exécution exact / barème), D-07 (médiane/grain), D-13 (format d'échange).
