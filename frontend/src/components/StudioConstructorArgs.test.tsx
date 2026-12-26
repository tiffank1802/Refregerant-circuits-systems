// @vitest-environment jsdom
/**
 * Le contrôle num_in/num_out de l'inspecteur, exercé par les DOM
 * events du champ (pas par appel direct aux actions) : refus de
 * retirer un port connecté — la connexion bloquante est nommée dans
 * l'alerte inline et le compte reste en place — et croissance du
 * compte déclarée au modèle. Le harnais applique le même câblage que
 * StudioPage (constructorArgRefusal + setConstructorArg).
 */

import { useState } from "react";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import {
  addComponent,
  componentPorts,
  connect,
  constructorArgRefusal,
  constructorArgsOf,
  createEmptyModel,
  setConstructorArg,
  type EditorPortRef,
} from "../state/editorActions";
import type { CatalogComponentEntry, ModelCatalog, ModelJson } from "../state/modeler";
import {
  ConstructorArgsEditor,
  constructorArgSpecs,
  type ConstructorArgName,
} from "./StudioConstructorArgs";

const stubEntry = (
  name: string,
  fluidIn: string[],
  fluidOut: string[],
  constructorArgs: string[],
): CatalogComponentEntry => ({
  name,
  module: "tespy.components",
  fluid_inlets: fluidIn,
  fluid_outlets: fluidOut,
  power_inlets: [],
  power_outlets: [],
  parameters: {},
  constructor_arguments: constructorArgs.map((argName) => ({
    name: argName,
    quantity: null,
    si_unit: null,
    unit: null,
    min: null,
    max: null,
  })),
  instantiation_error: null,
});

const MERGE_ENTRY = stubEntry("Merge", ["in1", "in2"], ["out1"], ["num_in"]);
const VALVE_ENTRY = stubEntry("Valve", ["in1"], ["out1"], []);
const CATALOG: ModelCatalog = {
  tespy_version: null,
  component_count: 2,
  components: { Merge: MERGE_ENTRY, Valve: VALVE_ENTRY },
  connections: {},
};

function link(model: ModelJson, from: EditorPortRef, to: EditorPortRef): ModelJson {
  const result = connect(model, CATALOG, from, to);
  if (!result.ok) throw new Error(`fixture connect refused: ${result.reason}`);
  return result.model;
}

/** Merge à 3 entrées, toutes connectées depuis trois vannes. */
function buildMerge3(): ModelJson {
  let model = createEmptyModel("ctor-ui");
  model = addComponent(model, MERGE_ENTRY, { x: 2, y: 1 });
  const merge = model.components[model.components.length - 1]!;
  model = setConstructorArg(model, merge.id, "num_in", 3);
  for (let i = 0; i < 3; i += 1) {
    model = addComponent(model, VALVE_ENTRY, { x: 0, y: i });
    const valve = model.components[model.components.length - 1]!;
    model = link(
      model,
      { component: valve.id, port: "out1" },
      { component: merge.id, port: `in${i + 1}` },
    );
  }
  return model;
}

function Harness(): React.JSX.Element {
  const [model, setModel] = useState<ModelJson>(buildMerge3);
  const merge = model.components.find((c) => c.type === "Merge")!;
  const specs = constructorArgSpecs(MERGE_ENTRY, constructorArgsOf(merge));
  const onCommit = (name: ConstructorArgName, value: number): string | null => {
    const reason = constructorArgRefusal(model, merge.id, name, value);
    if (reason !== null) return reason;
    setModel(setConstructorArg(model, merge.id, name, value));
    return null;
  };
  return (
    <>
      <ConstructorArgsEditor componentId={merge.id} args={specs} onCommit={onCommit} />
      <output data-testid="ctor">{JSON.stringify(constructorArgsOf(merge))}</output>
      <output data-testid="fluid-in">{componentPorts(MERGE_ENTRY, merge).fluidIn.join(",")}</output>
    </>
  );
}

describe("ConstructorArgsEditor (through the control)", () => {
  afterEach(cleanup);

  it("generates a num_in control from the catalog constructor arguments", () => {
    render(<Harness />);
    const input = screen.getByLabelText("num_in");
    expect(input).toBeTruthy();
    expect((input as HTMLInputElement).value).toBe("3");
    expect(screen.getByTestId("fluid-in").textContent).toBe("in1,in2,in3");
  });

  it("refuses to drop a connected port and names the blocking connection", () => {
    render(<Harness />);
    const input = screen.getByLabelText("num_in");
    fireEvent.change(input, { target: { value: "2" } });
    const alert = screen.getByRole("alert");
    expect(alert.textContent).toContain("num_in=2");
    expect(alert.textContent).toContain("in3");
    expect(alert.textContent).toContain("disconnect it first");
    // Le modèle est inchangé : le compte déclaré reste 3, les 3 ports existent.
    expect(screen.getByTestId("ctor").textContent).toBe('{"num_in":3}');
    expect(screen.getByTestId("fluid-in").textContent).toBe("in1,in2,in3");
    expect((input as HTMLInputElement).value).toBe("3");
  });

  it("grows num_in through the control when nothing blocks it", () => {
    render(<Harness />);
    const input = screen.getByLabelText("num_in");
    fireEvent.change(input, { target: { value: "4" } });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByTestId("ctor").textContent).toBe('{"num_in":4}');
    expect(screen.getByTestId("fluid-in").textContent).toBe("in1,in2,in3,in4");
    expect((input as HTMLInputElement).value).toBe("4");
  });

  it("refuses num_in=0 on a Merge (at least one port)", () => {
    render(<Harness />);
    fireEvent.change(screen.getByLabelText("num_in"), { target: { value: "0" } });
    expect(screen.getByRole("alert").textContent).toContain("num_in ≥ 1");
    expect(screen.getByTestId("ctor").textContent).toBe('{"num_in":3}');
  });
});
