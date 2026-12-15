# ADR-007 — Redis comme cache de lecture (sous conditions)

- **Status:** Proposed
- **Date:** 2026-12-15 (révisé le 2026-12-15)
- **Décision liée :** D-10 (politique Redis), D-02 (Docker)

## Contexte

Certaines requêtes dashboard peuvent être répétées avec les mêmes paramètres et être coûteuses (scan d'agrégats sur une plage de dates). Le cours mentionne Redis ; il faut démontrer un bénéfice réel plutôt que l'ajouter décorativement. **Aucune image Redis locale n'a été trouvée** lors de l'inventaire Docker du 2026-12-15, et Redis n'est pas nécessaire au fonctionnement de toutes les requêtes.

## Décision proposée

Retenir un pattern **cache-aside uniquement pour les endpoints analytiques répétés et coûteux** :

- Clés versionnées : `nyc-mob:{dataset_version}:{endpoint}:{paramètres_normalisés}`.
- Valeur JSON avec métadonnées (`cached_at`, `dataset_version`, `run_id`, `payload`).
- TTL configurable ; valeur initiale à définir après mesure (D-10).
- Invalidation à la publication d'un nouveau `dataset_version` (nouvelles clés) et éventuellement suppression explicite des anciennes clés.
- **Fallback vers MongoDB** si Redis est indisponible ; Redis n'est jamais la source de vérité et ne doit pas faire échouer la requête.
- Redis ne doit **pas** être présenté comme indispensable : les endpoints simples ou peu sollicités lisent directement MongoDB ; le dashboard reste fonctionnel sans Redis.
- Mesure obligatoire : hit/miss, latence cache vs MongoDB, taux d'erreur, sur un workload répétable.
- **Sécurité** : pas d'exposition publique ; mot de passe via variables d'environnement s'il est déployé.

**Précondition d'infrastructure :** confirmer la disponibilité d'une image Redis ou décider d'installer/environnement ; si Redis ne peut pas être démontré ou n'apporte aucun gain mesuré, le documenter honnêtement et reconsidérer le cache plutôt que de simuler un bénéfice.

## Justification

- Redis réduit potentiellement la latence et la charge MongoDB sur lectures répétées.
- Le versionnement des clés évite de servir des données obsolètes sans invalidation complexe.
- Le fallback garantit la disponibilité de la source de vérité.
- Le périmètre ciblé évite la sur-ingénierie.

## Conséquences

- Ajout d'une dépendance d'infrastructure à exploiter et sécuriser (pas d'exposition publique).
- Si le benchmark ne montre pas de bénéfice, le résultat doit être rapporté honnêtement et le cache reconsidéré.
- Les paramètres doivent être normalisés pour éviter des clés équivalentes multiples.
- TTL et politique d'invalidation à figer (D-10).

## Alternatives

- **Pas de cache** : plus simple mais ne démontre pas l'usage de Redis demandé par le cours ; option de repli si aucun bénéfice n'est mesuré.
- **Cache applicatif en mémoire** : ne satisfait pas l'exigence Redis et ne partage pas l'état.
- **Cache comme source de vérité** : rejeté, risque d'incohérence et de perte.

## Questions ouvertes

D-10 (disponibilité Redis, TTL, invalidation, benchmark), D-09 (framework API), D-02 (déploiement Docker).
