export const CHART_COLORS = [
  "#0f766e",
  "#2563eb",
  "#d97706",
  "#7c3aed",
  "#dc2626",
  "#64748b",
  "#0891b2",
  "#4d7c0f",
];

export const CHART_GRID = "#e2e8f0";
export const CHART_AXIS = "#64748b";

export function chartColor(index: number): string {
  return CHART_COLORS[index % CHART_COLORS.length];
}
