# ADR-008 — Prévision de la demande observée

- **Status:** Proposed
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, D-01 tranchée)
- **Décision liée :** D-11 (modèle, horizon, zones)

## Contexte

Le projet a une ambition descriptive et prédictive. Le temps, la qualité des données et le risque de leakage imposent un périmètre maîtrisé. La cible doit rester cohérente avec ADR-002 : on prévoit des pickups observés, pas une demande latente. Aucune série n'a encore été construite ni examinée à ce stade ; le périmètre de travail est **2025 uniquement** (D-01, 12 fichiers, 48 722 602 lignes), 2022–2024 étant différé.

## Décision proposée

- **Cible :** nombre de pickups observés par zone `z` et heure `t` :
  `y(z,t) = count(trajets valides où PULocationID=z et pickup_hour=t)`.
- **Baseline d'abord :** même heure la veille (`t-24h`) et/ou moyenne historique par zone × heure × jour de semaine ; choisir et documenter la baseline avant tout modèle.
- **Analyse préalable des séries :** examiner les séries (saisonnalité horaire/hebdomadaire, trous, zones à faible volume) avant de choisir une famille de modèle. **Ne choisir aucun modèle avant cet examen.**
- **Modèle candidat :** à sélectionner après évaluation de la baseline (régression, arbre boosting ou série temporelle). Aucun modèle n'est figé ici.
- **Validation :** split chronologique strict train/validation/test ; aucune séparation aléatoire ; features calculées uniquement avec le passé (lags, moyennes mobiles passées uniquement) ; aucun leakage.
- **Métriques :** MAE et RMSE globales et par zone ; MAPE évitée ou complétée lorsque les volumes peuvent être nuls.
- **Zones à faible volume :** comportement documenté (exclusion, regroupement ou avertissement) ; métriques non définies non inventées.
- **Publication :** `forecast_hourly_zone` avec `model_version`, `run_id`, `dataset_version`, période d'entraînement dans les métadonnées du run.

L'horizon de prévision, la couverture minimale des zones et le modèle candidat restent ouverts (D-11). La prévision reste une fonctionnalité **secondaire**, après validation du pipeline principal.

## Justification

- Cible alignée sur les données observées et sur les agrégats existants.
- La baseline naïve est indispensable pour juger si un modèle apporte de la valeur.
- Le split chronologique évite une évaluation optimiste irréaliste.
- Granularité horaire × zone utile pour le dashboard et cohérente avec `demand_hourly_zone`.

## Conséquences

- Nécessité d'un historique suffisant par zone ; les zones à faible volume seront bruitées.
- Les prévisions ne prétendent pas prévoir la demande totale ou la disponibilité des taxis.
- Le pipeline de prévision dépend des agrégats de demande validés et de la politique temporelle D-06.
- Les résultats doivent être présentés avec leurs limites et par zone.

## Alternatives

- Prévision globale toutes zones : trop grossière pour la décision opérationnelle par zone.
- Modèle profond complexe d'emblée : coûteux et non justifié avant la baseline.
- Prévision de la demande non satisfaite : impossible avec la source (ADR-002).

## Questions ouvertes

D-11 (modèle, horizon, zones), D-06 (fuseau/DST) ; D-01 est tranchée (2025 uniquement, 2022–2024 différé).
