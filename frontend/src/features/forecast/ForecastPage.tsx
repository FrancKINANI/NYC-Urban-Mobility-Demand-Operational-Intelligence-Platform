import { useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ChartCard } from "../../components/ChartCard";
import { KpiCard } from "../../components/KpiCard";
import { Notice } from "../../components/Notice";
import { ProvenanceBar } from "../../components/ProvenanceBar";
import { EmptyState, ErrorState, LoadingState } from "../../components/StatePanel";
import { useDemand, useForecast, useZones } from "../../hooks/useApiQueries";
import { describeApiError } from "../../services/api";
import type { DemandHourlyRow } from "../../types/api";
import { CHART_AXIS, CHART_GRID } from "../../utils/chart";
import { DATASET_MAX_DATE, DATASET_MIN_DATE } from "../../utils/dates";
import {
  FORECAST_HISTORICAL_WARNING,
  buildForecastSeries,
  forecastMetadata,
  forecastSummary,
} from "../../utils/forecast";
import {
  formatDateTime,
  formatDecimal,
  formatIsoDate,
  formatNumber,
} from "../../utils/format";
import { buildZoneLookup, zoneLabel } from "../../utils/series";

const DEFAULT_TARGET_DATE = "2025-11-01";

function formatLocalTimestamp(value: string): string {
  return value.replace("T", " ").slice(0, 16);
}

export function ForecastPage() {
  const zonesQuery = useZones();
  const zones = useMemo(() => zonesQuery.data?.data ?? [], [zonesQuery.data]);
  const zoneLookup = useMemo(() => buildZoneLookup(zones), [zones]);
  const [zoneId, setZoneId] = useState("");
  const [targetDate, setTargetDate] = useState(DEFAULT_TARGET_DATE);

  const defaultZoneId = useMemo(() => {
    if (zones.length === 0) {
      return "";
    }
    const preferred =
      zones.find((zone) => zone.location_id === 161) ?? zones[0];
    return String(preferred.location_id);
  }, [zones]);
  const selectedZoneId = zoneId || defaultZoneId;
  const hasSelection = Boolean(selectedZoneId) && Boolean(targetDate);

  const forecastParams = useMemo(
    () => ({
      from: targetDate,
      to: targetDate,
      ...(selectedZoneId ? { zone_id: Number(selectedZoneId) } : {}),
    }),
    [targetDate, selectedZoneId],
  );
  const forecastQuery = useForecast(forecastParams, hasSelection);

  const demandParams = useMemo(
    () => ({
      from: targetDate,
      to: targetDate,
      granularity: "hour" as const,
      ...(selectedZoneId ? { zone_id: Number(selectedZoneId) } : {}),
    }),
    [targetDate, selectedZoneId],
  );
  const observedQuery = useDemand(demandParams, hasSelection);

  const rows = useMemo(() => forecastQuery.data?.data ?? [], [forecastQuery.data]);
  const meta = forecastQuery.data?.meta;
  const observedRows = useMemo(
    () =>
      (observedQuery.data?.data ?? []).filter(
        (row): row is DemandHourlyRow => "hour_start" in row,
      ),
    [observedQuery.data],
  );
  const points = useMemo(
    () => buildForecastSeries(rows, observedRows),
    [rows, observedRows],
  );
  const summary = useMemo(() => forecastSummary(points), [points]);
  const metadata = useMemo(() => forecastMetadata(rows), [rows]);
  const selectedZoneLabel = selectedZoneId
    ? zoneLabel(Number(selectedZoneId), zoneLookup)
    : "—";

  return (
    <div className="page">
      <Notice tone="warning" title="Prévisions historiques 2025">
        {FORECAST_HISTORICAL_WARNING}
      </Notice>

      <div className="filter-bar">
        <div className="filter-bar__group">
          <label className="field">
            <span>Zone de prévision</span>
            <select
              value={selectedZoneId}
              onChange={(event) => setZoneId(event.target.value)}
              aria-label="Sélectionner la zone de prévision"
              disabled={zones.length === 0}
            >
              {zones.length === 0 ? (
                <option value="">Chargement des zones…</option>
              ) : null}
              {zones.map((zone) => (
                <option key={zone.location_id} value={zone.location_id}>
                  {zone.location_id} — {zone.zone} ({zone.borough})
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Journée cible (24 h)</span>
            <input
              type="date"
              value={targetDate}
              min={DATASET_MIN_DATE}
              max={DATASET_MAX_DATE}
              onChange={(event) => setTargetDate(event.target.value)}
              aria-label="Journée cible de la prévision"
            />
          </label>
        </div>
        <p className="filter-bar__note">
          La prévision porte sur une journée cible de 24 heures (horizon 1 à
          24 h) ; le filtre de période globale n'est pas appliqué à cette vue.
        </p>
      </div>

      {zonesQuery.isError ? (
        <ErrorState
          message={describeApiError(zonesQuery.error)}
          onRetry={() => void zonesQuery.refetch()}
        />
      ) : null}

      {zonesQuery.isLoading || forecastQuery.isLoading ? (
        <LoadingState label="Chargement de la prévision horaire…" />
      ) : null}

      {forecastQuery.isError ? (
        <ErrorState
          message={describeApiError(forecastQuery.error)}
          onRetry={() => void forecastQuery.refetch()}
        />
      ) : null}

      {meta && !forecastQuery.isLoading && !forecastQuery.isError ? (
        <>
          <ProvenanceBar meta={meta} />

          {metadata ? (
            <section className="provenance" aria-label="Provenance du modèle de prévision">
              <div className="provenance__items">
                <div className="provenance__item">
                  <span className="provenance__label">Modèle</span>
                  <span className="provenance__value provenance__value--mono">
                    {metadata.modelVersion}
                  </span>
                </div>
                <div className="provenance__item">
                  <span className="provenance__label">Type de modèle</span>
                  <span className="provenance__value">{metadata.modelType}</span>
                </div>
                <div className="provenance__item">
                  <span className="provenance__label">Origine de prévision</span>
                  <span className="provenance__value provenance__value--mono">
                    {formatLocalTimestamp(metadata.forecastOrigin)}
                  </span>
                </div>
                <div className="provenance__item">
                  <span className="provenance__label">Prévision générée</span>
                  <span className="provenance__value">
                    {formatDateTime(metadata.forecastTimestamp)}
                  </span>
                </div>
                <div className="provenance__item">
                  <span className="provenance__label">Horizon</span>
                  <span className="provenance__value">
                    1 → {metadata.horizonHours} h
                  </span>
                </div>
              </div>
            </section>
          ) : null}

          {rows.length === 0 ? (
            <EmptyState
              title="Aucune prévision publiée pour cette journée"
              message={`La journée cible ${formatIsoDate(targetDate)} ne contient aucune prévision pour la zone ${selectedZoneLabel}. Les prévisions publiées couvrent une fenêtre historique 2025 hors échantillon (par exemple le 2025-11-01) ; ajustez la journée cible ou la zone.`}
            />
          ) : (
            <>
              <Notice tone="info" title="Prévision horaire et comparaison historique">
                Série de 24 heures pour la zone {selectedZoneLabel} (journée cible{" "}
                {formatIsoDate(targetDate)}, origine{" "}
                {metadata ? formatLocalTimestamp(metadata.forecastOrigin) : "—"}).
                La comparaison porte sur la demande observée de la même journée
                en 2025 ; une heure sans observation est laissée vide et n'est
                jamais assimilée à zéro.
              </Notice>

              <section className="kpi-grid" aria-label="Indicateurs de prévision">
                <KpiCard
                  label="Pickups prédits (24 h)"
                  value={formatNumber(Math.round(summary.predictedTotal))}
                  unit="pickups"
                  hint="Somme des prédictions horaires publiées pour la journée cible."
                  tone="accent"
                />
                <KpiCard
                  label="Pic horaire prédit"
                  value={formatDecimal(summary.peakPredicted, 1)}
                  unit="pickups"
                  hint="Valeur prédite maximale parmi les heures publiées."
                />
                <KpiCard
                  label="Heures de prévision"
                  value={formatNumber(points.length)}
                  unit="heures"
                  hint={`Horizon maximum ${metadata?.horizonHours ?? "—"} h.`}
                />
                <KpiCard
                  label="MAE rétrospective"
                  value={formatDecimal(summary.mae, 2)}
                  unit="pickups/heure"
                  hint={`Calculée sur ${formatNumber(summary.observedHours)} heure(s) observée(s) ; ${formatNumber(summary.missingObservedHours)} heure(s) sans observation exclue(s).`}
                />
              </section>

              <ChartCard
                title="Prévision horaire sur 24 h"
                subtitle={`Zone ${selectedZoneLabel} · journée cible ${formatIsoDate(targetDate)} · modèle ${metadata?.modelVersion ?? "—"}`}
              >
                <div className="chart-frame">
                  <ResponsiveContainer width="100%" height={320}>
                    <LineChart data={points}>
                      <CartesianGrid stroke={CHART_GRID} strokeDasharray="3 3" vertical={false} />
                      <XAxis
                        dataKey="hourLabel"
                        tick={{ fill: CHART_AXIS, fontSize: 12 }}
                        minTickGap={16}
                        tickLine={false}
                      />
                      <YAxis
                        tick={{ fill: CHART_AXIS, fontSize: 12 }}
                        tickLine={false}
                        axisLine={false}
                        width={64}
                      />
                      <Tooltip
                        formatter={(value, name) => [
                          value === null || value === undefined
                            ? "Aucune observation"
                            : formatDecimal(Number(value), 1),
                          name === "predicted" ? "Pickups prédits" : "Demande observée",
                        ]}
                        labelFormatter={(label) => `Heure ${String(label)}`}
                      />
                      <Legend
                        formatter={(value) =>
                          value === "predicted" ? "Pickups prédits" : "Demande observée"
                        }
                      />
                      <Line
                        type="monotone"
                        dataKey="predicted"
                        stroke="#2563eb"
                        strokeWidth={2}
                        dot={{ r: 2 }}
                        activeDot={{ r: 4 }}
                      />
                      <Line
                        type="monotone"
                        dataKey="observed"
                        stroke="#0f766e"
                        strokeWidth={2}
                        strokeDasharray="5 4"
                        dot={{ r: 2 }}
                        connectNulls={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              {observedQuery.isLoading ? (
                <Notice tone="info" title="Comparaison historique">
                  Chargement de la demande observée pour la journée cible…
                </Notice>
              ) : null}
              {observedQuery.isError ? (
                <Notice tone="warning" title="Comparaison historique indisponible">
                  {describeApiError(observedQuery.error)} La prévision reste
                  affichée sans comparaison observée.
                </Notice>
              ) : null}
              {!observedQuery.isLoading &&
              !observedQuery.isError &&
              observedRows.length === 0 ? (
                <Notice tone="info" title="Comparaison historique">
                  Aucune demande observée n'est retournée pour cette journée et
                  cette zone : la comparaison reste vide, les heures absentes ne
                  sont jamais assimilées à zéro.
                </Notice>
              ) : null}

              <ChartCard
                title="Détail horaire — prévision et comparaison observée"
                subtitle={`${formatNumber(points.length)} heure(s) · zone ${selectedZoneLabel} · journée cible ${formatIsoDate(targetDate)}`}
              >
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th scope="col">Heure cible</th>
                        <th scope="col" className="data-table__numeric">
                          Horizon
                        </th>
                        <th scope="col" className="data-table__numeric">
                          Pickups prédits
                        </th>
                        <th scope="col" className="data-table__numeric">
                          Demande observée (même journée)
                        </th>
                        <th scope="col" className="data-table__numeric">
                          Écart (prédit − observé)
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {points.map((point) => (
                        <tr key={point.targetHour}>
                          <td>{point.hourLabel}</td>
                          <td className="data-table__numeric">
                            +{point.horizonHour} h
                          </td>
                          <td className="data-table__numeric">
                            {formatDecimal(point.predicted, 1)}
                          </td>
                          <td className="data-table__numeric">
                            {point.observed === null
                              ? "Aucune observation"
                              : formatNumber(point.observed)}
                          </td>
                          <td className="data-table__numeric">
                            {point.error === null
                              ? "—"
                              : formatDecimal(point.error, 1)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="comparison__rule">
                  Prévision publiée le{" "}
                  {metadata ? formatDateTime(metadata.forecastTimestamp) : "—"} ·
                  origine {metadata ? formatLocalTimestamp(metadata.forecastOrigin) : "—"} ·
                  dataset {meta.dataset_version ?? "—"} · run {meta.run_id ?? "—"}.
                </p>
              </ChartCard>
            </>
          )}
        </>
      ) : null}
    </div>
  );
}
