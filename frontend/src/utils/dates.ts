import type { PeriodParams } from "../types/api";

export const DEFAULT_FROM = "2025-01-01";
export const DEFAULT_TO = "2025-01-07";
export const DATASET_MIN_DATE = "2025-01-01";
export const DATASET_MAX_DATE = "2025-12-31";
export const MAX_RANGE_DAYS = 31;

export function parseIsoDate(value: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return null;
  }
  const [year, month, day] = value.split("-").map(Number);
  const parsed = new Date(Date.UTC(year, month - 1, day));
  if (
    parsed.getUTCFullYear() !== year ||
    parsed.getUTCMonth() !== month - 1 ||
    parsed.getUTCDate() !== day
  ) {
    return null;
  }
  return parsed;
}

export function toIsoDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

export function addDays(value: string, days: number): string {
  const parsed = parseIsoDate(value);
  if (!parsed) {
    return value;
  }
  parsed.setUTCDate(parsed.getUTCDate() + days);
  return toIsoDate(parsed);
}

export function periodDayCount(from: string, to: string): number | null {
  const start = parseIsoDate(from);
  const end = parseIsoDate(to);
  if (!start || !end || start > end) {
    return null;
  }
  return Math.round((end.getTime() - start.getTime()) / 86_400_000) + 1;
}

export function validatePeriod(from: string, to: string): string | null {
  const start = parseIsoDate(from);
  const end = parseIsoDate(to);
  if (!start || !end) {
    return "Utilisez des dates ISO valides au format YYYY-MM-DD.";
  }
  if (start > end) {
    return "La date de début doit précéder ou égaler la date de fin.";
  }
  const days = periodDayCount(from, to);
  if (days === null || days > MAX_RANGE_DAYS) {
    return `La période est limitée à ${MAX_RANGE_DAYS} jours inclus par l'API.`;
  }
  return null;
}

export function previousPeriod(period: PeriodParams): PeriodParams {
  const days = periodDayCount(period.from, period.to) ?? 1;
  const previousTo = addDays(period.from, -1);
  const previousFrom = addDays(previousTo, -(days - 1));
  return { from: previousFrom, to: previousTo };
}
