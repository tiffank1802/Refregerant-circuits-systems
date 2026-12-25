import { describe, expect, it } from "vitest";

import type { ModelCatalog, ModelJson } from "./modeler";
import {
  displayPairFor,
  listSweepOutputs,
  listSweepVariables,
  sweepOutputSiValue,
  sweepValues,
  type SweepPointResult,
} from "./sweep";

const MODEL: ModelJson = {
  components: [
    { id: "compressor", type: "Compressor", parameters: { eta_s: 0.7 } },
    { id: "evaporator", type: "SimpleHeatExchanger" },
    { id: "grid", type: "PowerSource" },
  ],
  connections: [
    {
      id: "evap_outlet",
      from: { component: "evaporator", port: "out1" },
      to: { component: "compressor", port: "in1" },
      specifications: { T: 278.15, x: 1, fluid: { water: 1 } },
    },
    {
      id: "elec",
      kind: "power",
      from: { component: "grid", port: "power" },
      to: { component: "compressor", port: "power" },
      specifications: { E: 600_000 },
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

const CATALOG: ModelCatalog = {
  tespy_version: "0.12.4",
  component_count: 3,
  components: {
    Compressor: {
      name: "Compressor",
      module: "tespy.components",
      fluid_inlets: ["in1"],
      fluid_outlets: ["out1"],
      power_inlets: ["power"],
      power_outlets: [],
      parameters: {
        eta_s: { quantity: null, si_unit: "1", unit: null, min: 0, max: 1 },
        P: { quantity: null, si_unit: "W", unit: "kW", min: null, max: null },
      },
      constructor_arguments: [],
      instantiation_error: null,
    },
    SimpleHeatExchanger: {
      name: "SimpleHeatExchanger",
      module: "tespy.components",
      fluid_inlets: ["in1"],
      fluid_outlets: ["out1"],
      power_inlets: [],
      power_outlets: [],
      parameters: {
        Q: { quantity: null, si_unit: "W", unit: "kW", min: null, max: null },
      },
      constructor_arguments: [],
      instantiation_error: null,
    },
  },
  connections: {
    Connection: {
      kind: "Connection",
      specifiable_properties: {
        T: { quantity: null, si_unit: "K", unit: null, min: null, max: null },
      },
    },
    PowerConnection: {
      kind: "PowerConnection",
      specifiable_properties: {
        E: { quantity: null, si_unit: "W", unit: null, min: null, max: null },
      },
    },
  },
};

describe("listSweepVariables", () => {
  it("lists set inputs only: component parameters and scalar connection specs", () => {
    const options = listSweepVariables(MODEL, CATALOG);
    const labels = options.map((o) => o.label);
    expect(labels).toContain("compressor.eta_s");
    expect(labels).toContain("evap_outlet.T");
    expect(labels).toContain("evap_outlet.x");
    expect(labels).toContain("elec.E");
    // Le fluide (objet) et les paramètres non imposés sont exclus.
    expect(labels).not.toContain("evap_outlet.fluid");
    expect(labels).not.toContain("compressor.pr");
    const eta = options.find((o) => o.label === "compressor.eta_s")!;
    expect(eta.vary).toEqual({
      kind: "component_parameter",
      component: "compressor",
      parameter: "eta_s",
    });
    expect(eta.siValue).toBe(0.7);
  });

  it("converts connection constraints through the shared descriptors", () => {
    const options = listSweepVariables(MODEL, CATALOG);
    const tVar = options.find((o) => o.label === "evap_outlet.T")!;
    expect(tVar.unit).toBe("°C");
    expect(tVar.toDisplay(278.15)).toBeCloseTo(5, 9);
    expect(tVar.fromDisplay(5)).toBeCloseTo(278.15, 9);
    const eVar = options.find((o) => o.label === "elec.E")!;
    expect(eVar.unit).toBe("kW");
    expect(eVar.fromDisplay(600)).toBe(600_000);
  });
});

describe("listSweepOutputs", () => {
  it("offers performance, connection quantities and component quantities", () => {
    const options = listSweepOutputs(MODEL, CATALOG);
    const keys = options.map((o) => o.key);
    expect(keys).toContain("performance:COP");
    expect(keys).toContain("connection:evap_outlet:T");
    expect(keys).toContain("connection:elec:E");
    // Une connexion de puissance n'offre que E ; une fluide jamais E.
    expect(keys).not.toContain("connection:elec:T");
    expect(keys).not.toContain("connection:evap_outlet:E");
    expect(keys).toContain("component:compressor:P");
    expect(keys).toContain("component:evaporator:Q");
    const pOption = options.find((o) => o.key === "component:compressor:P")!;
    expect(pOption.unit).toBe("kW");
    expect(pOption.toDisplay(2500)).toBeCloseTo(2.5, 12);
  });
});

describe("sweepOutputSiValue", () => {
  const okPoint: SweepPointResult = {
    index: 0,
    value: 0.7,
    status: "ok",
    reason: null,
    connections: { evap_outlet: { T: 278.15 } },
    components: {},
    performance: { COP: 3.88 },
  };
  const failedPoint: SweepPointResult = {
    ...okPoint,
    index: 1,
    status: "not_converged",
    reason: "TESPy solver did not converge",
    connections: { evap_outlet: { T: 999 } },
    performance: { COP: 42 },
  };

  it("reads values on ok points only — never on failed points", () => {
    const cop = { kind: "performance", id: "COP" } as const;
    expect(sweepOutputSiValue(okPoint, cop)).toBe(3.88);
    expect(sweepOutputSiValue(failedPoint, cop)).toBeNull();
    const tOut = { kind: "connection", connectionId: "evap_outlet", quantity: "T" } as const;
    expect(sweepOutputSiValue(okPoint, tOut)).toBe(278.15);
    expect(sweepOutputSiValue(failedPoint, tOut)).toBeNull();
  });
});

describe("displayPairFor", () => {
  it("converts known pairs and falls back to labelled identity", () => {
    const bar = displayPairFor("Pa", "bar");
    expect(bar.label).toBe("bar");
    expect(bar.fromDisplay(2)).toBe(200_000);
    expect(bar.toDisplay(200_000)).toBe(2);
    const unknown = displayPairFor("Wb", "maxwell-turns");
    expect(unknown.label).toBe("Wb");
    expect(unknown.toDisplay(12.5)).toBe(12.5);
    expect(displayPairFor("1", null).label).toBe("—");
    expect(displayPairFor(null, null).label).toBe("—");
  });
});

describe("sweepValues", () => {
  it("builds an inclusive linear grid", () => {
    expect(sweepValues(0, 1, 5)).toEqual([0, 0.25, 0.5, 0.75, 1]);
    expect(sweepValues(2, 2, 3)).toEqual([2, 2, 2]);
  });
});
