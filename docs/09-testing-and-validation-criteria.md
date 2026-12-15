# Testing & Validation Criteria

## 1. Principes

- Aucun résultat n'est déclaré sans preuve d'exécution (commande + sortie observée).
- Les tests de données, mappers/reducers, MongoDB, Redis, API et prévision sont séparés.
- Les seuils de qualité sont configurables et versionnés avec le run.
- Les benchmarks documentent matériel, dataset, paramètres, répétitions et méthodologie.

## 2. Tests de données

- Schéma canonique : colonnes requises, types, casse harmonisée (`airport_fee`), gestion de `cbd_congestion_fee`.
- Bornes temporelles : nulls interdits sur pickup/dropoff, dropoff >= pickup, timestamps hors période détectés.
- Contraintes durée/distance : valeurs négatives, nulles, extrêmes flaggées/quarantinées selon règles.
- Intégrité référentielle : LocationID dans 1..265 ; zones 264/265 classées explicitement.
- Détection des doublons (méthode documentée) et `trip_id` technique.
- Réconciliation des comptages entre étapes : `raw_rows = valid_rows + rejected_rows`, et agrégats vs échantillon de référence.

## 3. Tests Mapper / Reducer

Pour chaque mapper logique :
- entrée minimale valide ;
- champs null/manquants ;
- valeurs limites (durée nulle, distance nulle, vitesse extrême, zone 264/265) ;
- plusieurs lignes partageant la même clé ;
- sortie strictement conforme au contrat (`specs/001-core-analytics/contracts/mapper-reducer-contracts.md`).

Reducer :
- somme de compteurs ;
- agrégation des sommes/counts (moyenne dérivée correctement) ;
- entrées triées par clé comme attendu ;
- résultat stable/déterministe (formatage des nombres, ordre) ;
- comportement sur groupe vide ou invalide ;
- clés préfixées si le mode composite est retenu (D-03).

## 4. Tests MongoDB

- Documents conformes au schéma (`docs/06-data-schemas-and-api.md`).
- Index alignés sur les filtres fréquents ; `explain` documenté.
- Agrégats comparés aux résultats de référence.
- Upsert/re-run idempotent : aucun doublon après deux publications du même run.
- Filtres de période/zone/borough et pagination bornée.

## 5. Tests Redis

- Cache miss puis cache hit.
- TTL respecté.
- Invalidation après nouvelle publication ou contournement par nouvelle version de clé.
- Clé distincte pour paramètres distincts (ordre des filtres normalisé).
- Fallback MongoDB si Redis indisponible.
- Métriques hit/miss collectées.

## 6. Tests Forecast

- Split chronologique strict : aucune fuite du futur.
- Baseline naïve comparée au modèle candidat sur le même holdout.
- MAE/RMSE globales et par zone.
- Gestion des zones à faible volume ou volume nul.
- Reproductibilité de l'entraînement (graine, version des données, paramètres).

## 7. Tests API / Dashboard

- Validation des paramètres : dates, bornes, granularité, IDs de zone, limites.
- Réponses d'erreur structurées (400/404/503).
- Enveloppe commune : `dataset_version`, `run_id`, `cached`, `warnings`.
- Le dashboard affiche la période des données, la version du run et la mention « demande observée ».
- Parcours de démonstration : Overview → Demand → Performance → Forecast.

## 8. Expériences de performance

Comparer :
- temps de traitement local de référence vs Hadoop Streaming (même données, même matériel/cluster documenté) ;
- temps de requête MongoDB sans cache vs Redis hit ;
- nombre de lignes, configuration, ressources, répétitions suffisantes.

**Interdit :** annoncer un speedup ou un gain sans benchmark reproductible et sans documenter les limites (pseudo-cluster, échantillon, etc.).

## 9. Critères de validation du projet

| ID | Critère | Preuve attendue | Statut initial |
|---|---|---|---|
| V-01 | Faisabilité des données documentée avec mesures réelles | `03-data-feasibility-report.md` + preuves JSON | **Fait** (2026-12-15) |
| V-02 | Profilage complet de la période retenue | Rapport par fichier, nulls, distributions, doublons, zones | À faire |
| V-03 | Schéma canonique et harmonisation validés | Tests de schéma sur les 3 variantes | À faire |
| V-04 | Qualité : rejets motivés, aucune perte silencieuse | `raw_rows = valid_rows + rejected_rows` par run | À faire |
| V-05 | Agrégats Hadoop déterministes et réconciliés | Tests fixtures + comparaison échantillon de référence | À faire |
| V-06 | Trois responsabilités de mapping documentées et testées | Contrats + tests unitaires + contrat d'exécution D-03 | À faire |
| V-07 | Publication MongoDB idempotente et requêtes validées | Tests upsert + `explain` + requêtes dashboard | À faire |
| V-08 | Cache Redis démontré avec mesures | Hit/miss, TTL, invalidation, fallback, latences | À faire |
| V-09 | Prévision évaluée vs baseline sur split temporel | MAE/RMSE globaux et par zone, absence de leakage | À faire |
| V-10 | Dashboard complet et honnête | 4 pages, filtres, métadonnées, avertissements | À faire |
| V-11 | Documentation et ADRs cohérents | Liens, statuts, décisions ouvertes mises à jour | À faire (itératif) |
| V-12 | Sécurité de base | Secrets hors Git, ports non exposés, filtres bornés | À faire |

## 10. Definition of Done d'une fonctionnalité

1. Contrat/spécification mis à jour.
2. Tests unitaires et d'intégration exécutés avec résultat observé.
3. Réconciliation des comptages effectuée.
4. Documentation et ADRs mis à jour si décision change.
5. Limites et risques connus consignés.
