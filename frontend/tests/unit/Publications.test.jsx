import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { mockGet, mockPost, mockRequest } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockPost: vi.fn(),
  mockRequest: vi.fn(),
}));

vi.mock("../../src/api.js", () => ({
  adminWorkspace: false,
  api: { get: mockGet, post: mockPost, request: mockRequest },
  message: (err) => err?.response?.data?.error?.message || err?.message || String(err),
}));

import { Editor, PublicationDetail, PublicationList } from "../../src/Publications.jsx";

beforeEach(() => {
  mockGet.mockReset();
  mockPost.mockReset();
  mockRequest.mockReset();
});

const tokenA = "a".repeat(64);
const tokenB = "b".repeat(64);

const draftReport = {
  id: "PUB-1",
  kind: "Report",
  state: "Draft",
  revision: 1,
  headline: "Exam outage review",
  body: "Service was restored after restart.",
  audience: "All",
  department: "",
  incident: "INC-OLD",
  pinned: false,
  notice_type: "Announcement",
  published_at: null,
  updated_at: "2026-12-31T10:00:00+00:00",
  report_fields: {
    service: "live_exam",
    area: "Old Hall",
    unique_reporters: 1,
    restored_at: "Unknown",
    verified_start: "10:00 UTC",
    root_cause: "Restart needed",
    resolution_actions: "Restarted service.",
    preventive_steps: "Added alerting.",
  },
};

describe("PublicationDetail", () => {
  it("renders friendly service label, Report kind (not Announcement badge), and unescaped area", async () => {
    mockGet.mockResolvedValue({
      data: {
        id: "PUB-1",
        kind: "Report",
        headline: "Exam outage review",
        body: "Service was restored after restart.",
        notice_type: "Restoration update",
        published_at: "2026-12-31T10:00:00+00:00",
        updated_at: "2026-12-31T10:00:00+00:00",
        report_fields: {
          service: "live_exam",
          area: "Lab A & B",
          unique_reporters: 4,
          restored_at: "Unknown",
          resolution_actions: "Restarted service.",
          preventive_steps: "Added alerting.",
        },
      },
    });
    render(
      <MemoryRouter initialEntries={["/reports/PUB-1"]}>
        <Routes>
          <Route path="/reports/:id" element={<PublicationDetail kind="Report" />} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByRole("heading", { name: "Exam outage review" })).toBeTruthy();
    expect(screen.getByText("Live exam system")).toBeTruthy();
    expect(screen.getByText("Lab A & B")).toBeTruthy();
    expect(screen.getByText("Report")).toBeTruthy();
    expect(screen.queryByText("Restoration update")).toBeNull();
  });

  it("fetches server facts for report previews, discards stale responses on edit, and sends preview_token on publish", async () => {
    const stale = Promise.withResolvers();
    mockPost
      .mockReturnValueOnce(stale.promise)
      .mockResolvedValueOnce({
        data: {
          revision: 1,
          preview_token: tokenB,
          values: {
            kind: "Report",
            headline: "Updated headline",
            body: draftReport.body,
            audience: "All",
            department: "",
            incident: "INC-NEW",
            pinned: false,
            expires_at: null,
            notice_type: "Announcement",
            report_fields: {
              verified_start: "10:00 UTC",
              root_cause: "Restart needed",
              resolution_actions: "Restarted service.",
              preventive_steps: "Added alerting.",
            },
          },
          report_facts: {
            service: "shared_lab",
            area: "Block C & D",
            unique_reporters: 5,
            restored_at: "Unknown",
          },
        },
      });
    mockRequest.mockResolvedValueOnce({ data: { id: "PUB-1", state: "Published", revision: 2 } });

    render(
      <MemoryRouter initialEntries={["/support/publications/PUB-1?kind=Report"]}>
        <Editor item={draftReport} refresh={vi.fn()} />
      </MemoryRouter>
    );
    fireEvent.change(screen.getByLabelText("Incident ID"), { target: { value: "INC-NEW" } });
    fireEvent.click(screen.getByRole("button", { name: "Preview publication" }));
    const firstSignal = mockPost.mock.lastCall[2].signal;
    expect(mockPost.mock.lastCall[0]).toBe("support/publications/preview/");

    fireEvent.change(screen.getByLabelText("Headline"), { target: { value: "Updated headline" } });
    expect(firstSignal.aborted).toBe(true);
    await act(async () => {
      stale.resolve({
        data: {
          revision: 1,
          preview_token: tokenA,
          values: { ...draftReport, report_fields: { verified_start: "10:00 UTC", root_cause: "x", resolution_actions: "y", preventive_steps: "z" } },
          report_facts: { service: "live_exam", area: "Old Hall", unique_reporters: 1, restored_at: "Unknown" },
        },
      });
    });
    expect(screen.queryByText("Old Hall")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Preview publication" }));
    expect(await screen.findByText("Block C & D")).toBeTruthy();
    expect(screen.getByText("5")).toBeTruthy();
    expect(screen.queryByText("Old Hall")).toBeNull();

    fireEvent.click(screen.getByRole("checkbox", { name: "I reviewed this public content and audience" }));
    fireEvent.click(screen.getByRole("button", { name: "Publish" }));
    await waitFor(() => expect(mockRequest).toHaveBeenCalledTimes(1));
    expect(mockRequest).toHaveBeenCalledWith(expect.objectContaining({
      method: "PATCH",
      url: "support/publications/PUB-1/",
      data: expect.objectContaining({
        action: "publish",
        expected_revision: 1,
        confirmed: true,
        preview_token: tokenB,
      }),
    }));
  });

  it("shows published date on notice correction preview and draft-specific archive copy", async () => {
    const publishedNotice = {
      id: "PUB-2",
      kind: "Notice",
      state: "Published",
      revision: 2,
      headline: "Library notice",
      body: "Maintenance tonight.",
      audience: "All",
      department: "",
      incident: "",
      pinned: false,
      notice_type: "Maintenance",
      published_at: "2026-12-30T10:00:00+00:00",
      updated_at: "2026-12-30T10:00:00+00:00",
    };
    const { unmount } = render(
      <MemoryRouter>
        <Editor item={publishedNotice} refresh={vi.fn()} />
      </MemoryRouter>
    );
    fireEvent.click(screen.getByRole("button", { name: "Preview publication" }));
    await screen.findByRole("heading", { name: "Preview" });
    expect(screen.queryByText("Draft")).toBeNull();
    unmount();

    render(
      <MemoryRouter>
        <Editor item={draftReport} refresh={vi.fn()} />
      </MemoryRouter>
    );
    expect(screen.getByText("Archived drafts cannot be published or edited again.")).toBeTruthy();
  });

  it("hides notice_type badges for reports in lists and clears formError on edit", async () => {
    mockGet.mockResolvedValue({
      data: {
        items: [{
          id: "PUB-9",
          kind: "Report",
          state: "Published",
          audience: "All",
          department: "",
          headline: "Campus Wi-Fi summary",
          notice_type: "Announcement",
          pinned: false,
          published_at: "2026-12-30T10:00:00+00:00",
        }],
        has_more: false,
      },
    });
    const { unmount } = render(
      <MemoryRouter initialEntries={["/support/publications?kind=Report"]}>
        <PublicationList editor />
      </MemoryRouter>
    );
    expect(await screen.findByText("Campus Wi-Fi summary")).toBeTruthy();
    expect(screen.queryByText("Announcement")).toBeNull();
    unmount();

    const { unmount: unmountReader } = render(
      <MemoryRouter initialEntries={["/reports"]}>
        <PublicationList kind="Report" />
      </MemoryRouter>
    );
    expect(await screen.findByText("Campus Wi-Fi summary")).toBeTruthy();
    expect(screen.queryByText("Announcement")).toBeNull();
    unmountReader();

    render(
      <MemoryRouter>
        <Editor item={{ ...draftReport, headline: "   " }} refresh={vi.fn()} />
      </MemoryRouter>
    );
    fireEvent.click(screen.getByRole("button", { name: "Preview publication" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Headline"), { target: { value: "Fixed headline" } });
    expect(screen.queryByText("Enter both a headline and public summary.")).toBeNull();
  });
});
