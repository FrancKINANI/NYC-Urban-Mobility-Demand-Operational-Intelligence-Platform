import type { ReactNode } from "react";

export function KpiCard({
  label,
  value,
  unit,
  hint,
  tone = "default",
  icon,
}: {
  label: string;
  value: string;
  unit?: string;
  hint?: ReactNode;
  tone?: "default" | "accent" | "muted";
  icon?: ReactNode;
}) {
  return (
    <article className={`kpi-card kpi-card--${tone}`}>
      <div className="kpi-card__top">
        <span className="kpi-card__label">{label}</span>
        {icon ? <span className="kpi-card__icon">{icon}</span> : null}
      </div>
      <div className="kpi-card__value-row">
        <span className="kpi-card__value">{value}</span>
        {unit ? <span className="kpi-card__unit">{unit}</span> : null}
      </div>
      {hint ? <div className="kpi-card__hint">{hint}</div> : null}
    </article>
  );
}
