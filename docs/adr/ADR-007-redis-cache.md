# ADR-007 — Redis comme cache de lecture obligatoire en démonstration

- **Status:** Accepted pour le principe (2026-12-15) — Redis obligatoire en démonstration, déployé via Docker ; TTL/invalidation/benchmark à définir (D-10)
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, conteneur cible `nyc-mobility-redis`)
- **Décision liée :** D-10 (politique Redis), D-02 (Docker)

## Contexte

Certaines requêtes dashboard peuvent être répétées avec les mêmes paramètres et être coûteuses (scan d'agrégats sur une plage de dates). **Le professeur impose Redis pour la démonstration** : Redis doit donc être déployé et son usage (cache-aside, hit/miss, TTL, invalidation, fallback) démontré avec des mesures réelles, même si le bénéfice mesuré s'avère limité. **Aucune image Redis locale n'a été trouvée** lors de l'inventaire Docker du 2026-12-15 : elle sera tirée depuis l'image officielle dans le cadre du déploiement Docker. Redis n'est en revanche pas requis pour la disponibilité du cœur applicatif : MongoDB reste la source de vérité.

## Décision

Redis est **obligatoire pour la démonstration académique** et est déployé dans la stack **Docker** (service dédié, réseau interne, non exposé publiquement). Il est utilisé en pattern **cache-aside pour les endpoints analytiques répétés et coûteux** :

- Clés versionnées : `nyc-mob:{dataset_version}:{endpoint}:{paramètres_normalisés}` (périmètre actif : `dataset_version` `yellow_2025_v001`).
- Valeur JSON avec métadonnées (`cached_at`, `dataset_version`, `run_id`, `payload`).
- TTL configurable ; valeur initiale à définir après mesure (D-10).
- Invalidation à la publication d'un nouveau `dataset_version` (nouvelles clés) et éventuellement suppression explicite des anciennes clés.
- **Fallback vers MongoDB** si Redis est indisponible ; Redis n'est jamais la source de vérité et ne doit pas faire échouer la requête.
- **Distinction obligatoire :** Redis est requis pour la démonstration/le barème, mais **pas requis pour le fonctionnement ou la disponibilité des données** ; les endpoints simples ou peu sollicités lisent directement MongoDB et le dashboard reste fonctionnel sans Redis.
- Mesure obligatoire : hit/miss, latence cache vs MongoDB, taux d'erreur, sur un workload répétable ; les résultats sont rapportés même s'ils sont modestes ou négatifs.
- **Infrastructure :** conteneur/service cible `nyc-mobility-redis` ajouté au compose Docker (image officielle à tirer ; tag à confirmer au déploiement, D-10), volume optionnel, healthcheck `redis-cli ping`, ports non exposés publiquement ; convention projet `nyc-mobility-*` (noms cibles non encore construits/tagués/testés).
- **Sécurité** : pas d'exposition publique ; mot de passe via variables d'environnement.

**Précondition de démonstration :** tirer l'image Redis et démarrer le service dans Docker, puis exécuter les tests et le benchmark ; ne jamais simuler un hit ou un gain.

## Justification

- Redis est explicitement exigé par le professeur pour la démonstration ; l'omettre rendrait le livrable incomplet.
- Le déploiement Docker fournit l'image officielle sans installation native.
- Redis réduit potentiellement la latence et la charge MongoDB sur lectures répétées.
- Le versionnement des clés évite de servir des données obsolètes sans invalidation complexe.
- Le fallback garantit la disponibilité de la source de vérité sans rendre Redis critique pour le cœur applicatif.
- Le périmètre ciblé évite la sur-ingénierie.

## Conséquences

- Un service Redis est ajouté au compose Docker ; il doit être démarré, testé et mesuré (pas seulement déclaré).
- Si le benchmark montre un bénéfice limité, le résultat doit être rapporté honnêtement ; la démonstration Redis reste obligatoire.
- Les paramètres doivent être normalisés pour éviter des clés équivalentes multiples.
- TTL et politique d'invalidation à figer (D-10).
- L'image officielle doit être tirée localement puisqu'aucune image Redis n'est présente au 2026-12-15.

## Alternatives

- **Pas de Redis** : rejeté, ne satisfait pas l'exigence explicite du professeur.
- **Cache applicatif en mémoire** : ne satisfait pas l'exigence Redis et ne partage pas l'état.
- **Cache comme source de vérité** : rejeté, risque d'incohérence et de perte.

## Questions ouvertes

D-10 (TTL, invalidation, tag d'image et benchmark ; rôle et déploiement Docker désormais décidés), D-09 (framework API), D-02 (détails de déploiement Docker).
