/**
 * Tests unitaires de la coloration du canvas OpenFLUME (échelle log-P,
 * palettes Viridis / Cool-Warm / Magma et respect strict des règles 13 et 14).
 */

import { describe, expect, it } from "vitest";

import type { SimulateResponse, StatePointOut } from "../api/client";
import {
  computeEdgeVisual,
  computeNodeVisual,
  computeQuantityDomain,
  normalizeValue,
} from "./canvasColor";
import { sampleColormap } from "./tokens";

function sp(role: string, T_K: number, P_Pa: number, x: number, m = 0.01): StatePointOut {
  return {
    index: 1,
    role,
    label: role,
    T_K,
    P_Pa,
    h_J_per_kg: 2500000,
    s_J_per_kgK: 7500,
    rho_kg_per_m3: 1,
    x,
    mass_flow_kg_per_s: m,
  };
}

function makeResponse(status: "ok" | "infeasible", points: StatePointOut[]): SimulateResponse {
  return {
    contract_version: "1.1",
    graph: {
      contract_version: "1.1",
      topology_id: "c1_return_pump_tespy",
      params_echo: {},
      nodes: [
        { id: "evap", type: "evaporator", label: "Evaporator", stage: null, editable_params: [], position: { x: 1, y: 1 } },
      ],
      edges: [
        { id: "e1", source: "evap", source_port: "refrigerant_out", target: "evap", target_port: "refrigerant_out", kind: "refrigerant", state_role: "evap_outlet", flow_key: null, mass_flow_kg_per_s: 0.01, label: "evap_outlet" },
        { id: "e2", source: "evap", source_port: "cold_out", target: "evap", target_port: "cold_out", kind: "heat", state_role: null, flow_key: "Q_evap_W", mass_flow_kg_per_s: null, label: "cooling load" },
      ],
    },
    result: {
      contract_version: "1.1",
      status,
      reason: status === "ok" ? null : "pressure_ratio <= 1",
      topology_id: "c1_return_pump_tespy",
      cop_basis: "electric",
      COP: status === "ok" ? 3.27 : null,
      electric_power_W: status === "ok" ? 305 : null,
      thermal_input_W: 0,
      discharge_temperature_K: status === "ok" ? 360 : null,
      suction_volume_flow_m3_per_s: null,
      stage_discharge_temperatures_K: [],
      state_points: status === "ok" ? points : [],
      flows: { mass_flows_kg_per_s: {} },
      mass_flows_kg_per_s: {},
      parameters: {},
      stage_intercooler_duties_W: [],
      stage_pressure_ratios: [],
      stage_suction_volume_flows_m3_per_s: [],
      warnings: [],
      diagnostics: status === "ok" ? { w_entrainment_ratio: 0.16 } : {},
    },
    criteria: null,
  };
}

describe("OpenFLUME canvas coloration", () => {
  it("computes log-scale pressure domain in kPa when status is ok", () => {
    const res = makeResponse("ok", [sp("evap_outlet", 278.15, 872.57, 1), sp("cond_outlet", 318.15, 9595.8, 0)]);
    const dom = computeQuantityDomain(res, "P", true);
    expect(dom.hasData).toBe(true);
    expect(dom.displayMin).toBe("0.873");
    expect(dom.displayMax).toBe("9.6");
    expect(dom.unit).toBe("kPa");
    expect(normalizeValue(872.57, dom)).toBeCloseTo(0, 6);
    expect(normalizeValue(9595.8, dom)).toBeCloseTo(1, 6);
  });

  it("produces NO numeric domain or readout when status !== ok (Rule 14)", () => {
    const res = makeResponse("infeasible", []);
    const dom = computeQuantityDomain(res, "P", true);
    expect(dom.hasData).toBe(false);
    expect(dom.displayMin).toBe("–");

    const vis = computeNodeVisual(res.graph.nodes[0]!, res.graph, new Map(), "P", dom, false);
    expect(vis.readout).toBe("");

    const edgeVis = computeEdgeVisual(res.graph.edges[0]!, new Map(), "P", dom, false);
    expect(edgeVis.readout).toBe("evap_outlet");
  });

  it("uses distinct OpenFLUME colormaps for magnitude, temperature, and quality", () => {
    expect(sampleColormap("magnitude", 0)).toBe("rgb(70, 52, 128)");
    expect(sampleColormap("magnitude", 1)).toBe("rgb(253, 231, 37)");
    expect(sampleColormap("temperature", 0)).toBe("rgb(59, 76, 192)");
    expect(sampleColormap("quality", 1)).toBe("rgb(252, 244, 181)");
  });
});
