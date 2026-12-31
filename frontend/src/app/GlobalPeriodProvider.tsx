import { useCallback, useMemo, useState, type ReactNode } from "react";

import { DEFAULT_FROM, DEFAULT_TO } from "../utils/dates";
import type { PeriodParams } from "../types/api";
import { PeriodContext, type PeriodContextValue } from "./PeriodContext";

export function GlobalPeriodProvider({ children }: { children: ReactNode }) {
  const [period, setPeriodState] = useState<PeriodParams>({
    from: DEFAULT_FROM,
    to: DEFAULT_TO,
  });

  const setPeriod = useCallback((next: PeriodParams) => {
    setPeriodState(next);
  }, []);

  const resetPeriod = useCallback(() => {
    setPeriodState({ from: DEFAULT_FROM, to: DEFAULT_TO });
  }, []);

  const value = useMemo<PeriodContextValue>(
    () => ({ period, setPeriod, resetPeriod }),
    [period, setPeriod, resetPeriod],
  );

  return (
    <PeriodContext.Provider value={value}>{children}</PeriodContext.Provider>
  );
}
