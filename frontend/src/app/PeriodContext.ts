import { createContext } from "react";

import type { PeriodParams } from "../types/api";

export interface PeriodContextValue {
  period: PeriodParams;
  setPeriod: (period: PeriodParams) => void;
  resetPeriod: () => void;
}

export const PeriodContext = createContext<PeriodContextValue | null>(null);
