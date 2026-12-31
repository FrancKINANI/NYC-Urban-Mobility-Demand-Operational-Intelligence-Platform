import type { PeriodComparison } from "../types/api";

const NUMBER_FORMAT = new Intl.NumberFormat("fr-FR");
const DECIMAL_FORMAT = new Intl.NumberFormat("fr-FR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const DATE_TIME_FORMAT = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "medium",
  timeStyle: "short",
});

export const UNAVAILABLE = "Indisponible";

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return UNAVAILABLE;
  }
  return NUMBER_FORMAT.format(value);
}

export function formatDecimal(
  value: number | null | undefined,
  digits = 2,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return UNAVAILABLE;
  }
  return new Intl.NumberFormat("fr-FR", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

export function formatSignedPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return UNAVAILABLE;
  }
  const formatted = DECIMAL_FORMAT.format(Math.abs(value));
  if (value > 0) {
    return `+${formatted} %`;
  }
  if (value < 0) {
    return `−${formatted} %`;
  }
  return `0,00 %`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return UNAVAILABLE;
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return DATE_TIME_FORMAT.format(parsed);
}

export function formatPeriodLabel(from: string, to: string): string {
  if (from === to) {
    return formatIsoDate(from);
  }
  return `${formatIsoDate(from)} → ${formatIsoDate(to)}`;
}

export function formatIsoDate(value: string): string {
  const parsed = new Date(`${value}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(parsed);
}

export function formatBucketLabel(value: string, granularity: "hour" | "day"): string {
  if (granularity === "day") {
    return formatIsoDate(value);
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("fr-FR", {
    timeZone: "America/New_York",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(parsed);
}

export type VariationDisplay =
  | { kind: "value"; text: string; tone: "positive" | "negative" | "neutral" }
  | { kind: "masked"; text: string; reason: string }
  | { kind: "unavailable"; text: string; reason: string };

export function describeVariation(comparison: PeriodComparison): VariationDisplay {
  if (comparison.variation_pct_masked) {
    return {
      kind: "masked",
      text: "Pourcentage masqué",
      reason:
        "Référence inférieure à 20 pickups : les valeurs absolues restent affichées.",
    };
  }
  if (comparison.variation_pct === null) {
    const reason =
      comparison.mask_reason === "REFERENCE_ZERO"
        ? "Référence nulle : aucun pourcentage ne peut être calculé."
        : "Variation non disponible pour cette période.";
    return { kind: "unavailable", text: UNAVAILABLE, reason };
  }
  const tone =
    comparison.variation_pct > 0
      ? "positive"
      : comparison.variation_pct < 0
        ? "negative"
        : "neutral";
  return {
    kind: "value",
    text: formatSignedPercent(comparison.variation_pct),
    tone,
  };
}

export function describeMaskReason(maskReason: string | null): string {
  if (maskReason === "REFERENCE_BELOW_THRESHOLD_20") {
    return "référence < 20 pickups";
  }
  if (maskReason === "REFERENCE_ZERO") {
    return "référence nulle";
  }
  return maskReason ?? UNAVAILABLE;
}
