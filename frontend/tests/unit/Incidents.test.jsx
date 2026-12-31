import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../../src/api.js", () => ({
  adminWorkspace: false,
  api: {
    get: vi.fn().mockImplementation(async (path) => {
      if (path === "support/agents/") return { data: [] };
      return {
        data: {
          id: "INC-LEGACY",
          title: "Legacy resolved incident",
          description: "Resolved before snapshot persistence.",
          category: "Network",
          state: "Resolved",
          revision: 3,
          service: "ordinary",
          severity: "minor",
          urgency: "routine",
          assignee_uuid: "",
          priority: null,
          saved_priority: null,
          priority_due: false,
          tickets: [],
        },
      };
    }),
    request: vi.fn(),
  },
  message: (err) => String(err),
}));

import { IncidentDetail } from "../../src/Incidents.jsx";

describe("IncidentDetail legacy priority guard", () => {
  it("renders Priority pending cleanly when a legacy resolved incident has priority: null", async () => {
    render(
      <MemoryRouter initialEntries={["/support/incidents/INC-LEGACY"]}>
        <Routes>
          <Route path="/support/incidents/:id" element={<IncidentDetail />} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByRole("heading", { name: "Legacy resolved incident" })).toBeTruthy();
    expect(screen.getByText("Priority pending")).toBeTruthy();
    expect(screen.getByText("No priority snapshot was recorded for this incident.")).toBeTruthy();
  });
});
