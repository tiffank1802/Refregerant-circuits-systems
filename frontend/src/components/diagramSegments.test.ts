import { describe, expect, it } from "vitest";

import type { GraphOut, StatePointOut } from "../api/client";
import { buildDiagramSegments } from "./diagramSegments";

function sp(index: number, role: string): StatePointOut {
  return {
    index,
    role,
    label: role,
    T_K: 300,
    P_Pa: 1000,
    h_J_per_kg: 100000,
    s_J_per_kgK: 1000,
    rho_kg_per_m3: 1,
    x: 1,
    mass_flow_kg_per_s: 0.1,
  };
}

describe("buildDiagramSegments", () => {
  it("reconstruit la boucle fermée 1->2->3->4->1 pour simple_stage", () => {
    const graph: GraphOut = {
      contract_version: "1.1",
      topology_id: "simple_stage",
      params_echo: {},
      nodes: [
        { id: "evap", type: "evaporator", label: "Evap", stage: null, editable_params: [], position: { x: 0, y: 0 } },
        { id: "comp", type: "compressor", label: "Comp", stage: 1, editable_params: [], position: { x: 1, y: 0 } },
        { id: "cond", type: "condenser", label: "Cond", stage: null, editable_params: [], position: { x: 2, y: 0 } },
        { id: "valve", type: "expansion_valve", label: "Valve", stage: null, editable_params: [], position: { x: 2, y: 1 } },
      ],
      edges: [
        { id: "e1", source: "evap", source_port: "refrigerant_out", target: "comp", target_port: "suction", kind: "refrigerant", state_role: "evap_outlet", flow_key: null, mass_flow_kg_per_s: 0.1, label: "" },
        { id: "e2", source: "comp", source_port: "discharge", target: "cond", target_port: "refrigerant_in", kind: "refrigerant", state_role: "comp1_discharge", flow_key: null, mass_flow_kg_per_s: 0.1, label: "" },
        { id: "e3", source: "cond", source_port: "refrigerant_out", target: "valve", target_port: "in", kind: "refrigerant", state_role: "cond_outlet", flow_key: null, mass_flow_kg_per_s: 0.1, label: "" },
        { id: "e4", source: "valve", source_port: "out", target: "evap", target_port: "refrigerant_in", kind: "refrigerant", state_role: "evap_inlet", flow_key: null, mass_flow_kg_per_s: 0.1, label: "" },
      ],
    };
    const points = [
      sp(1, "evap_outlet"),
      sp(2, "comp1_discharge"),
      sp(3, "cond_outlet"),
      sp(4, "evap_inlet"),
    ];
    const segs = buildDiagramSegments(graph, points);
    expect(segs.map((s) => `${s.fromRole}->${s.toRole}`)).toEqual([
      "evap_inlet->evap_outlet",
      "evap_outlet->comp1_discharge",
      "comp1_discharge->cond_outlet",
      "cond_outlet->evap_inlet",
    ]);
    expect(segs.find((s) => s.nodeType === "expansion_valve")?.dashed).toBe(true);
    expect(segs.find((s) => s.nodeType === "compressor")?.dashed).toBe(false);
  });

  it("relie les états internes nozzle_exit et mixing_section d'un éjecteur", () => {
    const graph: GraphOut = {
      contract_version: "1.1",
      topology_id: "steam_jet_single",
      params_echo: {},
      nodes: [
        { id: "gen", type: "generator", label: "Gen", stage: null, editable_params: [], position: { x: 0, y: 0 } },
        { id: "evap", type: "evaporator", label: "Evap", stage: null, editable_params: [], position: { x: 0, y: 1 } },
        { id: "ej", type: "ejector", label: "Ej", stage: null, editable_params: [], position: { x: 1, y: 0 } },
        { id: "cond", type: "condenser", label: "Cond", stage: null, editable_params: [], position: { x: 2, y: 0 } },
      ],
      edges: [
        { id: "e1", source: "gen", source_port: "refrigerant_out", target: "ej", target_port: "motive", kind: "refrigerant", state_role: "generator_outlet", flow_key: null, mass_flow_kg_per_s: 0.1, label: "" },
        { id: "e2", source: "evap", source_port: "refrigerant_out", target: "ej", target_port: "suction", kind: "refrigerant", state_role: "evap_outlet", flow_key: null, mass_flow_kg_per_s: 0.1, label: "" },
        { id: "e3", source: "ej", source_port: "outlet", target: "cond", target_port: "refrigerant_in", kind: "refrigerant", state_role: "ejector_outlet", flow_key: null, mass_flow_kg_per_s: 0.2, label: "" },
      ],
    };
    const points = [
      sp(1, "generator_outlet"),
      sp(2, "nozzle_exit"),
      sp(3, "evap_outlet"),
      sp(4, "mixing_section"),
      sp(5, "ejector_outlet"),
    ];
    const segs = buildDiagramSegments(graph, points);
    expect(segs.map((s) => `${s.fromRole}->${s.toRole}`)).toEqual([
      "generator_outlet->nozzle_exit",
      "evap_outlet->mixing_section",
      "nozzle_exit->mixing_section",
      "mixing_section->ejector_outlet",
    ]);
  });
});
