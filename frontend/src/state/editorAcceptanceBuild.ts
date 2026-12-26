/**
 * Construction d'acceptation de simple_stage par les actions d'édition
 * (partagée entre le test vitest et le générateur de fixture backend).
 * Le catalogue minimal ne sert qu'aux ports : il ne prétend pas valider
 * les paramètres, qui passent par les setters usuels du modèle.
 */

import {
  addComponent,
  connect,
  createEmptyModel,
  type EditorPortRef,
} from "./editorActions";
import {
  setComponentParameter,
  setConnectionSpecification,
  setFluidFraction,
  setPerformanceIndicators,
  type CatalogComponentEntry,
  type ModelCatalog,
  type ModelJson,
} from "./modeler";

function entry(name: string, fluidIn: string[], fluidOut: string[], powerIn: string[] = []): CatalogComponentEntry {
  return {
    name,
    module: "tespy.components",
    fluid_inlets: fluidIn,
    fluid_outlets: fluidOut,
    power_inlets: powerIn,
    power_outlets: [],
    parameters: {},
    constructor_arguments: [],
    instantiation_error: null,
  };
}

/** Catalogue minimal des cinq types du template (ports réels TESPy). */
export const ACCEPTANCE_CATALOG: ModelCatalog = {
  tespy_version: null,
  component_count: 5,
  components: {
    CycleCloser: entry("CycleCloser", ["in1"], ["out1"]),
    SimpleHeatExchanger: entry("SimpleHeatExchanger", ["in1"], ["out1"]),
    Compressor: entry("Compressor", ["in1"], ["out1"], ["power"]),
    Valve: entry("Valve", ["in1"], ["out1"]),
  },
  connections: {},
};

function mustConnect(model: ModelJson, from: EditorPortRef, to: EditorPortRef): ModelJson {
  const result = connect(model, ACCEPTANCE_CATALOG, from, to);
  if (!result.ok) throw new Error(`acceptance build: connect refused: ${result.reason}`);
  return result.model;
}

/** simple_stage assemblé par les actions d'édition, aux positions/spécifications du template. */
export function buildSimpleStageViaEditor(): ModelJson {
  let model = createEmptyModel("simple_stage");
  model = addComponent(model, ACCEPTANCE_CATALOG.components["CycleCloser"]!, { x: 0, y: 2 });
  model = addComponent(model, ACCEPTANCE_CATALOG.components["SimpleHeatExchanger"]!, { x: 1, y: 2 });
  model = addComponent(model, ACCEPTANCE_CATALOG.components["Compressor"]!, { x: 3, y: 2 });
  model = addComponent(model, ACCEPTANCE_CATALOG.components["SimpleHeatExchanger"]!, { x: 4, y: 1 });
  model = addComponent(model, ACCEPTANCE_CATALOG.components["Valve"]!, { x: 4, y: 3 });
  const [closer, evaporator, compressor, condenser, valve] = model.components;
  model = mustConnect(model, { component: closer!.id, port: "out1" }, { component: evaporator!.id, port: "in1" });
  model = mustConnect(model, { component: evaporator!.id, port: "out1" }, { component: compressor!.id, port: "in1" });
  model = mustConnect(model, { component: compressor!.id, port: "out1" }, { component: condenser!.id, port: "in1" });
  model = mustConnect(model, { component: condenser!.id, port: "out1" }, { component: valve!.id, port: "in1" });
  model = mustConnect(model, { component: valve!.id, port: "out1" }, { component: closer!.id, port: "in1" });
  const byPair = (from: string, to: string): string =>
    model.connections.find(
      (c) => c.from.component === from && c.to.component === to,
    )!.id;
  model = setConnectionSpecification(model, byPair(closer!.id, evaporator!.id), "m", 1.0);
  const evapOut = byPair(evaporator!.id, compressor!.id);
  model = setConnectionSpecification(model, evapOut, "T", 278.15);
  model = setConnectionSpecification(model, evapOut, "x", 1.0);
  model = setFluidFraction(model, evapOut, "water", 1.0);
  const condOut = byPair(condenser!.id, valve!.id);
  model = setConnectionSpecification(model, condOut, "T", 318.15);
  model = setConnectionSpecification(model, condOut, "x", 0.0);
  model = setComponentParameter(model, compressor!.id, "eta_s", 0.7);
  model = setComponentParameter(model, evaporator!.id, "pr", 1.0);
  model = setComponentParameter(model, condenser!.id, "pr", 1.0);
  model = setPerformanceIndicators(model, [
    {
      id: "COP",
      numerator: { component: evaporator!.id, quantity: "Q" },
      denominator: [{ component: compressor!.id, quantity: "P" }],
    },
  ]);
  return model;
}

