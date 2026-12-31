import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { api } from "../../src/api.js";
import { BatchWork } from "../../src/BatchWork.jsx";

vi.mock("../../src/api.js", () => ({
  api: { get: vi.fn(), request: vi.fn() },
  message: (failure) => failure.message,
}));

const incident = { id: "INC-1", revision: 4, state: "In Progress" };

beforeEach(() => {
  api.get.mockReset();
  api.request.mockReset().mockResolvedValue({ data: { batch_id: "BATCH-1" } });
});

afterEach(() => vi.useRealTimers());

async function reviewMembers(summary) {
  fireEvent.click(await screen.findByText(summary));
  fireEvent.click(screen.getByRole("checkbox", { name: "Confirm the reviewed member list" }));
}

it("closes an in-progress incident whose members are individually resolved", async () => {
  api.get.mockResolvedValue({ data: {
    preview_key: "closeout-preview", revision: 4, can_submit: true, blocked_reason: null,
    eligible: [], blocked: [], already_resolved: ["0042"],
  } });
  render(<BatchWork incident={{ ...incident, tickets: [{ id: "0042", status: "Resolved" }] }} refresh={vi.fn()} />);
  await reviewMembers("0 eligible · 0 blocked · 1 already resolved");
  fireEvent.change(screen.getByRole("textbox", { name: /resolution note/i }), {
    target: { value: "  Confirmed fictional closeout.  " },
  });
  const confirm = screen.getByRole("button", { name: "Confirm resolve" });
  await waitFor(() => expect(confirm.disabled).toBe(false));
  fireEvent.click(confirm);
  expect(api.request).toHaveBeenCalledWith(expect.objectContaining({
    method: "POST", url: "incidents/INC-1/resolve/",
    data: { expected_revision: 4, preview_key: "closeout-preview", resolution_note: "Confirmed fictional closeout." },
  }));
});

it("uses the start preview and command to resume an aborted partial start", async () => {
  api.get.mockResolvedValue({ data: {
    preview_key: "resume-preview", revision: 4, can_submit: true, blocked_reason: null,
    eligible: ["0043"], blocked: [], already_resolved: [],
  } });
  render(<BatchWork incident={{ ...incident, tickets: [
    { id: "0042", status: "In Progress" }, { id: "0043", status: "Open" },
  ] }} refresh={vi.fn()} />);
  await reviewMembers("1 eligible · 0 blocked · 0 already resolved");
  const confirm = screen.getByRole("button", { name: "Resume start" });
  await waitFor(() => expect(confirm.disabled).toBe(false));
  expect(api.get.mock.lastCall[0]).toBe("incidents/INC-1/start/");
  expect(screen.queryByRole("textbox", { name: /resolution note/i })).toBeNull();
  fireEvent.click(confirm);
  expect(api.request).toHaveBeenCalledWith(expect.objectContaining({
    method: "POST", url: "incidents/INC-1/start/",
    data: { expected_revision: 4, preview_key: "resume-preview", resolution_note: "" },
  }));
});

it("blocks submission when Frappe disallows start despite an Open member", async () => {
  api.get.mockResolvedValue({ data: {
    preview_key: "blocked-preview", revision: 4, can_submit: false, blocked_reason: "INCIDENT_LOCKED",
    eligible: ["0043"], blocked: [], already_resolved: [],
  } });
  render(<BatchWork incident={{ ...incident, tickets: [{ id: "0043", status: "Open" }] }} refresh={vi.fn()} />);
  await reviewMembers("1 eligible · 0 blocked · 0 already resolved");
  expect(screen.getByRole("button", { name: "Resume start" }).disabled).toBe(true);
  expect(api.request).not.toHaveBeenCalled();
});

it("requires review again after a changed member preview at the same incident revision", async () => {
  const data = {
    revision: 4, can_submit: true, blocked_reason: null, blocked: [], already_resolved: [],
  };
  api.get
    .mockResolvedValueOnce({ data: { ...data, preview_key: "before-change", eligible: ["0043"] } })
    .mockResolvedValueOnce({ data: { ...data, preview_key: "after-change", eligible: ["0043", "0044"] } });
  api.request.mockRejectedValueOnce(new Error("The selected tickets or incident changed."));
  render(<BatchWork incident={{ ...incident, state: "Open", tickets: [{ id: "0043", status: "Open" }] }} refresh={vi.fn()} />);
  await reviewMembers("1 eligible · 0 blocked · 0 already resolved");
  await waitFor(() => expect(screen.getByRole("button", { name: "Confirm start" }).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "Confirm start" }));
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "Reload incident" }));
  await screen.findByText("2 eligible · 0 blocked · 0 already resolved");
  expect(screen.getByRole("checkbox", { name: "Confirm the reviewed member list" }).checked).toBe(false);
  expect(screen.getByRole("button", { name: "Confirm start" }).disabled).toBe(true);
  expect(api.request).toHaveBeenCalledTimes(1);
});

const activeIncident = { ...incident, tickets: [], active_batch: "BATCH-1" };

function failedTickets(count) {
  return Array.from({ length: count }, (_, index) => ({
    ticket: String(index + 1).padStart(4, "0"), failure_code: "HISTORY_MISMATCH", attempts: 3,
  }));
}

function batchPage(failures, { failure_start, failure_limit }) {
  const end = failure_start + failure_limit;
  return { data: {
    state: "Active", target_status: "In Progress",
    counts: { Pending: 0, Succeeded: 101 - failures.length, Failed: failures.length },
    failures: failures.slice(failure_start, end),
    failures_truncated: end < failures.length,
  } };
}

function failureNav() {
  return within(screen.getByRole("navigation", { name: "Batch failure pages" }));
}

it("retries the 101st failed ticket and returns to the last available page", async () => {
  let failures = failedTickets(101);
  api.get.mockImplementation(async (path, { params }) => path === "tickets/0101/"
    ? { data: { status: "Open", revision: 2 } }
    : batchPage(failures, params));
  api.request.mockImplementationOnce(async () => {
    failures = failures.slice(0, -1);
    return { data: { outcome: "Pending" } };
  });
  render(<BatchWork incident={activeIncident} refresh={vi.fn()} />);
  await screen.findByText(/^Ticket 0001 /);
  fireEvent.click(failureNav().getByRole("button", { name: "Next" }));
  await screen.findByText(/^Ticket 0051 /);
  fireEvent.click(failureNav().getByRole("button", { name: "Next" }));
  await screen.findByText(/^Ticket 0101 /);
  expect(failureNav().getByText("Page 3")).toBeTruthy();
  expect(screen.getByText(/Failed 101/)).toBeTruthy();
  expect(screen.getAllByRole("button", { name: "Retry item" })).toHaveLength(1);
  fireEvent.click(screen.getByRole("button", { name: "Retry item" }));
  await screen.findByText("Current status: Open (revision 2)");
  fireEvent.change(screen.getByLabelText("Retry reason"), { target: { value: "Fictional correction confirmed." } });
  fireEvent.click(screen.getByRole("button", { name: "Confirm retry" }));
  expect(api.request).toHaveBeenCalledWith(expect.objectContaining({
    method: "POST", url: "incidents/INC-1/batches/BATCH-1/retry-item/",
    data: { ticket_id: "0101", expected_revision: 2, reason: "Fictional correction confirmed." },
  }));
  await screen.findByText(/^Ticket 0051 /);
  expect(failureNav().getByText("Page 2")).toBeTruthy();
  expect(failureNav().getByRole("button", { name: "Next" }).disabled).toBe(true);
  fireEvent.click(failureNav().getByRole("button", { name: "Previous" }));
  await screen.findByText(/^Ticket 0001 /);
  expect(screen.getByText(/Failed 100/)).toBeTruthy();
});

it("cancels stale page and ticket reads when navigating during a slow response", async () => {
  const failures = failedTickets(101);
  const secondPage = Promise.withResolvers();
  const ticket = Promise.withResolvers();
  api.get.mockImplementation((path, { params }) => {
    if (path === "tickets/0001/") return ticket.promise;
    if (params.failure_start === 50) return secondPage.promise;
    return Promise.resolve(batchPage(failures, params));
  });
  render(<BatchWork incident={activeIncident} refresh={vi.fn()} />);
  await screen.findByText(/^Ticket 0001 /);
  fireEvent.click(screen.getAllByRole("button", { name: "Retry item" })[0]);
  const ticketSignal = api.get.mock.lastCall[1].signal;
  fireEvent.click(failureNav().getByRole("button", { name: "Next" }));
  await screen.findByText("Loading batch failures…");
  const pageSignal = api.get.mock.lastCall[1].signal;
  expect(ticketSignal.aborted).toBe(true);
  expect(screen.queryByText(/^Ticket 0001 /)).toBeNull();

  fireEvent.click(failureNav().getByRole("button", { name: "Previous" }));
  await screen.findByText(/^Ticket 0001 /);
  expect(pageSignal.aborted).toBe(true);
  await act(async () => {
    secondPage.resolve(batchPage(failures, { failure_start: 50, failure_limit: 50 }));
    ticket.resolve({ data: { status: "Open", revision: 1 } });
  });
  expect(failureNav().getByText("Page 1")).toBeTruthy();
  expect(screen.queryByText(/^Ticket 0051 /)).toBeNull();
  expect(screen.queryByRole("button", { name: "Confirm retry" })).toBeNull();
});

it.each(["403", "Completed"])("stops batch polling on %s", async (outcome) => {
  vi.useFakeTimers();
  const page = batchPage(failedTickets(101), { failure_start: 0, failure_limit: 50 });
  const finished = vi.fn();
  api.get.mockResolvedValueOnce(page);
  if (outcome === "403") {
    api.get.mockRejectedValueOnce({ response: { status: 403 } });
  } else {
    api.get.mockResolvedValueOnce({ data: { ...page.data, state: "Completed" } });
  }
  await act(async () => render(<BatchWork incident={activeIncident} refresh={finished} />));
  await act(async () => vi.advanceTimersByTimeAsync(2000));
  if (outcome === "403") {
    expect(screen.getByRole("alert").textContent).toContain("Access to this batch is no longer available.");
    expect(screen.queryByRole("button", { name: "Retry item" })).toBeNull();
    expect(screen.getByRole("button", { name: "Reconcile batch" }).disabled).toBe(true);
  }
  await act(async () => vi.advanceTimersByTimeAsync(30_000));
  expect(api.get).toHaveBeenCalledTimes(2);
  expect(finished).toHaveBeenCalledTimes(outcome === "Completed" ? 1 : 0);
});

it("allows canceling a failed ticket-revision lookup on a batch failure row", async () => {
  const page = batchPage(failedTickets(1), { failure_start: 0, failure_limit: 50 });
  api.get.mockImplementation((path) => path === "tickets/0001/"
    ? Promise.reject(new Error("Lookup failed."))
    : Promise.resolve(page));
  render(<BatchWork incident={activeIncident} refresh={vi.fn()} />);
  await screen.findByText(/^Ticket 0001 /);
  fireEvent.click(screen.getByRole("button", { name: "Retry item" }));
  await screen.findByRole("alert");
  expect(screen.queryByRole("button", { name: "Confirm retry" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("alert")).toBeNull();
});
