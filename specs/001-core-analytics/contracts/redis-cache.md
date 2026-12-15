# Contrat Redis — Cache-aside

**Statut :** proposé ; TTL, politique d'invalidation et disponibilité de Redis à confirmer (D-10). Redis est un cache optionnel ciblé, jamais la source de vérité et jamais indispensable à toutes les requêtes. Aucune image Redis locale n'a été trouvée le 2026-12-15.

## Pattern de clé

```text
nyc-mob:{dataset_version}:{endpoint}:{paramètres_normalisés}
```

Exemples :
```text
nyc-mob:yellow_2022_2025_v001:demand:hourly:zone=161:from=2025-01-01:to=2025-01-07
nyc-mob:yellow_2022_2025_v001:performance:zone=161:from=2025-01-01:to=2025-01-07
nyc-mob:yellow_2022_2025_v001:overview:from=2025-01-01:to=2025-01-31:borough=Manhattan
nyc-mob:yellow_2022_2025_v001:forecast:model=model_v1:zone=161:from=2025-02-01:to=2025-02-07
```

## Normalisation des paramètres

- Dates au format ISO `YYYY-MM-DD` (ou ISO complet documenté).
- Paramètres triés par ordre alphabétique dans la clé.
- Chaînes en minuscules si la valeur est normalisée ; identifiants numériques sans zéros superflus.
- Absence d'espaces ou de caractères non contrôlés.

## Valeur

```json
{
  "cached_at": "2026-12-15T11:00:00Z",
  "dataset_version": "yellow_2022_2025_v001",
  "run_id": "run_20261215_001",
  "payload": {}
}
```

## Règles de fonctionnement

1. **Lecture :** `GET` clé. Si hit → retourner payload avec `meta.cached=true`.
2. **Miss :** lire MongoDB, construire la réponse, `SET` clé avec TTL, retourner `meta.cached=false`.
3. **TTL :** configurable ; valeur initiale `TBD` (D-10), à choisir après mesure.
4. **Invalidation :** un nouveau `dataset_version` génère de nouvelles clés ; les anciennes expirent par TTL ou sont supprimées à la publication (politique à décider). Ne jamais servir une clé d'une autre version.
5. **Fallback :** si Redis est indisponible, lire MongoDB et répondre `cached=false` ; journaliser l'incident sans faire échouer la requête.
6. **Sécurité :** pas d'exposition publique ; credentials via variables d'environnement.
7. **Observabilité :** exposer/mesurer `cache_hit`, `cache_miss`, latence, erreurs Redis.
8. **Périmètre :** le cache ne s'applique qu'aux endpoints répétés/coûteux ; les endpoints simples lisent directement MongoDB. L'API et le dashboard restent fonctionnels sans Redis.
9. **Honnêteté :** si Redis est indisponible ou n'apporte aucun bénéfice mesuré, le consigner et reconsidérer le cache, sans simuler de gain.

## Tests

- Miss puis hit sur mêmes paramètres.
- Clés différentes pour paramètres différents ; même clé pour paramètres équivalents normalisés.
- Expiration TTL.
- Invalidation/contournement après nouveau `dataset_version`.
- Fallback si Redis arrêté ou inaccessible.
- Benchmark reproductible cache vs MongoDB (méthodologie, répétitions, résultats réels).
