/** Dates from the API are plain `YYYY-MM-DD` calendar days or ISO timestamps. */

/** "2026-12-14" → "Dec 14, 2026", without shifting across time zones. */
export function formatDay(value: string | undefined): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value ?? "");
  if (!match) {
    return "—";
  }
  const [, y, m, d] = match.map(Number);
  return new Intl.DateTimeFormat("en-US", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(y, m - 1, d, 12));
}

/** Local date and time for an ISO timestamp, e.g. "Dec 14, 9:30 AM". */
export function formatDateTime(value: string | undefined): string {
  const date = value ? new Date(value) : undefined;
  if (!date || Number.isNaN(date.getTime())) {
    return "—";
  }
  return new Intl.DateTimeFormat("en-US", {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}
