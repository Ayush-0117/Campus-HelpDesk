import { describe, expect, it } from "vitest";
import { newRequestId } from "../../src/requestId.js";

const UUID_V4_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

describe("newRequestId", () => {
  it("generates unique RFC 4122 v4 UUIDs", () => {
    const ids = new Set(Array.from({ length: 20 }, () => newRequestId()));
    expect(ids.size).toBe(20);
    for (const id of ids) {
      expect(id).toMatch(UUID_V4_RE);
    }
  });
});
