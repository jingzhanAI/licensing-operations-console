import { describe, expect, it } from "vitest";
import { describeChanges, formatMoney, humanize, initialsOf, toneOf } from "./labels";

describe("labels", () => {
  it("turns codes into words", () => {
    expect(humanize("INFO_REQUESTED")).toBe("Info requested");
    expect(humanize(undefined)).toBe("Unknown");
    expect(toneOf("SOMETHING_NEW")).toBe("neutral");
    expect(initialsOf("Ada Kestrel")).toBe("AK");
    expect(formatMoney(18500)).toBe("$185.00");
  });
  it("describes audit changes, including falsy values", () => {
    expect(
      describeChanges({
        fee_paid: [false, true],
        education_hours: [0, 180],
        background_check: ["PENDING", "CLEAR"],
      }),
    ).toEqual(["Fee paid: no → yes", "Education hours: 0 → 180", "Background check: Pending → Clear"]);
    expect(describeChanges(undefined)).toEqual([]);
  });
});
