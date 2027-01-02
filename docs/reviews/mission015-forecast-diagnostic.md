# Mission 015 — Lot A (R-021) — Diagnostic de la dégradation de `seasonal_blend_v1` en décembre 2025

**Date :** 2027-01-02
**Périmètre :** diagnostic prévision uniquement — **aucun modèle n'est sélectionné ni modifié dans ce document** ; la décision est consignée dans `docs/reviews/mission015-forecast-model-selection.md`.
**Source des chiffres :** `reports/evidence/mission015/forecast-segment-analysis.json` (généré par `scripts/analyze_forecast_mission015.py`, lecture seule de `demand_hourly_zone`, aucune écriture MongoDB).
**Référence de reproduction :** `reports/evidence/mission014-2/december-reproduction.json` (Mission 014.2, reproduction exacte de décembre).

## 1. Protocole exact

- Dataset : `yellow_2025_v001`, run `run_20261229T1842Z_m009_c`, 262 zones, grille murale `America/New_York` du 2025-01-01 00:00 au 2025-12-31 23:00 (8 759 heures).
- Modèle diagnostiqué : `seasonal_blend_v1` figé, entraîné sur TRAIN (2025-01-01 → 2025-08-31, 944 289 cellules observées), paramètres figés de Mission 014 : `alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`, `lag_hours=168`. Prédiction : `0.7 × profil + 0.3 × lag t-168 h`.
- Test de décembre complet : 744 heures, 194 928 cellules, 125 857 cellules cibles observées, **masque commun n = 97 160** (cible observée ET lags t-24 h et t-168 h observés) ; 236 zones ont au moins une cellule dans ce masque.
- Politique d'absence : cellule absente = `NaN`, jamais zéro ; les cellules hors masque commun sont exclues de toutes les métriques comparées.
- Convention de biais : `Mean Error = moyenne(prédiction − observé)` ; **une valeur négative signifie une sous-prédiction**, positive une sur-prédiction.
- Le diagnostic porte sur des prédictions journalières rétrospectives : le modèle reste figé sur TRAIN (scénario Mission 014), aucune information postérieure à l'origine n'entre dans les composantes.

## 2. Métriques globales — décembre 2025 complet (n = 97 160)

| Modèle | MAE | RMSE | Mean Error (pred − obs) | Δ MAE vs naïve t-24 |
|---|---:|---:|---:|---:|
| Baseline naïve t-24 h | **12,185056** | 30,173132 | −0,035179 | 0 |
| Baseline saisonnière t-168 h | 14,649928 | 36,540783 | +1,660611 | +2,464872 |
| Profil seul (alphas 1,0/1,0) | 13,078884 | 31,595850 | −2,966274 | +0,893828 |
| **`seasonal_blend_v1` (actuel)** | **12,498587** | **30,286072** | **−1,578208** | **+0,313531 (+2,573 %)** |
| Candidat `seasonal_blend_v2` (2 lags fixes) | 11,752431 | 28,249131 | −1,285099 | −0,432625 (−3,550 %) |
| Candidat `blend_daily_lag` (profil+lag24) | 11,078141 | 26,063712 | −2,086945 | −1,106915 (−9,084 %) |
| Candidat adaptatif `adaptive_blend_candidate` | 10,444163 | 24,310084 | −1,765710 | −1,740893 (−14,287 %) |

**Constat central :** `seasonal_blend_v1` sous-prédit globalement décembre (−1,578 pickup/h/zone en moyenne), alors que la naïve t-24 est quasi non biaisée (−0,035). La dégradation n'est donc pas un problème de calibration unique : elle est **structurelle et segmentée**.

## 3. Où se concentre la dégradation ?

### 3.1 Type de jour (semaine / week-end)

| Segment | n | v1 MAE | Naïve t-24 | Δ v1 − naïve | Biais v1 |
|---|---:|---:|---:|---:|---:|
| Semaine | 72 309 | 12,424645 | 11,508111 | **+0,9165** | −1,672 |
| Week-end | 24 851 | 12,713739 | 14,154762 | −1,4410 | −1,304 |

La dégradation vs naïve est **entièrement portée par la semaine** ; le week-end reste un point fort relatif de v1.

### 3.2 Heure de la journée

- Plage critique **15 h–22 h** (n = 32 409) : v1 MAE **18,143518** vs naïve 15,488414 → **+2,6551** ; biais v1 −1,669.
- Heures 00–06 (n = 22 711) : v1 **7,915323** vs naïve 10,853595 → **−2,9383** (nettement meilleur).
- Détail des heures défavorables (toutes supérieures à la naïve) :

| Heure | n | v1 MAE | Naïve t-24 | Δ | Biais v1 |
|---:|---:|---:|---:|---:|---:|
| 15 | 4 577 | 12,054 | 11,004 | +1,050 | −3,256 |
| 16 | 4 473 | 13,379 | 11,262 | +2,118 | −2,964 |
| 17 | 4 399 | 16,992 | 13,425 | +3,567 | −0,761 |
| 18 | 4 154 | 20,001 | 15,584 | **+4,417** | +0,381 |
| 19 | 3 852 | 19,468 | 16,817 | +2,650 | −1,524 |
| 20 | 3 608 | 20,829 | 17,671 | +3,159 | −1,906 |
| 21 | 3 559 | 23,282 | 20,010 | +3,272 | −1,629 |
| 22 | 3 787 | 21,695 | 20,513 | +1,182 | −1,486 |

L'erreur v1 culmine en soirée (18 h–21 h), là où la demande est forte et où le niveau journalier varie le plus.

### 3.3 Niveau de demande (pickups observés par heure×zone)

| Bucket | n | v1 MAE | Naïve t-24 | Δ v1 − naïve | Biais v1 |
|---|---:|---:|---:|---:|---:|
| 1–5 | 39 539 | 1,671 | 2,177 | −0,508 | — |
| 6–20 | 25 103 | 4,687 | 5,925 | −1,382 | — |
| 21–50 | 10 613 | 14,243 | 14,488 | −0,943 | — |
| 51–100 | 7 796 | 26,377 | 23,597 | **+1,280** | — |
| 101+ | 14 109 | 47,762 | 43,330 | **+1,431** | — |

La dégradation se concentre sur les **demandes élevées (51–100 et 101+)** : les faibles demandes restent bien servies par le profil.

### 3.4 Type de zone (volume total sur décembre)

| Palier | n | v1 MAE | Naïve t-24 | Δ v1 − naïve |
|---|---:|---:|---:|---:|
| Faible (< 1 000) | 8 373 | 0,993 | 1,155 | −0,174 |
| Moyen (1 000–9 999) | 45 578 | 2,589 | 3,079 | −0,554 |
| Élevé (≥ 10 000) | 43 209 | 25,181 | 23,928 | **+0,355** |

Les zones à fort volume concentrent la dégradation, ce qui est cohérent avec les buckets de demande.

### 3.5 Concentration géographique

- 236 zones évaluables dans le masque commun : **179 zones où v1 bat la naïve**, **57 zones où v1 est pire**.
- Les **10 zones les plus contributrices concentrent 32,96 %** de l'erreur absolue totale de v1 (contre 30,99 % pour la naïve) : l'erreur est très concentrée sur quelques zones à fort volume (top 10 pires vs naïve : zones 236, 237, 234, 238, 161, 141, 107, 231, 262, 68 ; écarts v1−naïve de +4,15 à +20,91 MAE).
- Exemple : zone 236, v1 MAE 72,275 vs naïve 51,367 (+20,908) ; zone 237, 78,433 vs 58,514 (+19,919).

## 4. Pourquoi la dégradation ? (hypothèses testées)

1. **Sensibilité au lag t-168 h** : en décembre, la baseline t-168 seule est très mauvaise (14,650) et v1 lui donne un poids de 30 %. La sensibilité sur profil + lag168 montre un optimum local vers w=0,3 (12,499) mais une dégradation nette dès que le poids augmente (w=0,5 : 12,605 ; w=1 : 14,650) ; à l'inverse, remplacer le lag168 par du lag24 (profil + lag24) améliore fortement en décembre (w=0,3 : 11,078 ; w=0,6 : 10,525). **Le lag hebdomadaire est le mauvais signal pour le régime de décembre** (décalage de niveau entre semaine et week-end, périodes de fêtes, variabilité journalière).
2. **Le profil, entraîné janvier–août, sous-estime le niveau d'automne/hiver** : profil seul MAE 13,079 avec biais −2,966 ; les zones à fort volume sont les plus touchées (25,181 vs naïve 23,928). Le modèle ne dispose que d'une seule année et le split TRAIN s'arrête en août, ce qui fige un niveau saisonnier chaud.
3. **Changement de régime** : la naïve t-24 s'adapte instantanément au niveau du jour précédent et devient globalement non biaisée (−0,035), tandis que le blend figé reste en retard de niveau (biais −1,578) ; le week-end, moins affecté par la baisse de demande en semaine, reste favorable à v1.
4. **Concentration** : l'erreur se concentre sur les heures de pointe et les zones à volume élevé, ce qui amplifie l'effet des erreurs de niveau.

## 5. Sensibilité aux pics d'erreur et robustesse

- Les métriques absolues (MAE) et quadratiques (RMSE) donnent le même classement des candidats sur décembre ; l'écart v1 vs naïve est +0,3135 en MAE et +0,1129 en RMSE, alors que les candidats intégrant le lag t-24 réduisent le RMSE de 2,0 à 6,0 points (28,249 pour `seasonal_blend_v2`, 26,064 pour `blend_daily_lag`, 24,310 pour l'adaptatif), signe que les pics d'erreur v1 sont eux aussi réduits.
- L'estimation adaptative des poids sur 28 jours glissants (candidat `adaptive_blend_candidate`, 31 sélections journalières en décembre, aucune utilisation du repli) choisit majoritairement des poids donnant une place importante au lag24 (ex. (0,4, 0,4, 0,2) 10 jours ; (0,6, 0,2, 0,2) 5 jours ; (0,7, 0,2, 0,1) 4 jours) — signal cohérent avec le diagnostic : **le lag t-24 porte l'information de régime que le lag t-168 ne porte pas**.
- Le candidat adaptatif obtient les meilleures métriques décembre (10,444), mais **il dégrade la validation indépendante** (8,090 vs 7,926 pour v1) : il ne peut pas être retenu sur la base de décembre seul (cf. `mission015-forecast-model-selection.md`).

## 6. Limites du diagnostic

- Le masque commun impose l'observation des lags t-24 et t-168 : les cellules sans historique (ou après DST) sont exclues ; les conclusions portent sur les 97 160 cellules comparables, pas sur 100 % de décembre (125 857 cellules cibles observées).
- Une seule année de données 2025 est disponible ; aucune généralisation 2026 n'est revendiquée.
- L'analyse est rétrospective et hors production : aucune écriture MongoDB, aucun changement de modèle dans ce lot de diagnostic.
- Les causes de la baisse de régime de décembre (météo, fêtes, événements) ne sont pas isolées faute de variables exogènes ; elles sont décrites par leurs effets mesurables.

## 7. Conclusion du diagnostic

La dégradation de `seasonal_blend_v1` en décembre est **réelle, reproductible et expliquée** : combinaison d'un profil figé sur janvier–août qui sous-estime le niveau d'hiver, et d'un poids trop important donné au lag t-168 h, inadapté au régime de décembre. Elle se concentre sur la semaine, les heures 15–22, les demandes 51+ et quelques zones à fort volume, tandis que le week-end et les heures creuses restent favorables au modèle. Les leviers identifiés (intégrer le lag t-24, rééquilibrer les poids vers le profil, éventuellement pondérer adaptativement) sont évalués sans fuite dans `docs/reviews/mission015-forecast-model-selection.md`.
