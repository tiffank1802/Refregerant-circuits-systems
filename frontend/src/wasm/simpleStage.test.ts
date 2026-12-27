import { describe, expect, it } from "vitest";

import type { TesrustSolveResult } from "./tesrust";
import { interpretSimpleStage, simpleStageTesrustNetwork } from "./simpleStage";

const CONDITIONS = { T_evap_K: 278.15, T_cond_K: 318.15, Q_evap_W: 1e6 };

describe("simpleStageTesrustNetwork", () => {
  it("mirrors the backend reference network (components, specs, IF97 water)", () => {
    const net = simpleStageTesrustNetwork(CONDITIONS, 0.7);
    expect(net["Network"]).toMatchObject({ backend: "IF97" });
    const components = net["Component"] as Record<string, Record<string, unknown>>;
    expect(components["compressor"]).toMatchObject({
      class: "Compressor",
      params: { eta_s: 0.7 },
    });
    expect(components["evaporator"]).toMatchObject({
      class: "SimpleHeatExchanger",
      params: { pr: 1 },
    });
    expect(components["cycle closer"]).toMatchObject({ class: "CycleCloser" });
    expect(components["expansion valve"]).toMatchObject({ class: "Valve" });

    const connections = net["Connection"] as Record<string, Record<string, unknown>>;
    expect(connections["1"]).toMatchObject({
      source_comp: "evaporator",
      target_comp: "compressor",
      t_spec: 278.15,
      x_spec: 1,
      fluid: { water: 1 },
      spec: { t: true, x: true, m: false },
    });
    expect(connections["3"]).toMatchObject({ t_spec: 318.15, x_spec: 0 });
    expect(connections["4"]).toMatchObject({
      source_comp: "cycle closer",
      target_comp: "evaporator",
      m: 1,
      spec: { m: true },
    });
    for (const conn of Object.values(connections)) {
      expect(conn["fluid"]).toEqual({ water: 1 });
    }
  });

  it("rejects infeasible conditions like the backend", () => {
    expect(() => simpleStageTesrustNetwork(CONDITIONS, 0)).toThrow(/eta_is/);
    expect(() => simpleStageTesrustNetwork({ ...CONDITIONS, Q_evap_W: 0 }, 0.7)).toThrow(/Q_evap_W/);
    expect(() =>
      simpleStageTesrustNetwork({ ...CONDITIONS, T_cond_K: CONDITIONS.T_evap_K }, 0.7),
    ).toThrow(/T_cond_K/);
    expect(() => simpleStageTesrustNetwork({ ...CONDITIONS, T_evap_K: 250 }, 0.7)).toThrow(
      /triple point/,
    );
  });
});

describe("interpretSimpleStage", () => {
  const result: TesrustSolveResult = {
    ok: true,
    status: "Ok",
    connections: [
      { label: "4", m: 1, p_bar: 0.087, h_kj: 400 },
      { label: "1", m: 1, p_bar: 0.087, h_kj: 2500 },
      { label: "2", m: 1, p_bar: 0.115, h_kj: 2900 },
      { label: "3", m: 1, p_bar: 0.115, h_kj: 420 },
      { label: "4b", m: 1, p_bar: 0.087, h_kj: 400 },
    ],
    circuit_svg: "<svg>circuit</svg>",
    ph_svg: "<svg>ph</svg>",
    ts_svg: "<svg>ts</svg>",
  };

  it("scales the reference solve linearly to Q_evap (backend rule)", () => {
    // q_ref = 1*(2500-400)kJ = 2.1 MW ; scale = 1e6/2.1e6.
    // P = 1*(2900-2500)kJ*scale ; COP = 5.25.
    const out = interpretSimpleStage(result, 1e6);
    expect(out.cop).toBeCloseTo(5.25, 10);
    expect(out.electricPower_W).toBeCloseTo(190476.1904761905, 4);
    expect(out.condenserDuty_W).toBeCloseTo(1180952.380952381, 3);
    expect(out.massFlow_kg_per_s).toBeCloseTo(0.4761904761904762, 12);
    expect(out.points.map((p) => p.label)).toEqual(["1", "2", "3", "4"]);
    expect(out.points[1]?.p_Pa).toBeCloseTo(11500, 6);
    expect(out.circuitSvg).toContain("circuit");
  });

  it("returns no numbers when the WASM solve failed or is incomplete", () => {
    const failedOut = interpretSimpleStage({ ok: false, error: "boom" }, 1e6);
    expect(failedOut.cop).toBeNull();
    expect(failedOut.points).toEqual([]);
    const incomplete: TesrustSolveResult = {
      ...result,
      connections: result.ok ? result.connections.slice(0, 2) : [],
    };
    expect(interpretSimpleStage(incomplete, 1e6).cop).toBeNull();
  });
});
