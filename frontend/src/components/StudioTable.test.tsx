// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StudioTable, formatStudioNumber } from "./StudioTable";

const COLUMNS = [
  { key: "T", header: "T", unit: "K", numeric: true },
  { key: "p", header: "p", unit: "Pa", numeric: true },
];

const ROWS = [
  { id: "c1", label: "c1", values: { T: 350, p: 101325 } },
  { id: "c2", label: "c2", values: { T: null, p: 200000 } },
];

afterEach(() => {
  cleanup();
});

describe("formatStudioNumber", () => {
  it("renders a dash for missing values", () => {
    expect(formatStudioNumber(null)).toBe("—");
    expect(formatStudioNumber(undefined)).toBe("—");
  });

  it("caps at 6 significant digits with a locale decimal separator", () => {
    const locale = navigator.language || "fr-FR";
    const rendered = formatStudioNumber(101325.0);
    const expected = new Intl.NumberFormat(locale, {
      maximumSignificantDigits: 6,
      minimumSignificantDigits: 1,
    }).format(101325.0);
    expect(rendered).toBe(expected);
  });
});

describe("StudioTable", () => {
  it("shows units in the header row and a dash for missing values", () => {
    render(
      <StudioTable caption="Connections" firstColumnHeader="connection" columns={COLUMNS} rows={ROWS} />,
    );
    expect(screen.getByText("T [K]")).toBeTruthy();
    expect(screen.getByText("p [Pa]")).toBeTruthy();
    expect(screen.getByText("—")).toBeTruthy();
  });

  it("selects a cell on click and copies TSV on Ctrl+C", () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(async () => undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });
    render(
      <StudioTable caption="Connections" firstColumnHeader="connection" columns={COLUMNS} rows={ROWS} />,
    );
    const cell = screen.getByText("c1");
    fireEvent.pointerDown(cell);
    fireEvent.keyDown(cell, { key: "ArrowRight", shiftKey: true });
    fireEvent.keyDown(cell, { key: "ArrowRight", shiftKey: true });
    fireEvent.keyDown(cell, { key: "c", ctrlKey: true });
    expect(writeText).toHaveBeenCalledTimes(1);
    const fmt = (n: number): string =>
      new Intl.NumberFormat(navigator.language || "fr-FR", {
        maximumSignificantDigits: 6,
        minimumSignificantDigits: 1,
        useGrouping: false,
      }).format(n);
    expect(String(writeText.mock.calls[0]?.[0])).toBe(`c1\t${fmt(350)}\t${fmt(101325)}`);
  });

  it("extends the selection with Shift+Arrow keys", () => {
    render(
      <StudioTable caption="Connections" firstColumnHeader="connection" columns={COLUMNS} rows={ROWS} />,
    );
    const first = screen.getByText("c1");
    fireEvent.focus(first);
    fireEvent.keyDown(first, { key: "ArrowRight", shiftKey: true });
    expect(screen.getByText("2 cells selected — Ctrl+C to copy")).toBeTruthy();
  });
});
