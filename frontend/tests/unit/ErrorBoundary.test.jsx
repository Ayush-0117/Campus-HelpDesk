import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ErrorBoundary } from "../../src/ErrorBoundary.jsx";

function Boom({ message = "Boom" }) {
  throw new Error(message);
}

describe("ErrorBoundary", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.spyOn(console, "error").mockImplementation(() => {});
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders children when no error occurs", () => {
    render(<ErrorBoundary><p>Healthy view</p></ErrorBoundary>);
    expect(screen.getByText("Healthy view")).toBeTruthy();
  });

  it("renders a single heading alert card on generic error", () => {
    render(<ErrorBoundary outer home="/tickets"><Boom message="Render crash" /></ErrorBoundary>);
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { name: "Something went wrong" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Go to home" }).getAttribute("href")).toBe("/tickets");
  });

  it("shows stale-chunk copy and respects the 10-second reload cooldown", () => {
    sessionStorage.setItem("campus-chunk-reload", String(Date.now()));
    render(<ErrorBoundary><Boom message="Failed to fetch dynamically imported module: /assets/chunk.js" /></ErrorBoundary>);
    expect(screen.getByText(/newer version of this page/i)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Reload page" })).toBeTruthy();
  });
});
