import { useHealth, useRuns } from "../hooks/useApiQueries";
import { describeApiError } from "../services/api";

function StatusDot({ ok }: { ok: boolean | null }) {
  return (
    <span
      className={`status-dot ${ok === null ? "status-dot--pending" : ok ? "status-dot--ok" : "status-dot--error"}`}
      aria-hidden="true"
    />
  );
}

export function SystemStatus() {
  const health = useHealth();
  const runs = useRuns(20);

  const latestSucceeded = runs.data?.data.find((run) => run.status === "SUCCEEDED");
  const healthOk = health.data?.status === "ok";
  const mongoOk = health.data?.mongodb === "ok";
  const redisOk = health.data?.redis === "ok";

  return (
    <div className="system-status">
      <div className="system-status__row">
        <span className="system-status__label">API</span>
        <span className="system-status__value">
          <StatusDot ok={health.isError ? false : health.data ? healthOk : null} />
          {health.isError ? "Injoignable" : health.data ? "En ligne" : "Vérification…"}
        </span>
      </div>
      <div className="system-status__row">
        <span className="system-status__label">MongoDB</span>
        <span className="system-status__value">
          <StatusDot ok={health.data ? mongoOk : null} />
          {health.data ? (mongoOk ? "OK" : "Indisponible") : "—"}
        </span>
      </div>
      <div className="system-status__row">
        <span className="system-status__label">Redis</span>
        <span className="system-status__value">
          <StatusDot ok={health.data ? redisOk : null} />
          {health.data ? (redisOk ? "OK" : "Indisponible") : "—"}
        </span>
      </div>

      {health.isError ? (
        <p className="system-status__message" role="status">
          {describeApiError(health.error)}
        </p>
      ) : null}

      <div className="system-status__run">
        <span className="system-status__label">Run actif</span>
        {latestSucceeded ? (
          <>
            <strong className="system-status__run-id">{latestSucceeded.run_id}</strong>
            <span className="system-status__run-meta">
              {latestSucceeded.dataset_version} · {latestSucceeded.status}
            </span>
          </>
        ) : (
          <span className="system-status__run-meta">
            {runs.isLoading ? "Chargement…" : "Aucun run réussi"}
          </span>
        )}
      </div>
    </div>
  );
}
