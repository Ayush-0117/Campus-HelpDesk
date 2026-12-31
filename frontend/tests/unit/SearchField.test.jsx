import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SearchField } from "../../src/SearchField.jsx";

describe("SearchField", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it("debounces user input by 300 ms", () => {
    const onSearch = vi.fn();
    render(<SearchField label="Search tickets" value="" onSearch={onSearch} placeholder="Title" />);
    const input = screen.getByLabelText("Search tickets");
    fireEvent.change(input, { target: { value: "wifi" } });
    fireEvent.change(input, { target: { value: "wifi outage" } });
    expect(onSearch).not.toHaveBeenCalled();
    act(() => { vi.advanceTimersByTime(299); });
    expect(onSearch).not.toHaveBeenCalled();
    act(() => { vi.advanceTimersByTime(1); });
    expect(onSearch).toHaveBeenCalledTimes(1);
    expect(onSearch).toHaveBeenCalledWith("wifi outage");
  });

  it("syncs external value when unfocused", () => {
    const { rerender } = render(<SearchField label="Search" value="old" onSearch={() => {}} />);
    const input = screen.getByLabelText("Search");
    expect(input.value).toBe("old");
    rerender(<SearchField label="Search" value="new" onSearch={() => {}} />);
    expect(input.value).toBe("new");
  });

  it("syncs external URL changes even while focused (Back/Forward navigation)", () => {
    const { rerender } = render(<SearchField label="Search" value="first" onSearch={() => {}} />);
    const input = screen.getByLabelText("Search");
    input.focus();
    rerender(<SearchField label="Search" value="restored" onSearch={() => {}} />);
    expect(input.value).toBe("restored");
  });
});
