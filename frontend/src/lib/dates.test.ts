import { describe, expect, it } from "vitest";
import { formatDateTime, formatDay } from "./dates";

describe("dates", () => {
  it("keeps the calendar day", () => {
    expect(formatDay("2026-12-14")).toBe("Dec 14, 2026");
    expect(formatDay("2027-01-01")).toBe("Jan 1, 2027");
  });
  it("shows a dash for missing or unreadable values", () => {
    expect(formatDay(undefined)).toBe("—");
    expect(formatDateTime("not a date")).toBe("—");
  });
});
