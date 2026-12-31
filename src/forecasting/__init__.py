"""Prévision horaire des pickups par zone (D-11, Mission 014).

Modules :
- `series` : chargement de `demand_hourly_zone` en grille zones × heures murales
  (heures absentes = NaN, jamais zéro ; DST géré en heure locale) et inspection.
- `evaluation` : split chronologique strict, lags, baselines naïves t-24 h /
  t-168 h, modèle candidat profil saisonnier + lag hebdomadaire, métriques.
- `publish` : construction des documents `forecast_hourly_zone`, publication
  MongoDB idempotente/versionnée avec contrôles d'intégrité et index.
- `run_forecast` : orchestration CLI (audit, évaluation, publication, preuves).
"""
