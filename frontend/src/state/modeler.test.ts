import { describe, expect, it } from "vitest";

import {
  analysisIdSets,
  canonicalFluidName,
  countSetStateProperties,
  errorIdSets,
  findComponent,
  findConnection,
  fluidEntries,
  formatBound,
  setComponentLabel,
  setComponentParameter,
  setConnectionGuess,
  setConnectionSpecification,
  setFluidFraction,
  setModelFluid,
  unitLabel,
  type ModelAnalysisResponse,
  type ModelJson,
} from "./modeler";

function sampleModel(): ModelJson {
  return {
    name: "sample",
    components: [
      {
        id: "compressor",
        type: "Compressor",
        parameters: { eta_s: 0.7 },
        position: { x: 1, y: 0 },
      },
      { id: "valve", type: "Valve", position: { x: 2, y: 0 } },
    ],
    connections: [
      {
        id: "inlet",
        from: { component: "compressor", port: "out1" },
        to: { component: "valve", port: "in1" },
        specifications: { T: 350, fluid: { water: 1 } },
      },
    ],
  };
}

describe("setComponentParameter", () => {
  it("sets a parameter without mutating the input model", () => {
    const model = sampleModel();
    const next = setComponentParameter(model, "compressor", "pr", 3);
    expect(findComponent(model, "compressor")?.parameters).toEqual({ eta_s: 0.7 });
    expect(findComponent(next, "compressor")?.parameters).toEqual({ eta_s: 0.7, pr: 3 });
  });

  it("clears a parameter and drops the empty record", () => {
    const next = setComponentParameter(sampleModel(), "compressor", "eta_s", null);
    expect(findComponent(next, "compressor")?.parameters).toBeUndefined();
  });

  it("leaves unknown components untouched", () => {
    const model = sampleModel();
    expect(setComponentParameter(model, "ghost", "pr", 3)).toEqual(model);
  });
});

describe("setComponentLabel", () => {
  it("sets then removes the label key", () => {
    const model = sampleModel();
    const labelled = setComponentLabel(model, "valve", "throttle");
    expect(findComponent(labelled, "valve")?.label).toBe("throttle");
    const cleared = setComponentLabel(labelled, "valve", "");
    expect(findComponent(cleared, "valve")?.label).toBeUndefined();
  });
});

describe("setConnectionSpecification", () => {
  it("sets and clears numeric constraints immutably", () => {
    const model = sampleModel();
    const next = setConnectionSpecification(model, "inlet", "p", 100000);
    expect(findConnection(model, "inlet")?.specifications?.["p"]).toBeUndefined();
    expect(findConnection(next, "inlet")?.specifications?.["p"]).toBe(100000);
    const cleared = setConnectionSpecification(next, "inlet", "T", null);
    expect(findConnection(cleared, "inlet")?.specifications?.["T"]).toBeUndefined();
    expect(fluidEntries(findConnection(cleared, "inlet")!)).toEqual([["water", 1]]);
  });
});

describe("setConnectionGuess", () => {
  it("writes initial_guesses without touching specifications", () => {
    const model = sampleModel();
    const next = setConnectionGuess(model, "inlet", "p", 120000);
    expect(findConnection(next, "inlet")?.initial_guesses).toEqual({ p: 120000 });
    expect(findConnection(next, "inlet")?.specifications).toEqual({
      T: 350,
      fluid: { water: 1 },
    });
    const cleared = setConnectionGuess(next, "inlet", "p", null);
    expect(findConnection(cleared, "inlet")?.initial_guesses).toBeUndefined();
  });

  it("guesses do not count as set state properties", () => {
    const next = setConnectionGuess(sampleModel(), "inlet", "x", 1);
    const connection = findConnection(next, "inlet");
    expect(connection).toBeDefined();
    expect(countSetStateProperties(connection as never, ["T", "x"])).toBe(1);
  });
});

describe("analysisIdSets", () => {
  it("collects under/over ids from parts and free variables", () => {
    const analysis: ModelAnalysisResponse = {
      status: "under",
      dof: 1,
      free_variables: [
        { id: "inlet", object_kind: "connection", property: "h", label: "h1" },
      ],
      underdetermined: [
        {
          equations: [
            { id: "compressor", object_kind: "component", name: "eta_s", sub_index: 0 },
          ],
          variables: [
            { id: "inlet", object_kind: "connection", property: "h", label: "h1" },
          ],
        },
      ],
      conflicts: [
        {
          equations: [
            { id: "valve", object_kind: "connection", name: "x", sub_index: null },
          ],
          variables: [],
        },
      ],
      suggestions: [],
      errors: [],
      note: "",
    };
    const sets = analysisIdSets(analysis);
    expect([...sets.underConnections]).toEqual(["inlet"]);
    expect([...sets.underComponents]).toEqual(["compressor"]);
    expect([...sets.overConnections]).toEqual(["valve"]);
    expect([...sets.overComponents]).toEqual([]);
    expect([...analysisIdSets(null).underConnections]).toEqual([]);
  });
});

describe("setFluidFraction", () => {
  it("adds, updates and removes composition entries", () => {
    const model = sampleModel();
    const withSteam = setFluidFraction(model, "inlet", "steam", 0.25);
    expect(fluidEntries(findConnection(withSteam, "inlet")!)).toEqual([
      ["steam", 0.25],
      ["water", 1],
    ]);
    const removed = setFluidFraction(withSteam, "inlet", "water", null);
    expect(fluidEntries(findConnection(removed, "inlet")!)).toEqual([["steam", 0.25]]);
    const emptied = setFluidFraction(removed, "inlet", "steam", null);
    expect(findConnection(emptied, "inlet")?.specifications?.["fluid"]).toBeUndefined();
  });
});

describe("setModelFluid", () => {
  it("replaces the fluid on fluid connections, preserves other specs, skips power", () => {
    const model = sampleModel();
    const withPower: ModelJson = {
      ...model,
      connections: [
        ...model.connections,
        {
          id: "shaft",
          kind: "power",
          from: { component: "compressor", port: "power" },
          to: { component: "compressor", port: "power" },
        },
      ],
    };
    const next = setModelFluid(withPower, "R134a");
    expect(findConnection(next, "inlet")?.specifications).toEqual({
      T: 350,
      fluid: { R134a: 1 },
    });
    expect(findConnection(next, "shaft")?.specifications).toBeUndefined();
    expect(findConnection(withPower, "inlet")?.specifications?.["fluid"]).toEqual({ water: 1 });
  });
});

describe("canonicalFluidName", () => {
  it("matches exactly, then case-insensitively, else null", () => {
    const fluids = ["R134a", "Water", "CO2"];
    expect(canonicalFluidName(fluids, "R134a")).toBe("R134a");
    expect(canonicalFluidName(fluids, "r134a")).toBe("R134a");
    expect(canonicalFluidName(fluids, "  water ")).toBe("Water");
    expect(canonicalFluidName(fluids, "unobtainium")).toBeNull();
    expect(canonicalFluidName(fluids, "")).toBeNull();
  });
});

describe("countSetStateProperties", () => {
  it("counts only numeric state properties from the catalog list", () => {
    const model = sampleModel();
    expect(
      countSetStateProperties(findConnection(model, "inlet")!, ["T", "p", "x"]),
    ).toBe(1);
    const next = setConnectionSpecification(model, "inlet", "x", 0.5);
    expect(
      countSetStateProperties(findConnection(next, "inlet")!, ["T", "p", "x"]),
    ).toBe(2);
  });
});

describe("errorIdSets", () => {
  it("collects component and connection ids, skipping nulls", () => {
    const sets = errorIdSets([
      { kind: "a", message: "m", component_id: "compressor", connection_id: null, field: null },
      { kind: "b", message: "m", component_id: null, connection_id: "inlet", field: null },
      { kind: "c", message: "m", component_id: null, connection_id: null, field: "model" },
    ]);
    expect([...sets.componentIds]).toEqual(["compressor"]);
    expect([...sets.connectionIds]).toEqual(["inlet"]);
  });
});

describe("display helpers", () => {
  it("prefers SI unit, falls back to declared unit", () => {
    const prop = { quantity: "temperature", si_unit: "K", unit: null, min: 0, max: null };
    expect(unitLabel(prop)).toBe("K");
    expect(unitLabel({ ...prop, si_unit: null, unit: "degC" })).toBe("degC");
    expect(unitLabel({ ...prop, si_unit: null })).toBe("");
  });

  it("formats bounds compactly", () => {
    expect(formatBound(null)).toBe("—");
    expect(formatBound(undefined)).toBe("—");
    expect(formatBound(0)).toBe("0");
    expect(formatBound(273.16)).toBe("273.2");
    expect(formatBound(1e12)).toBe("1.00e+12");
  });


});
