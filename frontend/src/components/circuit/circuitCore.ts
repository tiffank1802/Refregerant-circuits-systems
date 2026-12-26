/**
 * Géométrie du renderer de circuit partagé : pose des symboles sur la
 * grille de cellules source, résolution des ports en coordonnées du
 * dessin, routage orthogonal des arêtes (tronçons droits, canaux
 * candidats, pénalité de longueur/coudes/superposition) avec évitement
 * strict de l'encre des symboles. Sortie pure : la même géométrie
 * alimente le SVG exporté, le canvas React et les tests d'acceptation.
 */

import type { CircuitInput } from "./adapters";
import { routeEdge, type Obstacle } from "./circuitRoute";
import {
  SYMBOLS,
  SYMBOL_H,
  SYMBOL_W,
  axisNormal,
  emptyDeclaredPorts,
  rotateSymbolDef,
  variableSymbolDef,
  type DeclaredPorts,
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
  /**
   * Rotation horaire appliquée au symbole canonique (0/90/180/270) pour
   * suivre le flux qui le traverse ; absent = 0. `def` porte déjà la
   * géométrie tournée (ports, boîte d'encre, dimensions).
   */
  rotation?: number;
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

export const PITCH_X = 300;
export const PITCH_Y = 200;
export const PAD = 28;

/**
 * Origine px d'un symbole de boîte donnée posé en cellule (grille
 * source du modèle) : la boîte est centrée dans le pas, avec la
 * hauteur nominale SYMBOL_H comme plancher (les petites boîtes restent
 * sur la ligne médiane de la cellule).
 */
export function placedOrigin(
  cell: { x: number; y: number },
  boxW: number,
  boxH: number,
): Pt {
  return {
    x: PAD + cell.x * PITCH_X + (PITCH_X - boxW) / 2,
    y: PAD + cell.y * PITCH_Y + (PITCH_Y - Math.max(SYMBOL_H, boxH)) / 2,
  };
}

/** Origine px en cellule pour la boîte nominale (éditeur : fantôme, snap). */
export function cellOrigin(
  cell: { x: number; y: number },
  boxW: number = SYMBOL_W,
  boxH: number = SYMBOL_H,
): Pt {
  return placedOrigin(cell, boxW, boxH);
}

/** Cellule grille sous un point px (snap entier, cellule la plus proche). */
export function cellAtPoint(point: Pt): { x: number; y: number } {
  return {
    x: Math.round((point.x - PAD - (PITCH_X - SYMBOL_W) / 2) / PITCH_X),
    y: Math.round((point.y - PAD - (PITCH_Y - SYMBOL_H) / 2) / PITCH_Y),
  };
}

function symbolOf(key: string): SymbolDef {
  return SYMBOLS[key] ?? SYMBOLS["fallback"]!;
}

/** Longueur des tronçons terminaux (ports non connectés). */
const STUB_LENGTH = 54;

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
  /**
   * Coût par crossing entre arêtes. Absent = défaut du routeur
   * (`DEFAULT_CROSSING_COST`) ; 0 explicite = ignorés.
   */
  crossingCost?: number;
}

/** Pénalité de crossing par défaut : les arêtes contournent au lieu de se croiser. */
export const DEFAULT_CROSSING_COST = 4000;

/** Ports référencés par les arêtes/tronçons, par composant et par groupe. */
function referencedPorts(input: CircuitInput): Map<string, DeclaredPorts> {
  const byId = new Map<string, DeclaredPorts>();
  const add = (componentId: string, portId: string, kind: FlowKind, dir: "in" | "out"): void => {
    let declared = byId.get(componentId);
    if (declared === undefined) {
      declared = emptyDeclaredPorts();
      byId.set(componentId, declared);
    }
    const list =
      kind === "work"
        ? dir === "in"
          ? declared.powerIn
          : declared.powerOut
        : dir === "in"
          ? declared.fluidIn
          : declared.fluidOut;
    if (!list.includes(portId)) list.push(portId);
  };
  for (const connection of input.connections) {
    add(connection.from.component, connection.from.port, connection.kind, "out");
    add(connection.to.component, connection.to.port, connection.kind, "in");
  }
  for (const stub of input.stubs) {
    add(stub.at.component, stub.at.port, stub.kind, stub.dir);
  }
  return byId;
}

/** Déclaration modèle d'abord, références d'arêtes ensuite (ordre stable, sans doublon). */
function mergeDeclaredPorts(
  declared: DeclaredPorts | undefined,
  referenced: DeclaredPorts | undefined,
): DeclaredPorts {
  const merged = emptyDeclaredPorts();
  const groups = ["fluidIn", "fluidOut", "powerIn", "powerOut"] as const;
  for (const group of groups) {
    for (const portId of [...(declared?.[group] ?? []), ...(referenced?.[group] ?? [])]) {
      if (!merged[group].includes(portId)) merged[group].push(portId);
    }
  }
  return merged;
}

/**
 * Symboles orientés selon le flux frigorifique qui les traverse :
 * leur axe canonique entrée→sortie est tourné pour suivre la
 * direction dominante (en cellules) du flux — compression vers le
 * haut : trapézoïde tourné de 270°, détente vers le bas : 90°. Les
 * autres symboles gardent leur pose canonique.
 */
const FLOW_ORIENTED_KEYS = new Set([
  "compressor",
  "pump",
  "expansion_valve",
  "heat_exchanger",
]);

function flowRotation(
  input: CircuitInput,
  componentId: string,
  cell: { x: number; y: number },
): number {
  const cellById = new Map(input.components.map((c) => [c.id, c.cell]));
  const ins: { x: number; y: number }[] = [];
  const outs: { x: number; y: number }[] = [];
  for (const connection of input.connections) {
    if (connection.kind !== "refrigerant") continue;
    if (
      connection.to.component === componentId &&
      connection.from.component !== componentId
    ) {
      const from = cellById.get(connection.from.component);
      if (from !== undefined) ins.push(from);
    }
    if (
      connection.from.component === componentId &&
      connection.to.component !== componentId
    ) {
      const to = cellById.get(connection.to.component);
      if (to !== undefined) outs.push(to);
    }
  }
  const average = (points: { x: number; y: number }[]): { x: number; y: number } => ({
    x: points.reduce((sum, p) => sum + p.x, 0) / points.length,
    y: points.reduce((sum, p) => sum + p.y, 0) / points.length,
  });
  let vx = 0;
  let vy = 0;
  if (ins.length > 0 && outs.length > 0) {
    const a = average(ins);
    const b = average(outs);
    vx = b.x - a.x;
    vy = b.y - a.y;
  } else if (ins.length > 0) {
    const a = average(ins);
    vx = cell.x - a.x;
    vy = cell.y - a.y;
  } else if (outs.length > 0) {
    const b = average(outs);
    vx = b.x - cell.x;
    vy = b.y - cell.y;
  }
  if (vx === 0 && vy === 0) return 0;
  if (Math.abs(vx) >= Math.abs(vy)) return vx >= 0 ? 0 : 180;
  return vy >= 0 ? 90 : 270;
}

/** Pose les symboles, résout les ports et route toutes les arêtes (sans cache). */
function computeGeometry(input: CircuitInput, crossingCost: number): CircuitGeometry {
  const referenced = referencedPorts(input);
  const symbols = input.components.map((component) => {
    const effective = mergeDeclaredPorts(
      component.declaredPorts,
      referenced.get(component.id),
    );
    const baseDef =
      component.declaredPorts !== undefined || referenced.has(component.id)
        ? (variableSymbolDef(component.symbolKey, effective) ?? symbolOf(component.symbolKey))
        : symbolOf(component.symbolKey);
    const rotation = FLOW_ORIENTED_KEYS.has(component.symbolKey)
      ? flowRotation(input, component.id, component.cell)
      : 0;
    const def = rotation === 0 ? baseDef : rotateSymbolDef(baseDef, rotation);
    const boxH = def.boxH ?? SYMBOL_H;
    const boxW = def.boxW ?? SYMBOL_W;
    const origin = placedOrigin(component.cell, boxW, boxH);
    return {
      id: component.id,
      symbolKey: def.key,
      label: component.label,
      kindLabel: component.kindLabel,
      x: origin.x,
      y: origin.y,
      def,
      ...(rotation !== 0 ? { rotation } : {}),
      // Ports déclarés : tous dessinés (point + trait), connectés ou non.
      usedPortIds:
        component.declaredPorts !== undefined
          ? new Set(def.ports.map((port) => port.id))
          : new Set<string>(),
      stage: component.stage ?? null,
      ...(component.fill !== undefined ? { fill: component.fill } : {}),
      ...(component.tone !== undefined ? { tone: component.tone } : {}),
      portColors: component.portColors ?? {},
    } satisfies PlacedSymbol;
  });
  const byId = new Map(symbols.map((s) => [s.id, s]));
  const obstacles: Obstacle[] = symbols.map((s) => ({
    x0: s.x + s.def.bodyBox.x0,
    y0: s.y + s.def.bodyBox.y0,
    x1: s.x + s.def.bodyBox.x1,
    y1: s.y + s.def.bodyBox.y1,
    ...(s.def.bodyPolygon !== undefined
      ? {
          polygon: s.def.bodyPolygon.map((p) => ({ x: s.x + p.x, y: s.y + p.y })),
        }
      : {}),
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
    const far = offset(port, port.axis, STUB_LENGTH);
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
    const { points, fellBack } = routeEdge(p1, p2, obstacles, symbols, routed, { crossingCost });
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

  const width = Math.max(PAD, ...symbols.map((s) => s.x + (s.def.boxW ?? SYMBOL_W) + PAD));
  const height = Math.max(
    PAD,
    ...symbols.map((s) => s.y + (s.def.boxH ?? SYMBOL_H) + PAD),
  );
  return { width, height, symbols, edges, stubs, frames, routeFallbacks };
}

interface LayoutTemplateSymbol {
  id: string;
  symbolKey: string;
  label: string;
  kindLabel: string;
  x: number;
  y: number;
  def: SymbolDef;
  rotation?: number;
  stage: number | null;
  usedPortIds: string[];
}

interface LayoutTemplate {
  symbols: LayoutTemplateSymbol[];
  edges: { id: string; kind: FlowKind; points: Pt[] }[];
  stubs: { id: string; kind: FlowKind; dir: "in" | "out"; points: Pt[] }[];
  frames: CircuitFrame[];
  width: number;
  height: number;
  routeFallbacks: string[];
}

/**
 * Cache structurel : la clé décrit la STRUCTURE du circuit (composants,
 * cellules, ports nommés, ordre des arêtes, coût de crossing) — jamais
 * les valeurs affichées (remplissages, tons, traits, titres sont
 * ré-appliqués à chaque hit). Deux rendus de la même structure avec des
 * valeurs différentes partagent donc les mêmes tracés routés.
 */
const layoutCache = new Map<string, LayoutTemplate>();
const LAYOUT_CACHE_LIMIT = 64;

function structureKey(input: CircuitInput, crossingCost: number): string {
  return JSON.stringify([
    crossingCost,
    input.components.map((c) => [
      c.id,
      c.symbolKey,
      c.label,
      c.kindLabel,
      c.cell.x,
      c.cell.y,
      c.stage ?? null,
      c.declaredPorts ?? null,
    ]),
    input.connections.map((c) => [c.id, c.from.component, c.from.port, c.to.component, c.to.port, c.kind]),
    input.stubs.map((s) => [s.id, s.at.component, s.at.port, s.kind, s.dir]),
  ]);
}

function toTemplate(geometry: CircuitGeometry): LayoutTemplate {
  return {
    symbols: geometry.symbols.map((s) => ({
      id: s.id,
      symbolKey: s.symbolKey,
      label: s.label,
      kindLabel: s.kindLabel,
      x: s.x,
      y: s.y,
      def: s.def,
      ...(s.rotation !== undefined ? { rotation: s.rotation } : {}),
      stage: s.stage,
      usedPortIds: [...s.usedPortIds],
    })),
    edges: geometry.edges.map((e) => ({ id: e.id, kind: e.kind, points: e.points.map((p) => ({ ...p })) })),
    stubs: geometry.stubs.map((s) => ({ id: s.id, kind: s.kind, dir: s.dir, points: s.points.map((p) => ({ ...p })) })),
    frames: geometry.frames.map((f) => ({ ...f })),
    width: geometry.width,
    height: geometry.height,
    routeFallbacks: [...geometry.routeFallbacks],
  };
}

function materialise(template: LayoutTemplate, input: CircuitInput): CircuitGeometry {
  const compById = new Map(input.components.map((c) => [c.id, c]));
  const connById = new Map(input.connections.map((c) => [c.id, c]));
  const stubById = new Map(input.stubs.map((s) => [s.id, s]));
  return {
    width: template.width,
    height: template.height,
    frames: template.frames.map((f) => ({ ...f })),
    routeFallbacks: [...template.routeFallbacks],
    symbols: template.symbols.map((s) => {
      const c = compById.get(s.id)!;
      return {
        id: s.id,
        symbolKey: s.symbolKey,
        label: s.label,
        kindLabel: s.kindLabel,
        x: s.x,
        y: s.y,
        def: s.def,
        ...(s.rotation !== undefined ? { rotation: s.rotation } : {}),
        stage: s.stage,
        usedPortIds: new Set(s.usedPortIds),
        ...(c.fill !== undefined ? { fill: c.fill } : {}),
        ...(c.tone !== undefined ? { tone: c.tone } : {}),
        portColors: c.portColors ?? {},
      } satisfies PlacedSymbol;
    }),
    edges: template.edges.map((e) => {
      const c = connById.get(e.id)!;
      return {
        id: e.id,
        kind: e.kind,
        title: c.title,
        points: e.points.map((p) => ({ ...p })),
        ...(c.stroke !== undefined ? { stroke: c.stroke } : {}),
      };
    }),
    stubs: template.stubs.map((s) => {
      const st = stubById.get(s.id)!;
      return {
        id: s.id,
        kind: s.kind,
        dir: s.dir,
        title: st.title,
        points: s.points.map((p) => ({ ...p })),
        ...(st.stroke !== undefined ? { stroke: st.stroke } : {}),
      };
    }),
  };
}

/**
 * Géométrie du circuit, mémoïsée par structure (voir `layoutCache`) :
 * les hits ré-appliquent remplissages/tons/traits/titres courants sur
 * les tracés routés mis en cache.
 */
export function layoutCircuit(input: CircuitInput, options: LayoutOptions = {}): CircuitGeometry {
  const crossingCost = options.crossingCost ?? DEFAULT_CROSSING_COST;
  const key = structureKey(input, crossingCost);
  let template = layoutCache.get(key);
  if (template === undefined) {
    template = toTemplate(computeGeometry(input, crossingCost));
    layoutCache.set(key, template);
    if (layoutCache.size > LAYOUT_CACHE_LIMIT) {
      const oldest = layoutCache.keys().next().value;
      if (oldest !== undefined) layoutCache.delete(oldest);
    }
  }
  return materialise(template, input);
}
