/** Presentation helpers for values coming from the API. */
import type { AuditEvent } from "../api/types";

export type Tone = "positive" | "attention" | "critical" | "info" | "neutral";

const TONES: Record<string, Tone> = {
  SUBMITTED: "info",
  IN_REVIEW: "info",
  INFO_REQUESTED: "attention",
  RECOMMENDED: "neutral",
  APPROVED: "positive",
  DENIED: "critical",
  ACTIVE: "positive",
  EXPIRED: "attention",
  SUSPENDED: "critical",
  PENDING: "attention",
  CLEAR: "positive",
  FLAGGED: "critical",
};

/** Visual tone for a status; unknown values are neutral. */
export function toneOf(value: string | undefined): Tone {
  return (value && TONES[value]) || "neutral";
}

/** "IN_REVIEW" → "In review"; missing values → "Unknown". */
export function humanize(value: string | undefined): string {
  const sentence = (value ?? "").toLowerCase().split(/[_\s]+/).filter(Boolean).join(" ");
  return sentence ? sentence.charAt(0).toUpperCase() + sentence.slice(1) : "Unknown";
}

/** Up to two initials, e.g. "Ada Lovelace" → "AL"; "—" when nothing usable. */
export function initialsOf(name: string | undefined): string {
  const letters = (name ?? "")
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase());
  return letters.length > 0 ? letters.join("") : "—";
}

export function formatMoney(cents: number): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(cents / 100);
}

function showValue(value: unknown): string {
  if (typeof value === "boolean") {
    return value ? "yes" : "no";
  }
  return typeof value === "string" && /^[A-Z_]+$/.test(value) ? humanize(value) : String(value);
}

/** One line per changed field: "Education hours: 0 → 180". */
export function describeChanges(changes: AuditEvent["changes"]): string[] {
  return Object.entries(changes ?? {}).map(
    ([field, [before, after]]) => `${humanize(field)}: ${showValue(before)} → ${showValue(after)}`,
  );
}
