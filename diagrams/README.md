# Architecture diagrams

Sources éditables (aucun outil de rendu n'a été exécuté dans cette livraison) :

- `architecture.mmd` — architecture logique HDFS → Hadoop Streaming → MongoDB → API/Redis → Dashboard.
- `data-flow.mmd` — flux de données et quarantaine.
- `mongodb-collections.mmd` — modèle documentaire MongoDB (ERD).
- `sequence-cache.mmd` — séquence cache-aside Redis.
- `context.puml` — diagramme de contexte PlantUML.

## Rendu

Les fichiers `.mmd` peuvent être rendus par un outil compatible Mermaid (IDE, CLI Mermaid, etc.). Le fichier `.puml` nécessite PlantUML. Aucun rendu « Archify » n'est utilisé : aucun outil de ce nom n'a été identifié ou exécuté.

## Cohérence

Le nom de collection canonique proposé est `performance_hourly_zone` (aligné sur `docs/06-data-schemas-and-api.md` et ADR-006). Le brouillon initial utilisait `performance_period_zone` dans le diagramme : corrigé ici.
