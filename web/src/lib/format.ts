// Display formatting in English (the API returns standard JSON numbers).

/** Number with a decimal point and ``decimals`` decimals; "n/a" when undefined. */
export function formatNumber(value: number | null | undefined, decimals: number): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "n/a";
  return value.toFixed(decimals).replace(/^-(0\.0*)$/, "$1");
}

/** Metric: 4 decimals, no scientific notation. */
export function formatMetric(value: number | null | undefined): string {
  return formatNumber(value, 4);
}

/** Gate-count ratio: "×1.00". */
export function formatFactor(value: number | null | undefined): string {
  return value === null || value === undefined || !Number.isFinite(value) ? "n/a" : `×${formatNumber(value, 2)}`;
}

/** Share as a percentage: "33.3%". */
export function formatPercent(value: number | null | undefined): string {
  return value === null || value === undefined || !Number.isFinite(value) ? "n/a" : `${formatNumber(100 * value, 1)}%`;
}

/** Local date and time, in English. API dates are UTC without a time zone. */
export function formatDateTime(iso: string): string {
  const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`);
  return date.toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" });
}
