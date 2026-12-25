/**
 * Géométrie du renderer de circuit partagé : pose des symboles sur la
 * grille de cellules source, résolution des ports en coordonnées du
 * dessin, routage orthogonal des arêtes (tronçons droits, canaux
 * candidats, pénalité de longueur/coudes/superposition) avec évitement
 * strict de l'encre des symboles. Sortie pure : la même géométrie
 * alimente le SVG exporté, le canvas React et les tests d'acceptation.
 */

import type { CircuitInput } from "./adapters";
import { routeEdge, type Box } from "./circuitRoute";
import {
  SYMBOLS,
  SYMBOL_H,
  SYMBOL_W,
  axisNormal,
  type FlowKind,
  type PortAxis,
  type SymbolDef,
} from "./symbols";

export interface Pt {
  x: number;
  y: number;
}

export interface PlacedPort {
  id: string;
  kind: FlowKind;
  dir: "in" | "out";
  x: number;
  y: number;
  axis: PortAxis;
}

export interface PlacedSymbol {
  id: string;
  symbolKey: string;
  label: string;
  kindLabel: string;
  x: number;
  y: number;
  def: SymbolDef;
  usedPortIds: Set<string>;
  stage: number | null;
  fill?: string;
  tone?: string;
  portColors: Record<string, string>;
}

export interface CircuitFrame {
  stage: number;
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface RoutedEdge {
  id: string;
  kind: FlowKind;
  title: string;
  points: Pt[];
  stroke?: string;
}

export interface RoutedStub {
  id: string;
  kind: FlowKind;
  dir: "in" | "out";
  title: string;
  points: Pt[];
  stroke?: string;
}

export interface CircuitGeometry {
  width: number;
  height: number;
  symbols: PlacedSymbol[];
  edges: RoutedEdge[];
  stubs: RoutedStub[];
  frames: CircuitFrame[];
  /** Arêtes ayant emprunté le repli en L (doit rester vide en test). */
  routeFallbacks: string[];
}

const PITCH_X = 168;
const PITCH_Y = 132;
const PAD = 28;

function symbolOf(key: string): SymbolDef {
  return SYMBOLS[key] ?? SYMBOLS["fallback"]!;
}

function resolvePort(
  symbol: PlacedSymbol,
  def: SymbolDef,
  requested: string,
  kind: FlowKind,
  dir: "in" | "out",
): PlacedPort {
  const found =
    def.ports.find((p) => p.id === requested) ??
    def.ports.find((p) => p.kind === kind && p.dir === dir) ??
    def.ports[0]!;
  return {
    id: found.id,
    kind: found.kind,
    dir: found.dir,
    x: symbol.x + found.x,
    y: symbol.y + found.y,
    axis: found.axis,
  };
}

function offset(point: Pt, axis: PortAxis, distance: number): Pt {
  const n = axisNormal(axis);
  return { x: point.x + n.dx * distance, y: point.y + n.dy * distance };
}

export interface LayoutOptions {
  /** Coût par crossing entre arêtes (absent/0 = ignorés, comportement historique). */
  crossingCost?: number;
}

/** Pose les symboles, résout les ports et route toutes les arêtes. */
export function layoutCircuit(input: CircuitInput, options: LayoutOptions = {}): CircuitGeometry {
  const symbols = input.components.map((component) => {
    const def = symbolOf(component.symbolKey);
    return {
      id: component.id,
      symbolKey: def.key,
      label: component.label,
      kindLabel: component.kindLabel,
      x: PAD + component.cell.x * PITCH_X + (PITCH_X - SYMBOL_W) / 2,
      y: PAD + component.cell.y * PITCH_Y + (PITCH_Y - SYMBOL_H) / 2,
      def,
      usedPortIds: new Set<string>(),
      stage: component.stage ?? null,
      ...(component.fill !== undefined ? { fill: component.fill } : {}),
      ...(component.tone !== undefined ? { tone: component.tone } : {}),
      portColors: component.portColors ?? {},
    } satisfies PlacedSymbol;
  });
  const byId = new Map(symbols.map((s) => [s.id, s]));
  const obstacles: Box[] = symbols.map((s) => ({
    x0: s.x + s.def.bodyBox.x0,
    y0: s.y + s.def.bodyBox.y0,
    x1: s.x + s.def.bodyBox.x1,
    y1: s.y + s.def.bodyBox.y1,
  }));
  const portAt = (
    componentId: string,
    portId: string,
    kind: FlowKind,
    dir: "in" | "out",
  ): PlacedPort | null => {
    const symbol = byId.get(componentId);
    if (symbol === undefined) return null;
    const port = resolvePort(symbol, symbol.def, portId, kind, dir);
    symbol.usedPortIds.add(port.id);
    return port;
  };

  const stubs: RoutedStub[] = [];
  const routed: Pt[][] = [];
  for (const stub of input.stubs) {
    const port = portAt(stub.at.component, stub.at.port, stub.kind, stub.dir);
    if (port === null) continue;
    const far = offset(port, port.axis, 34);
    const origin = { x: port.x, y: port.y };
    const points = stub.dir === "in" ? [far, origin] : [origin, far];
    routed.push(points);
    stubs.push({
      id: stub.id,
      kind: stub.kind,
      dir: stub.dir,
      title: stub.title,
      points,
      ...(stub.stroke !== undefined ? { stroke: stub.stroke } : {}),
    });
  }

  const edges: RoutedEdge[] = [];
  const routeFallbacks: string[] = [];
  for (const connection of input.connections) {
    const p1 = portAt(connection.from.component, connection.from.port, connection.kind, "out");
    const p2 = portAt(connection.to.component, connection.to.port, connection.kind, "in");
    if (p1 === null || p2 === null) continue;
    const { points, fellBack } = routeEdge(p1, p2, obstacles, symbols, routed, options);
    if (fellBack) routeFallbacks.push(connection.id);
    routed.push(points);
    edges.push({
      id: connection.id,
      kind: connection.kind,
      title: connection.title,
      points,
      ...(connection.stroke !== undefined ? { stroke: connection.stroke } : {}),
    });
  }

  const frames: CircuitFrame[] = [];
  const byStage = new Map<number, PlacedSymbol[]>();
  for (const symbol of symbols) {
    if (symbol.stage === null) continue;
    const group = byStage.get(symbol.stage) ?? [];
    group.push(symbol);
    byStage.set(symbol.stage, group);
  }
  for (const [stage, members] of byStage) {
    const x0 = Math.min(...members.map((m) => m.x)) - 14;
    const y0 = Math.min(...members.map((m) => m.y)) - 14;
    const x1 = Math.max(...members.map((m) => m.x + SYMBOL_W)) + 14;
    const y1 = Math.max(...members.map((m) => m.y + SYMBOL_H)) + 14;
    frames.push({ stage, x: x0, y: y0, width: x1 - x0, height: y1 - y0 });
  }

  const width = Math.max(PAD, ...symbols.map((s) => s.x + SYMBOL_W + PAD));
  const height = Math.max(PAD, ...symbols.map((s) => s.y + SYMBOL_H + PAD));
  return { width, height, symbols, edges, stubs, frames, routeFallbacks };
}
