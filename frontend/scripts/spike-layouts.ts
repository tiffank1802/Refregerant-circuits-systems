/**
 * Spike comparatif (sans rien remplacer) : pour trois topologies, mise
 * en page par (a) elkjs layered + routage orthogonal + côtés de ports
 * fixés, (b) le routeur actuel avec pénalité de crossing, et (b0) le
 * routeur actuel inchangé (référence). Mêmes symboles, même sérialiseur
 * SVG (`circuitToSvg`) pour toutes les variantes ; les arêtes ELK sont
 * recalées exactement sur nos ports (jonction le long de la normale).
 *
 * Métriques identiques pour toutes les variantes : crossings (segments
 * se croisant en leurs intérieurs, stubs inclus), coudes et longueur
 * totale des arêtes routées, lecture « boucle fermée » (condenseur au-
 * dessus de l'évaporateur), déterminisme (double exécution comparée).
 *
 * Usage : npx tsx scripts/spike-layouts.ts
 * Sorties : exports/spike/<topologie>-<variante>.svg + tableau console.
 */

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import type { GraphOut } from "../src/api/client";
import { circuitFromGraph, type CircuitInput } from "../src/components/circuit/adapters";
import {
  layoutCircuit,
  type CircuitGeometry,
  type PlacedSymbol,
  type Pt,
} from "../src/components/circuit/circuitCore";
import { circuitToSvg } from "../src/components/circuit/circuitSvg";
import { SYMBOLS, SYMBOL_H, SYMBOL_W, axisNormal, type PortAxis } from "../src/components/circuit/symbols";

type ElkCtor = new () => { layout: (graph: unknown) => Promise<ElkResult> };
interface ElkPt {
  x: number;
  y: number;
}
interface ElkResult {
  children?: { id: string; x?: number; y?: number }[];
  edges?: { id: string; sections?: { startPoint: ElkPt; endPoint: ElkPt; bendPoints?: ElkPt[] }[] }[];
}

const TOPOLOGIES = ["open_ejector_evap_cond", "c1_return_pump_tespy", "simple_stage"];
const CROSSING_COST = 4000;
const PAD = 28;
const SNAP = 8;

const here = dirname(fileURLToPath(import.meta.url));
const fixtures = JSON.parse(
  readFileSync(join(here, "../src/components/circuit/graphFixtures.json"), "utf8"),
) as Record<string, GraphOut>;
const outDir = join(here, "../../exports/spike");
mkdirSync(outDir, { recursive: true });

const require = createRequire(import.meta.url);
let ElkMod: ElkCtor & { default?: ElkCtor };
try {
  ElkMod = require("elkjs") as ElkCtor & { default?: ElkCtor };
} catch {
  console.error("elkjs introuvable — spike uniquement : npm i -D elkjs");
  process.exit(1);
}
const ELK = (ElkMod.default ?? ElkMod) as ElkCtor;

// ---------------------------------------------------------------- helpers

function simplify(points: Pt[]): Pt[] {
  const out: Pt[] = [];
  for (const point of points) {
    const last = out[out.length - 1];
    if (last !== undefined && last.x === point.x && last.y === point.y) continue;
    if (out.length >= 2) {
      const prev = out[out.length - 2]!;
      const cur = out[out.length - 1]!;
      if ((prev.x === cur.x && cur.x === point.x) || (prev.y === cur.y && cur.y === point.y)) {
        out[out.length - 1] = point;
        continue;
      }
    }
    out.push(point);
  }
  return out;
}

interface Seg {
  id: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

function segmentsOf(g: CircuitGeometry): Seg[] {
  const segs: Seg[] = [];
  for (const item of [...g.edges, ...g.stubs]) {
    for (let i = 0; i + 1 < item.points.length; i++) {
      const a = item.points[i]!;
      const b = item.points[i + 1]!;
      segs.push({ id: item.id, x1: a.x, y1: a.y, x2: b.x, y2: b.y });
    }
  }
  return segs;
}

function crosses(a: Seg, b: Seg): boolean {
  const av = a.x1 === a.x2;
  const bv = b.x1 === b.x2;
  if (av === bv) return false;
  const v = av ? a : b;
  const h = av ? b : a;
  return (
    v.x1 > Math.min(h.x1, h.x2) &&
    v.x1 < Math.max(h.x1, h.x2) &&
    h.y1 > Math.min(v.y1, v.y2) &&
    h.y1 < Math.max(v.y1, v.y2)
  );
}

interface Metrics {
  crossings: number;
  bends: number;
  length: number;
}

function measure(g: CircuitGeometry): Metrics {
  const segs = segmentsOf(g);
  let crossings = 0;
  for (let i = 0; i < segs.length; i++) {
    for (let j = i + 1; j < segs.length; j++) {
      if (segs[i]!.id !== segs[j]!.id && crosses(segs[i]!, segs[j]!)) crossings += 1;
    }
  }
  let bends = 0;
  let length = 0;
  for (const edge of g.edges) {
    for (let i = 0; i + 1 < edge.points.length; i++) {
      length += Math.abs(edge.points[i + 1]!.x - edge.points[i]!.x) + Math.abs(edge.points[i + 1]!.y - edge.points[i]!.y);
      if (i > 0) {
        const prevDx = Math.sign(edge.points[i]!.x - edge.points[i - 1]!.x);
        const prevDy = Math.sign(edge.points[i]!.y - edge.points[i - 1]!.y);
        const dx = Math.sign(edge.points[i + 1]!.x - edge.points[i]!.x);
        const dy = Math.sign(edge.points[i + 1]!.y - edge.points[i]!.y);
        if (dx !== prevDx || dy !== prevDy) bends += 1;
      }
    }
  }
  return { crossings, bends, length: Math.round(length) };
}

function closedLoopReads(g: CircuitGeometry, input: CircuitInput): string {
  const byKind = (kind: string) =>
    input.components.find((c) => c.kindLabel === kind);
  const cond = byKind("condenser");
  const evap = byKind("evaporator");
  if (cond === undefined || evap === undefined) return "n/a";
  const cs = g.symbols.find((s) => s.id === cond.id);
  const es = g.symbols.find((s) => s.id === evap.id);
  if (cs === undefined || es === undefined) return "n/a";
  return cs.y < es.y ? `yes (cond y=${Math.round(cs.y)}, evap y=${Math.round(es.y)})` : `no (cond y=${Math.round(cs.y)}, evap y=${Math.round(es.y)})`;
}

function serialize(g: CircuitGeometry): string {
  return JSON.stringify({
    s: g.symbols.map((s) => [s.id, s.x, s.y]),
    e: g.edges.map((e) => [e.id, e.points]),
    t: g.stubs.map((e) => [e.id, e.points]),
  });
}

function throughSymbolSegments(g: CircuitGeometry): number {
  let count = 0;
  for (const seg of segmentsOf(g)) {
    for (const symbol of g.symbols) {
      const box = symbol.def.bodyBox;
      const x0 = symbol.x + box.x0;
      const x1 = symbol.x + box.x1;
      const y0 = symbol.y + box.y0;
      const y1 = symbol.y + box.y1;
      const hit =
        seg.y1 === seg.y2
          ? y0 < seg.y1 && seg.y1 < y1 && Math.max(Math.min(seg.x1, seg.x2), x0) < Math.min(Math.max(seg.x1, seg.x2), x1)
          : x0 < seg.x1 && seg.x1 < x1 && Math.max(Math.min(seg.y1, seg.y2), y0) < Math.min(Math.max(seg.y1, seg.y2), y1);
      if (hit) count += 1;
    }
  }
  return count;
}

// ---------------------------------------------------------------- ELK variant

const SIDE_OF_AXIS: Record<PortAxis, string> = { left: "WEST", right: "EAST", top: "NORTH", bottom: "SOUTH" };

async function elkGeometry(input: CircuitInput, direction: string): Promise<{ geometry: CircuitGeometry; sideMismatches: number; sideTotal: number }> {
  const defOf = (compId: string) => SYMBOLS[input.components.find((c) => c.id === compId)!.symbolKey]!;
  const portDefOf = (compId: string, portId: string) => defOf(compId).ports.find((p) => p.id === portId)!;

  const portsByComp = new Map<string, { portId: string; side: string }[]>();
  const addPort = (compId: string, portId: string): void => {
    const list = portsByComp.get(compId) ?? [];
    if (!list.some((p) => p.portId === portId)) list.push({ portId, side: SIDE_OF_AXIS[portDefOf(compId, portId).axis] });
    portsByComp.set(compId, list);
  };
  for (const c of input.connections) {
    addPort(c.from.component, c.from.port);
    addPort(c.to.component, c.to.port);
  }

  const graph = {
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": direction,
      "elk.edgeRouting": "ORTHOGONAL",
      "elk.spacing.nodeNode": "56",
      "elk.layered.spacing.nodeNodeBetweenLayers": "84",
    },
    children: input.components.map((comp) => ({
      id: comp.id,
      width: SYMBOL_W,
      height: SYMBOL_H,
      layoutOptions: { "elk.portConstraints": "FIXED_SIDE" },
      ports: (portsByComp.get(comp.id) ?? []).map((p) => ({
        id: `${comp.id}#${p.portId}`,
        width: 4,
        height: 4,
        layoutOptions: { "elk.port.side": p.side },
      })),
    })),
    edges: input.connections.map((c) => ({
      id: c.id,
      sources: [`${c.from.component}#${c.from.port}`],
      targets: [`${c.to.component}#${c.to.port}`],
    })),
  };

  const result = await new ELK().layout(graph);
  const nodePos = new Map<string, Pt>();
  for (const child of result.children ?? []) nodePos.set(child.id, { x: (child.x ?? 0) + PAD, y: (child.y ?? 0) + PAD });
  const sectionsById = new Map<string, Pt[]>();
  for (const edge of result.edges ?? []) {
    const pts: Pt[] = [];
    for (const section of edge.sections ?? []) {
      pts.push({ x: section.startPoint.x + PAD, y: section.startPoint.y + PAD });
      for (const bend of section.bendPoints ?? []) pts.push({ x: bend.x + PAD, y: bend.y + PAD });
      pts.push({ x: section.endPoint.x + PAD, y: section.endPoint.y + PAD });
    }
    sectionsById.set(edge.id, pts);
  }

  const symbols: PlacedSymbol[] = input.components.map((comp) => {
    const pos = nodePos.get(comp.id)!;
    const used = new Set<string>();
    for (const c of input.connections) {
      if (c.from.component === comp.id) used.add(c.from.port);
      if (c.to.component === comp.id) used.add(c.to.port);
    }
    for (const s of input.stubs) if (s.at.component === comp.id) used.add(s.at.port);
    return {
      id: comp.id,
      symbolKey: comp.symbolKey,
      label: comp.label,
      kindLabel: comp.kindLabel,
      x: pos.x,
      y: pos.y,
      def: SYMBOLS[comp.symbolKey]!,
      usedPortIds: used,
      stage: comp.stage ?? null,
      portColors: {},
    };
  });
  const symbolById = new Map(symbols.map((s) => [s.id, s]));
  const portAbs = (compId: string, portId: string): Pt => {
    const s = symbolById.get(compId)!;
    const p = s.def.ports.find((pp) => pp.id === portId)!;
    return { x: s.x + p.x, y: s.y + p.y };
  };

  let sideMismatches = 0;
  let sideTotal = 0;
  const edges = input.connections.map((c) => {
    const elkPts = sectionsById.get(c.id)!;
    const aStart = elkPts[0]!;
    const aEnd = elkPts[elkPts.length - 1]!;
    const fromDef = portDefOf(c.from.component, c.from.port);
    const toDef = portDefOf(c.to.component, c.to.port);
    const checkSide = (anchor: Pt, compId: string, def: { axis: PortAxis }): void => {
      sideTotal += 1;
      const node = nodePos.get(compId)!;
      const tol = 6;
      const ok =
        def.axis === "left"
          ? Math.abs(anchor.x - node.x) <= tol
          : def.axis === "right"
            ? Math.abs(anchor.x - (node.x + SYMBOL_W)) <= tol
            : def.axis === "top"
              ? Math.abs(anchor.y - node.y) <= tol
              : Math.abs(anchor.y - (node.y + SYMBOL_H)) <= tol;
      if (!ok) sideMismatches += 1;
    };
    checkSide(aStart, c.from.component, fromDef);
    checkSide(aEnd, c.to.component, toDef);
    const ps = portAbs(c.from.component, c.from.port);
    const pt = portAbs(c.to.component, c.to.port);
    const ns = axisNormal(fromDef.axis);
    const nt = axisNormal(toDef.axis);
    const raw: Pt[] = [
      ps,
      { x: ps.x + ns.dx * SNAP, y: ps.y + ns.dy * SNAP },
      { x: aStart.x + ns.dx * SNAP, y: aStart.y + ns.dy * SNAP },
      ...elkPts.slice(1, -1),
      { x: aEnd.x + nt.dx * SNAP, y: aEnd.y + nt.dy * SNAP },
      { x: pt.x + nt.dx * SNAP, y: pt.y + nt.dy * SNAP },
      pt,
    ];
    return { id: c.id, kind: c.kind, title: c.title, points: simplify(raw) };
  });

  const stubs = input.stubs.map((stub) => {
    const p = portDefOf(stub.at.component, stub.at.port);
    const origin = portAbs(stub.at.component, stub.at.port);
    const n = axisNormal(p.axis);
    const far = { x: origin.x + n.dx * 34, y: origin.y + n.dy * 34 };
    return {
      id: stub.id,
      kind: stub.kind,
      dir: stub.dir,
      title: stub.title,
      points: stub.dir === "in" ? [far, origin] : [origin, far],
    };
  });

  const frames: CircuitGeometry["frames"] = [];
  const byStage = new Map<number, PlacedSymbol[]>();
  for (const s of symbols) {
    if (s.stage === null) continue;
    const group = byStage.get(s.stage) ?? [];
    group.push(s);
    byStage.set(s.stage, group);
  }
  for (const [stage, members] of byStage) {
    const x0 = Math.min(...members.map((m) => m.x)) - 14;
    const y0 = Math.min(...members.map((m) => m.y)) - 14;
    const x1 = Math.max(...members.map((m) => m.x + SYMBOL_W)) + 14;
    const y1 = Math.max(...members.map((m) => m.y + SYMBOL_H)) + 14;
    frames.push({ stage, x: x0, y: y0, width: x1 - x0, height: y1 - y0 });
  }

  const maxX = Math.max(
    PAD,
    ...symbols.map((s) => s.x + SYMBOL_W),
    ...edges.flatMap((e) => e.points.map((p) => p.x)),
  );
  const maxY = Math.max(
    PAD,
    ...symbols.map((s) => s.y + SYMBOL_H),
    ...edges.flatMap((e) => e.points.map((p) => p.y)),
  );

  return {
    geometry: { width: maxX + PAD, height: maxY + PAD, symbols, edges, stubs, frames, routeFallbacks: [] },
    sideMismatches,
    sideTotal,
  };
}

// ---------------------------------------------------------------- main

const dump: Record<string, unknown> = {};

for (const topo of TOPOLOGIES) {
  const graph = fixtures[topo]!;
  const input = circuitFromGraph(graph);

  const variants: { name: string; geometry: CircuitGeometry; extra: string }[] = [];

  const base = layoutCircuit(input, { crossingCost: 0 });
  variants.push({ name: "base", geometry: base, extra: `fallbacks=${base.routeFallbacks.length}` });

  const cross = layoutCircuit(input, { crossingCost: CROSSING_COST });
  variants.push({ name: "cross", geometry: cross, extra: `fallbacks=${cross.routeFallbacks.length}` });

  for (const direction of ["RIGHT", "DOWN"]) {
    const elk = await elkGeometry(input, direction);
    variants.push({
      name: `elk-${direction.toLowerCase()}`,
      geometry: elk.geometry,
      extra: `side-mismatch=${elk.sideMismatches}/${elk.sideTotal} through-symbol=${throughSymbolSegments(elk.geometry)}`,
    });
  }

  console.log(`\n## ${topo}`);
  console.log("| variant | crossings | bends | length | closed loop | deterministic | notes |");
  console.log("|---|---|---|---|---|---|---|");
  for (const variant of variants) {
    writeFileSync(
      join(outDir, `${topo}-${variant.name}.svg`),
      circuitToSvg(variant.geometry, { title: `${topo} — ${variant.name}` }),
    );
    const m = measure(variant.geometry);
    const det =
      variant.name.startsWith("elk")
        ? serialize((await elkGeometry(input, variant.name === "elk-right" ? "RIGHT" : "DOWN")).geometry) === serialize(variant.geometry)
        : serialize(
            variant.name === "cross" ? layoutCircuit(input, { crossingCost: CROSSING_COST }) : layoutCircuit(input, { crossingCost: 0 }),
          ) === serialize(variant.geometry);
    console.log(
      `| ${variant.name} | ${m.crossings} | ${m.bends} | ${m.length} | ${closedLoopReads(variant.geometry, input)} | ${det ? "yes" : "NO"} | ${variant.extra} |`,
    );
    dump[`${topo}-${variant.name}`] = {
      w: variant.geometry.width,
      h: variant.geometry.height,
      symbols: variant.geometry.symbols.map((s) => ({ id: s.id, key: s.def.key, x: s.x, y: s.y })),
      edges: variant.geometry.edges.map((e) => ({ id: e.id, kind: e.kind, pts: e.points })),
      stubs: variant.geometry.stubs.map((e) => ({ id: e.id, kind: e.kind, pts: e.points })),
      frames: variant.geometry.frames,
    };
  }
}

writeFileSync("/tmp/spike-geoms.json", JSON.stringify(dump));
console.log(`\nSVGs in ${outDir}`);
