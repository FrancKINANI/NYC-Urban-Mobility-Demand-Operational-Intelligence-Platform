import { useHealth } from "../hooks/useApiQueries";
import type { Meta } from "../types/api";
import { formatDateTime, formatPeriodLabel } from "../utils/format";
import { Badge, type BadgeTone } from "./Badge";

function cacheIndicator(
  meta: Meta,
  redisStatus: "ok" | "unavailable" | undefined,
): { label: string; tone: BadgeTone; title: string } {
  if (meta.cached) {
    return {
      label: "Cache Redis · hit",
      tone: "success",
      title: "Réponse servie depuis le cache Redis (meta.cached=true).",
    };
  }
  if (redisStatus === "unavailable") {
    return {
      label: "MongoDB · cache indisponible",
      tone: "warning",
      title:
        "Réponse calculée via MongoDB (meta.cached=false) ; Redis est indisponible ou désactivé.",
    };
  }
  return {
    label: "MongoDB · cache miss",
    tone: "info",
    title: "Réponse calculée via MongoDB (meta.cached=false).",
  };
}

export function ProvenanceBar({ meta }: { meta: Meta }) {
  const health = useHealth();
  const cache = cacheIndicator(meta, health.data?.redis);
  const period = meta.data_period
    ? formatPeriodLabel(meta.data_period.from, meta.data_period.to)
    : "—";

  return (
    <section className="provenance" aria-label="Provenance de la réponse">
      <div className="provenance__items">
        <div className="provenance__item">
          <span className="provenance__label">Dataset</span>
          <span className="provenance__value">{meta.dataset_version ?? "—"}</span>
        </div>
        <div className="provenance__item">
          <span className="provenance__label">Run</span>
          <span className="provenance__value provenance__value--mono">
            {meta.run_id ?? "—"}
          </span>
        </div>
        <div className="provenance__item">
          <span className="provenance__label">Période</span>
          <span className="provenance__value">{period}</span>
        </div>
        <div className="provenance__item">
          <span className="provenance__label">Généré</span>
          <span className="provenance__value">{formatDateTime(meta.generated_at)}</span>
        </div>
        <div className="provenance__item">
          <span className="provenance__label">Fuseau</span>
          <span className="provenance__value">{meta.timezone}</span>
        </div>
      </div>
      <Badge tone={cache.tone} title={cache.title}>
        {cache.label}
      </Badge>
    </section>
  );
}
