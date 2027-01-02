"""Modèle candidat expérimental `adaptive_blend_candidate` (non retenu, Mission 015).

Améliore la robustesse temporelle de `seasonal_blend_v1` sans fuite :

- le profil saisonnier hiérarchique est ajusté sur une fenêtre expansive
  `[première heure observée, origine]` par `fit_seasonal_profile` ;
- les poids `(w_profile, w_lag24, w_lag168)` sont choisis parmi une grille
  convexe de pas `0.1` en minimisant la MAE sur les **28 jours glissants
  strictement antérieurs ou égaux à l'origine** (aucune observation future) ;
- la prédiction est la combinaison convexe `w_p·profil + w_24·lag t-24 +
  w_168·lag t-168`, bornée à zéro ; si un lag est absent (`NaN`), les poids
  sont renormalisés sur les composantes disponibles, avec repli sur le profil
  si aucune composante lag n'est disponible ;
- la politique des heures/cellules absentes reste `NaN` (jamais zéro) : une
  cible non observée reste exclue du masque commun d'évaluation.

La fenêtre de 28 jours et le pas de grille de 0.1 sont des paramètres
pré-spécifiés ; la fenêtre de 28 jours a été comparée sur la validation
(14/28/42/56/84 jours) sans utiliser décembre pour la choisir.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from src.forecasting.evaluation import (
    FittedForecastModel,
    lagged_values,
)
from src.forecasting.series import DemandSeries

ADAPTIVE_MODEL_VERSION = "adaptive_blend_candidate"
ADAPTIVE_MODEL_TYPE = "adaptive_convex_profile_lag_blend"
ADAPTIVE_MODEL_TYPE_LABEL = (
    "profil saisonnier hiérarchique + lags t-24 h et t-168 h à poids "
    "convexes adaptatifs (28 jours glissants)"
)


@dataclass(frozen=True)
class AdaptiveBlendParams:
    window_days: int = 28
    grid_step: float = 0.1
    fallback_weights: tuple[float, float, float] = (0.7, 0.0, 0.3)

    def to_dict(self) -> dict[str, Any]:
        return {
            "window_days": self.window_days,
            "grid_step": self.grid_step,
            "fallback_weights_profile_lag24_lag168": list(self.fallback_weights),
            "selection_metric": "trailing_window_mae_common_mask",
            "weight_constraint": "non_negative_sum_to_one",
        }


def convex_weight_grid(step: float = 0.1) -> list[tuple[float, float, float]]:
    """Grille déterministe de poids convexes (profil, lag24, lag168)."""
    if not (0.0 < step <= 0.5):
        raise ValueError("grid_step doit être dans (0, 0.5]")
    n_steps = int(round(1.0 / step))
    if abs(n_steps * step - 1.0) > 1e-9:
        raise ValueError("grid_step doit diviser 1 exactement")
    grid: list[tuple[float, float, float]] = []
    for i in range(n_steps + 1):
        for j in range(n_steps + 1 - i):
            k = n_steps - i - j
            grid.append(
                (
                    round(i * step, 6),
                    round(j * step, 6),
                    round(k * step, 6),
                )
            )
    return grid


def _profile_matrix(
    model: FittedForecastModel,
    hours: list,
    indices: np.ndarray,
) -> np.ndarray:
    indices = np.asarray(indices, dtype=np.int32)
    profile = np.empty((len(model.zones), len(indices)), dtype=np.float64)
    for column, index in enumerate(indices):
        hour = hours[int(index)]
        profile[:, column] = model.profile[:, hour.hour, hour.weekday()]
    return profile


def combine_convex(
    profile: np.ndarray,
    lag24: np.ndarray,
    lag168: np.ndarray,
    weights: tuple[float, float, float],
) -> np.ndarray:
    """Combinaison convexe avec renormalisation sur composantes disponibles."""
    assert len(weights) == 3
    available = np.stack(
        [np.ones_like(profile, dtype=bool), np.isfinite(lag24), np.isfinite(lag168)]
    )
    safe_l24 = np.where(np.isfinite(lag24), lag24, 0.0)
    safe_l168 = np.where(np.isfinite(lag168), lag168, 0.0)
    values = np.stack([profile, safe_l24, safe_l168])
    weight_vector = np.array(weights, dtype=np.float64).reshape(3, 1, 1)
    effective = np.where(available, weight_vector, 0.0)
    weight_sum = effective.sum(axis=0)
    fallback = weight_sum <= 0.0
    if np.any(fallback):
        # Profil toujours disponible : poids unitaire en repli.
        effective[0, fallback] = 1.0
        weight_sum = np.where(fallback, 1.0, weight_sum)
    blended = (effective * values).sum(axis=0) / weight_sum
    return np.clip(blended, 0.0, None)


@dataclass(frozen=True)
class AdaptiveWeightSelection:
    weights: tuple[float, float, float]
    trailing_mae: float
    trailing_cells: int
    trailing_start_index: int
    trailing_end_index: int
    used_fallback: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "weights_profile_lag24_lag168": list(self.weights),
            "trailing_mae": round(float(self.trailing_mae), 6),
            "trailing_cells": int(self.trailing_cells),
            "trailing_start_index": int(self.trailing_start_index),
            "trailing_end_index": int(self.trailing_end_index),
            "used_fallback": bool(self.used_fallback),
        }


def select_adaptive_weights(
    series: DemandSeries,
    model: FittedForecastModel,
    origin_index: int,
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
    params: AdaptiveBlendParams = AdaptiveBlendParams(),
) -> AdaptiveWeightSelection:
    """Sélectionne les poids sur la fenêtre glissante strictement ≤ origine."""
    origin_index = int(origin_index)
    window_hours = int(params.window_days) * 24
    if window_hours <= 0:
        raise ValueError("window_days doit être strictement positif")
    if origin_index < 0 or origin_index >= len(series.hours):
        raise ValueError("origin_index hors grille")
    if model.fit_end_index > origin_index:
        raise ValueError("le modèle ne doit pas inclure d'observation postérieure à l'origine")
    start = max(int(model.fit_start_index), origin_index - window_hours + 1)
    trailing = np.arange(start, origin_index + 1, dtype=np.int32)
    if trailing.size == 0:
        return AdaptiveWeightSelection(
            weights=params.fallback_weights,
            trailing_mae=0.0,
            trailing_cells=0,
            trailing_start_index=start,
            trailing_end_index=origin_index,
            used_fallback=True,
        )
    y = series.values[:, trailing]
    lag24 = lagged_values(series.values, lag24_source)[:, trailing]
    lag168 = lagged_values(series.values, lag168_source)[:, trailing]
    profile = _profile_matrix(model, series.hours, trailing)
    common = np.isfinite(y) & np.isfinite(lag24) & np.isfinite(lag168)
    cells = int(common.sum())
    if cells == 0:
        return AdaptiveWeightSelection(
            weights=params.fallback_weights,
            trailing_mae=0.0,
            trailing_cells=0,
            trailing_start_index=start,
            trailing_end_index=origin_index,
            used_fallback=True,
        )
    y_flat = y[common]
    p_flat = profile[common]
    l24_flat = lag24[common]
    l168_flat = lag168[common]
    best_mae = float("inf")
    best_weights = params.fallback_weights
    for weights in convex_weight_grid(params.grid_step):
        prediction = np.clip(
            weights[0] * p_flat + weights[1] * l24_flat + weights[2] * l168_flat,
            0.0,
            None,
        )
        mae = float(np.mean(np.abs(y_flat - prediction)))
        if mae < best_mae - 1e-12:
            best_mae = mae
            best_weights = weights
    return AdaptiveWeightSelection(
        weights=best_weights,
        trailing_mae=best_mae,
        trailing_cells=cells,
        trailing_start_index=start,
        trailing_end_index=origin_index,
        used_fallback=False,
    )


def predict_adaptive_blend(
    series: DemandSeries,
    model: FittedForecastModel,
    origin_index: int,
    target_indices: np.ndarray,
    lag24_source: np.ndarray,
    lag168_source: np.ndarray,
    params: AdaptiveBlendParams = AdaptiveBlendParams(),
) -> dict[str, Any]:
    """Prédit les cibles strictement postérieures à l'origine (sans fuite)."""
    target_indices = np.asarray(target_indices, dtype=np.int32)
    if np.any(target_indices <= origin_index):
        raise ValueError("une cible doit être strictement postérieure à l'origine")
    for source in (lag24_source, lag168_source):
        sources = source[target_indices]
        valid = sources[sources >= 0]
        if np.any(valid > origin_index):
            raise ValueError("une source de lag est postérieure à l'origine (fuite)")
    selection = select_adaptive_weights(
        series, model, origin_index, lag24_source, lag168_source, params
    )
    profile = _profile_matrix(model, series.hours, target_indices)
    lag24 = lagged_values(series.values, lag24_source)[:, target_indices]
    lag168 = lagged_values(series.values, lag168_source)[:, target_indices]
    prediction = combine_convex(profile, lag24, lag168, selection.weights)
    return {
        "selection": selection,
        "profile": profile,
        "lag24": lag24,
        "lag168": lag168,
        "prediction": prediction,
    }
