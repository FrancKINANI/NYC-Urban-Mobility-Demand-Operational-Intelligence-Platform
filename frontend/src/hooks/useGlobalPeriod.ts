import { useContext } from "react";

import { PeriodContext, type PeriodContextValue } from "../app/PeriodContext";

export function useGlobalPeriod(): PeriodContextValue {
  const context = useContext(PeriodContext);
  if (!context) {
    throw new Error("useGlobalPeriod doit être utilisé dans GlobalPeriodProvider.");
  }
  return context;
}
