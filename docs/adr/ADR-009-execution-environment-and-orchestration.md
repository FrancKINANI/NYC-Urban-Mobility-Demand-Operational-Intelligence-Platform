# ADR-009 — Environnement d'exécution et orchestration

- **Status:** Proposed
- **Date:** 2026-12-15
- **Décision liée :** D-02

## Contexte

Le projet doit démontrer HDFS, Hadoop Streaming, MongoDB et Redis. L'inspection du 2026-12-15 sur la machine locale montre : Java/Hadoop/HDFS/mongosh/redis-cli absents du PATH ; Docker CLI 29.10.1 présente et `docker info` répond ; 130 GB libres sur `/home`. Le cluster pédagogique n'a pas été inspecté.

## Décision proposée

Ne pas figer l'environnement avant d'avoir comparé deux options :

- **Option A — cluster fourni par l'école** : privilégié s'il est disponible, car il démontre un véritable environnement distribué et correspond aux attentes du cours ; nécessite d'en connaître la configuration (nœuds, block size, replication, accès).
- **Option B — Docker Compose local (pseudo-distribué ou mono-nœud)** : praticable pour le développement et les tests, mais les limites doivent être explicites (pas de tolérance aux pannes multi-nœuds, performance non représentative d'un cluster).

Quel que soit le choix, prévoir une orchestration reproductible (scripts/Makefile ou équivalent) et documenter les commandes réellement exécutées.

## Justification

- Hadoop n'est pas installé sur la machine inspectée ; supposer un cluster accessible sans vérification serait une hypothèse non fondée.
- Docker est présent et peut réduire la friction, mais ne doit pas être présenté comme équivalent à un cluster.
- Le choix conditionne le dimensionnement HDFS (D-04), les tests d'intégration et les captures de démonstration.

## Conséquences

- Le plan d'implémentation et la roadmap gardent D-02 comme décision bloquante de Phase 0/1.
- Les benchmarks devront préciser l'environnement exact.
- Si Docker est retenu, les ports MongoDB/Redis restent non exposés publiquement et les volumes sont clairement identifiés.

## Alternatives

- Installation locale native de Hadoop : plus de maintenance et de risque de configuration ; à éviter si le cluster école ou Docker convient.
- Traitement local Python uniquement : insuffisant pour démontrer HDFS et Hadoop.

## Questions ouvertes

D-02 (environnement), D-04 (dimensionnement HDFS).
