# ADR-007 — Redis comme cache de lecture

- **Status:** Proposed
- **Date:** 2026-12-15
- **Décision liée :** D-10

## Contexte

Certaines requêtes dashboard peuvent être répétées avec les mêmes paramètres et être coûteuses (scan d'agrégats sur une plage de dates). Le cours demande Redis ; il faut démontrer un bénéfice réel plutôt que l'ajouter décorativement.

## Décision proposée

Adopter un pattern **cache-aside** pour les endpoints analytiques fréquents :

- Clés versionnées : `nyc-mob:{dataset_version}:{endpoint}:{paramètres_normalisés}`.
- Valeur JSON avec métadonnées (`cached_at`, `dataset_version`, `run_id`, `payload`).
- TTL configurable ; valeur initiale à définir après mesure (D-10).
- Invalidation à la publication d'un nouveau `dataset_version` (nouvelles clés) et éventuellement suppression explicite des anciennes clés.
- Fallback vers MongoDB si Redis est indisponible ; Redis n'est jamais la source de vérité.
- Mesure obligatoire : hit/miss, latence cache vs MongoDB, taux d'erreur, sur un workload répétable.

## Justification

- Redis réduit potentiellement la latence et la charge MongoDB sur lectures répétées.
- Le versionnement des clés évite de servir des données obsolètes sans invalidation complexe.
- Le fallback garantit la disponibilité de la source de vérité.

## Conséquences

- Ajout d'une dépendance d'infrastructure à exploiter et sécuriser (pas d'exposition publique).
- Si le benchmark ne montre pas de bénéfice, le résultat doit être rapporté honnêtement et le cache reconsidéré.
- Les paramètres doivent être normalisés pour éviter des clés équivalentes multiples.
- TTL et politique d'invalidation à figer (D-10).

## Alternatives

- Pas de cache : plus simple mais ne démontre pas l'usage de Redis demandé par le cours.
- Cache applicatif en mémoire : ne satisfait pas l'exigence Redis et ne partage pas l'état.
- Cache comme source de vérité : rejeté, risque d'incohérence et de perte.

## Questions ouvertes

D-10 (TTL, invalidation, benchmark), D-09 (framework API).
