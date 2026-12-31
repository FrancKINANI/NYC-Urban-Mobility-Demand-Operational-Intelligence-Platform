import { describe, expect, it } from "vitest";

import {
  addDays,
  parseIsoDate,
  periodDayCount,
  previousPeriod,
  validatePeriod,
} from "../utils/dates";

describe("validation de période", () => {
  it("accepte une période valide jusqu'à 31 jours inclus", () => {
    expect(validatePeriod("2025-01-01", "2025-01-31")).toBeNull();
    expect(periodDayCount("2025-01-01", "2025-01-31")).toBe(31);
  });

  it("refuse une période de plus de 31 jours", () => {
    expect(validatePeriod("2025-01-01", "2025-02-01")).toContain("31");
  });

  it("refuse une date de début postérieure à la fin", () => {
    expect(validatePeriod("2025-01-10", "2025-01-09")).toContain("début");
  });

  it("refuse les dates ISO invalides", () => {
    expect(parseIsoDate("2025-02-30")).toBeNull();
    expect(parseIsoDate("01/02/2025")).toBeNull();
    expect(validatePeriod("2025-13-01", "2025-13-02")).not.toBeNull();
  });

  it("calcule la période précédente de même durée", () => {
    expect(previousPeriod({ from: "2025-01-01", to: "2025-01-07" })).toEqual({
      from: "2024-12-25",
      to: "2024-12-31",
    });
    expect(addDays("2024-12-31", 1)).toBe("2025-01-01");
  });
});
