// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { OpenFlumeWasm } from "./OpenFlumeWasm";
import type { TesrustSolveResult } from "../wasm/tesrust";

const CANNED: TesrustSolveResult = {
  ok: true,
  status: "Ok",
  connections: [
    { label: "4", m: 1, p_bar: 0.087, h_kj: 400 },
    { label: "1", m: 1, p_bar: 0.087, h_kj: 2500 },
    { label: "2", m: 1, p_bar: 0.115, h_kj: 2900 },
    { label: "3", m: 1, p_bar: 0.115, h_kj: 420 },
    { label: "4b", m: 1, p_bar: 0.087, h_kj: 400 },
  ],
  circuit_svg: '<svg data-testid="circuit-svg"></svg>',
  ph_svg: "",
  ts_svg: "",
};

afterEach(() => {
  cleanup();
});

describe("OpenFlumeWasm", () => {
  it("runs the tesrust WASM solve on mount and shows COP in Results", async () => {
    const solve = vi.fn(async (_payload: unknown) => CANNED);
    render(<OpenFlumeWasm onExit={() => undefined} solve={solve} />);
    expect(solve).toHaveBeenCalled();
    const payload = solve.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(payload["Network"]).toMatchObject({ backend: "IF97" });

    fireEvent.click(screen.getByRole("tab", { name: "Results" }));
    // Q défaut 1000 kW, échelle depuis q_ref = 2.1 MW -> COP 5.250.
    expect(await screen.findByText(/5\.250/)).toBeTruthy();
    expect(screen.getByText("simple_stage — vapour compression")).toBeTruthy();
  });

  it("shows the build instruction when the WASM module is missing", async () => {
    const solve = async (): Promise<TesrustSolveResult> => {
      throw new Error("tesrust.wasm introuvable (HTTP 404) — construisez-le : scripts/build-tesrust-wasm.sh");
    };
    render(<OpenFlumeWasm onExit={() => undefined} solve={solve} />);
    expect(await screen.findByText(/tesrust\.wasm introuvable/)).toBeTruthy();
  });
});
