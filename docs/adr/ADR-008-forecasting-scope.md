# ADR-008 — Prévision de la demande observée

- **Status:** Accepted (2026-12-29, Mission 008-A — D-11 : prévision horaire des pickups par zone à 24 h, baselines naïve t-24 h et saisonnière t-168 h, évaluation chronologique sans fuite, modèle complexe seulement si justifié) ; évaluation à faire
- **Date:** 2026-12-15 (révisé le 2026-12-22 : périmètre 2025, D-01 tranchée ; révisé le 2026-12-29 : D-11 retenue, Mission 008-A)
- **Décisions liées :** D-11 (modèle, horizon, zones), D-06 (fuseau/DST)

## Contexte

Le projet a une ambition descriptive et prédictive. Le temps, la qualité des données et le risque de leakage imposent un périmètre maîtrisé. La cible doit rester cohérente avec ADR-002 : on prévoit des pickups observés, pas une demande latente. Aucune série n'a encore été construite ni examinée à ce stade ; le périmètre de travail est **2025 uniquement** (D-01, 12 fichiers, 48 722 602 lignes), 2022–2024 étant différé.

## Décision

**D-11 retenue le 2026-12-29 :**

- **Cible :** nombre de pickups observés par zone `z` et heure `t` :
  `y(z,t) = count(trajets valides où PULocationID=z et pickup_hour=t)`.
- **Horizon :** **24 h** (prévision horaire par zone).
- **Analyse préalable des séries :** construire et inspecter les séries (saisonnalités horaire/hebdomadaire, trous, zones à faible volume) avant de choisir une famille de modèle. **Ne choisir aucun modèle complexe avant cet examen.**
- **Baselines à comparer :** baseline naïve = même heure le jour précédent (`t-24 h`) ; baseline saisonnière = même heure la semaine précédente (`t-168 h`).
- **Modèle candidat :** un modèle plus complexe (régression, arbre boosting ou série temporelle) **seulement s'il est justifié** par l'évaluation face aux baselines. Aucun modèle n'est figé ici.
- **Validation :** split chronologique strict train/validation/test ; aucune séparation aléatoire ; features calculées uniquement avec le passé (lags, moyennes mobiles passées uniquement) ; aucun leakage.
- **Métriques :** MAE et RMSE globales et par zone ; MAPE évitée ou complétée lorsque les volumes peuvent être nuls.
- **Zones à faible volume :** comportement documenté (exclusion, regroupement ou avertissement) ; métriques non définies non inventées.
- **Publication :** `forecast_hourly_zone` avec `model_version`, `run_id`, `dataset_version`, période d'entraînement dans les métadonnées du run.

La prévision reste une fonctionnalité **secondaire**, après validation du pipeline principal ; les choix de couverture minimale des zones et de modèle candidat restent des conditions d'implémentation/évaluation, pas des décisions ouvertes.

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

**Aucune décision ouverte D-11/D-06** (closes le 2026-12-29). Conditions résiduelles : construire/inspecter les séries, évaluer les baselines naïve (t-24 h) et saisonnière (t-168 h) en split chronologique, tester un modèle complexe seulement si justifié ; appliquer la politique D-06 (fuseau local, fall-back fusionné).
