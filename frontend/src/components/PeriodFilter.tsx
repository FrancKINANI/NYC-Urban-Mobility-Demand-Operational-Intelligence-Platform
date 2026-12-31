import { useState, type FormEvent } from "react";

import { useGlobalPeriod } from "../hooks/useGlobalPeriod";
import {
  DATASET_MAX_DATE,
  DATASET_MIN_DATE,
  DEFAULT_FROM,
  DEFAULT_TO,
  validatePeriod,
} from "../utils/dates";

export function PeriodFilter() {
  const { period, setPeriod, resetPeriod } = useGlobalPeriod();
  const [draft, setDraft] = useState(period);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const validationError = validatePeriod(draft.from, draft.to);
    if (validationError) {
      setError(validationError);
      return;
    }
    setError(null);
    setPeriod(draft);
  };

  const onReset = () => {
    setDraft({ from: DEFAULT_FROM, to: DEFAULT_TO });
    setError(null);
    resetPeriod();
  };

  return (
    <form className="period-filter" onSubmit={onSubmit} aria-label="Filtre de période global">
      <div className="period-filter__fields">
        <label className="field field--compact">
          <span>Du</span>
          <input
            type="date"
            value={draft.from}
            min={DATASET_MIN_DATE}
            max={DATASET_MAX_DATE}
            onChange={(event) =>
              setDraft((current) => ({ ...current, from: event.target.value }))
            }
          />
        </label>
        <label className="field field--compact">
          <span>Au</span>
          <input
            type="date"
            value={draft.to}
            min={DATASET_MIN_DATE}
            max={DATASET_MAX_DATE}
            onChange={(event) =>
              setDraft((current) => ({ ...current, to: event.target.value }))
            }
          />
        </label>
        <button type="submit" className="button button--primary">
          Appliquer
        </button>
        <button type="button" className="button button--ghost" onClick={onReset}>
          Réinitialiser
        </button>
      </div>
      {error ? (
        <p className="period-filter__error" role="alert">
          {error}
        </p>
      ) : (
        <p className="period-filter__hint">
          Période active : {period.from} → {period.to} · 31 jours maximum
        </p>
      )}
    </form>
  );
}
