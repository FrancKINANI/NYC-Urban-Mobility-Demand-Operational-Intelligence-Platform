# Contrat Redis — Cache-aside

**Statut :** rôle et déploiement acceptés (Redis obligatoire en démonstration, service Docker, image `redis:8.8`, cache volatile sans persistance, volatilité approuvée par l'humain le 2026-12-25) ; fallback applicatif, TTL, politique d'invalidation et benchmark à implémenter/tester (D-10). Redis est **obligatoire pour la démonstration exigée par le professeur**, jamais la source de vérité, et non requis pour la disponibilité du cœur applicatif (fallback MongoDB). L'image officielle `redis:8.8` est présente localement, déployée et vérifiée les 2026-12-23 et 2026-12-25 (`PONG`, `SET`/`GET`, expiration, indisponibilité infra sans impact Hadoop/MongoDB) dans `nyc-mobility-redis` en **cache volatile sans persistance AOF/RDB** (`--save "" --appendonly no`, volume historique `redis_data` conservé non monté ; clé absente après recréation, comportement attendu).

## Pattern de clé

```text
nyc-mob:{dataset_version}:{endpoint}:{paramètres_normalisés}
```

Exemples :
```text
nyc-mob:yellow_2025_v001:demand:from=2025-01-01:granularity=hour:to=2025-01-07:zone_id=161
nyc-mob:yellow_2025_v001:performance:from=2025-01-01:granularity=hour:to=2025-01-07:zone_id=161
nyc-mob:yellow_2025_v001:overview:borough=manhattan:from=2025-01-01:to=2025-01-31
nyc-mob:yellow_2025_v001:forecast:from=2025-02-01:model_version=model_v1:to=2025-02-07:zone_id=161
```

## Normalisation des paramètres

- `endpoint` = nom court du segment final de l'URL (`overview`, `demand`, `performance`, `od-flows`, `forecast`, `zones`) ; la granularité est un paramètre (`granularity=hour|day`), pas un segment d'endpoint.
- Dates au format ISO `YYYY-MM-DD` (ou ISO complet documenté).
- Les valeurs par défaut de l'API sont appliquées avant construction de la clé ; tous les paramètres effectifs sont inclus dans la clé.
- Paramètres triés par ordre alphabétique dans la clé.
- Chaînes normalisées en minuscules (`borough=manhattan`, `model_version=model_v1`) ; identifiants numériques sans zéros superflus.
- Absence d'espaces ou de caractères non contrôlés.

## Valeur

```json
{
  "cached_at": "2026-12-15T11:00:00Z",
  "dataset_version": "yellow_2025_v001",
  "run_id": "run_20261215_001",
  "payload": {}
}
```

## Règles de fonctionnement

1. **Lecture :** `GET` clé. Si hit → retourner payload avec `meta.cached=true`.
2. **Miss :** lire MongoDB, construire la réponse, `SET` clé avec TTL, retourner `meta.cached=false`.
3. **TTL :** configurable ; valeur initiale `TBD` (D-10), à choisir après mesure.
4. **Invalidation :** un nouveau `dataset_version` génère de nouvelles clés ; les anciennes expirent par TTL ou sont supprimées à la publication (politique à décider). Ne jamais servir une clé d'une autre version. **Contrainte :** si un même `dataset_version` est republié avec un nouveau `run_id`, les clés existantes doivent être supprimées/invalidées à la publication ou le namespace de clé doit inclure le `run_id` actif ; le mécanisme exact reste à trancher avec D-10.
5. **Fallback :** si Redis est indisponible, lire MongoDB et répondre `cached=false` ; journaliser l'incident sans faire échouer la requête.
6. **Sécurité :** pas d'exposition publique ; credentials via variables d'environnement.
7. **Observabilité :** exposer/mesurer `cache_hit`, `cache_miss`, latence, erreurs Redis.
8. **Périmètre :** le cache s'applique aux endpoints répétés/coûteux ; les endpoints simples lisent directement MongoDB. L'API et le dashboard restent fonctionnels sans Redis.
9. **Obligation de démonstration :** Redis étant exigé par le professeur, le service Docker doit être déployé et les tests hit/miss/TTL/invalidation/fallback exécutés avec des résultats réels. Si le bénéfice mesuré est faible ou nul, le consigner honnêtement sans simuler de gain ; l'omission de Redis n'est pas une option.
10. **Distinction :** Redis est requis pour la démonstration/le barème, pas pour la disponibilité des données ni pour toutes les requêtes.

## Tests

- Miss puis hit sur mêmes paramètres.
- Clés différentes pour paramètres différents ; même clé pour paramètres équivalents normalisés.
- Expiration TTL.
- Invalidation/contournement après nouveau `dataset_version`.
- Fallback si Redis arrêté ou inaccessible.
- Benchmark reproductible cache vs MongoDB (méthodologie, répétitions, résultats réels).
