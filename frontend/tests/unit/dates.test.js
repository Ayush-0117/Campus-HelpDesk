import { describe, expect, it } from "vitest";
import { formatLocalDate, parsePage, toIsoOrNull } from "../../src/dates.js";

describe("dates utilities", () => {
  it("handles empty and invalid dates safely", () => {
    expect(formatLocalDate("")).toBe("Unknown");
    expect(formatLocalDate("not-a-date", "N/A")).toBe("N/A");
    expect(formatLocalDate("2026-12-30T10:00:00Z")).not.toBe("Unknown");
  });

  it("converts valid local values to ISO and invalid values to null", () => {
    expect(toIsoOrNull("")).toBeNull();
    expect(toIsoOrNull("invalid-value")).toBeNull();
    expect(toIsoOrNull("2026-12-30T10:00:00Z")).toBe("2026-12-30T10:00:00.000Z");
  });

  it("parses valid positive integer pages and defaults otherwise", () => {
    expect(parsePage(new URLSearchParams(""))).toBe(1);
    expect(parsePage(new URLSearchParams("page=abc"))).toBe(1);
    expect(parsePage(new URLSearchParams("page=0"))).toBe(1);
    expect(parsePage(new URLSearchParams("page=-2"))).toBe(1);
    expect(parsePage(new URLSearchParams("page=1.5"))).toBe(1);
    expect(parsePage(new URLSearchParams("page=3"))).toBe(3);
  });
});
