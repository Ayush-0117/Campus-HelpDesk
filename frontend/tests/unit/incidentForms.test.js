import { describe, expect, it } from "vitest";
import { flattenFieldErrors } from "../../src/incidentForms.js";

describe("flattenFieldErrors", () => {
  it("flattens flat and nested DRF validation error shapes without [object Object]", () => {
    expect(flattenFieldErrors({ title: ["Required."] })).toEqual(["Required."]);
    const nested = flattenFieldErrors({
      values: {
        report_fields: { root_cause: ["Enter root cause."] },
        headline: ["Too short."],
      },
      override: { expires_at: ["Must be in the future."] },
    });
    expect(nested.join(" ")).not.toContain("[object Object]");
    expect(nested.join(" ")).toContain("Enter root cause.");
    expect(nested.join(" ")).toContain("Too short.");
    expect(nested.join(" ")).toContain("Must be in the future.");
  });
});
