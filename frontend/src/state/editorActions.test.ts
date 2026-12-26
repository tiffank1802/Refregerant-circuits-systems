/**
 * Tests des actions d'édition du canevas Studio — les mêmes fonctions
 * que l'UI appelle. L'acceptation reconstruit simple_stage depuis un
 * modèle vide par ces actions et la compare au template livré
 * (sémantiquement : ids générés libres, structure/spécifications/
 * positions identiques) ; la fixture backend fige le JSON construit
 * pour le test pytest de résolution (COP égal au template).
 */

import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

import { buildSimpleStageViaEditor } from "./editorAcceptanceBuild";
import {
  addComponent,
  compatibleInlets,
  compatibleOutlets,
  connect,
  createEmptyModel,
  disconnect,
  findCloserlessCycle,
  insertCloser,
  moveComponent,
  occupiedPortKeys,
  reconnect,
  removeComponent,
  setConstructorArg,
  type EditorPortRef,
} from "./editorActions";
import {
  cloneModel,
  setConnectionSpecification,
  type CatalogComponentEntry,
  type ModelCatalog,
  type ModelJson,
} from "./modeler";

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
  component_count: 6,
  components: {
    CycleCloser: entry("CycleCloser", ["in1"], ["out1"]),
    Compressor: entry("Compressor", ["in1"], ["out1"], ["power"]),
    SimpleHeatExchanger: entry("SimpleHeatExchanger", ["in1"], ["out1"]),
    Valve: entry("Valve", ["in1"], ["out1"]),
    Merge: entry("Merge", ["in1", "in2"], ["out1"]),
    PowerSource: entry("PowerSource", [], [], [], ["power"]),
    PowerBus: entry("PowerBus", [], [], [], [], { num_in: 0, num_out: 0 }),
  },
  connections: {},
};

function baseModel(): ModelJson {
  let model = createEmptyModel("test");
  model = addComponent(model, CATALOG.components["Compressor"]!, { x: 0, y: 0 });
  model = addComponent(model, CATALOG.components["SimpleHeatExchanger"]!, { x: 2, y: 0 });
  model = addComponent(model, CATALOG.components["Valve"]!, { x: 2, y: 2 });
  return model;
}

describe("addComponent / move / remove", () => {
  it("generates unique ids and stamps integer positions", () => {
    let model = baseModel();
    expect(model.components.map((c) => c.id)).toEqual([
      "compressor",
      "simple_heat_exchanger",
      "valve",
    ]);
    model = addComponent(model, CATALOG.components["Compressor"]!, { x: 5, y: 5 });
    expect(model.components[3]!.id).toBe("compressor_2");
  });

  it("stamps Merge/Splitter constructor arguments from catalog arity", () => {
    const model = addComponent(createEmptyModel(), CATALOG.components["Merge"]!, { x: 0, y: 0 });
    const raw = model.components[0] as unknown as Record<string, unknown>;
    expect(raw["constructor"]).toEqual({ num_in: 2 });
  });

  it("move snaps to integer cells; remove cascades connections", () => {
    let model = baseModel();
    const moved = moveComponent(model, "compressor", { x: 1.6, y: 2.4 });
    expect(moved.components[0]!.position).toEqual({ x: 2, y: 2 });
    const linked = connect(model, CATALOG, { component: "compressor", port: "out1" }, { component: "simple_heat_exchanger", port: "in1" });
    expect(linked.ok).toBe(true);
    if (!linked.ok) return;
    const removed = removeComponent(linked.model, "compressor");
    expect(removed.components).toHaveLength(2);
    expect(removed.connections).toHaveLength(0);
  });
});

describe("connect validation (explicit refusals)", () => {
  const ref = (component: string, port: string): EditorPortRef => ({ component, port });

  it("accepts a fluid outlet to inlet and a power outlet to inlet", () => {
    const model = baseModel();
    const fluid = connect(model, CATALOG, ref("compressor", "out1"), ref("simple_heat_exchanger", "in1"));
    expect(fluid.ok).toBe(true);
    let withSource = addComponent(model, CATALOG.components["PowerSource"]!, { x: 0, y: 2 });
    const power = connect(withSource, CATALOG, ref("power_source", "power"), ref("compressor", "power"));
    expect(power.ok).toBe(true);
    if (power.ok) expect(power.model.connections[0]!.kind).toBe("power");
    withSource = model; // (le modèle de base reste inchangé : actions pures)
  });

  it("refuses wrong direction with a reason", () => {
    const result = connect(baseModel(), CATALOG, ref("compressor", "in1"), ref("simple_heat_exchanger", "in1"));
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toContain("inlet");
  });

  it("refuses incompatible kinds (power into fluid inlet)", () => {
    let model = addComponent(baseModel(), CATALOG.components["PowerSource"]!, { x: 0, y: 2 });
    const result = connect(model, CATALOG, ref("power_source", "power"), ref("simple_heat_exchanger", "in1"));
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.reason).toContain("incompatible");
  });

  it("refuses unknown ports, self-connections and occupied ports", () => {
    const model = baseModel();
    const unknown = connect(model, CATALOG, ref("compressor", "out9"), ref("simple_heat_exchanger", "in1"));
    expect(unknown.ok).toBe(false);
    const self = connect(model, CATALOG, ref("compressor", "out1"), ref("compressor", "in1"));
    expect(self.ok).toBe(false);
    if (!self.ok) expect(self.reason).toContain("itself");
    const first = connect(model, CATALOG, ref("compressor", "out1"), ref("simple_heat_exchanger", "in1"));
    if (!first.ok) throw new Error("fixture connect failed");
    const occupiedOut = connect(first.model, CATALOG, ref("compressor", "out1"), ref("valve", "in1"));
    expect(occupiedOut.ok).toBe(false);
    if (!occupiedOut.ok) expect(occupiedOut.reason).toContain("already connected");
    const occupiedIn = connect(first.model, CATALOG, ref("valve", "out1"), ref("simple_heat_exchanger", "in1"));
    expect(occupiedIn.ok).toBe(false);
    if (!occupiedIn.ok) expect(occupiedIn.reason).toContain("already connected");
  });

  it("lists compatible free inlets and tracks occupancy", () => {
    const model = baseModel();
    const targets = compatibleInlets(model, CATALOG, ref("compressor", "out1"));
    expect(targets).toContainEqual({ component: "simple_heat_exchanger", port: "in1" });
    expect(targets).toContainEqual({ component: "valve", port: "in1" });
    expect(targets.some((t) => t.component === "compressor")).toBe(false);
    const linked = connect(model, CATALOG, ref("compressor", "out1"), ref("simple_heat_exchanger", "in1"));
    if (!linked.ok) throw new Error("fixture connect failed");
    expect(occupiedPortKeys(linked.model).has("compressor.out1")).toBe(true);
    const after = compatibleInlets(linked.model, CATALOG, ref("valve", "out1"));
    expect(after.some((t) => t.port === "in1" && t.component === "simple_heat_exchanger")).toBe(false);
  });

  it("lists compatible free outlets for a dragged inlet, kind-aware", () => {
    const model = baseModel();
    const sources = compatibleOutlets(model, CATALOG, ref("simple_heat_exchanger", "in1"));
    expect(sources).toContainEqual({ component: "compressor", port: "out1" });
    expect(sources).toContainEqual({ component: "valve", port: "out1" });
    // L'entrée power du compresseur n'accepte que des sorties power.
    const withSource = addComponent(model, CATALOG.components["PowerSource"]!, { x: 0, y: 2 });
    const powerSources = compatibleOutlets(withSource, CATALOG, ref("compressor", "power"));
    expect(powerSources).toEqual([{ component: "power_source", port: "power" }]);
  });
});

describe("disconnect / reconnect / closer insertion", () => {
  function linkedModel(): { model: ModelJson; connId: string } {
    const result = connect(baseModel(), CATALOG, { component: "compressor", port: "out1" }, { component: "simple_heat_exchanger", port: "in1" });
    if (!result.ok) throw new Error("fixture connect failed");
    const withSpec = setConnectionSpecification(result.model, result.model.connections[0]!.id, "T", 300);
    return { model: withSpec, connId: withSpec.connections[0]!.id };
  }

  it("disconnect removes the connection", () => {
    const { model, connId } = linkedModel();
    expect(disconnect(model, connId).connections).toHaveLength(0);
  });

  it("reconnect preserves id and specifications on the new port", () => {
    const { model, connId } = linkedModel();
    const moved = reconnect(model, CATALOG, connId, "to", { component: "valve", port: "in1" });
    expect(moved.ok).toBe(true);
    if (!moved.ok) return;
    const conn = moved.model.connections[0]!;
    expect(conn.id).toBe(connId);
    expect(conn.to).toEqual({ component: "valve", port: "in1" });
    expect(conn.specifications).toEqual({ T: 300 });
  });

  it("insertCloser splits the edge, specs stay on the upstream leg", () => {
    const { model, connId } = linkedModel();
    const next = insertCloser(model, connId);
    expect(next.components.some((c) => c.type === "CycleCloser")).toBe(true);
    const first = next.connections.find((c) => c.id === connId)!;
    expect(first.specifications).toEqual({ T: 300 });
    expect(first.to.port).toBe("in1");
    const second = next.connections.find((c) => c.id !== connId)!;
    expect(second.from.port).toBe("out1");
    expect(second.to).toEqual({ component: "simple_heat_exchanger", port: "in1" });
  });
});

describe("findCloserlessCycle", () => {
  function loopModel(withCloser: boolean): ModelJson {
    let model = createEmptyModel("loop");
    model = addComponent(model, CATALOG.components["Compressor"]!, { x: 0, y: 0 });
    model = addComponent(model, CATALOG.components["SimpleHeatExchanger"]!, { x: 1, y: 0 });
    model = addComponent(model, CATALOG.components["Valve"]!, { x: 1, y: 1 });
    if (withCloser) model = addComponent(model, CATALOG.components["CycleCloser"]!, { x: 0, y: 1 });
    const [comp, hx, valve] = model.components;
    const closer = withCloser ? model.components[3]! : null;
    const link = (from: EditorPortRef, to: EditorPortRef): ModelJson => {
      const result = connect(model, CATALOG, from, to);
      if (!result.ok) throw new Error(result.reason);
      model = result.model;
      return model;
    };
    link({ component: comp!.id, port: "out1" }, { component: hx!.id, port: "in1" });
    link({ component: hx!.id, port: "out1" }, { component: valve!.id, port: "in1" });
    if (closer !== null) {
      link({ component: valve!.id, port: "out1" }, { component: closer.id, port: "in1" });
      link({ component: closer.id, port: "out1" }, { component: comp!.id, port: "in1" });
    } else {
      link({ component: valve!.id, port: "out1" }, { component: comp!.id, port: "in1" });
    }
    return model;
  }

  it("detects a closerless closed fluid loop and returns its edges", () => {
    const cycle = findCloserlessCycle(loopModel(false));
    expect(cycle).not.toBeNull();
    expect(cycle).toHaveLength(3);
  });

  it("accepts the same loop closed through a CycleCloser", () => {
    expect(findCloserlessCycle(loopModel(true))).toBeNull();
  });

  it("returns null on an open chain", () => {
    expect(findCloserlessCycle(baseModel())).toBeNull();
  });
});

describe("acceptance: simple_stage built from empty via editor actions", () => {
  function semanticForm(model: ModelJson): string {
    const compKey = new Map(
      model.components.map((c) => [c.id, `${c.type}@${c.position?.x},${c.position?.y}`]),
    );
    const components = model.components
      .map((c) => ({
        key: compKey.get(c.id),
        parameters: c.parameters ?? {},
      }))
      .sort((a, b) => String(a.key).localeCompare(String(b.key)));
    const connections = model.connections
      .map((c) => ({
        from: `${compKey.get(c.from.component)}.${c.from.port}`,
        to: `${compKey.get(c.to.component)}.${c.to.port}`,
        kind: c.kind ?? "fluid",
        specifications: c.specifications ?? {},
      }))
      .sort((a, b) => `${a.from}->${a.to}`.localeCompare(`${b.from}->${b.to}`));
    const performance = (model.performance ?? []).map((indicator) => ({
      id: indicator.id,
      numerator: {
        component: compKey.get(indicator.numerator.component),
        quantity: indicator.numerator.quantity,
        sign: indicator.numerator.sign ?? null,
      },
      denominator: indicator.denominator.map((term) => ({
        component: compKey.get(term.component),
        quantity: term.quantity,
        sign: term.sign ?? null,
      })),
    }));
    return JSON.stringify({ components, connections, performance }, null, 1);
  }

  it("matches the shipped template semantically", () => {
    const built = buildSimpleStageViaEditor();
    const template = JSON.parse(
      readFileSync(
        resolve(process.cwd(), "..", "backend/r718_cycles/modeler/cases/simple_stage.json"),
        "utf-8",
      ),
    ) as ModelJson;
    expect(semanticForm(built)).toBe(semanticForm(template));
  });

  it("matches the committed backend fixture exactly (drift guard)", () => {
    const built = buildSimpleStageViaEditor();
    const fixture = JSON.parse(
      readFileSync(
        resolve(process.cwd(), "..", "backend/tests/fixtures/simple_stage_via_editor.json"),
        "utf-8",
      ),
    ) as ModelJson;
    expect(JSON.stringify(built)).toBe(JSON.stringify(fixture));
  });

  it("built model needs no closer warning (same closed loop as the template)", () => {
    expect(findCloserlessCycle(buildSimpleStageViaEditor())).toBeNull();
  });

  it("is untouched by later edits on clones (immutability)", () => {
    const built = buildSimpleStageViaEditor();
    const snapshot = cloneModel(built);
    moveComponent(built, built.components[0]!.id, { x: 9, y: 9 });
    expect(built).toEqual(snapshot);
  });
});

describe("constructor arity (declared ports)", () => {
  const ref = (component: string, port: string): EditorPortRef => ({ component, port });

  it("Merge: in3 refused before the bump, connectable after num_in=3", () => {
    let model = createEmptyModel("arity");
    model = addComponent(model, CATALOG.components["Merge"]!, { x: 2, y: 0 });
    model = addComponent(model, CATALOG.components["Valve"]!, { x: 0, y: 0 });
    const mergeId = model.components[0]!.id;
    const refused = connect(model, CATALOG, ref("valve", "out1"), ref(mergeId, "in3"));
    expect(refused.ok).toBe(false);
    model = setConstructorArg(model, mergeId, "num_in", 3);
    const accepted = connect(model, CATALOG, ref("valve", "out1"), ref(mergeId, "in3"));
    expect(accepted.ok).toBe(true);
  });

  it("setConstructorArg guards invalid values (same reference back)", () => {
    const model = addComponent(createEmptyModel(), CATALOG.components["Merge"]!, { x: 0, y: 0 });
    const id = model.components[0]!.id;
    expect(setConstructorArg(model, id, "num_in", 0)).toBe(model);
    expect(setConstructorArg(model, id, "num_in", 2.5)).toBe(model);
    expect(setConstructorArg(model, "missing", "num_in", 3)).toBe(model);
    const bus = addComponent(createEmptyModel(), CATALOG.components["PowerBus"]!, { x: 0, y: 0 });
    const busId = bus.components[0]!.id;
    expect(setConstructorArg(bus, busId, "num_in", 0)).not.toBe(bus);
  });

  it("PowerBus: stamped 1/1, counted power ports connectable after bump", () => {
    let model = baseModel();
    model = addComponent(model, CATALOG.components["PowerBus"]!, { x: 1, y: 2 });
    const bus = model.components[model.components.length - 1]!;
    const raw = bus as unknown as Record<string, unknown>;
    expect(raw["constructor"]).toEqual({ num_in: 1, num_out: 1 });
    // power_out2 inconnu avant bump.
    const refused = connect(model, CATALOG, ref(bus.id, "power_out2"), ref("compressor", "power"));
    expect(refused.ok).toBe(false);
    model = setConstructorArg(model, bus.id, "num_out", 2);
    const accepted = connect(model, CATALOG, ref(bus.id, "power_out2"), ref("compressor", "power"));
    expect(accepted.ok).toBe(true);
    if (accepted.ok) expect(accepted.model.connections[0]!.kind).toBe("power");
    // Aucun port fluide sur un PowerBus.
    const fluid = connect(model, CATALOG, ref(bus.id, "power_out1"), ref("valve", "in1"));
    expect(fluid.ok).toBe(false);
  });
});
