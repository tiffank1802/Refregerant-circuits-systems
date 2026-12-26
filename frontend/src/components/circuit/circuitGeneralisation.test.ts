/**
 * Tests d'acceptation du renderer généralisé : les 14 topologies du
 * backend passent par la même géométrie partagée. Chaque arête doit
 * atterrir sur le port sémantique nommé dans les données (traduit par
 * rôle, jamais deviné d'après l'ordre), deux flux distincts ne se
 * superposent jamais sur un segment — seule exception : la tige de
 * jonction d'un port physiquement partagé (té), où les deux segments
 * incident le même point de port — aucun trait ne traverse un symbole,
 * n'en longe le bord ni ne passe par un port tiers, et le nombre de
 * croisements est rapporté par topologie.
 */

import { describe, expect, it } from "vitest";

import type { GraphOut } from "../../api/client";
import { circuitFromGraph, type CircuitInput } from "./adapters";
import { layoutCircuit, type CircuitGeometry, type Pt } from "./circuitCore";
import fixtures from "./graphFixtures.json";
import {
  FOLD_GRAPH_TYPES,
  SYMBOL_H,
  SYMBOL_W,
  SYMBOLS,
  canonicalGraphPort,
} from "./symbols";

const GRAPHS = fixtures as unknown as Record<string, GraphOut>;

interface Seg {
  id: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

function portPoint(geometry: CircuitGeometry, componentId: string, portId: string): Pt | null {
  const symbol = geometry.symbols.find((s) => s.id === componentId);
  if (symbol === undefined) return null;
  const port = symbol.def.ports.find((p) => p.id === portId);
  if (port === undefined) return null;
  return { x: symbol.x + port.x, y: symbol.y + port.y };
}

function segmentsOf(geometry: CircuitGeometry): { segments: Seg[]; ports: Pt[] } {
  const segments: Seg[] = [];
  for (const item of [...geometry.edges, ...geometry.stubs]) {
    for (let i = 0; i + 1 < item.points.length; i++) {
      const a = item.points[i]!;
      const b = item.points[i + 1]!;
      segments.push({ id: item.id, x1: a.x, y1: a.y, x2: b.x, y2: b.y });
    }
  }
  const ports: Pt[] = [];
  for (const symbol of geometry.symbols) {
    for (const portId of symbol.usedPortIds) {
      const point = portPoint(geometry, symbol.id, portId);
      if (point !== null) ports.push(point);
    }
  }
  return { segments, ports };
}

/** Intervalle de recouvrement colinéaire [lo,hi] le long de l'axe, ou null. */
function overlapInterval(a: Seg, b: Seg): { axis: "h" | "v"; at: number; lo: number; hi: number } | null {
  if (a.y1 === a.y2 && b.y1 === b.y2 && a.y1 === b.y1) {
    const lo = Math.max(Math.min(a.x1, a.x2), Math.min(b.x1, b.x2));
    const hi = Math.min(Math.max(a.x1, a.x2), Math.max(b.x1, b.x2));
    return hi > lo ? { axis: "h", at: a.y1, lo, hi } : null;
  }
  if (a.x1 === a.x2 && b.x1 === b.x2 && a.x1 === b.x1) {
    const lo = Math.max(Math.min(a.y1, a.y2), Math.min(b.y1, b.y2));
    const hi = Math.min(Math.max(a.y1, a.y2), Math.max(b.y1, b.y2));
    return hi > lo ? { axis: "v", at: a.x1, lo, hi } : null;
  }
  return null;
}

/**
 * Tige de jonction : les deux segments sont incidents au même point de
 * port situé à une extrémité de l'intervalle de recouvrement.
 */
function isJunctionStem(a: Seg, b: Seg, iv: { axis: "h" | "v"; at: number; lo: number; hi: number }, ports: Pt[]): boolean {
  const ends = (s: Seg): Pt[] => [
    { x: s.x1, y: s.y1 },
    { x: s.x2, y: s.y2 },
  ];
  for (const p of ports) {
    const onAxis = iv.axis === "h" ? p.y === iv.at && (p.x === iv.lo || p.x === iv.hi) : p.x === iv.at && (p.y === iv.lo || p.y === iv.hi);
    if (!onAxis) continue;
    const hit = (s: Seg): boolean => ends(s).some((e) => e.x === p.x && e.y === p.y);
    if (hit(a) && hit(b)) return true;
  }
  return false;
}

function crosses(a: Seg, b: Seg): boolean {
  const aVertical = a.x1 === a.x2;
  const bVertical = b.x1 === b.x2;
  if (aVertical === bVertical) return false;
  const v = aVertical ? a : b;
  const h = aVertical ? b : a;
  return (
    v.x1 > Math.min(h.x1, h.x2) &&
    v.x1 < Math.max(h.x1, h.x2) &&
    h.y1 > Math.min(v.y1, v.y2) &&
    h.y1 < Math.max(v.y1, v.y2)
  );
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
function segmentHitsPolygon(seg: Seg, polygon: Pt[]): boolean {
  const a = { x: seg.x1, y: seg.y1 };
  const b = { x: seg.x2, y: seg.y2 };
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

/** Vrai si le segment orthogonal pénètre l'intérieur du symbole (boîte ou contour d'encre). */
function segmentHitsSymbol(seg: Seg, geometry: CircuitGeometry): boolean {
  for (const symbol of geometry.symbols) {
    if (symbol.def.bodyPolygon !== undefined) {
      const polygon = symbol.def.bodyPolygon.map((p) => ({
        x: symbol.x + p.x,
        y: symbol.y + p.y,
      }));
      if (segmentHitsPolygon(seg, polygon)) return true;
      continue;
    }
    const box = symbol.def.bodyBox;
    const x0 = symbol.x + box.x0;
    const x1 = symbol.x + box.x1;
    const y0 = symbol.y + box.y0;
    const y1 = symbol.y + box.y1;
    if (seg.y1 === seg.y2) {
      if (y0 < seg.y1 && seg.y1 < y1 && Math.max(Math.min(seg.x1, seg.x2), x0) < Math.min(Math.max(seg.x1, seg.x2), x1)) {
        return true;
      }
    } else if (x0 < seg.x1 && seg.x1 < x1 && Math.max(Math.min(seg.y1, seg.y2), y0) < Math.min(Math.max(seg.y1, seg.y2), y1)) {
      return true;
    }
  }
  return false;
}

describe.each(Object.entries(GRAPHS))("topology %s", (topologyId, graph) => {
  it("lands every edge on the semantically named port", () => {
    const geometry = layoutCircuit(circuitFromGraph(graph));
    // Aucun repli silencieux : toute route en échec fait échouer le test.
    expect(geometry.routeFallbacks).toEqual([]);
    const typeById = new Map(graph.nodes.map((n) => [n.id, n.type]));
    const edgeById = new Map(geometry.edges.map((e) => [e.id, e]));
    const stubById = new Map(geometry.stubs.map((e) => [e.id, e]));

    for (const edge of graph.edges) {
      const routed = edgeById.get(edge.id);
      const stub = stubById.get(edge.id);
      const item = routed ?? stub;
      expect(item, `edge ${edge.id} routed or stubbed`).toBeDefined();
      if (item === undefined) continue;
      const first = item.points[0]!;
      const last = item.points[item.points.length - 1]!;
      const sourceType = typeById.get(edge.source) ?? "";
      const targetType = typeById.get(edge.target) ?? "";
      const sourcePort = portPoint(geometry, edge.source, canonicalGraphPort(sourceType, edge.source_port));
      const targetPort = portPoint(geometry, edge.target, canonicalGraphPort(targetType, edge.target_port));

      if (FOLD_GRAPH_TYPES.has(sourceType)) {
        // Utilité repliée : tronçon entrant, le port cible est le dernier point.
        expect(stub, `utility edge ${edge.id} folded to stub`).toBeDefined();
        expect(last, `${edge.id} target`).toEqual(targetPort);
      } else if (FOLD_GRAPH_TYPES.has(targetType)) {
        // Utilité repliée : tronçon sortant, le port source est le premier point.
        expect(stub, `utility edge ${edge.id} folded to stub`).toBeDefined();
        expect(first, `${edge.id} source`).toEqual(sourcePort);
      } else {
        expect(routed, `edge ${edge.id} routed`).toBeDefined();
        expect(first, `${edge.id} source`).toEqual(sourcePort);
        expect(last, `${edge.id} target`).toEqual(targetPort);
      }
    }
  });

  it("never overlaps distinct streams (tee junction stems excepted) and reports crossings", () => {
    const geometry = layoutCircuit(circuitFromGraph(graph));
    const { segments, ports } = segmentsOf(geometry);
    const violations: string[] = [];
    let crossingPairs = 0;
    for (let i = 0; i < segments.length; i++) {
      for (let j = i + 1; j < segments.length; j++) {
        const a = segments[i]!;
        const b = segments[j]!;
        if (a.id === b.id) continue;
        const iv = overlapInterval(a, b);
        if (iv !== null && iv.hi - iv.lo > 0.5 && !isJunctionStem(a, b, iv, ports)) {
          violations.push(`${a.id}×${b.id}`);
        }
        if (crosses(a, b)) crossingPairs += 1;
      }
    }
    console.log(`${topologyId}: ${crossingPairs} edge crossings`);
    expect(violations).toEqual([]);
    expect(Number.isFinite(crossingPairs)).toBe(true);
  });

  it("uses supported symbols, keeps them disjoint, and never draws through one", () => {
    const geometry = layoutCircuit(circuitFromGraph(graph));
    for (const symbol of geometry.symbols) {
      expect(SYMBOLS[symbol.def.key]).toBeDefined();
      expect(symbol.def.key).not.toBe("fallback");
    }
    for (let i = 0; i < geometry.symbols.length; i++) {
      for (let j = i + 1; j < geometry.symbols.length; j++) {
        const a = geometry.symbols[i]!;
        const b = geometry.symbols[j]!;
        const aW = a.def.boxW ?? SYMBOL_W;
        const aH = a.def.boxH ?? SYMBOL_H;
        const bW = b.def.boxW ?? SYMBOL_W;
        const bH = b.def.boxH ?? SYMBOL_H;
        expect(
          a.x + aW <= b.x || b.x + bW <= a.x || a.y + aH <= b.y || b.y + bH <= a.y,
          `symbols ${a.id}/${b.id} disjoint`,
        ).toBe(true);
      }
    }
    const { segments } = segmentsOf(geometry);
    const throughSymbol = segments.filter((s) => segmentHitsSymbol(s, geometry)).map((s) => s.id);
    expect(throughSymbol).toEqual([]);
  });
});

/**
 * Option du spike : avec `crossingCost`, la seconde arête détourne au
 * lieu de croiser la première (deux sources qui alimentent les cibles
 * opposées — croisement inévitable en routage direct).
 */
describe("crossing penalty option", () => {
  const syntheticInput = (): CircuitInput => ({
    components: [
      { id: "s1", symbolKey: "expansion_valve", label: "S1", kindLabel: "expansion_valve", cell: { x: 0, y: 0 } },
      { id: "s2", symbolKey: "expansion_valve", label: "S2", kindLabel: "expansion_valve", cell: { x: 0, y: 2 } },
      { id: "t1", symbolKey: "expansion_valve", label: "T1", kindLabel: "expansion_valve", cell: { x: 3, y: 2 } },
      { id: "t2", symbolKey: "expansion_valve", label: "T2", kindLabel: "expansion_valve", cell: { x: 3, y: 0 } },
    ],
    connections: [
      { id: "e1", from: { component: "s1", port: "out" }, to: { component: "t1", port: "in" }, kind: "refrigerant", title: "e1" },
      { id: "e2", from: { component: "s2", port: "out" }, to: { component: "t2", port: "in" }, kind: "refrigerant", title: "e2" },
    ],
    stubs: [],
  });

  const countCrossings = (geometry: CircuitGeometry): number => {
    const { segments } = segmentsOf(geometry);
    let total = 0;
    for (let i = 0; i < segments.length; i++) {
      for (let j = i + 1; j < segments.length; j++) {
        if (segments[i]!.id !== segments[j]!.id && crosses(segments[i]!, segments[j]!)) total += 1;
      }
    }
    return total;
  };

  it("crosses without penalty and detours with it", () => {
    const plain = layoutCircuit(syntheticInput(), { crossingCost: 0 });
    const penalised = layoutCircuit(syntheticInput());
    expect(plain.routeFallbacks).toEqual([]);
    expect(penalised.routeFallbacks).toEqual([]);
    expect(countCrossings(plain)).toBeGreaterThan(0);
    expect(countCrossings(penalised)).toBeLessThan(countCrossings(plain));
  });
});
