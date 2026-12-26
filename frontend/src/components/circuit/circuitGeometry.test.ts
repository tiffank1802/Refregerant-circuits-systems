/**
 * Tests d'acceptation du renderer de circuit partagé, sur la géométrie
 * réellement rendue (même code que le canvas et l'export SVG) :
 * extrémités d'arêtes égales aux ports, aucun composant dupliqué,
 * symboles disjoints, aucun trait ne traverse un symbole, routage
 * orthogonal, aucun nom/valeur dessiné (tooltip/inspecteur seulement).
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import type { GraphOut } from "../../api/client";
import type { ModelJson } from "../../state/modeler";
import { circuitFromGraph, circuitFromStudioModel, type CircuitInput } from "./adapters";
import { layoutCircuit, type CircuitGeometry, type Pt } from "./circuitCore";
import { circuitToSvg } from "./circuitSvg";

function loadTemplate(name: string): ModelJson {
  const path = fileURLToPath(
    new URL(`../../../../backend/r718_cycles/modeler/cases/${name}.json`, import.meta.url),
  );
  return JSON.parse(readFileSync(path, "utf8")) as ModelJson;
}

/** Miroir du graphe backend ``simple_stage`` (builders graphs.py). */
const GRAPH_SIMPLE_STAGE = {
  topology_id: "simple_stage",
  params_echo: {},
  nodes: [
    { id: "evaporator", type: "evaporator", label: "Evaporator", stage: null, position: { x: 2, y: 4 } },
    { id: "compressor_1", type: "compressor", label: "Compressor 1", stage: 1, position: { x: 4, y: 2 } },
    { id: "condenser", type: "condenser", label: "Condenser", stage: null, position: { x: 3, y: 0 } },
    { id: "expansion_valve", type: "expansion_valve", label: "Expansion valve", stage: null, position: { x: 1, y: 2 } },
    { id: "load", type: "load", label: "Cooling load", stage: null, position: { x: 0, y: 4 } },
    { id: "heat_sink", type: "heat_sink", label: "Heat sink", stage: null, position: { x: 4, y: 0 } },
    { id: "power_source", type: "power_source", label: "Electric supply", stage: null, position: { x: 5, y: 2 } },
  ],
  edges: [
    { id: "edge_1", source: "load", source_port: "out", target: "evaporator", target_port: "hot_in", kind: "heat", label: "cooling load" },
    { id: "edge_2", source: "condenser", source_port: "hot_out", target: "heat_sink", target_port: "in", kind: "heat", label: "condenser heat" },
    { id: "edge_3", source: "evaporator", source_port: "refrigerant_out", target: "compressor_1", target_port: "suction", kind: "refrigerant", label: "evap_outlet" },
    { id: "edge_4", source: "compressor_1", source_port: "discharge", target: "condenser", target_port: "refrigerant_in", kind: "refrigerant", label: "comp1_discharge" },
    { id: "edge_5", source: "condenser", source_port: "refrigerant_out", target: "expansion_valve", target_port: "in", kind: "refrigerant", label: "cond_outlet" },
    { id: "edge_6", source: "expansion_valve", source_port: "out", target: "evaporator", target_port: "refrigerant_in", kind: "refrigerant", label: "evap_inlet" },
    { id: "edge_7", source: "power_source", source_port: "out", target: "compressor_1", target_port: "power", kind: "work", label: "electric work" },
  ],
} as unknown as GraphOut;

interface Built {
  input: CircuitInput;
  geometry: CircuitGeometry;
  svg: string;
}

function build(input: CircuitInput): Built {
  const geometry = layoutCircuit(input);
  return { input, geometry, svg: circuitToSvg(geometry) };
}

function portAbs(geometry: CircuitGeometry, component: string, port: string): Pt {
  const symbol = geometry.symbols.find((s) => s.id === component);
  expect(symbol, `symbol ${component}`).toBeDefined();
  const def = symbol!.def.ports.find((p) => p.id === port);
  expect(def, `port ${component}.${port}`).toBeDefined();
  return { x: symbol!.x + def!.x, y: symbol!.y + def!.y };
}

function segmentEntersInterior(a: Pt, b: Pt, box: { x0: number; y0: number; x1: number; y1: number }): boolean {
  if (a.y === b.y) {
    return box.y0 < a.y && a.y < box.y1 &&
      Math.max(Math.min(a.x, b.x), box.x0) < Math.min(Math.max(a.x, b.x), box.x1);
  }
  return box.x0 < a.x && a.x < box.x1 &&
    Math.max(Math.min(a.y, b.y), box.y0) < Math.min(Math.max(a.y, b.y), box.y1);
}

/** Point strictement à l'intérieur du polygone (le bord compte dehors). */
function pointInPolygonStrict(p: Pt, polygon: Pt[]): boolean {
  for (let i = 0; i < polygon.length; i += 1) {
    const a = polygon[i]!;
    const b = polygon[(i + 1) % polygon.length]!;
    const cross = (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x);
    if (
      cross === 0 &&
      p.x >= Math.min(a.x, b.x) && p.x <= Math.max(a.x, b.x) &&
      p.y >= Math.min(a.y, b.y) && p.y <= Math.max(a.y, b.y)
    ) {
      return false;
    }
  }
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i, i += 1) {
    const a = polygon[i]!;
    const b = polygon[j]!;
    if (a.y > p.y !== b.y > p.y) {
      const xAtY = a.x + ((p.y - a.y) * (b.x - a.x)) / (b.y - a.y);
      if (p.x < xAtY) inside = !inside;
    }
  }
  return inside;
}

/** Vrai si le segment pénètre l'intérieur du polygone convexe (bord exclu). */
function segmentEntersPolygon(a: Pt, b: Pt, polygon: Pt[]): boolean {
  if (pointInPolygonStrict(a, polygon) || pointInPolygonStrict(b, polygon)) return true;
  const mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
  if (pointInPolygonStrict(mid, polygon)) return true;
  const orient = (p: Pt, q: Pt, r: Pt): number =>
    Math.sign((q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x));
  for (let i = 0; i < polygon.length; i += 1) {
    const c = polygon[i]!;
    const d = polygon[(i + 1) % polygon.length]!;
    const o1 = orient(a, b, c);
    const o2 = orient(a, b, d);
    const o3 = orient(c, d, a);
    const o4 = orient(c, d, b);
    if (o1 !== 0 && o2 !== 0 && o3 !== 0 && o4 !== 0 && o1 !== o2 && o3 !== o4) return true;
  }
  return false;
}

function svgPathEndpoints(svg: string, edgeId: string): { first: Pt; last: Pt } {
  const pattern = new RegExp(`data-edge-id="${edgeId}"[^>]* d="([^"]+)"`);
  const match = pattern.exec(svg);
  expect(match, `svg path for ${edgeId}`).not.toBeNull();
  const coords = [...match![1]!.matchAll(/[ML]([\d.]+),([\d.]+)/g)].map((m) => ({
    x: Number(m[1]),
    y: Number(m[2]),
  }));
  return { first: coords[0]!, last: coords[coords.length - 1]! };
}

function assertAcceptance(built: Built): void {
  const { input, geometry, svg } = built;

  // Aucun repli silencieux : toute route en échec fait échouer le test.
  expect(geometry.routeFallbacks).toEqual([]);

  // 1. Chaque extrémité d'arête égale la position de son port (géom. + SVG).
  const connectionById = new Map(input.connections.map((c) => [c.id, c]));
  for (const edge of geometry.edges) {
    const connection = connectionById.get(edge.id);
    expect(connection, `connection ${edge.id}`).toBeDefined();
    const fromPort = portAbs(geometry, connection!.from.component, connection!.from.port);
    const toPort = portAbs(geometry, connection!.to.component, connection!.to.port);
    expect(edge.points[0]).toEqual(fromPort);
    expect(edge.points[edge.points.length - 1]).toEqual(toPort);
    const svgEnds = svgPathEndpoints(svg, edge.id);
    expect(svgEnds.first).toEqual(fromPort);
    expect(svgEnds.last).toEqual(toPort);
    // Routage orthogonal uniquement.
    for (let i = 0; i + 1 < edge.points.length; i += 1) {
      const a = edge.points[i]!;
      const b = edge.points[i + 1]!;
      expect(a.x === b.x || a.y === b.y, `${edge.id} segment ${i} orthogonal`).toBe(true);
    }
  }

  // 2. Aucun composant physique dupliqué ; auxiliaires repliés absents.
  const ids = geometry.symbols.map((s) => s.id);
  expect(new Set(ids).size).toBe(ids.length);
  for (const foldedId of ["closer", "load", "heat_sink", "heat_source", "power_source", "grid"]) {
    expect(ids).not.toContain(foldedId);
  }
  expect(ids.filter((id) => id === "evaporator")).toHaveLength(1);
  expect(ids.filter((id) => id === "condenser")).toHaveLength(1);

  // 3. Symboles disjoints (boîtes d'encre deux à deux sans aire commune).
  const boxes = geometry.symbols.map((s) => ({
    id: s.id,
    x0: s.x + s.def.bodyBox.x0,
    y0: s.y + s.def.bodyBox.y0,
    x1: s.x + s.def.bodyBox.x1,
    y1: s.y + s.def.bodyBox.y1,
  }));
  for (let i = 0; i < boxes.length; i += 1) {
    for (let j = i + 1; j < boxes.length; j += 1) {
      const a = boxes[i]!;
      const b = boxes[j]!;
      const overlap =
        Math.min(a.x1, b.x1) > Math.max(a.x0, b.x0) && Math.min(a.y1, b.y1) > Math.max(a.y0, b.y0);
      expect(overlap, `symbols ${a.id}/${b.id} disjoint`).toBe(false);
    }
  }

  // 4. Aucun trait (arête ou tronçon) ne traverse un symbole.
  const strokes = [...geometry.edges.map((e) => e.points), ...geometry.stubs.map((s) => s.points)];
  const polygons = geometry.symbols
    .filter((s) => s.def.bodyPolygon !== undefined)
    .map((s) => ({
      id: s.id,
      polygon: s.def.bodyPolygon!.map((p) => ({ x: s.x + p.x, y: s.y + p.y })),
    }));
  const polygonIds = new Set(polygons.map((p) => p.id));
  for (const points of strokes) {
    for (let i = 0; i + 1 < points.length; i += 1) {
      for (const box of boxes.filter((b) => !polygonIds.has(b.id))) {
        expect(
          segmentEntersInterior(points[i]!, points[i + 1]!, box),
          `segment ${points[i]!.x},${points[i]!.y}->${points[i + 1]!.x},${points[i + 1]!.y} through ${box.id}`,
        ).toBe(false);
      }
      for (const { id, polygon } of polygons) {
        expect(
          segmentEntersPolygon(points[i]!, points[i + 1]!, polygon),
          `segment ${points[i]!.x},${points[i]!.y}->${points[i + 1]!.x},${points[i + 1]!.y} through ${id} outline`,
        ).toBe(false);
      }
    }
  }

  // 5. Aucun texte dessiné : noms/valeurs en tooltip et inspecteur.
  expect(svg).not.toContain("<text");
}

describe("circuit renderer acceptance — simple_stage (Studio template)", () => {
  it("satisfies all geometry criteria", () => {
    assertAcceptance(build(circuitFromStudioModel(loadTemplate("simple_stage"))));
  });
});

describe("circuit renderer acceptance — c1_ejector (Studio template)", () => {
  it("satisfies all geometry criteria", () => {
    const built = build(circuitFromStudioModel(loadTemplate("c1_ejector")));
    assertAcceptance(built);
    const ejector = built.geometry.symbols.find((s) => s.id === "ejector");
    expect(ejector?.symbolKey).toBe("ejector");
    expect(built.geometry.edges).toHaveLength(8);
  });
});

describe("circuit renderer acceptance — simple_stage (backend graph)", () => {
  it("satisfies all geometry criteria and folds utilities into stubs", () => {
    const built = build(circuitFromGraph(GRAPH_SIMPLE_STAGE));
    assertAcceptance(built);
    const stubPorts = built.geometry.stubs.map((s) => {
      const stub = built.input.stubs.find((x) => x.id === s.id);
      return `${stub!.at.component}.${stub!.at.port}`;
    });
    expect(stubPorts).toContain("evaporator.secondary_in");
    expect(stubPorts).toContain("condenser.secondary_out");
    expect(stubPorts).toContain("compressor_1.power");
  });
});
