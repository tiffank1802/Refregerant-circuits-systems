// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { computeBranches } from "../state/branches";
import { StudioProfiles } from "./StudioProfiles";

const BRANCHES = computeBranches([
  { id: "c1", fromComponent: "evap", toComponent: "comp" },
  { id: "c2", fromComponent: "comp", toComponent: "cond" },
  { id: "pw", fromComponent: "ps", toComponent: "comp" },
]);

const VALUES = {
  c1: { p: 300_000, T: 280 },
  c2: { p: 1_200_000, T: 320 },
  pw: { E: 5_000 },
};

afterEach(() => {
  cleanup();
});

describe("StudioProfiles", () => {
  it("shows no values without a solve (empty values)", () => {
    render(
      <StudioProfiles
        branches={BRANCHES}
        values={{}}
        selectedConnectionId={null}
        onSelectConnection={() => undefined}
      />,
    );
    expect(screen.getByText("Run Solve to see connection profiles.")).toBeTruthy();
  });

  it("plots pressure by default and selects the connection on point hover", () => {
    const onSelect = vi.fn();
    render(
      <StudioProfiles
        branches={BRANCHES}
        values={VALUES}
        selectedConnectionId={null}
        onSelectConnection={onSelect}
      />,
    );
    expect(screen.getAllByText(/Pressure p \[kPa\]/).length).toBeGreaterThan(0);
    const point = screen.getByRole("button", { name: /c2:/ });
    fireEvent.mouseEnter(point);
    expect(onSelect).toHaveBeenCalledWith("c2");
    fireEvent.mouseLeave(point);
    expect(onSelect).toHaveBeenLastCalledWith(null);
  });

  it("focuses the clicked branch and restores the previous selection after hover", () => {
    const onSelect = vi.fn();
    render(
      <StudioProfiles
        branches={BRANCHES}
        values={VALUES}
        selectedConnectionId="c1"
        onSelectConnection={onSelect}
      />,
    );
    // Branche de c1 focalisée : les autres branches sont masquées.
    expect(screen.queryByRole("button", { name: /c2:/ })).toBeNull();
    const point = screen.getByRole("button", { name: /c1:/ });
    fireEvent.mouseEnter(point);
    fireEvent.mouseLeave(point);
    expect(onSelect).toHaveBeenLastCalledWith("c1");
  });

  it("offers derived CoolProp quantities and omits undefined points", () => {
    render(
      <StudioProfiles
        branches={BRANCHES}
        values={{
          c1: { p: 300_000, rho: 995.7 },
          c2: { p: 1_200_000, rho: null },
        }}
        selectedConnectionId={null}
        onSelectConnection={() => undefined}
      />,
    );
    const select = screen.getByRole("combobox", { name: /Quantity/ });
    expect(screen.getByRole("option", { name: /Density/ })).toBeTruthy();
    fireEvent.change(select, { target: { value: "rho" } });
    expect(screen.getByRole("button", { name: /c1:/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /c2:/ })).toBeNull();
  });
});
