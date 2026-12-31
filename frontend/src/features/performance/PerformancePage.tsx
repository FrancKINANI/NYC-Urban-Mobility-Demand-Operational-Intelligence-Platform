import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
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
import { usePerformance, useZones } from "../../hooks/useApiQueries";
import { useGlobalPeriod } from "../../hooks/useGlobalPeriod";
import { describeApiError } from "../../services/api";
import type { Granularity } from "../../types/api";
import { previousPeriod } from "../../utils/dates";
import {
  UNAVAILABLE,
  formatBucketLabel,
  formatDecimal,
  formatNumber,
  formatPeriodLabel,
  formatSignedPercent,
} from "../../utils/format";
import {
  aggregatePerformance,
  buildPerformanceByZone,
  buildPerformanceSeries,
  buildZoneLookup,
  metricDelta,
  type PerformanceBucketPoint,
} from "../../utils/series";
import { CHART_AXIS, CHART_GRID } from "../../utils/chart";

type MetricKey = "duration" | "distance" | "speed";
type MetricField = "meanDurationMin" | "meanDistanceMi" | "meanSpeedMph";

const METRICS: Record<
  MetricKey,
  {
    label: string;
    shortLabel: string;
    unit: string;
    field: MetricField;
    color: string;
    decimals: number;
  }
> = {
  duration: {
    label: "Durée moyenne",
    shortLabel: "Durée",
    unit: "min",
    field: "meanDurationMin",
    color: "#0f766e",
    decimals: 2,
  },
  distance: {
    label: "Distance moyenne",
    shortLabel: "Distance",
    unit: "mi",
    field: "meanDistanceMi",
    color: "#2563eb",
    decimals: 2,
  },
  speed: {
    label: "Vitesse moyenne",
    shortLabel: "Vitesse",
    unit: "mph",
    field: "meanSpeedMph",
    color: "#d97706",
    decimals: 2,
  },
};

function metricValue(point: PerformanceBucketPoint, field: MetricField): number | null {
  return point[field];
}

export function PerformancePage() {
  const { period } = useGlobalPeriod();
  const [zoneId, setZoneId] = useState("");
  const [borough, setBorough] = useState("");
  const [granularity, setGranularity] = useState<Granularity>("day");
  const [metric, setMetric] = useState<MetricKey>("duration");
  const zonesQuery = useZones();
  const zones = useMemo(() => zonesQuery.data?.data ?? [], [zonesQuery.data]);

  const params = useMemo(
    () => ({
      ...period,
      granularity,
      ...(zoneId ? { zone_id: Number(zoneId) } : {}),
      ...(borough ? { borough } : {}),
    }),
    [period, granularity, zoneId, borough],
  );
  const previous = useMemo(() => previousPeriod(period), [period]);
  const previousParams = useMemo(
    () => ({
      ...previous,
      granularity,
      ...(zoneId ? { zone_id: Number(zoneId) } : {}),
      ...(borough ? { borough } : {}),
    }),
    [previous, granularity, zoneId, borough],
  );

  const currentQuery = usePerformance(params);
  const previousQuery = usePerformance(previousParams);

  const zoneLookup = useMemo(() => buildZoneLookup(zones), [zones]);
  const rows = useMemo(() => currentQuery.data?.data ?? [], [currentQuery.data]);
  const meta = currentQuery.data?.meta;
  const aggregate = useMemo(() => aggregatePerformance(rows), [rows]);
  const series = useMemo(
    () => buildPerformanceSeries(rows, granularity),
    [rows, granularity],
  );
  const byZone = useMemo(
    () => buildPerformanceByZone(rows, zoneLookup).slice(0, 10),
    [rows, zoneLookup],
  );

  const activeMetric = METRICS[metric];
  const chartData = useMemo(
    () =>
      series.map((point) => ({
        label: formatBucketLabel(point.bucket, granularity),
        value: metricValue(point, activeMetric.field),
      })),
    [series, granularity, activeMetric.field],
  );
  const zoneChartData = useMemo(
    () =>
      byZone.map((point) => ({
        zoneName: point.zoneName,
        value: point[activeMetric.field],
      })),
    [byZone, activeMetric.field],
  );

  const previousRows = useMemo(
    () => previousQuery.data?.data ?? [],
    [previousQuery.data],
  );
  const previousAggregate = useMemo(
    () => aggregatePerformance(previousRows),
    [previousRows],
  );
  const canCompare = previousAggregate.tripCount >= 20;

  const compareRows = useMemo(() => {
    const deltaFor = (currentValue: number | null, previousValue: number | null) =>
      canCompare ? metricDelta(currentValue, previousValue) : null;
    return [
      {
        label: "Trajets",
        current: formatNumber(aggregate.tripCount),
        previous: formatNumber(previousAggregate.tripCount),
        delta: formatSignedPercent(deltaFor(aggregate.tripCount, previousAggregate.tripCount)),
      },
      {
        label: "Durée moyenne",
        current: formatDecimal(aggregate.meanDurationMin, 2),
        previous: formatDecimal(previousAggregate.meanDurationMin, 2),
        delta: formatSignedPercent(
          deltaFor(aggregate.meanDurationMin, previousAggregate.meanDurationMin),
        ),
      },
      {
        label: "Distance moyenne",
        current: formatDecimal(aggregate.meanDistanceMi, 2),
        previous: formatDecimal(previousAggregate.meanDistanceMi, 2),
        delta: formatSignedPercent(
          deltaFor(aggregate.meanDistanceMi, previousAggregate.meanDistanceMi),
        ),
      },
      {
        label: "Vitesse moyenne",
        current: formatDecimal(aggregate.meanSpeedMph, 2),
        previous: formatDecimal(previousAggregate.meanSpeedMph, 2),
        delta: formatSignedPercent(
          deltaFor(aggregate.meanSpeedMph, previousAggregate.meanSpeedMph),
        ),
      },
    ];
  }, [aggregate, previousAggregate, canCompare]);

  return (
    <div className="page">
      <div className="filter-bar">
        <div className="filter-bar__group">
          <label className="field">
            <span>Zone de pickup</span>
            <select
              value={zoneId}
              onChange={(event) => setZoneId(event.target.value)}
              aria-label="Filtrer par zone de pickup"
            >
              <option value="">Toutes les zones</option>
              {zones.map((zone) => (
                <option key={zone.location_id} value={zone.location_id}>
                  {zone.location_id} — {zone.zone} ({zone.borough})
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Borough</span>
            <select
              value={borough}
              onChange={(event) => setBorough(event.target.value)}
              aria-label="Filtrer par borough"
            >
              <option value="">Tous les boroughs</option>
              {[...new Set(zones.map((zone) => zone.borough))]
                .sort((a, b) => a.localeCompare(b))
                .map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
            </select>
          </label>
          <label className="field">
            <span>Granularité</span>
            <select
              value={granularity}
              onChange={(event) => setGranularity(event.target.value as Granularity)}
              aria-label="Granularité"
            >
              <option value="day">Journalière</option>
              <option value="hour">Horaire</option>
            </select>
          </label>
        </div>
        <p className="filter-bar__note">
          Les moyennes sont recalculées depuis les sommes et comptages exposés
          par l'API, avec leurs dénominateurs propres.
        </p>
      </div>

      {currentQuery.isLoading ? (
        <LoadingState label="Chargement des performances…" />
      ) : null}

      {currentQuery.isError ? (
        <ErrorState
          message={describeApiError(currentQuery.error)}
          onRetry={() => void currentQuery.refetch()}
        />
      ) : null}

      {meta ? (
        <>
          <ProvenanceBar meta={meta} />

          <Notice tone="info" title="Lecture des métriques de performance">
            Durée et distance sont divisées par <strong>trip_count</strong> ;
            la vitesse est divisée par <strong>speed_valid_count</strong>. Une
            moyenne de moyennes n'est jamais utilisée. Une valeur{" "}
            <code>null</code> s'affiche « Indisponible », jamais comme zéro. La
            médiane de durée n'est pas calculée dans le MVP (D-07).
          </Notice>

          {rows.length === 0 ? (
            <EmptyState
              title="Aucune donnée de performance"
              message="La période et les filtres courants ne retournent aucun agrégat de performance."
            />
          ) : (
            <>
              <section className="kpi-grid" aria-label="Indicateurs de performance">
                <KpiCard
                  label="Durée moyenne"
                  value={formatDecimal(aggregate.meanDurationMin, 2)}
                  unit="min"
                  hint={`${formatNumber(aggregate.tripCount)} trajets (trip_count).`}
                  tone="accent"
                />
                <KpiCard
                  label="Distance moyenne"
                  value={formatDecimal(aggregate.meanDistanceMi, 2)}
                  unit="mi"
                  hint={`${formatNumber(aggregate.tripCount)} trajets (trip_count).`}
                />
                <KpiCard
                  label="Vitesse moyenne"
                  value={formatDecimal(aggregate.meanSpeedMph, 2)}
                  unit="mph"
                  hint={`${formatNumber(aggregate.speedValidCount)} trajets avec vitesse valide (speed_valid_count).`}
                />
                <KpiCard
                  label="Trajets"
                  value={formatNumber(aggregate.tripCount)}
                  unit="trajets"
                  hint="Somme des trip_count des lignes retournées."
                />
                <KpiCard
                  label="Vitesse valide"
                  value={formatNumber(aggregate.speedValidCount)}
                  unit="trajets"
                  hint="Dénominateur dédié de la vitesse moyenne."
                />
                <KpiCard
                  label="Trajets flaggés"
                  value={formatNumber(aggregate.flaggedCount)}
                  unit="trajets"
                  hint="Anomalies conservées et signalées (D-05)."
                />
              </section>

              <ChartCard
                title={`Évolution — ${activeMetric.label}`}
                subtitle={`Moyenne pondérée par créneau (${activeMetric.unit}), recalculée depuis les sommes et comptages API.`}
                action={
                  <label className="field field--inline">
                    <span>Métrique</span>
                    <select
                      value={metric}
                      onChange={(event) => setMetric(event.target.value as MetricKey)}
                      aria-label="Métrique affichée"
                    >
                      <option value="duration">Durée moyenne (min)</option>
                      <option value="distance">Distance moyenne (mi)</option>
                      <option value="speed">Vitesse moyenne (mph)</option>
                    </select>
                  </label>
                }
              >
                <div className="chart-frame">
                  <ResponsiveContainer width="100%" height={300}>
                    <LineChart data={chartData}>
                      <CartesianGrid stroke={CHART_GRID} strokeDasharray="3 3" vertical={false} />
                      <XAxis
                        dataKey="label"
                        tick={{ fill: CHART_AXIS, fontSize: 12 }}
                        minTickGap={24}
                        tickLine={false}
                      />
                      <YAxis
                        tick={{ fill: CHART_AXIS, fontSize: 12 }}
                        tickLine={false}
                        axisLine={false}
                        width={64}
                      />
                      <Tooltip
                        formatter={(value) => [
                          value === null
                            ? UNAVAILABLE
                            : `${formatDecimal(Number(value), activeMetric.decimals)} ${activeMetric.unit}`,
                          activeMetric.label,
                        ]}
                        labelFormatter={(label) => String(label)}
                      />
                      <Line
                        type="monotone"
                        dataKey="value"
                        stroke={activeMetric.color}
                        strokeWidth={2}
                        dot={{ r: 2 }}
                        activeDot={{ r: 4 }}
                        connectNulls={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <div className="content-grid content-grid--two">
                <ChartCard
                  title={`Comparaison des zones — ${activeMetric.shortLabel}`}
                  subtitle="Top 10 des zones par volume de trajets ; moyenne pondérée par zone."
                >
                  <div className="chart-frame">
                    <ResponsiveContainer width="100%" height={330}>
                      <BarChart
                        data={zoneChartData}
                        layout="vertical"
                        margin={{ top: 4, right: 16, bottom: 4, left: 8 }}
                      >
                        <CartesianGrid stroke={CHART_GRID} strokeDasharray="3 3" horizontal={false} />
                        <XAxis
                          type="number"
                          tick={{ fill: CHART_AXIS, fontSize: 12 }}
                          tickLine={false}
                          axisLine={false}
                        />
                        <YAxis
                          type="category"
                          dataKey="zoneName"
                          width={140}
                          tick={{ fill: CHART_AXIS, fontSize: 11 }}
                          tickLine={false}
                          axisLine={false}
                        />
                        <Tooltip
                          formatter={(value) => [
                            value === null
                              ? UNAVAILABLE
                              : `${formatDecimal(Number(value), activeMetric.decimals)} ${activeMetric.unit}`,
                            activeMetric.label,
                          ]}
                        />
                        <Bar dataKey="value" fill={activeMetric.color} radius={[0, 5, 5, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>

                <ChartCard
                  title="Comparaison entre périodes"
                  subtitle={`Période précédente : ${formatPeriodLabel(previous.from, previous.to)} (même durée).`}
                >
                  {previousQuery.isLoading ? (
                    <LoadingState label="Chargement de la période précédente…" />
                  ) : previousQuery.isError ? (
                    <ErrorState
                      title="Période précédente indisponible"
                      message={describeApiError(previousQuery.error)}
                      onRetry={() => void previousQuery.refetch()}
                    />
                  ) : previousRows.length === 0 ? (
                    <EmptyState
                      title="Aucune donnée sur la période précédente"
                      message="La comparaison n'est pas calculable sans données de référence. Les indicateurs de la période courante restent affichés."
                    />
                  ) : (
                    <>
                      <div className="table-wrap">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th scope="col">Métrique</th>
                              <th scope="col">Actuelle</th>
                              <th scope="col">Précédente</th>
                              <th scope="col">Écart</th>
                            </tr>
                          </thead>
                          <tbody>
                            {compareRows.map((row) => (
                              <tr key={row.label}>
                                <th scope="row">{row.label}</th>
                                <td>{row.current}</td>
                                <td>{row.previous}</td>
                                <td>{row.delta}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <p className="comparison__rule">
                        {canCompare
                          ? "Écart descriptif calculé à partir des sommes/comptages API ; la période de référence contient au moins 20 trajets."
                          : "Écart masqué : la période de référence contient moins de 20 trajets (valeurs absolues conservées)."}
                      </p>
                    </>
                  )}
                </ChartCard>
              </div>
            </>
          )}
        </>
      ) : null}
    </div>
  );
}
