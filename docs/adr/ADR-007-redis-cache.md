# ADR-007 — Redis comme cache de lecture obligatoire en démonstration

- **Status:** Accepted (2026-12-15 pour le principe Redis obligatoire en démonstration ; **complétée le 2026-12-29, Mission 008-A — D-10 : cache-aside, TTL initial 300 s, clés avec `run_id` actif, MongoDB source de vérité, fallback MongoDB, Redis dérivé/volatil/non critique, benchmark avec l'API/requêtes réelles** ; **implémentée, testée et benchmarkée en Mission 012, 2026-12-31** : `src/cache/`, orchestration `AnalyticsService`, 21 tests unitaires + 6 intégrations Redis réelles isolées, preuve `reports/evidence/mission012-redis-benchmark.json`) — Redis obligatoire en démonstration, déployé via Docker en cache volatile sans persistance (**volatilité approuvée par l'humain le 2026-12-25**)
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, conteneur cible `nyc-mobility-redis` ; révisé le 2026-12-25 : cache volatile sans AOF/RDB, `redis_data` conservé non monté, expiration et absence après recréation vérifiées ; révisé le 2026-12-29 : D-10 retenue, Mission 008-A ; révisé le 2026-12-31 : implémentation/test/benchmark, Mission 012)
- **Décision liée :** D-10 (politique Redis), D-02 (Docker), D-15 (sécurité locale)

## Contexte

Certaines requêtes dashboard peuvent être répétées avec les mêmes paramètres et être coûteuses (scan d'agrégats sur une plage de dates). **Le professeur impose Redis pour la démonstration** : Redis doit donc être déployé et son usage (cache-aside, hit/miss, TTL, invalidation, fallback) démontré avec des mesures réelles, même si le bénéfice mesuré s'avère limité. L'image officielle `redis:8.8` est présente localement, déployée dans `nyc-mobility-redis` et vérifiée les 2026-12-23 et 2026-12-25 (`PONG`, `SET`/`GET`, expiration ; **cache volatile sans persistance AOF/RDB**, clé absente après recréation, comportement attendu). Redis n'est en revanche pas requis pour la disponibilité du cœur applicatif : MongoDB reste la source de vérité.

## Décision

Redis est **obligatoire pour la démonstration académique** et est déployé dans la stack **Docker** (service dédié, réseau interne, non exposé publiquement). Il est utilisé en pattern **cache-aside pour les endpoints analytiques répétés et coûteux** :

- **D-10** : clés versionnées `nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}` où `run_id` est le run actif (périmètre actif : `dataset_version` `yellow_2025_v001`). Un nouveau run actif produit de nouvelles clés.
- Valeur JSON avec métadonnées (`cached_at`, `dataset_version`, `run_id`, `payload`).
- **TTL initial : 300 s**, configurable.
- Invalidation par changement de `dataset_version`/`run_id` actif (nouvelles clés), avec suppression explicite éventuelle des anciennes clés.
- **MongoDB est la source de vérité ; fallback vers MongoDB** si Redis est indisponible ; Redis est dérivé, volatil, non critique et ne doit pas faire échouer la requête.
- **Distinction obligatoire :** Redis est requis pour la démonstration/le barème, mais **pas requis pour le fonctionnement ou la disponibilité des données** ; les endpoints simples ou peu sollicités lisent directement MongoDB et le dashboard reste fonctionnel sans Redis.
- Mesure obligatoire (D-10) : hit/miss, latence cache vs MongoDB, taux d'erreur, avec l'API et des requêtes réelles ; les résultats sont rapportés même s'ils sont modestes ou négatifs. **Réalisé en Mission 012** : 5 catégories × 4 modes (`no_cache`/`miss`/`hits`/`fallback`), 30 répétitions, p95, SHA-256 métier identique ; gains médians hits vs no_cache de −21,4 % à −95,1 % selon l'endpoint, coût résiduel des métadonnées MongoDB documenté.
- **Infrastructure :** service `nyc-mobility-redis` dans `docker-compose.dev.yml` avec l'image officielle `redis:8.8`, commande `redis-server --save "" --appendonly no` (aucune persistance AOF/RDB), **aucun volume monté** (le volume historique `redis_data` est conservé intact mais non monté), limite mémoire 512 Mo, `restart: unless-stopped`, healthcheck `redis-cli ping`, port publié sur loopback uniquement ; déployé et vérifié les 2026-12-23 et 2026-12-25 (`PONG`, `SET`/`GET`, expiration, clé absente après recréation ; `reports/evidence/mission001_docker_2026-12-25.txt`) ; **volatilité sans persistance approuvée par l'humain le 2026-12-25** ; convention projet `nyc-mobility-*`.
- **Sécurité** : pas d'exposition publique ; mot de passe via variables d'environnement.

**Démonstration réalisée (Mission 012, 2026-12-31) :** le service Redis est déployé dans Docker (image `redis:8.8`, conteneur vérifié) ; le cache-aside est implémenté dans l'API (`src/cache/` + `AnalyticsService`) ; les tests miss/hit, TTL 300 s, invalidation/contournement par nouveau run, fallback et entrée corrompue sont exécutés sur Redis réel ; le benchmark réel avec l'API est versionné (`reports/evidence/mission012-redis-benchmark.json`) ; aucun hit ni gain n'est simulé.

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
- TTL initial 300 s et clé avec `run_id` actif décidés (D-10) ; implémentés, testés et benchmarkés en Mission 012 (2026-12-31).
- L'image officielle `redis:8.8` est présente localement, déployée et vérifiée les 2026-12-23 et 2026-12-25 ; aucun tirage supplémentaire n'est nécessaire. La volatilité est assumée : Redis est un cache dérivable de MongoDB.

## Alternatives

- **Pas de Redis** : rejeté, ne satisfait pas l'exigence explicite du professeur.
- **Cache applicatif en mémoire** : ne satisfait pas l'exigence Redis et ne partage pas l'état.
- **Cache comme source de vérité** : rejeté, risque d'incohérence et de perte.

## Questions ouvertes

**Aucune décision ouverte D-09/D-10/D-15** (closes le 2026-12-29). Conditions résiduelles traitées en Missions 011–012 : API FastAPI et cache-aside/fallback implémentés, hit/miss/TTL/fallback mesurés sur Redis réel avec l'API réelle, sécurité locale D-15 appliquée (Redis non exposé, aucun endpoint admin/métriques, logs sans secrets). Limite restante : pas de mesure sous charge concurrente.
