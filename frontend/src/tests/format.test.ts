import { describe, expect, it } from "vitest";

import type { PeriodComparison } from "../types/api";
import {
  UNAVAILABLE,
  describeMaskReason,
  describeVariation,
  formatBucketLabel,
  formatDateTime,
  formatDecimal,
  formatIsoDate,
  formatNumber,
  formatPeriodLabel,
  formatSignedPercent,
} from "../utils/format";

describe("formatage des métriques", () => {
  it("affiche null/undefined/NaN comme indisponible, jamais comme zéro", () => {
    expect(formatNumber(null)).toBe(UNAVAILABLE);
    expect(formatNumber(undefined)).toBe(UNAVAILABLE);
    expect(formatNumber(Number.NaN)).toBe(UNAVAILABLE);
    expect(formatDecimal(null)).toBe(UNAVAILABLE);
    expect(formatDecimal(undefined)).toBe(UNAVAILABLE);
  });

  it("formate les nombres en locale française", () => {
    expect(formatNumber(0)).toBe("0");
    expect(formatNumber(1234567).replace(/\s/g, " ")).toBe("1 234 567");
    expect(formatDecimal(12.5)).toBe("12,50");
    expect(formatDecimal(12.3456, 3)).toBe("12,346");
  });

  it("formate les pourcentages signés", () => {
    expect(formatSignedPercent(12.5).replace(/\s/g, " ")).toBe("+12,50 %");
    expect(formatSignedPercent(-3.2).replace(/\s/g, " ")).toBe("−3,20 %");
    expect(formatSignedPercent(0).replace(/\s/g, " ")).toBe("0,00 %");
    expect(formatSignedPercent(null)).toBe(UNAVAILABLE);
  });
});

describe("formatage des dates", () => {
  it("formate une date ISO sans décalage de fuseau", () => {
    expect(formatIsoDate("2025-01-07")).toContain("2025");
    expect(formatIsoDate("2025-01-07")).toContain("07");
    expect(formatIsoDate("invalid")).toBe("invalid");
  });

  it("formate une période et un bucket", () => {
    expect(formatPeriodLabel("2025-01-01", "2025-01-01")).toBe(
      formatIsoDate("2025-01-01"),
    );
    expect(formatPeriodLabel("2025-01-01", "2025-01-07")).toContain("→");
    expect(formatBucketLabel("2025-01-01", "day")).toBe(formatIsoDate("2025-01-01"));
    expect(formatBucketLabel("2025-01-01T08:00:00-05:00", "hour")).toContain("08");
  });

  it("gère les dates absentes ou invalides", () => {
    expect(formatDateTime(null)).toBe(UNAVAILABLE);
    expect(formatDateTime("not-a-date")).toBe("not-a-date");
    expect(formatDateTime("2025-01-01T12:00:00Z")).not.toBe(UNAVAILABLE);
  });
});

function comparison(overrides: Partial<PeriodComparison> = {}): PeriodComparison {
  return {
    reference_period: { from: "2024-12-25", to: "2024-12-31" },
    current_pickups: 1000,
    previous_pickups: 800,
    variation_pct: 25,
    variation_pct_masked: false,
    mask_reason: null,
    ...overrides,
  };
}

describe("D-12 — variation et masquage", () => {
  it("affiche la variation quand la référence est suffisante", () => {
    const result = describeVariation(comparison());
    expect(result.kind).toBe("value");
    if (result.kind === "value") {
      expect(result.tone).toBe("positive");
      expect(result.text.replace(/\s/g, " ")).toBe("+25,00 %");
    }
  });

  it("masque le pourcentage si la référence est sous le seuil de 20 pickups", () => {
    const result = describeVariation(
      comparison({
        previous_pickups: 12,
        variation_pct: null,
        variation_pct_masked: true,
        mask_reason: "REFERENCE_BELOW_THRESHOLD_20",
      }),
    );
    expect(result.kind).toBe("masked");
    expect(result.text).toContain("masqué");
    expect(describeMaskReason("REFERENCE_BELOW_THRESHOLD_20")).toContain("20");
  });

  it("n'affiche aucun pourcentage si la référence est nulle", () => {
    const result = describeVariation(
      comparison({
        previous_pickups: 0,
        variation_pct: null,
        variation_pct_masked: false,
        mask_reason: "REFERENCE_ZERO",
      }),
    );
    expect(result.kind).toBe("unavailable");
    if (result.kind === "unavailable") {
      expect(result.reason).toContain("Référence nulle");
    }
  });
});
