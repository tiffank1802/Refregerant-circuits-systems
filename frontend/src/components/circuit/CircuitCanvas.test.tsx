// @vitest-environment jsdom
/**
 * Gestes d'édition du canevas : connexion port à port (aperçu pendant
 * le glissement, référence modèle au relâchement) et déplacement snapé
 * à la grille. Le point écran est calculé depuis la géométrie réelle
 * du layout appliquée à la vue « fit » du composant.
 */

import { cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  addComponent,
  createEmptyModel,
  setConstructorArg,
} from "../../state/editorActions";
import type {
  CatalogComponentEntry,
  ModelCatalog,
  ModelJson,
} from "../../state/modeler";
import { circuitFromStudioModel } from "./adapters";
import { CircuitCanvas } from "./CircuitCanvas";
import { cellOrigin, layoutCircuit, type Pt } from "./circuitCore";

const MODEL: ModelJson = {
  name: "gesture-test",
  units: {
    temperature: "K",
    pressure: "Pa",
    enthalpy: "J/kg",
    power: "W",
    heat: "W",
    mass_flow: "kg/s",
  },
  components: [
    { id: "compressor", type: "Compressor", position: { x: 0, y: 0 } },
    { id: "evaporator", type: "SimpleHeatExchanger", position: { x: 2, y: 0 } },
  ],
  connections: [],
};

const RECT = { width: 1200, height: 800, left: 0, top: 0, right: 1200, bottom: 800, x: 0, y: 0 };

function portNameOf(componentId: string, symbolPortId: string): string | null {
  const tables: Record<string, Record<string, string>> = {
    compressor: { suction: "in1", discharge: "out1", power: "power" },
    evaporator: { refrigerant_in: "in1", refrigerant_out: "out1", secondary_in: "in2", secondary_out: "out2" },
  };
  return tables[componentId]?.[symbolPortId] ?? null;
}

describe("CircuitCanvas edit gestures", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  function setup(
    model: ModelJson = MODEL,
    nameOf: typeof portNameOf = portNameOf,
  ) {
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(
      RECT as DOMRect,
    );
    Element.prototype.setPointerCapture = vi.fn();
    const input = circuitFromStudioModel(model);
    const geometry = layoutCircuit(input);
    const scale = Math.min(RECT.width / geometry.width, RECT.height / geometry.height, 1.5);
    const view = {
      x: (RECT.width - geometry.width * scale) / 2,
      y: (RECT.height - geometry.height * scale) / 2,
      scale,
    };
    const toScreen = (point: Pt): { clientX: number; clientY: number } => ({
      clientX: point.x * view.scale + view.x,
      clientY: point.y * view.scale + view.y,
    });
    const portPoint = (componentId: string, symbolPortId: string): Pt => {
      const symbol = geometry.symbols.find((s) => s.id === componentId)!;
      const port = symbol.def.ports.find((p) => p.id === symbolPortId)!;
      return { x: symbol.x + port.x, y: symbol.y + port.y };
    };
    const onPortDown = vi.fn();
    const onPortUp = vi.fn();
    const onMoveComponent = vi.fn();
    const utils = render(
      <CircuitCanvas
        input={input}
        onSelect={vi.fn()}
        editMode
        portNameOf={nameOf}
        onPortDown={onPortDown}
        onPortUp={onPortUp}
        onMoveComponent={onMoveComponent}
      />,
    );
    const host = utils.container.querySelector(".circuit-host")!;
    return { ...utils, host, toScreen, portPoint, onPortDown, onPortUp, onMoveComponent };
  }

  it("connects port-to-port on drop, with preview during the drag", () => {
    const s = setup();
    const from = s.toScreen(s.portPoint("compressor", "discharge"));
    const to = s.toScreen(s.portPoint("evaporator", "refrigerant_in"));
    fireEvent.pointerDown(s.host, { ...from, button: 0, pointerId: 7 });
    expect(s.onPortDown).toHaveBeenCalledWith({ component: "compressor", port: "out1" });
    fireEvent.pointerMove(s.host, { clientX: (from.clientX + to.clientX) / 2, clientY: from.clientY, pointerId: 7 });
    expect(s.host.querySelector(".link-preview")).not.toBeNull();
    fireEvent.pointerUp(s.host, { ...to, pointerId: 7 });
    expect(s.onPortUp).toHaveBeenCalledWith({ component: "evaporator", port: "in1" });
  });

  it("cancels cleanly when released away from any port", () => {
    const s = setup();
    const from = s.toScreen(s.portPoint("compressor", "discharge"));
    fireEvent.pointerDown(s.host, { ...from, button: 0, pointerId: 7 });
    fireEvent.pointerUp(s.host, { clientX: 30, clientY: 30, pointerId: 7 });
    expect(s.onPortUp).toHaveBeenCalledWith(null);
  });

  it("moves a component to the snapped cell on drop, not during the drag", () => {
    const s = setup();
    const node = s.host.querySelector('[data-component-id="compressor"]')!;
    const symbol = layoutCircuit(circuitFromStudioModel(MODEL)).symbols.find(
      (sym) => sym.id === "compressor",
    )!;
    const start = s.toScreen({ x: symbol.x + 36, y: symbol.y + 28 });
    const targetOrigin = cellOrigin({ x: 1, y: 1 });
    const target = s.toScreen({ x: targetOrigin.x + 36, y: targetOrigin.y + 28 });
    expect(s.host.querySelector("#circuit-drag-grid")).toBeNull();
    fireEvent.pointerDown(node, { ...start, button: 0, pointerId: 3 });
    fireEvent.pointerMove(s.host, { ...target, pointerId: 3 });
    expect(s.onMoveComponent).not.toHaveBeenCalled();
    expect(s.host.querySelector(".component-ghost")).not.toBeNull();
    // Grille visible seulement pendant le glissement.
    expect(s.host.querySelector("#circuit-drag-grid")).not.toBeNull();
    fireEvent.pointerUp(s.host, { ...target, pointerId: 3 });
    expect(s.onMoveComponent).toHaveBeenCalledWith("compressor", { x: 1, y: 1 });
  });

  it("drags onto the third inlet of a grown Merge symbol (num_in=3)", () => {
    const stub = (name: string, fluidIn: string[], fluidOut: string[], powerIn: string[] = []): CatalogComponentEntry => ({
      name,
      module: "tespy.components",
      fluid_inlets: fluidIn,
      fluid_outlets: fluidOut,
      power_inlets: powerIn,
      power_outlets: [],
      parameters: {},
      constructor_arguments: [],
      instantiation_error: null,
    });
    const catalog: ModelCatalog = {
      tespy_version: null,
      component_count: 2,
      components: {
        Compressor: stub("Compressor", ["in1"], ["out1"], ["power"]),
        Merge: stub("Merge", ["in1", "in2"], ["out1"]),
      },
      connections: {},
    };
    let model = createEmptyModel("merge-drag");
    model = addComponent(model, catalog.components["Compressor"]!, { x: 0, y: 0 });
    model = addComponent(model, catalog.components["Merge"]!, { x: 2, y: 0 });
    const merge = model.components[model.components.length - 1]!;
    model = setConstructorArg(model, merge.id, "num_in", 3);
    const nameOf = (componentId: string, symbolPortId: string): string | null => {
      const tables: Record<string, Record<string, string>> = {
        compressor: { suction: "in1", discharge: "out1", power: "power" },
        merge: { in_1: "in1", in_2: "in2", in_3: "in3", out: "out1" },
      };
      return tables[componentId]?.[symbolPortId] ?? null;
    };
    const s = setup(model, nameOf);
    const from = s.toScreen(s.portPoint("compressor", "discharge"));
    const to = s.toScreen(s.portPoint(merge.id, "in_3"));
    fireEvent.pointerDown(s.host, { ...from, button: 0, pointerId: 9 });
    expect(s.onPortDown).toHaveBeenCalledWith({ component: "compressor", port: "out1" });
    fireEvent.pointerUp(s.host, { ...to, pointerId: 9 });
    expect(s.onPortUp).toHaveBeenCalledWith({ component: merge.id, port: "in3" });
  });
});
