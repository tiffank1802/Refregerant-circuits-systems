/**
 * Symboles à nombre de ports variable (Merge, Splitter, PowerBus) :
 * chaque port déclaré par le modèle (num_in/num_out) est dessiné —
 * point et trait, connecté ou non — et le symbole grandit avec le
 * compte. Les modèles sont construits par les actions d'édition du
 * Studio, exactement comme dans l'UI.
 */

import { describe, expect, it } from "vitest";

import {
  addComponent,
  connect,
  createEmptyModel,
  setConstructorArg,
  type EditorPortRef,
} from "../../state/editorActions";
import type { CatalogComponentEntry, ModelCatalog, ModelJson } from "../../state/modeler";
import { circuitFromStudioModel } from "./adapters";
import { layoutCircuit, type PlacedSymbol } from "./circuitCore";
import {
  SYMBOL_H,
  canonicalTespyPort,
  tespyPortForCanonical,
} from "./symbols";

const entry = (
  name: string,
  fluidIn: string[],
  fluidOut: string[],
  powerIn: string[] = [],
  powerOut: string[] = [],
  portCountDefaults?: Record<string, number>,
): CatalogComponentEntry => ({
  name,
  module: "tespy.components",
  fluid_inlets: fluidIn,
  fluid_outlets: fluidOut,
  power_inlets: powerIn,
  power_outlets: powerOut,
  parameters: {},
  constructor_arguments: [],
  instantiation_error: null,
  ...(portCountDefaults !== undefined ? { port_count_defaults: portCountDefaults } : {}),
});

const CATALOG: ModelCatalog = {
  tespy_version: null,
  component_count: 5,
  components: {
    Merge: entry("Merge", ["in1", "in2"], ["out1"]),
    Splitter: entry("Splitter", ["in1"], ["out1", "out2"]),
    PowerBus: entry("PowerBus", [], [], [], [], { num_in: 0, num_out: 0 }),
    SimpleHeatExchanger: entry("SimpleHeatExchanger", ["in1"], ["out1"]),
    Compressor: entry("Compressor", ["in1"], ["out1"], ["power"]),
  },
  connections: {},
};

function link(model: ModelJson, from: EditorPortRef, to: EditorPortRef): ModelJson {
  const result = connect(model, CATALOG, from, to);
  if (!result.ok) throw new Error(`fixture connect refused: ${result.reason}`);
  return result.model;
}

function lastAdded(model: ModelJson): ModelJson["components"][number] {
  return model.components[model.components.length - 1]!;
}

function symbolOf(model: ModelJson, id: string): PlacedSymbol {
  const geometry = layoutCircuit(circuitFromStudioModel(model));
  const symbol = geometry.symbols.find((s) => s.id === id);
  if (symbol === undefined) throw new Error(`no symbol for ${id}`);
  return symbol;
}

describe("variable port symbols", () => {
  it("Merge num_in=3: three drawn inlets, grown box, edges land on distinct ports", () => {
    let model = createEmptyModel("merge3");
    model = addComponent(model, CATALOG.components["Merge"]!, { x: 3, y: 1 });
    const merge = lastAdded(model);
    model = setConstructorArg(model, merge.id, "num_in", 3);
    const sources: string[] = [];
    for (let i = 0; i < 3; i += 1) {
      model = addComponent(model, CATALOG.components["SimpleHeatExchanger"]!, { x: 0, y: i });
      sources.push(lastAdded(model).id);
    }
    sources.forEach((sourceId, i) => {
      model = link(
        model,
        { component: sourceId, port: "out1" },
        { component: merge.id, port: `in${i + 1}` },
      );
    });

    const symbol = symbolOf(model, merge.id);
    const inlets = symbol.def.ports.filter((p) => p.dir === "in");
    expect(inlets.map((p) => p.id)).toEqual(["in_1", "in_2", "in_3"]);
    expect(new Set(inlets.map((p) => p.y)).size).toBe(3);
    expect(symbol.def.boxH ?? SYMBOL_H).toBeGreaterThan(SYMBOL_H);
    // Tous les ports déclarés sont dessinés (point + trait).
    for (const port of symbol.def.ports) expect(symbol.usedPortIds.has(port.id)).toBe(true);
    // Les trois arêtes aboutissent sur trois points d'entrée distincts.
    const geometry = layoutCircuit(circuitFromStudioModel(model));
    const ends = geometry.edges
      .filter((edge) => edge.id.includes(merge.id))
      .map((edge) => edge.points[edge.points.length - 1]!);
    expect(ends).toHaveLength(3);
    expect(new Set(ends.map((pt) => `${pt.x},${pt.y}`)).size).toBe(3);
  });

  it("declared but unconnected Merge inlet is still drawn", () => {
    let model = createEmptyModel("merge4");
    model = addComponent(model, CATALOG.components["Merge"]!, { x: 3, y: 1 });
    const merge = lastAdded(model);
    model = setConstructorArg(model, merge.id, "num_in", 4);
    model = addComponent(model, CATALOG.components["SimpleHeatExchanger"]!, { x: 0, y: 0 });
    const source = lastAdded(model);
    model = link(model, { component: source.id, port: "out1" }, { component: merge.id, port: "in2" });

    const symbol = symbolOf(model, merge.id);
    expect(symbol.def.ports.filter((p) => p.dir === "in").map((p) => p.id)).toEqual([
      "in_1",
      "in_2",
      "in_3",
      "in_4",
    ]);
    expect(symbol.usedPortIds.has("in_4")).toBe(true);
    expect(symbol.def.boxH ?? SYMBOL_H).toBeGreaterThan(SYMBOL_H);
  });

  it("Splitter num_out=3: grown box, three drawn outlets", () => {
    let model = createEmptyModel("splitter3");
    model = addComponent(model, CATALOG.components["Splitter"]!, { x: 1, y: 1 });
    const splitter = lastAdded(model);
    model = setConstructorArg(model, splitter.id, "num_out", 3);
    model = addComponent(model, CATALOG.components["SimpleHeatExchanger"]!, { x: 0, y: 1 });
    model = link(
      model,
      { component: lastAdded(model).id, port: "out1" },
      { component: splitter.id, port: "in1" },
    );
    for (let i = 0; i < 3; i += 1) {
      model = addComponent(model, CATALOG.components["SimpleHeatExchanger"]!, { x: 3, y: i });
      model = link(
        model,
        { component: splitter.id, port: `out${i + 1}` },
        { component: lastAdded(model).id, port: "in1" },
      );
    }

    const symbol = symbolOf(model, splitter.id);
    const outlets = symbol.def.ports.filter((p) => p.dir === "out");
    expect(outlets.map((p) => p.id)).toEqual(["out_1", "out_2", "out_3"]);
    expect(new Set(outlets.map((p) => p.y)).size).toBe(3);
    expect(symbol.def.boxH ?? SYMBOL_H).toBeGreaterThan(SYMBOL_H);
    for (const port of symbol.def.ports) expect(symbol.usedPortIds.has(port.id)).toBe(true);
  });

  it("PowerBus num_in=2/num_out=3: all power ports drawn on a grown symbol", () => {
    let model = createEmptyModel("powerbus");
    model = addComponent(model, CATALOG.components["PowerBus"]!, { x: 2, y: 1 });
    const bus = lastAdded(model);
    model = setConstructorArg(model, bus.id, "num_in", 2);
    model = setConstructorArg(model, bus.id, "num_out", 3);
    for (let i = 0; i < 2; i += 1) {
      model = addComponent(model, CATALOG.components["Compressor"]!, { x: 4, y: i });
      model = link(
        model,
        { component: bus.id, port: `power_out${i + 1}` },
        { component: lastAdded(model).id, port: "power" },
      );
    }

    const symbol = symbolOf(model, bus.id);
    expect(symbol.def.key).toBe("powerbus");
    expect(symbol.def.ports.filter((p) => p.kind === "work" && p.dir === "in").map((p) => p.id))
      .toEqual(["in_1", "in_2"]);
    expect(symbol.def.ports.filter((p) => p.kind === "work" && p.dir === "out").map((p) => p.id))
      .toEqual(["out_1", "out_2", "out_3"]);
    expect(symbol.def.boxH ?? SYMBOL_H).toBeGreaterThan(SYMBOL_H);
    for (const port of symbol.def.ports) expect(symbol.usedPortIds.has(port.id)).toBe(true);
  });

  it("variable alias patterns round-trip beyond the static tables", () => {
    expect(canonicalTespyPort("mixer", "in3")).toBe("in_3");
    expect(canonicalTespyPort("splitter", "out4")).toBe("out_4");
    expect(canonicalTespyPort("powerbus", "power_in2")).toBe("in_2");
    expect(canonicalTespyPort("powerbus", "power_out3")).toBe("out_3");
    expect(tespyPortForCanonical("mixer", "in_3")).toBe("in3");
    expect(tespyPortForCanonical("splitter", "out_4")).toBe("out4");
    expect(tespyPortForCanonical("powerbus", "in_2")).toBe("power_in2");
    expect(tespyPortForCanonical("powerbus", "out_3")).toBe("power_out3");
  });

  it("default-count Merge keeps the static drawing (no growth, no regression)", () => {
    let model = createEmptyModel("merge2");
    model = addComponent(model, CATALOG.components["Merge"]!, { x: 1, y: 1 });
    const symbol = symbolOf(model, lastAdded(model).id);
    expect(symbol.def.boxH).toBeUndefined();
    expect(symbol.def.ports.map((p) => p.id)).toEqual(["in_1", "in_2", "out"]);
  });
});
