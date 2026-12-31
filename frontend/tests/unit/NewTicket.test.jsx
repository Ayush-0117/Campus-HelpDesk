import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { api } from "../../src/api.js";
import { AccountContext } from "../../src/auth.js";
import { NewTicket } from "../../src/NewTicket.jsx";

vi.mock("../../src/api.js", () => ({
  api: { get: vi.fn(), post: vi.fn() },
  message: (error) => error.message,
}));

const account = { uuid: "student-one", email: "student01@example.com" };
const category = "Academic Systems";
const slot = `campus-submission:${account.uuid}:new`;
const existingKey = "7f2365be-08b8-449f-b971-1e3293228f8c";
const otherKey = "4f93a969-9191-4c13-b78c-5c488593257b";
const invalid = { message: "Category is unavailable.", response: { status: 400 } };

beforeEach(() => {
  sessionStorage.clear();
  api.get.mockReset().mockResolvedValue({ data: [{ name: category, subcategories: [] }] });
  api.post.mockReset();
  vi.stubGlobal("URL", class extends URL {
    static createObjectURL() { return "blob:fictional-image"; }
    static revokeObjectURL() {}
  });
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function deferPost() {
  const pending = Promise.withResolvers();
  api.post.mockReturnValueOnce(pending.promise);
  return pending;
}

async function openForm(path = "/tickets/new", user = account) {
  const view = render(
    <MemoryRouter initialEntries={[path]}>
      <AccountContext.Provider value={user}>
        <Routes>
          <Route path="/tickets/new" element={<NewTicket />} />
          <Route path="/tickets/:id" element={<h1>Ticket detail</h1>} />
        </Routes>
      </AccountContext.Provider>
    </MemoryRouter>,
  );
  await screen.findByRole("option", { name: category });
  return view;
}

function submitReport(title = "Fictional portal issue") {
  fireEvent.change(screen.getByLabelText("Title"), { target: { value: title } });
  fireEvent.change(screen.getByLabelText("Description"), { target: { value: "A fictional campus service is unavailable." } });
  fireEvent.change(screen.getByLabelText("Category", { exact: true }), { target: { value: category } });
  fireEvent.click(screen.getByRole("button", { name: "Submit ticket" }));
  return api.post.mock.lastCall[2].headers["Idempotency-Key"];
}

function chooseImages(...names) {
  fireEvent.change(screen.getByLabelText("Choose images"), {
    target: { files: names.map((name) => new File(["test image"], name, { type: "image/png" })) },
  });
}

it.each(["older response first", "newer response first", "older request rejected"])(
  "preserves the newer recovery key when the %s",
  async (order) => {
    const first = deferPost();
    const firstView = await openForm();
    const oldKey = submitReport("Original fictional issue");
    firstView.unmount();

    const second = deferPost();
    const secondView = await openForm();
    fireEvent.click(screen.getByRole("button", { name: "Start a separate report" }));
    const newKey = submitReport("Separate fictional issue");
    expect(newKey).not.toBe(oldKey);
    expect(sessionStorage.getItem(slot)).toBe(newKey);

    const loseNewResponse = () => act(() => second.reject(new Error("Response lost.")));
    if (order === "newer response first") await loseNewResponse();
    await act(() => {
      if (order === "older request rejected") first.reject(invalid);
      else first.resolve({ data: { id: "0041" } });
    });
    if (order !== "newer response first") await loseNewResponse();
    expect(sessionStorage.getItem(slot)).toBe(newKey);

    secondView.unmount();
    await openForm();
    api.get.mockResolvedValueOnce({ data: { id: "0042" } });
    fireEvent.click(screen.getByRole("button", { name: "Check previous submission" }));
    const open = await screen.findByRole("link", { name: "Open ticket" });
    expect(api.get).toHaveBeenLastCalledWith("tickets/submission/", {
      headers: { "Idempotency-Key": newKey },
    });
    expect(open.getAttribute("href")).toBe("/tickets/0042");
    fireEvent.click(open);
    expect(sessionStorage.getItem(slot)).toBeNull();
  },
);

it("keeps the pending key and stops before uploading when the create response arrives after unmount", async () => {
  const pending = deferPost();
  api.post.mockResolvedValue({ data: { id: "FILE1" } });
  const view = await openForm();
  chooseImages("queued.png");
  const key = submitReport();
  view.unmount();
  await act(() => pending.resolve({ data: { id: "0041" } }));

  expect(api.post).toHaveBeenCalledTimes(1);
  expect(sessionStorage.getItem(slot)).toBe(key);
});

it.each([false, true])("handles definitive validation errors with prior recovery set to %s", async (hasRecovery) => {
  if (hasRecovery) sessionStorage.setItem(slot, existingKey);
  api.post.mockRejectedValueOnce(invalid);
  await openForm();
  const key = submitReport();
  await screen.findByRole("alert");

  if (hasRecovery) expect(key).toBe(existingKey);
  expect(sessionStorage.getItem(slot)).toBe(hasRecovery ? existingKey : null);
});

it("reuses the saved follow-up key and isolates it by requester and resolved parent", async () => {
  const followUpSlot = `campus-submission:${account.uuid}:0041`;
  sessionStorage.setItem(followUpSlot, existingKey);
  sessionStorage.setItem(slot, otherKey);
  const otherParent = await openForm("/tickets/new?follow_up_of=0042");
  expect(screen.queryByRole("button", { name: "Check previous submission" })).toBeNull();
  otherParent.unmount();
  const otherAccount = await openForm("/tickets/new?follow_up_of=0041", {
    uuid: "student-two", email: "student02@example.com",
  });
  expect(screen.queryByRole("button", { name: "Check previous submission" })).toBeNull();
  otherAccount.unmount();

  api.post.mockResolvedValueOnce({ data: { id: "0043" } });
  await openForm("/tickets/new?follow_up_of=0041");
  expect(submitReport()).toBe(existingKey);
  await screen.findByRole("heading", { name: "Ticket detail" });
  expect(api.post.mock.lastCall[1].follow_up_of).toBe("0041");
  expect(sessionStorage.getItem(followUpSlot)).toBeNull();
  expect(sessionStorage.getItem(slot)).toBe(otherKey);
});

it("retries only the failed image on a recovered ticket and leaves a newer key intact", async () => {
  sessionStorage.setItem(slot, existingKey);
  await openForm();
  api.get.mockResolvedValueOnce({ data: { id: "0041" } });
  fireEvent.click(screen.getByRole("button", { name: "Check previous submission" }));
  await screen.findByRole("link", { name: "Open ticket" });
  chooseImages("first.png", "second.png");

  api.post
    .mockResolvedValueOnce({ data: { id: "FILE1" } })
    .mockRejectedValueOnce(new Error("Upload interrupted."))
    .mockResolvedValueOnce({ data: { id: "FILE2" } });
  fireEvent.click(screen.getByRole("button", { name: "Retry images" }));
  await screen.findByText("Upload interrupted.");
  expect(sessionStorage.getItem(slot)).toBe(existingKey);

  sessionStorage.setItem(slot, otherKey);
  fireEvent.click(screen.getByRole("button", { name: "Retry images" }));
  await screen.findByRole("heading", { name: "Ticket detail" });
  const uploads = api.post.mock.calls.map(([path, body]) => ({
    path, file: body.get("file").name, id: body.get("upload_id"),
  }));
  expect(uploads.map((item) => item.path)).toEqual(Array(3).fill("tickets/0041/files/"));
  expect(uploads.map((item) => item.file)).toEqual(["first.png", "second.png", "second.png"]);
  expect(uploads[2]).toEqual(uploads[1]);
  expect(sessionStorage.getItem(slot)).toBe(otherKey);
});

it("reuses the same key for an in-page retry when session storage is blocked", async () => {
  const unavailable = () => { throw new Error("Storage disabled"); };
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(unavailable);
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(unavailable);
  api.post.mockRejectedValueOnce(new Error("Response lost.")).mockResolvedValueOnce({ data: { id: "0041" } });
  await openForm();
  const firstKey = submitReport();
  await screen.findByRole("alert");
  expect(submitReport()).toBe(firstKey);
  await screen.findByRole("heading", { name: "Ticket detail" });
});

it("clears field errors when starting a separate report and updates copy after removing the last failed image", async () => {
  sessionStorage.setItem(slot, existingKey);
  api.post.mockRejectedValueOnce({
    message: "Check fields.",
    response: { status: 400, data: { error: { fields: { title: ["Invalid title."] } } } },
  });
  const first = await openForm();
  submitReport("Bad title");
  await screen.findByRole("alert");
  expect(screen.getByLabelText("Title").getAttribute("aria-invalid")).toBe("true");
  fireEvent.click(screen.getByRole("button", { name: "Start a separate report" }));
  expect(screen.getByLabelText("Title").getAttribute("aria-invalid")).toBeNull();
  expect(screen.getByLabelText("Title").getAttribute("aria-describedby")).toBe("title-count");
  first.unmount();

  sessionStorage.setItem(slot, existingKey);
  api.post.mockReset();
  await openForm("/tickets/new");
  api.get.mockResolvedValueOnce({ data: { id: "0041" } });
  fireEvent.click(screen.getByRole("button", { name: "Check previous submission" }));
  await screen.findByRole("link", { name: "Open ticket" });
  chooseImages("only.png");
  api.post.mockRejectedValueOnce(new Error("Upload failed."));
  fireEvent.click(screen.getByRole("button", { name: "Retry images" }));
  await screen.findByText(/retry the remaining images/i);
  fireEvent.click(screen.getByRole("button", { name: "Remove only.png" }));
  await screen.findByText("Ticket 0041 is saved. Open the ticket to view it.");
  expect(screen.getByRole("button", { name: "Retry images" }).disabled).toBe(true);
});
