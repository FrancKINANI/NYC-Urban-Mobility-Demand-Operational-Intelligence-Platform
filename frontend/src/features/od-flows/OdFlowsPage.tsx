import { useMemo, useState } from "react";

import { ChartCard } from "../../components/ChartCard";
import { KpiCard } from "../../components/KpiCard";
import { Notice } from "../../components/Notice";
import { ProvenanceBar } from "../../components/ProvenanceBar";
import { EmptyState, ErrorState, LoadingState } from "../../components/StatePanel";
import { useOdFlows, useZones } from "../../hooks/useApiQueries";
import { useGlobalPeriod } from "../../hooks/useGlobalPeriod";
import { describeApiError } from "../../services/api";
import type { OdFlowRow, ZoneInfo } from "../../types/api";
import {
  formatDateTime,
  formatNumber,
  formatPeriodLabel,
} from "../../utils/format";
import { buildZoneLookup, zoneLabel } from "../../utils/series";

const LIMIT_OPTIONS = [25, 50, 100, 200, 500] as const;
const MAX_PAGE = 100;

type SortKey = "volume_desc" | "volume_asc" | "origin_asc" | "dest_asc";

function sortRows(
  rows: OdFlowRow[],
  sort: SortKey,
  zoneLookup: Map<number, ZoneInfo>,
): OdFlowRow[] {
  const sorted = [...rows];
  switch (sort) {
    case "volume_asc":
      return sorted.sort(
        (a, b) =>
          a.trip_count - b.trip_count ||
          a.pickup_location_id - b.pickup_location_id ||
          a.dropoff_location_id - b.dropoff_location_id,
      );
    case "origin_asc":
      return sorted.sort(
        (a, b) =>
          zoneLabel(a.pickup_location_id, zoneLookup).localeCompare(
            zoneLabel(b.pickup_location_id, zoneLookup),
          ) ||
          a.dropoff_location_id - b.dropoff_location_id ||
          a.period_start.localeCompare(b.period_start),
      );
    case "dest_asc":
      return sorted.sort(
        (a, b) =>
          zoneLabel(a.dropoff_location_id, zoneLookup).localeCompare(
            zoneLabel(b.dropoff_location_id, zoneLookup),
          ) ||
          a.pickup_location_id - b.pickup_location_id ||
          a.period_start.localeCompare(b.period_start),
      );
    case "volume_desc":
    default:
      return sorted.sort(
        (a, b) =>
          b.trip_count - a.trip_count ||
          a.pickup_location_id - b.pickup_location_id ||
          a.dropoff_location_id - b.dropoff_location_id,
      );
  }
}

export function OdFlowsPage() {
  const { period } = useGlobalPeriod();
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [limit, setLimit] = useState<number>(100);
  const [sort, setSort] = useState<SortKey>("volume_desc");

  const zonesQuery = useZones();
  const zones = useMemo(() => zonesQuery.data?.data ?? [], [zonesQuery.data]);
  const zoneLookup = useMemo(() => buildZoneLookup(zones), [zones]);

  const filterKey = `${period.from}|${period.to}|${origin}|${destination}|${limit}`;
  const [pageState, setPageState] = useState<{ key: string; page: number }>({
    key: filterKey,
    page: 1,
  });
  const page = pageState.key === filterKey ? pageState.page : 1;
  const setPage = (next: number) => setPageState({ key: filterKey, page: next });

  const params = useMemo(
    () => ({
      ...period,
      limit,
      page,
      ...(origin ? { origin_zone_id: Number(origin) } : {}),
      ...(destination ? { dest_zone_id: Number(destination) } : {}),
    }),
    [period, limit, page, origin, destination],
  );
  const flowsQuery = useOdFlows(params, page <= MAX_PAGE);

  const meta = flowsQuery.data?.meta;
  const pagination = meta?.pagination ?? null;
  const rows = useMemo(() => flowsQuery.data?.data ?? [], [flowsQuery.data]);
  const sortedRows = useMemo(
    () => sortRows(rows, sort, zoneLookup),
    [rows, sort, zoneLookup],
  );
  const pageVolume = rows.reduce((total, row) => total + row.trip_count, 0);

  const goToPage = (next: number) => {
    if (!pagination) {
      return;
    }
    const clamped = Math.min(Math.max(next, 1), Math.max(pagination.total_pages, 1), MAX_PAGE);
    setPage(clamped);
  };

  return (
    <div className="page">
      <div className="filter-bar">
        <div className="filter-bar__group">
          <label className="field">
            <span>Origine</span>
            <select
              value={origin}
              onChange={(event) => setOrigin(event.target.value)}
              aria-label="Filtrer par zone d'origine"
            >
              <option value="">Toutes les origines</option>
              {zones.map((zone) => (
                <option key={zone.location_id} value={zone.location_id}>
                  {zone.location_id} — {zone.zone} ({zone.borough})
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Destination</span>
            <select
              value={destination}
              onChange={(event) => setDestination(event.target.value)}
              aria-label="Filtrer par zone de destination"
            >
              <option value="">Toutes les destinations</option>
              {zones.map((zone) => (
                <option key={zone.location_id} value={zone.location_id}>
                  {zone.location_id} — {zone.zone} ({zone.borough})
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Lignes par page</span>
            <select
              value={limit}
              onChange={(event) => setLimit(Number(event.target.value))}
              aria-label="Nombre de lignes par page"
            >
              {LIMIT_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Tri (page courante)</span>
            <select
              value={sort}
              onChange={(event) => setSort(event.target.value as SortKey)}
              aria-label="Tri de la page courante"
            >
              <option value="volume_desc">Volume décroissant</option>
              <option value="volume_asc">Volume croissant</option>
              <option value="origin_asc">Origine (A→Z)</option>
              <option value="dest_asc">Destination (A→Z)</option>
            </select>
          </label>
        </div>
        <p className="filter-bar__note">
          Une seule page est demandée à l'API (limite 1 à 500, page 1 à 100).
          L'ordre natif de l'API est conservé par défaut ; le tri s'applique aux
          lignes de la page affichée.
        </p>
      </div>

      {flowsQuery.isLoading ? (
        <LoadingState label="Chargement des flux origine-destination…" />
      ) : null}

      {flowsQuery.isError ? (
        <ErrorState
          message={describeApiError(flowsQuery.error)}
          onRetry={() => void flowsQuery.refetch()}
        />
      ) : null}

      {meta && pagination ? (
        <>
          <ProvenanceBar meta={meta} />

          <Notice tone="info" title="Flux agrégés observés">
            Chaque ligne agrège les courses observées entre une zone d'origine
            et une zone de destination sur un bucket temporel. Les flux ne
            représentent pas une demande non satisfaite.
          </Notice>

          {rows.length === 0 ? (
            <EmptyState
              title="Aucun flux pour ces critères"
              message="La période, l'origine et la destination courantes ne retournent aucun flux. Ajustez les filtres ou la période globale."
            />
          ) : (
            <>
              <section className="kpi-grid" aria-label="Indicateurs des flux">
                <KpiCard
                  label="Flux affichés"
                  value={formatNumber(rows.length)}
                  unit="lignes"
                  hint="Lignes de la page courante uniquement."
                  tone="accent"
                />
                <KpiCard
                  label="Volume de la page"
                  value={formatNumber(pageVolume)}
                  unit="trajets"
                  hint="Somme des trip_count des lignes affichées — pas un total global."
                />
                <KpiCard
                  label="Flux totaux"
                  value={formatNumber(pagination.total_items)}
                  unit="lignes"
                  hint="Total retourné par l'API pour ces filtres (meta.pagination)."
                />
                <KpiCard
                  label="Page"
                  value={`${pagination.page} / ${Math.max(pagination.total_pages, 1)}`}
                  hint={`${pagination.limit} lignes par page maximum.`}
                />
              </section>

              <ChartCard
                title="Tableau des flux origine → destination"
                subtitle={`Période ${formatPeriodLabel(period.from, period.to)} · page ${pagination.page} sur ${Math.max(pagination.total_pages, 1)}`}
                action={
                  <div className="pagination" aria-label="Pagination des flux">
                    <button
                      type="button"
                      className="button button--secondary"
                      disabled={!pagination.has_previous}
                      onClick={() => goToPage(page - 1)}
                    >
                      Précédent
                    </button>
                    <span className="pagination__label">
                      {pagination.page} / {Math.max(pagination.total_pages, 1)}
                    </span>
                    <button
                      type="button"
                      className="button button--secondary"
                      disabled={!pagination.has_next || page >= MAX_PAGE}
                      onClick={() => goToPage(page + 1)}
                    >
                      Suivant
                    </button>
                  </div>
                }
              >
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th scope="col">Période</th>
                        <th scope="col">Origine</th>
                        <th scope="col">Destination</th>
                        <th scope="col" className="data-table__numeric">
                          Trajets
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {sortedRows.map((row) => (
                        <tr
                          key={`${row.period_start}-${row.pickup_location_id}-${row.dropoff_location_id}`}
                        >
                          <td>{row.period_start}</td>
                          <td>{zoneLabel(row.pickup_location_id, zoneLookup)}</td>
                          <td>{zoneLabel(row.dropoff_location_id, zoneLookup)}</td>
                          <td className="data-table__numeric">
                            {formatNumber(row.trip_count)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="comparison__rule">
                  Généré le {formatDateTime(meta.generated_at)} · total{" "}
                  {formatNumber(pagination.total_items)} flux ·{" "}
                  {formatNumber(pagination.total_pages)} page(s).
                </p>
              </ChartCard>
            </>
          )}
        </>
      ) : null}
    </div>
  );
}
