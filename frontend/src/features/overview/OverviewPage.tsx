import { useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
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
import { useDemand, useOverview, useZones } from "../../hooks/useApiQueries";
import { useGlobalPeriod } from "../../hooks/useGlobalPeriod";
import { describeApiError } from "../../services/api";
import {
  buildDemandByBorough,
  buildDemandSeries,
  buildZoneLookup,
  countActiveZones,
} from "../../utils/series";
import {
  UNAVAILABLE,
  describeVariation,
  formatBucketLabel,
  formatDecimal,
  formatNumber,
  formatPeriodLabel,
} from "../../utils/format";
import { periodDayCount } from "../../utils/dates";
import { CHART_AXIS, CHART_GRID, chartColor } from "../../utils/chart";

export function OverviewPage() {
  const { period } = useGlobalPeriod();
  const [borough, setBorough] = useState("");
  const zonesQuery = useZones();
  const zones = useMemo(() => zonesQuery.data?.data ?? [], [zonesQuery.data]);

  const overviewParams = useMemo(
    () => ({ ...period, ...(borough ? { borough } : {}) }),
    [period, borough],
  );
  const overviewQuery = useOverview(overviewParams);

  const days = periodDayCount(period.from, period.to) ?? 7;
  const trendGranularity = days <= 2 ? "hour" : "day";
  const trendQuery = useDemand({
    ...period,
    granularity: trendGranularity,
    ...(borough ? { borough } : {}),
  });

  const boroughs = useMemo(
    () =>
      [...new Set(zones.map((zone) => zone.borough))].sort((a, b) =>
        a.localeCompare(b),
      ),
    [zones],
  );
  const zoneLookup = useMemo(() => buildZoneLookup(zones), [zones]);

  const trendSeries = useMemo(
    () =>
      buildDemandSeries(trendQuery.data?.data ?? [], trendGranularity).map(
        (point) => ({
          label: formatBucketLabel(point.bucket, trendGranularity),
          pickups: point.value,
        }),
      ),
    [trendQuery.data, trendGranularity],
  );
  const boroughSeries = useMemo(
    () => buildDemandByBorough(trendQuery.data?.data ?? [], zoneLookup),
    [trendQuery.data, zoneLookup],
  );
  const activeZones = useMemo(
    () => countActiveZones(trendQuery.data?.data ?? []),
    [trendQuery.data],
  );

  const meta = overviewQuery.data?.meta;
  const overview = overviewQuery.data?.data[0];
  const variation = overview ? describeVariation(overview.comparison) : null;

  return (
    <div className="page">
      <div className="filter-bar">
        <div className="filter-bar__group">
          <label className="field">
            <span>Borough</span>
            <select
              value={borough}
              onChange={(event) => setBorough(event.target.value)}
              aria-label="Filtrer par borough"
            >
              <option value="">Tous les boroughs</option>
              {boroughs.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p className="filter-bar__note">
          La période globale est appliquée depuis l'en-tête. Les filtres sont
          transmis tels quels à l'API.
        </p>
      </div>

      {overviewQuery.isLoading ? (
        <LoadingState label="Chargement de la vue générale…" />
      ) : null}

      {overviewQuery.isError ? (
        <ErrorState
          message={describeApiError(overviewQuery.error)}
          onRetry={() => void overviewQuery.refetch()}
        />
      ) : null}

      {meta && overview ? (
        <>
          <ProvenanceBar meta={meta} />

          <Notice tone="info" title="Demande observée">
            {meta.warnings[0] ??
              "Les volumes représentent les courses enregistrées (demande observée), pas la demande non satisfaite."}{" "}
            Les heures sont locales à New York ; l'heure répétée du changement
            d'heure d'automne est fusionnée dans le même bucket mural (D-06).
          </Notice>

          <section className="kpi-grid" aria-label="Indicateurs clés">
            <KpiCard
              label="Courses observées"
              value={formatNumber(overview.pickups_total)}
              unit="pickups"
              hint="Courses enregistrées sur la période — pas la demande non satisfaite."
              tone="accent"
            />
            <KpiCard
              label="Trajets performance"
              value={formatNumber(overview.trips_total)}
              unit="trajets"
              hint="Dénominateur des moyennes de durée et de distance."
            />
            <KpiCard
              label="Durée moyenne"
              value={formatDecimal(overview.mean_duration_min, 2)}
              unit="min"
              hint={
                overview.mean_duration_min === null
                  ? "Indisponible : aucun trajet sur la période."
                  : "Moyenne calculée par l'API à partir des sommes et comptages."
              }
            />
            <KpiCard
              label="Distance moyenne"
              value={formatDecimal(overview.mean_distance_mi, 2)}
              unit="mi"
              hint={
                overview.mean_distance_mi === null
                  ? "Indisponible : aucun trajet sur la période."
                  : "Moyenne calculée par l'API à partir des sommes et comptages."
              }
            />
            <KpiCard
              label="Vitesse moyenne"
              value={formatDecimal(overview.mean_speed_mph, 2)}
              unit="mph"
              hint={`${formatNumber(overview.speed_valid_count)} trajets avec vitesse valide (dénominateur dédié).`}
            />
            <KpiCard
              label="Trajets flaggés"
              value={formatNumber(overview.flagged_count)}
              unit="trajets"
              hint="Anomalies conservées et signalées selon la politique D-05."
            />
            <KpiCard
              label="Médiane de durée"
              value={UNAVAILABLE}
              hint="Non calculée dans le MVP (D-07) : aucune médiane approximative n'est affichée."
              tone="muted"
            />
            <KpiCard
              label="Zones actives"
              value={
                trendQuery.isLoading
                  ? "…"
                  : trendQuery.isError
                    ? UNAVAILABLE
                    : formatNumber(activeZones)
              }
              unit={trendQuery.isError ? undefined : "zones"}
              hint="Zones de pickup présentes dans les données de la période (demand)."
              tone="muted"
            />
          </section>

          <ChartCard
            title="Évolution des pickups observés"
            subtitle="Somme des pickups par créneau, toutes zones du filtre courant."
          >
            {trendQuery.isLoading ? (
              <LoadingState label="Chargement de la série…" />
            ) : trendQuery.isError ? (
              <ErrorState
                title="Série indisponible"
                message={describeApiError(trendQuery.error)}
                onRetry={() => void trendQuery.refetch()}
              />
            ) : trendSeries.length === 0 ? (
              <EmptyState
                title="Aucune série à afficher"
                message="La période et le filtre courants ne retournent aucun pickup."
              />
            ) : (
              <div className="chart-frame">
                <ResponsiveContainer width="100%" height={300}>
                  <AreaChart data={trendSeries}>
                    <defs>
                      <linearGradient id="overviewPickups" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#0f766e" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#0f766e" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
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
                      formatter={(value) => [formatNumber(Number(value)), "Pickups"]}
                      labelFormatter={(label) => String(label)}
                    />
                    <Area
                      type="monotone"
                      dataKey="pickups"
                      stroke="#0f766e"
                      strokeWidth={2}
                      fill="url(#overviewPickups)"
                      connectNulls={false}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </ChartCard>

          <div className="content-grid content-grid--two">
            <ChartCard
              title="Comparaison avec la période précédente"
              subtitle={`Référence : ${formatPeriodLabel(
                overview.comparison.reference_period.from,
                overview.comparison.reference_period.to,
              )} (même durée, immédiatement antérieure).`}
            >
              <div className="comparison">
                <div className="comparison__figures">
                  <div>
                    <span className="comparison__label">Période actuelle</span>
                    <strong>{formatNumber(overview.comparison.current_pickups)}</strong>
                    <span className="comparison__unit">pickups</span>
                  </div>
                  <div>
                    <span className="comparison__label">Période précédente</span>
                    <strong>{formatNumber(overview.comparison.previous_pickups)}</strong>
                    <span className="comparison__unit">pickups</span>
                  </div>
                </div>
                {variation?.kind === "value" ? (
                  <div className={`variation variation--${variation.tone}`}>
                    <span className="variation__label">Variation des pickups</span>
                    <strong>{variation.text}</strong>
                  </div>
                ) : (
                  <div className="variation variation--muted">
                    <span className="variation__label">{variation?.text}</span>
                    <p>{variation?.reason}</p>
                  </div>
                )}
                <p className="comparison__rule">
                  Règle D-12 : période de référence de même durée ; référence
                  nulle → aucun pourcentage ; référence &lt; 20 pickups →
                  pourcentage masqué, valeurs absolues conservées.
                </p>
              </div>
              <div className="chart-frame chart-frame--compact">
                <ResponsiveContainer width="100%" height={210}>
                  <BarChart
                    data={[
                      {
                        name: "Période actuelle",
                        pickups: overview.comparison.current_pickups,
                      },
                      {
                        name: "Période précédente",
                        pickups: overview.comparison.previous_pickups,
                      },
                    ]}
                  >
                    <CartesianGrid stroke={CHART_GRID} strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: CHART_AXIS, fontSize: 12 }} tickLine={false} />
                    <YAxis tick={{ fill: CHART_AXIS, fontSize: 12 }} tickLine={false} axisLine={false} width={64} />
                    <Tooltip formatter={(value) => [formatNumber(Number(value)), "Pickups"]} />
                    <Bar dataKey="pickups" radius={[6, 6, 0, 0]}>
                      <Cell fill="#0f766e" />
                      <Cell fill="#94a3b8" />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Répartition par borough"
              subtitle="Part des pickups observés sur la période (somme par borough)."
            >
              {trendQuery.isLoading ? (
                <LoadingState label="Chargement de la répartition…" />
              ) : trendQuery.isError ? (
                <ErrorState
                  title="Répartition indisponible"
                  message={describeApiError(trendQuery.error)}
                  onRetry={() => void trendQuery.refetch()}
                />
              ) : boroughSeries.length === 0 ? (
                <EmptyState
                  title="Aucune répartition"
                  message="Aucun pickup à répartir pour ce filtre."
                />
              ) : (
                <div className="chart-frame">
                  <ResponsiveContainer width="100%" height={300}>
                    <PieChart>
                      <Pie
                        data={boroughSeries}
                        dataKey="value"
                        nameKey="borough"
                        innerRadius={62}
                        outerRadius={98}
                        paddingAngle={2}
                      >
                        {boroughSeries.map((entry, index) => (
                          <Cell key={entry.borough} fill={chartColor(index)} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(value) => [formatNumber(Number(value)), "Pickups"]} />
                      <Legend
                        verticalAlign="bottom"
                        formatter={(value) => String(value)}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </ChartCard>
          </div>
        </>
      ) : null}
    </div>
  );
}
