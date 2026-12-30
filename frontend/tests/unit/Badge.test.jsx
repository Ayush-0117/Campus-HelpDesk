import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Badge } from "../../src/Badge.jsx";

describe("Badge", () => {
  it("maps known status and priority labels to semantic tones", () => {
    render(<Badge value="Urgent" />);
    const el = screen.getByText("Urgent");
    expect(el.className).toBe("status");
    expect(el.getAttribute("data-tone")).toBe("urgent");
  });

  it("falls back to neutral for unknown labels and honors explicit tone/children", () => {
    const { rerender } = render(<Badge value="Custom State" />);
    expect(screen.getByText("Custom State").getAttribute("data-tone")).toBe("neutral");

    rerender(<Badge value="Open" tone="progress">Custom Label</Badge>);
    const custom = screen.getByText("Custom Label");
    expect(custom.getAttribute("data-tone")).toBe("progress");
  });
});
