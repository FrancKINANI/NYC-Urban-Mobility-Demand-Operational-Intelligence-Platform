# Contracts — Core NYC Mobility Analytics

Contrats proposés, à valider avec les décisions ouvertes D-03, D-07, D-08, D-10, D-13.

| Fichier | Objet |
|---|---|
| `mapper-reducer-contracts.md` | Entrées/sorties des transformations logiques (Demande, Performance, OD) et de la réduction, format d'échange texte, invariants ; ne fixe aucun nombre de mappers/jobs/reducers |
| `mongodb-collections.md` | Collections, champs obligatoires, clés logiques, index candidats |
| `redis-cache.md` | Pattern de clé, valeur, TTL, invalidation, fallback, métriques |
| `api.md` | Endpoints, validation, enveloppe de réponse, erreurs |

Les schémas détaillés et exemples JSON sont dans `docs/06-data-schemas-and-api.md`. En cas de divergence, corriger les deux documents dans le même changement.

Rappels : les mappers reçoivent un flux texte converti depuis Parquet (pas de lecture Parquet directe) ; MongoDB est la source de vérité de service ; Redis est un cache optionnel ciblé et jamais indispensable à toutes les requêtes.
