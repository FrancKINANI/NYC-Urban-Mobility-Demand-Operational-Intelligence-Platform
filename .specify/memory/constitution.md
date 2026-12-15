# NYC Urban Mobility Intelligence Constitution

## Core Principles

### I. Evidence Before Assumptions
Toute décision de conception dépendante des données, du cluster ou du barème doit être vérifiée avant d'être figée. Les volumes, schémas, règles de qualité et contraintes d'environnement proviennent de mesures datées et reproductibles, pas d'estimations inventées. Les éléments non vérifiés sont marqués `TBD` ou `Proposed`.

### II. Traceability and Data Contracts
Chaque métrique dérivée possède une définition documentée, une unité, un grain, une source et une lignée. Chaque échange entre étapes (HDFS, mapper/reducer, MongoDB, API) est régi par un contrat explicite et versionné. Les lignes rejetées sont conservées en quarantaine avec un motif.

### III. Reproducibility
Chaque exécution est identifiable par un `run_id` et une version de dataset. Le pipeline doit pouvoir être rejoué avec les mêmes entrées et paramètres pour produire les mêmes agrégats. Les paramètres de qualité et la version du code sont journalisés.

### IV. Honest Interpretation
Les courses enregistrées sont une mesure de **demande observée**, jamais de la demande réelle ou non satisfaite. Une vitesse estimée faible n'est pas une preuve de congestion. Les résultats sont présentés comme des associations descriptives, sauf preuve causale indépendante. Aucun outil ou traitement n'est présenté comme exécuté s'il ne l'a pas été.

### V. Technology Justification
HDFS, Hadoop MapReduce/Streaming, MongoDB et Redis ont chacun une responsabilité démontrée et documentée. MongoDB est la persistance analytique de service ; Redis est un cache dérivable, jamais la source de vérité. Aucune technologie n'est ajoutée uniquement pour cocher une case.

### VI. Testability and Verification
Les contrats de données, transformations, mappers, reducers, requêtes et endpoints ont des tests automatisés ou des procédures de vérification explicites. Les comptages sont réconciliés entre étapes. Un benchmark n'est publié qu'avec une méthodologie répétable.

### VII. Incremental Delivery
Le pipeline Demand-Performance de bout en bout est prioritaire sur les extensions. Les choix technologiques irréversibles ou coûteux sont différés jusqu'à disposer des mesures et validations nécessaires (professeur, cluster, données).

### VIII. Security and Operational Hygiene
Les secrets restent hors du contrôle de version. MongoDB et Redis ne sont pas exposés publiquement. Les filtres API sont validés et bornés. Les données brutes restent immuables.

## Additional Constraints

- **Source :** NYC TLC Yellow Taxi Trip Records uniquement, ville de New York.
- **Périmètre :** Demand-Performance (demande observée, performance des trajets, flux OD, prévision de pickups observés). Hors périmètre : demande non satisfaite, trafic temps réel, GPS continu, optimisation de flotte, détection de fraude, tarification dynamique, streaming Kafka.
- **Période :** 2022–2025 est une hypothèse de travail vérifiée comme disponible ; la période finale reste à valider.
- **Environnement :** cluster pédagogique ou Docker Compose à confirmer ; aucun déploiement n'est supposé.
- **Langue :** documentation en français ; identifiants techniques et contrats en anglais.

## Development Workflow

1. Vérifier la faisabilité et le profil des données avant de figer les seuils ou le dimensionnement.
2. Valider les ADRs `Proposed` et résoudre les décisions ouvertes listées dans `docs/10-open-decisions-and-risks.md`.
3. Implémenter les contrats documentés, avec tests unitaires sur fixtures et réconciliation sur échantillon.
4. Mesurer avant d'affirmer : pas de speedup, de qualité ou de couverture sans résultat observé.
5. Mettre à jour la documentation et les statuts dès qu'une décision change.

## Governance

Cette constitution prime sur les choix opportunistes d'implémentation. Toute amendement doit être documenté avec justification, impact et date. Les écarts doivent être signalés dans la revue de cohérence. Les ADRs passent de `Proposed` à `Accepted` uniquement après validation explicite.

**Version**: 1.0.0 | **Ratified**: 2026-12-15 | **Last Amended**: 2026-12-15
