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

  it("restores the previous selection after hover", () => {
    const onSelect = vi.fn();
    render(
      <StudioProfiles
        branches={BRANCHES}
        values={VALUES}
        selectedConnectionId="c1"
        onSelectConnection={onSelect}
      />,
    );
    const point = screen.getByRole("button", { name: /c2:/ });
    fireEvent.mouseEnter(point);
    fireEvent.mouseLeave(point);
    expect(onSelect).toHaveBeenLastCalledWith("c1");
  });
});
