// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { ModelJson } from "../state/modeler";
import {
  listSweepOutputs,
  listSweepVariables,
  type SweepPointResult,
} from "../state/sweep";
import { SweepChart } from "./StudioSweep";

const MODEL: ModelJson = {
  components: [
    { id: "compressor", type: "Compressor", parameters: { eta_s: 0.7 } },
    { id: "evaporator", type: "SimpleHeatExchanger" },
  ],
  connections: [
    {
      id: "evap_outlet",
      from: { component: "evaporator", port: "out1" },
      to: { component: "compressor", port: "in1" },
      specifications: { T: 278.15 },
    },
  ],
  performance: [
    {
      id: "COP",
      numerator: { component: "evaporator", quantity: "Q" },
      denominator: [{ component: "compressor", quantity: "P" }],
    },
  ],
};

function point(index: number, eta: number, cop: number | null): SweepPointResult {
  const ok = cop !== null;
  return {
    index,
    value: eta,
    status: ok ? "ok" : "not_converged",
    reason: ok ? null : "TESPy solver did not converge",
    connections: {},
    components: {},
    performance: ok ? { COP: cop } : {},
  };
}

afterEach(() => {
  cleanup();
});

describe("SweepChart", () => {
  const variable = listSweepVariables(MODEL, null)[0]!;
  const copOutput = listSweepOutputs(MODEL, null).find((o) => o.key === "performance:COP")!;

  it("breaks the curve at failed points, with the status on the gap marker", () => {
    const points = [
      point(0, 0.7, 3.9),
      point(1, 0.65, 3.7),
      point(2, 0.01, null),
      point(3, 0.7, 3.9),
      point(4, 0.75, 4.1),
    ];
    const { container } = render(
      <SweepChart points={points} variable={variable} output={copOutput} />,
    );
    // Deux segments disjoints (avant/après l'échec), jamais de traversée.
    expect(container.querySelectorAll("polyline")).toHaveLength(2);
    const failed = container.querySelectorAll(".studio-sweep-failed");
    expect(failed).toHaveLength(1);
    expect(failed[0]?.textContent).toContain("not_converged");
    expect(screen.getByText(/COP \[—\]/)).toBeTruthy();
  });

  it("shows no curve and an explicit message when every point failed", () => {
    const points = [point(0, 0.01, null), point(1, 0.02, null)];
    const { container } = render(
      <SweepChart points={points} variable={variable} output={copOutput} />,
    );
    expect(container.querySelectorAll("polyline")).toHaveLength(0);
    expect(container.querySelectorAll(".studio-sweep-failed")).toHaveLength(2);
    expect(screen.getByText("No ok point for this output yet")).toBeTruthy();
  });
});
