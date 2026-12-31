import { useMemo, useState, type CSSProperties } from "react";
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
import { useDemand, useZones } from "../../hooks/useApiQueries";
import { useGlobalPeriod } from "../../hooks/useGlobalPeriod";
import { describeApiError } from "../../services/api";
import type { Granularity } from "../../types/api";
import {
  buildDemandByBorough,
  buildDemandByZone,
  buildDemandHeatmap,
  buildDemandSeries,
  buildZoneLookup,
  countActiveZones,
} from "../../utils/series";
import {
  formatBucketLabel,
  formatIsoDate,
  formatNumber,
} from "../../utils/format";
import { periodDayCount } from "../../utils/dates";
import { CHART_AXIS, CHART_GRID, chartColor } from "../../utils/chart";

export function DemandPage() {
  const { period } = useGlobalPeriod();
  const [zoneId, setZoneId] = useState("");
  const [borough, setBorough] = useState("");
  const [granularity, setGranularity] = useState<Granularity>("day");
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
  const demandQuery = useDemand(params);

  const zoneLookup = useMemo(() => buildZoneLookup(zones), [zones]);
  const rows = useMemo(() => demandQuery.data?.data ?? [], [demandQuery.data]);
  const meta = demandQuery.data?.meta;
  const series = useMemo(
    () =>
      buildDemandSeries(rows, granularity).map((point) => ({
        label: formatBucketLabel(point.bucket, granularity),
        pickups: point.value,
      })),
    [rows, granularity],
  );
  const byZone = useMemo(() => buildDemandByZone(rows, zoneLookup), [rows, zoneLookup]);
  const byBorough = useMemo(
    () => buildDemandByBorough(rows, zoneLookup),
    [rows, zoneLookup],
  );
  const heatmap = useMemo(() => buildDemandHeatmap(rows, granularity), [rows, granularity]);

  const totalPickups = rows.reduce((total, row) => total + row.pickup_count, 0);
  const activeZones = countActiveZones(rows);
  const bucketCount = new Set(
    rows.map((row) =>
      "hour_start" in row ? row.hour_start : row.day_start,
    ),
  ).size;
  const peakBucket = series.reduce(
    (peak, point) => (point.pickups > peak ? point.pickups : peak),
    0,
  );
  const topZones = byZone.slice(0, 10).map((item) => ({
    zoneName: item.zoneName,
    pickups: item.value,
  }));
  let heatmapMax = 0;
  for (const row of heatmap) {
    for (const value of row.values) {
      if (value !== null && value > heatmapMax) {
        heatmapMax = value;
      }
    }
  }
  const days = periodDayCount(period.from, period.to) ?? 0;
  const largeHourlyQuery =
    granularity === "hour" && !zoneId && !borough && days > 3;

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
          Zone et borough se combinent en intersection. Période globale appliquée
          depuis l'en-tête.
        </p>
      </div>

      {demandQuery.isLoading ? (
        <LoadingState label="Chargement de la demande…" />
      ) : null}

      {demandQuery.isError ? (
        <ErrorState
          message={describeApiError(demandQuery.error)}
          onRetry={() => void demandQuery.refetch()}
        />
      ) : null}

      {meta ? (
        <>
          <ProvenanceBar meta={meta} />

          <Notice tone="info" title="Demande observée">
            {meta.warnings[0] ??
              "Les volumes représentent les courses enregistrées (demande observée), pas la demande non satisfaite."}{" "}
            Les agrégats horaires sont en heure locale America/New_York ; les
            créneaux journaliers sont dérivés du préfixe de date locale.
          </Notice>

          {largeHourlyQuery ? (
            <Notice tone="warning" title="Requête horaire volumineuse">
              La granularité horaire sans filtre de zone ni de borough peut
              retourner beaucoup de lignes sur une période longue. Réduisez la
              période ou sélectionnez une zone pour une lecture plus rapide.
            </Notice>
          ) : null}

          {rows.length === 0 ? (
            <EmptyState
              title="Aucun pickup observé"
              message="La période, la zone et le borough courants ne retournent aucune donnée. Ajustez les filtres ou la période globale."
            />
          ) : (
            <>
              <section className="kpi-grid" aria-label="Indicateurs de demande">
                <KpiCard
                  label="Pickups observés"
                  value={formatNumber(totalPickups)}
                  unit="pickups"
                  hint="Somme des courses enregistrées sur les lignes retournées par l'API."
                  tone="accent"
                />
                <KpiCard
                  label="Zones actives"
                  value={formatNumber(activeZones)}
                  unit="zones"
                  hint="Zones de pickup distinctes présentes dans la réponse."
                />
                <KpiCard
                  label="Créneaux"
                  value={formatNumber(bucketCount)}
                  unit={granularity === "hour" ? "heures" : "jours"}
                  hint="Nombre de buckets distincts avec au moins une ligne."
                />
                <KpiCard
                  label="Pic par créneau"
                  value={formatNumber(peakBucket)}
                  unit="pickups"
                  hint="Maximum de la série temporelle affichée (somme des zones du filtre)."
                />
              </section>

              <ChartCard
                title="Série temporelle des pickups observés"
                subtitle={
                  granularity === "hour"
                    ? "Somme des pickups par heure locale (toutes zones du filtre)."
                    : "Somme des pickups par jour local (toutes zones du filtre)."
                }
              >
                <div className="chart-frame">
                  <ResponsiveContainer width="100%" height={300}>
                    <AreaChart data={series}>
                      <defs>
                        <linearGradient id="demandPickups" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#2563eb" stopOpacity={0.32} />
                          <stop offset="95%" stopColor="#2563eb" stopOpacity={0.02} />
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
                        stroke="#2563eb"
                        strokeWidth={2}
                        fill="url(#demandPickups)"
                        connectNulls={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              <div className="content-grid content-grid--two">
                <ChartCard
                  title="Comparaison entre zones"
                  subtitle="Top 10 des zones de pickup par volume cumulé sur la période."
                >
                  <div className="chart-frame">
                    <ResponsiveContainer width="100%" height={330}>
                      <BarChart
                        data={topZones}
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
                          formatter={(value) => [formatNumber(Number(value)), "Pickups"]}
                        />
                        <Bar dataKey="pickups" fill="#0f766e" radius={[0, 5, 5, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>

                <ChartCard
                  title="Répartition par borough"
                  subtitle="Part des pickups observés, borough résolu depuis le référentiel des zones."
                >
                  <div className="chart-frame">
                    <ResponsiveContainer width="100%" height={330}>
                      <PieChart>
                        <Pie
                          data={byBorough}
                          dataKey="value"
                          nameKey="borough"
                          innerRadius={64}
                          outerRadius={104}
                          paddingAngle={2}
                        >
                          {byBorough.map((entry, index) => (
                            <Cell key={entry.borough} fill={chartColor(index)} />
                          ))}
                        </Pie>
                        <Tooltip
                          formatter={(value) => [formatNumber(Number(value)), "Pickups"]}
                        />
                        <Legend verticalAlign="bottom" formatter={(value) => String(value)} />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </ChartCard>
              </div>

              <ChartCard
                title="Heatmap date × heure"
                subtitle="Pickups observés par heure locale ; disponible avec la granularité horaire."
              >
                {granularity !== "hour" ? (
                  <Notice tone="info" title="Heatmap non applicable">
                    Sélectionnez la granularité horaire pour construire la
                    matrice date × heure. Les données journalières ne permettent
                    pas cette ventilation.
                  </Notice>
                ) : heatmap.length === 0 ? (
                  <EmptyState
                    title="Aucune donnée horaire"
                    message="Aucune ligne horaire à afficher pour ce filtre."
                  />
                ) : (
                  <div className="heatmap-scroll">
                    <div className="heatmap" role="img" aria-label="Heatmap des pickups par date et heure">
                      <div className="heatmap__row heatmap__row--header">
                        <span className="heatmap__date" />
                        {Array.from({ length: 24 }, (_, hour) => (
                          <span key={hour} className="heatmap__hour">
                            {hour % 3 === 0 ? `${hour}h` : ""}
                          </span>
                        ))}
                      </div>
                      {heatmap.map((row) => (
                        <div className="heatmap__row" key={row.date}>
                          <span className="heatmap__date">{formatIsoDate(row.date)}</span>
                          {row.values.map((value, hour) => {
                            const alpha =
                              value === null || heatmapMax === 0
                                ? 0
                                : 0.12 + 0.88 * (value / heatmapMax);
                            const style: CSSProperties =
                              value === null
                                ? {}
                                : {
                                    backgroundColor: `rgba(15, 118, 110, ${alpha.toFixed(3)})`,
                                    color: alpha > 0.55 ? "#ffffff" : "#0f172a",
                                  };
                            return (
                              <span
                                key={`${row.date}-${hour}`}
                                className={`heatmap__cell${value === null ? " heatmap__cell--empty" : ""}`}
                                style={style}
                                title={`${formatIsoDate(row.date)} · ${hour}h — ${
                                  value === null ? "aucune donnée" : `${formatNumber(value)} pickups`
                                }`}
                              >
                                {value === null ? "" : ""}
                              </span>
                            );
                          })}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </ChartCard>
            </>
          )}
        </>
      ) : null}
    </div>
  );
}
