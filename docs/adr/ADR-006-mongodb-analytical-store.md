# ADR-006 — MongoDB pour les agrégats analytiques

- **Status:** Proposed
- **Date:** 2026-12-15
- **Décisions liées :** D-07, D-08

## Contexte

Le dashboard doit filtrer et consulter des agrégats par période, zone, borough et dimensions opérationnelles. Les données brutes représentent 167,86 M de lignes sur 2022–2025 ; les recopier intégralement dans MongoDB n'est pas nécessaire pour le besoin analytique.

## Décision proposée

Utiliser MongoDB comme **persistance analytique de service** pour les agrégats, pas comme copie de toutes les lignes brutes. Collections proposées :

- `pipeline_runs`
- `zones`
- `demand_hourly_zone`
- `performance_hourly_zone`
- `od_flows`
- `forecast_hourly_zone`

> Correction de cohérence : le brouillon initial utilisait `performance_hourly_zone` dans le texte et `performance_period_zone` dans le diagramme/ADR. Le nom canonique proposé est **`performance_hourly_zone`** (grain horaire, aligné sur la demande). Une agrégation quotidienne/mensuelle pourra être ajoutée plus tard sous un autre nom si nécessaire, sans casser ce contrat.

Chaque document analytique porte `run_id` et `dataset_version`. La publication est idempotente par upsert sur une clé logique. Les index candidats sont dans `docs/06-data-schemas-and-api.md` ; ils seront validés par `explain` sur les requêtes réelles (D-08).

## Justification

- Documents adaptés aux vues analytiques et aux filtres du dashboard.
- Publication versionnée et reproductible.
- Évite de stocker et d'indexer 167 M de lignes brutes dans MongoDB.
- Les sommes et comptages permettent de recalculer des moyennes sur des périodes plus longues ; la médiane exacte est traitée séparément (D-07).

## Conséquences

- Les agrégats doivent être exacts et réconciliés avec la source.
- La médiane multi-heures ne peut pas être dérivée de sommes ; elle est optionnelle/différée ou précalculée à un autre grain.
- Les index ajoutent du coût d'écriture mais sont nécessaires aux lectures.
- Le schéma documentaire doit rester stable pendant un `dataset_version`.

## Alternatives

- Stocker toutes les lignes brutes dans MongoDB : volume et coût inutiles pour le besoin.
- Base relationnelle pour les agrégats : possible mais le cours impose MongoDB et le modèle documentaire convient aux agrégats.

## Questions ouvertes

D-07 (grain performance/médiane/OD), D-08 (index et requêtes).
