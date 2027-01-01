# Mission 014.2 — Lot B : réconciliation R-021 (validation de décembre)

**Date :** 2027-01-01  
**Base de départ :** `main` HEAD `993985a`  
**Preuves :** `reports/evidence/mission014-2/december-reproduction.json` ; script reproductible `scripts/reproduce_forecast_december.py` (lecture seule MongoDB, aucun modèle modifié, aucun hyperparamètre sélectionné).  
**Référence historique :** `reports/evidence/mission014/forecast-evaluation.json`.

---

## 1. Incohérence initiale

- **Mission 014** : sur le split TEST 2025-11-01 → 2025-12-31 restreint au **mois de décembre**, le masque commun donnait `seasonal_blend_v1` MAE **12,499** contre baseline naïve t-24 h **12,185** (le blend perdait).
- **Mission 014.1** : le rapport rolling-origin affichait décembre blend MAE **10,757** contre A 13,262/B 12,246 et classait **R-021 `CLOSED`** en concluant « le blend n'est plus battu par A sur les fenêtres de décembre ».
- **Constat d'audit** : les fenêtres rolling-origin de décembre sont au nombre de **2** et ne couvrent que **2025-12-03 et 2025-12-13** (origines 2025-12-02 et 2025-12-12), pas le mois complet ; les deux chiffres ne portent donc pas sur le même intervalle ni sur le même masque.

---

## 2. B1 — Reconstitution exacte du test initial

Protocole retrouvé dans `src/forecasting/evaluation.py`, `src/forecasting/run_forecast.py`, `reports/evidence/mission014/forecast-evaluation.json` et rejoué par `scripts/reproduce_forecast_december.py` :

- Données : `demand_hourly_zone`, dataset `yellow_2025_v001`, run `run_20261229T1842Z_m009_c`, 262 zones, 8 759 heures (2025-01-01T00:00 → 2025-12-31T23:00), 1 430 167 documents chargés.
- Modèle figé : `seasonal_blend_v1` (`seasonal_profile_blend`), paramètres issus de la validation Mission 014 : `alpha_zone_hour=1.0`, `alpha_zone_hour_dow=1.0`, `weekly_lag_weight=0.3`, `lag_hours=168`. **Aucune nouvelle sélection d'hyperparamètres** ; le test final n'est pas utilisé pour choisir.
- Entraînement : 2025-01-01T00:00 → 2025-08-31T23:00 (944 289 cellules observées).
- Split TEST complet : 2025-11-01T00:00 → 2025-12-31T23:00, 1 464 heures (indices 7295..8758).
- Intervalle décembre : 2025-12-01T00:00 → 2025-12-31T23:00, **744 heures** (indices 8015..8758).
- Masque commun : cible observée **ET** lag t-24 h observé **ET** lag t-168 h observé.
- Politique heures/cellules absentes : `NaN` dans la série, jamais assimilée à zéro ; les cibles non observées sont exclues du masque commun.
- Métriques : MAE = `mean(|y_true - y_pred|)` ; RMSE = `sqrt(mean((y_true - y_pred)^2))` ; Mean Error = `mean(y_pred - y_true)` (positif = surestimation), arrondi 6 décimales.
- Contrôles anti-leakage : 9/9 passés (`leakage_checks.all_passed=true`) ; sources des lags strictement antérieures aux cibles.

---

## 3. B2 — Reproduction exacte des métriques

Surface d'évaluation décembre : 262 zones × 744 heures = **194 928 cellules** ; 125 857 observées (64,5659 %) ; **97 160 cellules dans le masque commun (49,8440 %)** — identique à la référence Mission 014.

| Modèle | n | MAE | RMSE | Mean Error |
|---|---:|---:|---:|---:|
| Baseline naïve t-24 h (A) | 97 160 | **12,185056** | 30,173132 | −0,035179 |
| Baseline saisonnière t-168 h (B) | 97 160 | 14,649928 | 36,540783 | +1,660611 |
| Profil seul (`profile_only`) | 97 160 | 13,078884 | 31,595850 | −2,966274 |
| **`seasonal_blend_v1`** | 97 160 | **12,498587** | 30,286072 | −1,578208 |

Contrôle de reproduction : pour les 4 modèles, `n`, `MAE` et `RMSE` recalculés sont **strictement égaux** aux valeurs de `reports/evidence/mission014/forecast-evaluation.json` (`reproduction_check.all_metrics_match_original = true`). Une réexécution du script vers `/tmp` a produit un JSON identique hors horodatage (`equal_ignoring_generated_at = true`).

Écarts du blend par rapport à la baseline naïve t-24 h :

| Indicateur | Écart absolu | Écart relatif |
|---|---:|---:|
| MAE | **+0,313531** (blend pire) | +2,573078 % |
| RMSE | +0,112940 | +0,374307 % |
| Mean Error | −1,543029 | — (blend sous-estime davantage) |

**Conclusion B2 :** la dégradation de décembre est **reproduite avec le protocole exact**. Les résultats rolling-origin « décembre 10,757 » de Mission 014.1 ne portaient que sur 2 jours (3 080 + 3 188 cellules, masques distincts) et ne peuvent pas remplacer la mesure du mois complet ; ils n'infirment pas le constat du split TEST.

---

## 4. B3 — Analyse par segment (décembre, masque commun n = 97 160)

### 4.1 Type de jour

| Segment | n | Blend MAE | Naïve t-24 MAE | Écart blend−naïve |
|---|---:|---:|---:|---:|
| Semaine | 72 309 | 12,424645 | 11,508111 | **+0,916534 (pire)** |
| Week-end | 24 851 | 12,713739 | 14,154762 | −1,441023 (meilleur) |

### 4.2 Heures (extraits ; les 24 heures sont dans le JSON)

Le blend bat la naïve t-24 sur les heures de nuit/très tôt (00 h–06 h, et 13 h, 23 h). Il est **battu** sur la journée et surtout la pointe du soir : 15 h (+1,05), 16 h (+2,12), 17 h (+3,57), 18 h (+4,42), 19 h (+2,65), 20 h (+3,16), 21 h (+3,27), 22 h (+1,18). La dégradation est donc concentrée sur les heures de forte activité, pas générale à toutes les heures.

### 4.3 Niveau de demande observée

| Seau (pickups) | n | Blend MAE | Naïve MAE | Écart | Profil seul |
|---|---:|---:|---:|---:|---:|
| 1–5 | 39 539 | 1,670602 | 2,177496 | −0,506894 | 1,589612 |
| 6–20 | 25 103 | 4,686560 | 5,924790 | −1,238230 | 4,723610 |
| 21–50 | 10 613 | 14,242597 | 14,488175 | −0,245578 | 14,473410 |
| 51–100 | 7 796 | 26,377252 | 23,597101 | **+2,780151** | 26,558558 |
| 101+ | 14 109 | 47,761596 | 43,330357 | **+4,431239** | 51,644986 |

Le blend est meilleur sur les faibles et moyennes demandes (bias Moyen Error sur 1–5 : +0,949 ; profil +0,818) mais **nettement battu sur les buckets 51–100 et 101+**, où il sous-estime fortement (Mean Error 101+ : −17,944 contre −8,185 pour la naïve).

### 4.4 Paliers de volume par zone (total observé décembre)

| Palier | Zones | n | Blend MAE | Naïve MAE | Écart |
|---|---:|---:|---:|---:|---:|
| Faible (< 1 000) | 108 | 8 373 | 0,993490 | 1,155261 | −0,161771 |
| Moyen (1 000–<10 000) | 95 | 45 578 | 2,589355 | 3,078525 | −0,489170 |
| Élevé (≥ 10 000) | 59 | 43 209 | 25,180556 | 23,928209 | **+1,252347** |

Sur 236 zones évaluées : blend meilleur que la naïve sur **179 zones**, moins bon sur **57 zones**, 0 égalité. Les plus grands écarts défavorables sont les zones 236 (+20,91 MAE), 237 (+19,92), 234 (+7,69), 238, etc. (liste complète et top 10 dans le JSON). La dégradation est **concentrée sur les zones à fort volume et les heures de pointe**, et sur les jours de semaine ; les zones à faible volume et les week-ends restent favorables au blend.

---

## 5. B4 — Conclusion de registre

Le problème est **confirmé** avec le protocole exact : au mois de décembre 2025 complet, sur le masque commun, `seasonal_blend_v1` (MAE 12,498587) est battu par la baseline naïve t-24 h (12,185056), de +0,3135 MAE (+2,57 %), malgré un meilleur RMSE que la baseline saisonnière et de bons résultats sur les faibles volumes/week-ends.

La clôture de **R-021** en Mission 014.1 reposait sur une comparaison inadaptée (2 jours rolling-origin seulement) ; elle est **annulée**.

| ID | Ancien statut | Nouveau statut | Justification | Preuve | Action restante / condition de fermeture |
|---|---|---|---|---|---|
| R-021 | `CLOSED` (014.1, fenêtres décembre incomplètes) | **OPEN** | Dégradation décembre confirmée sur le protocole exact (mois complet, masque commun n=97 160) : MAE 12,498587 vs 12,185056 pour la naïve t-24 h ; concentrée sur semaine, heures 15–22 et zones/demandes élevées | `reports/evidence/mission014-2/december-reproduction.json` ; `scripts/reproduce_forecast_december.py` | Amélioration future du modèle ou stratégie de repli explicite, sélectionnée **hors test** sur validation/rolling-origin, puis nouvelle évaluation sur le même protocole ; conserver `seasonal_blend_v1` inchangé d'ici là |

**Aucun changement de modèle ou d'hyperparamètre n'est effectué dans cette mission.** Les prévisions publiées et les données métier restent intactes.
