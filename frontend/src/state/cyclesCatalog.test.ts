/**
 * Tests unitaires du catalogue de cycles, du sélecteur d'éjecteur TESPy
 * (Elbel 0D vs HEM 1D) et du préremplissage C1 TESPy V2.
 */

import { describe, expect, it } from "vitest";

import type { TopologySpec } from "../api/client";
import {
  activeEjectorLabel,
  defaultStartupTopologyId,
  groupTopologies,
  hasTespyEjectorSelector,
  isTespyEjectorCycle,
} from "./cyclesCatalog";
import { createStore } from "./store";

const SPEC_C1: TopologySpec = {
  contract_version: "1.1",
  id: "c1_return_pump_tespy",
  label: "C1 TESPy V2 pre-compression cycle (return pump to condenser)",
  description: "TESPy V2 R718 pre-compression cycle",
  family: "electric",
  parameters: [
    {
      name: "ejector_model",
      label: "Ejector model",
      unit: "count",
      kind: "int",
      required: false,
      default: 0,
      min: 0,
      max: 1,
      description: "0 = HEM 1D, 1 = Elbel 0D TESPy",
      illustrative: false,
      source: null,
      group: "ejector",
      choices: ["HEM 1D constant-pressure (TESPy)", "Elbel 0D TESPy (Elbel0DEjector)"],
    },
    {
      name: "eta_elbel",
      label: "Elbel 0D efficiency",
      unit: "dimensionless",
      kind: "float",
      required: true,
      default: null,
      min: 0,
      max: 1,
      description: "Elbel efficiency",
      illustrative: true,
      source: null,
      group: "ejector",
      depends_on: "ejector_model",
      active_values: [1],
    },
    {
      name: "pump_pr",
      label: "Motive pump pressure ratio",
      unit: "dimensionless",
      kind: "float",
      required: true,
      default: null,
      min: 1,
      max: 10,
      description: "pump ratio",
      illustrative: true,
      source: null,
      group: "pump",
    },
    {
      name: "pump_eta_s",
      label: "Motive pump isentropic efficiency",
      unit: "dimensionless",
      kind: "float",
      required: true,
      default: null,
      min: 0,
      max: 1,
      description: "motive pump eta",
      illustrative: true,
      source: null,
      group: "pump",
    },
    {
      name: "return_pump_eta_s",
      label: "Return pump isentropic efficiency",
      unit: "dimensionless",
      kind: "float",
      required: true,
      default: null,
      min: 0,
      max: 1,
      description: "return pump eta",
      illustrative: true,
      source: null,
      group: "pump",
    },
    {
      name: "discharge_to_evap_pressure_ratio",
      label: "Discharge-to-evaporator pressure ratio",
      unit: "dimensionless",
      kind: "float",
      required: true,
      default: null,
      min: 1,
      max: 5,
      description: "p_d / p_evap",
      illustrative: false,
      source: null,
      group: "ejector",
    },
  ],
  dynamic_parameters: [],
  conditions_used: ["T_evap_K", "T_cond_K", "Q_evap_W"],
};

const SPEC_SIMPLE: TopologySpec = {
  contract_version: "1.1",
  id: "simple_stage",
  label: "Simple stage",
  description: "Basic",
  family: "electric",
  parameters: [],
  dynamic_parameters: [],
  conditions_used: ["T_evap_K", "T_cond_K", "Q_evap_W"],
};

describe("cyclesCatalog and C1 TESPy V2 support", () => {
  it("places c1_return_pump_tespy first and detects TESPy ejector selector", () => {
    const groups = groupTopologies([SPEC_SIMPLE, SPEC_C1]);
    expect(groups[0]?.id).toBe("ejector_tespy");
    expect(groups[0]?.items[0]?.id).toBe("c1_return_pump_tespy");
    expect(defaultStartupTopologyId([SPEC_SIMPLE, SPEC_C1])).toBe("c1_return_pump_tespy");
    expect(hasTespyEjectorSelector(SPEC_C1)).toBe(true);
    expect(hasTespyEjectorSelector(SPEC_SIMPLE)).toBe(false);
    expect(isTespyEjectorCycle("c1_return_pump_tespy")).toBe(true);
    expect(isTespyEjectorCycle("ejector_expansion")).toBe(true);
  });

  it("resolves unified ejector_model indices (0 = HEM, 1 = Elbel) from selector", () => {
    expect(activeEjectorLabel(SPEC_C1, { ejector_model: 0 })).toContain("HEM 1D");
    expect(activeEjectorLabel(SPEC_C1, { ejector_model: 1 })).toContain("Elbel 0D");
    expect(activeEjectorLabel(SPEC_C1, {})).toContain("HEM 1D");
  });

  it("prefills C1 TESPy V2 starting parameters and sends active ejector params only", async () => {
    const fakeClient = {
      getTopologies: () => Promise.resolve({ contract_version: "1.1" as const, topologies: [SPEC_C1] }),
      getPresetList: () => Promise.resolve({ contract_version: "1.1" as const, presets: [] }),
      simulate: () => Promise.reject(new Error("unused")),
      compare: () => Promise.reject(new Error("unused")),
      getSaturation: () => Promise.reject(new Error("unused")),
      getMaps: () => Promise.reject(new Error("unused")),
      getMap: () => Promise.reject(new Error("unused")),
      getModelCatalog: () => Promise.reject(new Error("unused")),
      getModelTemplates: () => Promise.reject(new Error("unused")),
      getModelTemplate: () => Promise.reject(new Error("unused")),
      getModelFluids: () => Promise.reject(new Error("unused")),
      applyConditions: () => Promise.reject(new Error("unused")),
      getModelConditions: () => Promise.reject(new Error("unused")),
      validateModel: () => Promise.reject(new Error("unused")),
      solveModel: () => Promise.reject(new Error("unused")),
      analyzeModel: () => Promise.reject(new Error("unused")),
      getModelDiagram: () => Promise.reject(new Error("unused")),
      startModelSweep: () => Promise.reject(new Error("unused")),
      getModelSweep: () => Promise.reject(new Error("unused")),
      cancelModelSweep: () => Promise.reject(new Error("unused")),
    };
    const store = createStore(fakeClient);
    await store.getState().loadMeta();
    store.getState().selectTopology("c1_return_pump_tespy");
    expect(store.getState().params).toEqual({
      ejector_model: 0,
      eta_elbel: 0.65,
      pump_pr: 1.05,
      pump_eta_s: 0.7,
      return_pump_eta_s: 0.7,
      discharge_to_evap_pressure_ratio: 1.3,
    });
  });
});
