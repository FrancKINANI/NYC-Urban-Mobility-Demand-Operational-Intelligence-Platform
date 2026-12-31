# Contrat Redis — Cache-aside

**Statut :** **D-10 retenue le 2026-12-29 (Mission 008-A), implémentée, testée et mesurée en Mission 012 (2026-12-31)** — cache-aside Redis, **TTL initial 300 s configurable** (`NYC_REDIS_CACHE_TTL_SECONDS`), clés avec `dataset_version` + `run_id` actif + endpoint + paramètres normalisés, MongoDB source de vérité, **fallback MongoDB** si Redis indisponible, Redis dérivé/volatil/non critique, **benchmark réel exécuté avec l'API et des requêtes réelles** (`reports/evidence/mission012-redis-benchmark.json`, rapport `docs/reviews/mission012-redis-cache-report.md`). Redis reste **obligatoire pour la démonstration exigée par le professeur** ; service Docker `nyc-mobility-redis` avec l'image officielle `redis:8.8`, cache volatile sans persistance AOF/RDB (`--save "" --appendonly no`, volume historique `redis_data` conservé non monté ; volatilité approuvée le 2026-12-25 ; déployé/vérifié les 2026-12-23 et 2026-12-25). Implémentation : `src/cache/keys.py`, `src/cache/redis_cache.py`, orchestration `AnalyticsService._cache_or_compute`, endpoints cachés `overview`/`demand`/`performance`/`od-flows` ; `/health`, `/meta/runs`, `/zones` non cachés. Préfixe configurable `NYC_REDIS_KEY_PREFIX` (défaut `nyc-mob`).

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

## Implémentation et comportement vérifiés (Mission 012)

- **Miss** : `GET` → MongoDB → enveloppe Pydantic → `SET` JSON avec TTL → `meta.cached=false`.
- **Hit** : désérialisation + validation Pydantic complète → `meta.cached=true` → aucune requête analytique MongoDB. Le payload stocké conserve `meta.cached=false` ; `cached=true` est forcé à la réponse.
- **Entrée corrompue/invalide** (JSON illisible, métadonnées `dataset_version`/`run_id` divergentes, forme/schéma invalide) : supprimée, comptée `cache_error` + `cache_miss`, recalculée MongoDB et réécrite avec TTL.
- **Redis indisponible** : statut `fallback`, `cache_error` + `cache_fallback`, pas de tentative d'écriture dans la même requête, réponse MongoDB `meta.cached=false`, aucune exception exposée ; retour de Redis → repeuplement paresseux miss puis hit.
- **Cache désactivé** (`NYC_REDIS_URL=""` ou URL invalide) : aucun `GET`/`SET`, aucun compteur hit/miss/erreur, `/health` `redis="unavailable"`.
- **Métriques** : `CacheMetrics` en mémoire par processus (`cache_hit`, `cache_miss`, `cache_error`, `cache_fallback`, moyennes latence Redis lecture/écriture et MongoDB), sans labels à cardinalité élevée ni endpoint d'administration ; logs `cache_hit`/`cache_miss`/`cache_fallback`/`cache_error` avec `endpoint`, `source` (`redis`, `mongodb` calculé ou fallback), `operation`, `error_type` — jamais d'URI, credentials ni payload.
- **Sécurité** : clés/URL Redis uniquement via variables d'environnement ; Redis loopback ; nettoyage des tests/benchmark par `SCAN`+`DEL` du seul préfixe isolé (jamais `FLUSHDB`/`FLUSHALL`).

## Tests

- [x] Miss puis hit sur mêmes paramètres (4 endpoints cachés, unitaire + intégration Redis réelle).
- [x] Clés différentes pour paramètres différents ; même clé pour paramètres équivalents normalisés.
- [x] Expiration TTL (TTL Redis réel 300 s vérifié ; expiration réelle avec TTL configuré à 2 s).
- [x] Invalidation/contournement après nouveau `dataset_version` ou nouveau `run_id` actif.
- [x] TTL 300 s vérifié.
- [x] Fallback si Redis arrêté ou inaccessible (puis rétablissement miss/hit).
- [x] Entrée corrompue supprimée/remplacée.
- [x] Benchmark reproductible cache vs MongoDB avec l'API réelle (`scripts/benchmark_redis_cache.py`, `reports/evidence/mission012-redis-benchmark.json` : 5 catégories × 4 modes, 30 répétitions, p95, SHA-256 métier identique, métriques séparées Redis/MongoDB).
