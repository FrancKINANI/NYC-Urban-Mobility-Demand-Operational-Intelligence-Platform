# Contrat Redis — Cache-aside

**Statut :** **D-10 retenue le 2026-12-29 (Mission 008-A)** — cache-aside Redis, **TTL initial 300 s**, clés avec `dataset_version` + `run_id` actif + endpoint + paramètres normalisés, MongoDB source de vérité, **fallback MongoDB** si Redis indisponible, Redis dérivé/volatil/non critique, **benchmark différé avec l'API et des requêtes réelles**. Redis reste **obligatoire pour la démonstration exigée par le professeur** ; service Docker `nyc-mobility-redis` avec l'image officielle `redis:8.8`, cache volatile sans persistance AOF/RDB (`--save "" --appendonly no`, volume historique `redis_data` conservé non monté ; volatilité approuvée le 2026-12-25 ; déployé/vérifié les 2026-12-23 et 2026-12-25). L'implémentation du cache/fallback et le benchmark restent à faire.

## Pattern de clé

```text
nyc-mob:{dataset_version}:{run_id}:{endpoint}:{paramètres_normalisés}
```

`run_id` est le **run actif** (D-10) : un nouveau run actif produit de nouvelles clés, ce qui invalide naturellement les anciennes.

Exemples :
```text
nyc-mob:yellow_2025_v001:run_20261215_001:demand:from=2025-01-01:granularity=hour:to=2025-01-07:zone_id=161
nyc-mob:yellow_2025_v001:run_20261215_001:performance:from=2025-01-01:granularity=hour:to=2025-01-07:zone_id=161
nyc-mob:yellow_2025_v001:run_20261215_001:overview:borough=manhattan:from=2025-01-01:to=2025-01-31
nyc-mob:yellow_2025_v001:run_20261215_001:forecast:from=2025-02-01:model_version=model_v1:to=2025-02-07:zone_id=161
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
3. **TTL (D-10) :** **300 s** (valeur initiale), configurable ; à ajuster seulement sur mesure.
4. **Invalidation (D-10) :** un nouveau `dataset_version` **ou un nouveau `run_id` actif** génère de nouvelles clés (le `run_id` fait partie de la clé) ; les anciennes expirent par TTL ou sont supprimées explicitement à la publication. Ne jamais servir une clé d'une autre version ou d'un autre run actif.
5. **Fallback (D-10) :** MongoDB est la source de vérité ; si Redis est indisponible, lire MongoDB et répondre `cached=false` ; journaliser l'incident sans faire échouer la requête. Redis est dérivé, volatil, non critique.
6. **Sécurité (D-15) :** Redis non exposé (loopback/réseau interne), MVP local sans authentification ; credentials via variables d'environnement hors Git ; revoir avant tout déploiement partagé/public.
7. **Observabilité :** exposer/mesurer `cache_hit`, `cache_miss`, latence, erreurs Redis ; benchmark à exécuter avec l'API et des requêtes réelles (D-10, différé à l'implémentation).
8. **Périmètre :** le cache s'applique aux endpoints répétés/coûteux ; les endpoints simples lisent directement MongoDB. L'API et le dashboard restent fonctionnels sans Redis.
9. **Obligation de démonstration :** Redis étant exigé par le professeur, le service Docker doit être déployé et les tests hit/miss/TTL/invalidation/fallback exécutés avec des résultats réels. Si le bénéfice mesuré est faible ou nul, le consigner honnêtement sans simuler de gain ; l'omission de Redis n'est pas une option.
10. **Distinction :** Redis est requis pour la démonstration/le barème, pas pour la disponibilité des données ni pour toutes les requêtes.

## Tests

- Miss puis hit sur mêmes paramètres.
- Clés différentes pour paramètres différents ; même clé pour paramètres équivalents normalisés.
- Expiration TTL.
- Invalidation/contournement après nouveau `dataset_version` ou nouveau `run_id` actif.
- TTL 300 s vérifié.
- Fallback si Redis arrêté ou inaccessible.
- Benchmark reproductible cache vs MongoDB avec l'API réelle (méthodologie, répétitions, résultats réels).
