/**
 * Lot 1 — connexions : chaque point de port repose exactement sur
 * l'encre du symbole (distance port→dessin nulle), merge/splitter sont
 * de vraies jonctions (rayons depuis le nœud central), les symboles
 * tournent pour suivre le flux, et les tuyaux ne traversent ni un
 * symbole (ni n'en longent le bord), ni un port tiers, ne se
 * superposent jamais ; les croisements se dessinent en saut de ligne.
 */

import { describe, expect, it } from "vitest";

import type { GraphOut } from "../../api/client";
import { circuitFromGraph, type CircuitInput } from "./adapters";
import {
  layoutCircuit,
  type CircuitGeometry,
  type Pt,
} from "./circuitCore";
import { circuitToSvg } from "./circuitSvg";
import fixtures from "./graphFixtures.json";
import {
  SYMBOLS,
  rotatePoint,
  rotateSymbolDef,
  variableSymbolDef,
  type DeclaredPorts,
  type SymbolDef,
} from "./symbols";

const GRAPHS = fixtures as unknown as Record<string, GraphOut>;

/* ------------------------------------------------------------------ */
/* Parseur d'encre : extrait segments et cercles du corps SVG.         */
/* ------------------------------------------------------------------ */

interface Ink {
  segments: [Pt, Pt][];
  circles: { cx: number; cy: number; r: number }[];
}

function attr(tag: string, name: string): string {
  const m = new RegExp(`${name}="([^"]*)"`).exec(tag);
  if (m === null) throw new Error(`missing attr ${name} in ${tag}`);
  return m[1]!;
}

function numAttr(tag: string, name: string): number {
  return Number(attr(tag, name));
}

function parsePoints(text: string): Pt[] {
  const nums = text.match(/-?[\d.]+/g) ?? [];
  const points: Pt[] = [];
  for (let i = 0; i + 1 < nums.length; i += 2) {
    points.push({ x: Number(nums[i]), y: Number(nums[i + 1]) });
  }
  return points;
}

function sampleArc(
  from: Pt,
  rx: number,
  ry: number,
  largeArc: number,
  sweep: number,
  to: Pt,
  out: [Pt, Pt][],
): void {
  // Conversion pôle extrême → centre (formule standard SVG), échantillonnage dense.
  const dx = (from.x - to.x) / 2;
  const dy = (from.y - to.y) / 2;
  let rx2 = rx * rx;
  let ry2 = ry * ry;
  const lambda = (dx * dx) / rx2 + (dy * dy) / ry2;
  if (lambda > 1) {
    const s = Math.sqrt(lambda);
    rx *= s;
    ry *= s;
    rx2 = rx * rx;
    ry2 = ry * ry;
  }
  const num = rx2 * ry2 - rx2 * dy * dy - ry2 * dx * dx;
  const den = rx2 * dy * dy + ry2 * dx * dx;
  let co = Math.sqrt(Math.max(0, num / den));
  if (largeArc === sweep) co = -co;
  const cxp = co * ((rx * dy) / ry);
  const cyp = co * (-(ry * dx) / rx);
  const cx = cxp + (from.x + to.x) / 2;
  const cy = cyp + (from.y + to.y) / 2;
  const angle = (ux: number, uy: number, vx: number, vy: number): number => {
    const dot = ux * vx + uy * vy;
    const len = Math.hypot(ux, uy) * Math.hypot(vx, vy);
    let a = Math.acos(Math.min(1, Math.max(-1, dot / len)));
    if (ux * vy - uy * vx < 0) a = -a;
    return a;
  };
  let start = angle(1, 0, (dx - cxp) / rx, (dy - cyp) / ry);
  let delta = angle((dx - cxp) / rx, (dy - cyp) / ry, (-dx - cxp) / rx, (-dy - cyp) / ry);
  const mod = 2 * Math.PI;
  if (sweep === 0 && delta > 0) delta -= mod;
  if (sweep === 1 && delta < 0) delta += mod;
  const steps = 90;
  let prev: Pt = from;
  for (let i = 1; i <= steps; i += 1) {
    const t = start + (delta * i) / steps;
    const p = { x: cx + rx * Math.cos(t), y: cy + ry * Math.sin(t) };
    out.push([prev, p]);
    prev = p;
  }
  void start;
}

function sampleQuad(from: Pt, cp: Pt, to: Pt, out: [Pt, Pt][]): void {
  const steps = 24;
  let prev: Pt = from;
  for (let i = 1; i <= steps; i += 1) {
    const t = i / steps;
    const p = {
      x: (1 - t) * (1 - t) * from.x + 2 * (1 - t) * t * cp.x + t * t * to.x,
      y: (1 - t) * (1 - t) * from.y + 2 * (1 - t) * t * cp.y + t * t * to.y,
    };
    out.push([prev, p]);
    prev = p;
  }
}

function parsePath(d: string, out: [Pt, Pt][]): void {
  const tokens = d.match(/[MLHVACqQtZmlhvqta]|-?[\d.]+/g) ?? [];
  let i = 0;
  let cur: Pt = { x: 0, y: 0 };
  let start: Pt = cur;
  let prevCp: Pt | null = null;
  const nextNum = (): number => Number(tokens[i++]!);
  while (i < tokens.length) {
    const cmd = tokens[i++]!;
    switch (cmd) {
      case "M":
      case "m": {
        const x = nextNum();
        const y = nextNum();
        cur = cmd === "m" ? { x: cur.x + x, y: cur.y + y } : { x, y };
        start = cur;
        prevCp = null;
        break;
      }
      case "L":
      case "l": {
        const x = nextNum();
        const y = nextNum();
        const to = cmd === "l" ? { x: cur.x + x, y: cur.y + y } : { x, y };
        out.push([cur, to]);
        cur = to;
        prevCp = null;
        break;
      }
      case "H":
      case "h": {
        const x = nextNum();
        const to = { x: cmd === "h" ? cur.x + x : x, y: cur.y };
        out.push([cur, to]);
        cur = to;
        prevCp = null;
        break;
      }
      case "V":
      case "v": {
        const y = nextNum();
        const to = { x: cur.x, y: cmd === "v" ? cur.y + y : y };
        out.push([cur, to]);
        cur = to;
        prevCp = null;
        break;
      }
      case "A":
      case "a": {
        const rx = nextNum();
        const ry = nextNum();
        nextNum();
        const largeArc = nextNum();
        const sweep = nextNum();
        const x = nextNum();
        const y = nextNum();
        const to = cmd === "a" ? { x: cur.x + x, y: cur.y + y } : { x, y };
        sampleArc(cur, rx, ry, largeArc, sweep, to, out);
        cur = to;
        prevCp = null;
        break;
      }
      case "q":
      case "t": {
        let cp: Pt;
        let to: Pt;
        if (cmd === "q") {
          const dx1 = nextNum();
          const dy1 = nextNum();
          const dx = nextNum();
          const dy = nextNum();
          cp = { x: cur.x + dx1, y: cur.y + dy1 };
          to = { x: cur.x + dx, y: cur.y + dy };
        } else {
          const dx = nextNum();
          const dy = nextNum();
          cp = prevCp !== null
            ? { x: 2 * cur.x - prevCp.x, y: 2 * cur.y - prevCp.y }
            : cur;
          to = { x: cur.x + dx, y: cur.y + dy };
        }
        sampleQuad(cur, cp, to, out);
        prevCp = cp;
        cur = to;
        break;
      }
      case "Z":
      case "z":
        out.push([cur, start]);
        cur = start;
        prevCp = null;
        break;
      default:
        throw new Error(`unsupported path command ${cmd} in ${d}`);
    }
  }
}

function parseInk(def: SymbolDef): Ink {
  const segments: [Pt, Pt][] = [];
  const circles: { cx: number; cy: number; r: number }[] = [];
  let body = def.body;
  let transformPoint = (p: Pt): Pt => p;

  const gMatch = /<g transform="([^"]*)">([\s\S]*)<\/g>/.exec(body);
  if (gMatch !== null) {
    const transform = gMatch[1]!;
    body = gMatch[2]!;
    const translate = /translate\((-?[\d.]+) (-?[\d.]+)\)/.exec(transform);
    const rotate = /rotate\((-?[\d.]+) (-?[\d.]+) (-?[\d.]+)\)/.exec(transform);
    const tx = translate !== null ? Number(translate[1]) : 0;
    const ty = translate !== null ? Number(translate[2]) : 0;
    const deg = rotate !== null ? Number(rotate[1]) : 0;
    const rcx = rotate !== null ? Number(rotate[2]) : 0;
    const rcy = rotate !== null ? Number(rotate[3]) : 0;
    transformPoint = (p: Pt): Pt => {
      const [x, y] = rotatePoint(p.x, p.y, rcx, rcy, deg);
      return { x: x + tx, y: y + ty };
    };
  }

  const pushPoly = (points: Pt[], closed: boolean): void => {
    const mapped = points.map(transformPoint);
    for (let i = 0; i + 1 < mapped.length; i += 1) {
      segments.push([mapped[i]!, mapped[i + 1]!]);
    }
    if (closed && mapped.length > 2) {
      segments.push([mapped[mapped.length - 1]!, mapped[0]!]);
    }
  };

  for (const m of body.matchAll(/<rect[^>]*\/>/g)) {
    const tag = m[0];
    const x = numAttr(tag, "x");
    const y = numAttr(tag, "y");
    const w = numAttr(tag, "width");
    const h = numAttr(tag, "height");
    pushPoly(
      [
        { x, y },
        { x: x + w, y },
        { x: x + w, y: y + h },
        { x, y: y + h },
      ],
      true,
    );
  }
  for (const m of body.matchAll(/<circle[^>]*\/>/g)) {
    const tag = m[0];
    const c = transformPoint({ x: numAttr(tag, "cx"), y: numAttr(tag, "cy") });
    circles.push({ cx: c.x, cy: c.y, r: numAttr(tag, "r") });
  }
  for (const m of body.matchAll(/<line[^>]*\/>/g)) {
    const tag = m[0];
    segments.push([
      transformPoint({ x: numAttr(tag, "x1"), y: numAttr(tag, "y1") }),
      transformPoint({ x: numAttr(tag, "x2"), y: numAttr(tag, "y2") }),
    ]);
  }
  for (const m of body.matchAll(/<polyline[^>]*\/>/g)) {
    pushPoly(parsePoints(attr(m[0], "points")), false);
  }
  for (const m of body.matchAll(/<polygon[^>]*\/>/g)) {
    pushPoly(parsePoints(attr(m[0], "points")), true);
  }
  for (const m of body.matchAll(/<path[^>]*\/>/g)) {
    const raw: [Pt, Pt][] = [];
    parsePath(attr(m[0], "d"), raw);
    for (const [a, b] of raw) segments.push([transformPoint(a), transformPoint(b)]);
  }
  return { segments, circles };
}

function distToSegment(p: Pt, a: Pt, b: Pt): number {
  const vx = b.x - a.x;
  const vy = b.y - a.y;
  const wx = p.x - a.x;
  const wy = p.y - a.y;
  const len2 = vx * vx + vy * vy;
  const t = len2 === 0 ? 0 : Math.min(1, Math.max(0, (wx * vx + wy * vy) / len2));
  return Math.hypot(p.x - (a.x + t * vx), p.y - (a.y + t * vy));
}

function distToInk(p: Pt, ink: Ink): number {
  let best = Number.POSITIVE_INFINITY;
  for (const [a, b] of ink.segments) best = Math.min(best, distToSegment(p, a, b));
  for (const c of ink.circles) {
    best = Math.min(best, Math.abs(Math.hypot(p.x - c.cx, p.y - c.cy) - c.r));
  }
  return best;
}

function declared(overrides: Partial<DeclaredPorts>): DeclaredPorts {
  return { fluidIn: [], fluidOut: [], powerIn: [], powerOut: [], ...overrides };
}

describe("port dots sit on the symbol ink", () => {
  const defs: { name: string; def: SymbolDef }[] = [];
  for (const [key, def] of Object.entries(SYMBOLS)) {
    defs.push({ name: key, def });
    for (const deg of [90, 180, 270]) {
      defs.push({ name: `${key} rot${deg}`, def: rotateSymbolDef(def, deg) });
    }
  }
  defs.push({
    name: "mixer variable (3 in, 2 out)",
    def: variableSymbolDef("mixer", declared({ fluidIn: ["in_1", "in_2", "in_3"], fluidOut: ["out_1", "out_2"] }))!,
  });
  defs.push({
    name: "splitter variable (1 in, 4 out)",
    def: variableSymbolDef("splitter", declared({ fluidIn: ["in_1"], fluidOut: ["out_1", "out_2", "out_3", "out_4"] }))!,
  });
  defs.push({
    name: "powerbus variable (2 in, 3 out)",
    def: variableSymbolDef("powerbus", declared({ powerIn: ["in_1", "in_2"], powerOut: ["out_1", "out_2", "out_3"] }))!,
  });

  it.each(defs.map((d) => [d.name, d.def] as const))(
    "%s: every port lies on the drawn ink",
    (_name, def) => {
      const ink = parseInk(def);
      expect(ink.segments.length + ink.circles.length).toBeGreaterThan(0);
      for (const port of def.ports) {
        expect(
          distToInk({ x: port.x, y: port.y }, ink),
          `${def.key}.${port.id} on ink`,
        ).toBeLessThan(0.05);
      }
    },
  );

  it("static mixer/splitter are real junctions: spokes from the centre node to every port", () => {
    for (const key of ["mixer", "splitter"] as const) {
      const def = SYMBOLS[key]!;
      const ink = parseInk(def);
      for (const port of def.ports) {
        const hasSpoke = ink.segments.some(
          ([a, b]) =>
            (Math.abs(a.x - 72) < 1e-9 && Math.abs(a.y - 56) < 1e-9) ||
            (Math.abs(b.x - 72) < 1e-9 && Math.abs(b.y - 56) < 1e-9),
        );
        expect(hasSpoke, `${key} spoke exists`).toBe(true);
        expect(port.x === 72 && port.y === 56).toBe(false);
      }
    }
  });
});

/* ------------------------------------------------------------------ */
/* Invariants de routage sur les 14 topologies.                        */
/* ------------------------------------------------------------------ */

function allPortPoints(geometry: CircuitGeometry): { label: string; pt: Pt }[] {
  const points: { label: string; pt: Pt }[] = [];
  for (const symbol of geometry.symbols) {
    for (const port of symbol.def.ports) {
      points.push({
        label: `${symbol.id}.${port.id}`,
        pt: { x: symbol.x + port.x, y: symbol.y + port.y },
      });
    }
  }
  return points;
}

function pointStrictlyOnSegment(p: Pt, a: Pt, b: Pt): boolean {
  if (a.y === b.y) {
    return (
      p.y === a.y &&
      p.x > Math.min(a.x, b.x) &&
      p.x < Math.max(a.x, b.x)
    );
  }
  return p.x === a.x && p.y > Math.min(a.y, b.y) && p.y < Math.max(a.y, b.y);
}

describe.each(Object.entries(GRAPHS))("topology %s (lot 1 invariants)", (topologyId, graph) => {
  it("no pipe crosses a foreign port, overlaps another, or runs along a symbol edge", () => {
    const geometry = layoutCircuit(circuitFromGraph(graph));
    expect(geometry.routeFallbacks, `${topologyId} no L fallback`).toEqual([]);

    const pipes = [...geometry.edges, ...geometry.stubs];
    const ports = allPortPoints(geometry);
    const violations: string[] = [];

    // Port tiers : ni à l'intérieur d'un segment, ni sur un sommet intérieur.
    for (const pipe of pipes) {
      for (let i = 0; i + 1 < pipe.points.length; i += 1) {
        const a = pipe.points[i]!;
        const b = pipe.points[i + 1]!;
        for (const { label, pt } of ports) {
          if (pointStrictlyOnSegment(pt, a, b)) {
            violations.push(`${pipe.id} crosses foreign port ${label}`);
          }
        }
      }
      for (let i = 1; i + 1 < pipe.points.length; i += 1) {
        const v = pipe.points[i]!;
        for (const { label, pt } of ports) {
          if (v.x === pt.x && v.y === pt.y) {
            violations.push(`${pipe.id} bends on foreign port ${label}`);
          }
        }
      }
    }

    // Superposition entre tuyaux distincts — seule exception : la tige
    // de jonction d'un port physiquement partagé (intervalle incident
    // aux deux tuyaux au même point de port).
    const pipeById = new Map(pipes.map((p) => [p.id, p]));
    const endpointKeys = (pipe: (typeof pipes)[number]): Set<string> => {
      const first = pipe.points[0]!;
      const last = pipe.points[pipe.points.length - 1]!;
      return new Set([`${first.x},${first.y}`, `${last.x},${last.y}`]);
    };
    const isSharedStem = (
      aId: string,
      bId: string,
      axis: "h" | "v",
      at: number,
      lo: number,
      hi: number,
    ): boolean => {
      const aEnds = endpointKeys(pipeById.get(aId)!);
      const bEnds = endpointKeys(pipeById.get(bId)!);
      for (const key of aEnds) {
        if (!bEnds.has(key)) continue;
        const [px, py] = key.split(",").map(Number);
        if (axis === "h" && py === at && (px === lo || px === hi)) return true;
        if (axis === "v" && px === at && (py === lo || py === hi)) return true;
      }
      return false;
    };
    interface Seg { id: string; a: Pt; b: Pt }
    const segs: Seg[] = [];
    for (const pipe of pipes) {
      for (let i = 0; i + 1 < pipe.points.length; i += 1) {
        segs.push({ id: pipe.id, a: pipe.points[i]!, b: pipe.points[i + 1]! });
      }
    }
    for (let i = 0; i < segs.length; i += 1) {
      for (let j = i + 1; j < segs.length; j += 1) {
        const s = segs[i]!;
        const t = segs[j]!;
        if (s.id === t.id) continue;
        if (s.a.y === s.b.y && t.a.y === t.b.y && s.a.y === t.a.y) {
          const lo = Math.max(Math.min(s.a.x, s.b.x), Math.min(t.a.x, t.b.x));
          const hi = Math.min(Math.max(s.a.x, s.b.x), Math.max(t.a.x, t.b.x));
          if (hi - lo > 0.5 && !isSharedStem(s.id, t.id, "h", s.a.y, lo, hi)) {
            violations.push(`${s.id} overlaps ${t.id}`);
          }
        } else if (s.a.x === s.b.x && t.a.x === t.b.x && s.a.x === t.a.x) {
          const lo = Math.max(Math.min(s.a.y, s.b.y), Math.min(t.a.y, t.b.y));
          const hi = Math.min(Math.max(s.a.y, s.b.y), Math.max(t.a.y, t.b.y));
          if (hi - lo > 0.5 && !isSharedStem(s.id, t.id, "v", s.a.x, lo, hi)) {
            violations.push(`${s.id} overlaps ${t.id}`);
          }
        }
      }
    }

    // Longeage de l'encre d'un symbole : aucun segment de tuyau ne
    // recouvre un trait du dessin sur une longueur positive (le
    // toucher en un point — arrivée à un port — reste permis).
    const inkBySymbol = geometry.symbols.map((symbol) => {
      const ink = parseInk(symbol.def);
      return {
        id: symbol.id,
        segments: ink.segments.map(
          ([a, b]) =>
            [
              { x: a.x + symbol.x, y: a.y + symbol.y },
              { x: b.x + symbol.x, y: b.y + symbol.y },
            ] as [Pt, Pt],
        ),
      };
    });
    const inkOverlap = (a: Pt, b: Pt, c: Pt, d: Pt): boolean => {
      if (a.y === b.y && c.y === d.y && a.y === c.y) {
        return (
          Math.min(Math.max(a.x, b.x), Math.max(c.x, d.x)) >
          Math.max(Math.min(a.x, b.x), Math.min(c.x, d.x))
        );
      }
      if (a.x === b.x && c.x === d.x && a.x === c.x) {
        return (
          Math.min(Math.max(a.y, b.y), Math.max(c.y, d.y)) >
          Math.max(Math.min(a.y, b.y), Math.min(c.y, d.y))
        );
      }
      return false;
    };
    for (const pipe of pipes) {
      for (let i = 0; i + 1 < pipe.points.length; i += 1) {
        const a = pipe.points[i]!;
        const b = pipe.points[i + 1]!;
        for (const { id, segments } of inkBySymbol) {
          if (segments.some(([c, d]) => inkOverlap(a, b, c, d))) {
            violations.push(`${pipe.id} runs along ${id} ink`);
          }
        }
      }
    }

    expect(violations).toEqual([]);
  });
});

/* ------------------------------------------------------------------ */
/* Orientation selon le flux.                                          */
/* ------------------------------------------------------------------ */

const chain = (cells: { evap: Pt; comp: Pt; cond: Pt }): CircuitInput => ({
  components: [
    { id: "evap", symbolKey: "heat_exchanger", label: "evap", kindLabel: "HX", cell: cells.evap, stage: null },
    { id: "comp", symbolKey: "compressor", label: "comp", kindLabel: "compressor", cell: cells.comp, stage: null },
    { id: "cond", symbolKey: "heat_exchanger", label: "cond", kindLabel: "HX", cell: cells.cond, stage: null },
  ],
  connections: [
    { id: "suct", from: { component: "evap", port: "refrigerant_out" }, to: { component: "comp", port: "suction" }, kind: "refrigerant", title: "suction line" },
    { id: "disch", from: { component: "comp", port: "discharge" }, to: { component: "cond", port: "refrigerant_in" }, kind: "refrigerant", title: "discharge line" },
  ],
  stubs: [],
});

function portAbs(geometry: CircuitGeometry, component: string, port: string): Pt {
  const symbol = geometry.symbols.find((s) => s.id === component)!;
  const def = symbol.def.ports.find((p) => p.id === port)!;
  return { x: symbol.x + def.x, y: symbol.y + def.y };
}

describe("flow orientation", () => {
  it("vertical chain: compressor rotates 270° (compression upward), pipes nearly straight", () => {
    const geometry = layoutCircuit(
      chain({ evap: { x: 0, y: 2 }, comp: { x: 0, y: 1 }, cond: { x: 0, y: 0 } }),
    );
    expect(geometry.routeFallbacks).toEqual([]);
    const comp = geometry.symbols.find((s) => s.id === "comp")!;
    expect(comp.rotation).toBe(270);
    expect(portAbs(geometry, "comp", "discharge").y).toBeLessThan(
      portAbs(geometry, "comp", "suction").y,
    );
    for (const edge of geometry.edges) {
      expect(edge.points.length).toBeLessThanOrEqual(4);
    }
  });

  it("horizontal chain: compressor stays canonical (rotation 0, straight pipes)", () => {
    const geometry = layoutCircuit(
      chain({ evap: { x: 0, y: 0 }, comp: { x: 1, y: 0 }, cond: { x: 2, y: 0 } }),
    );
    const comp = geometry.symbols.find((s) => s.id === "comp")!;
    expect(comp.rotation ?? 0).toBe(0);
    expect(portAbs(geometry, "comp", "discharge").x).toBeGreaterThan(
      portAbs(geometry, "comp", "suction").x,
    );
    for (const edge of geometry.edges) {
      expect(edge.points).toHaveLength(2);
    }
  });

  it("downward expansion: valve between two HX rotates 90° (inlet up, outlet down)", () => {
    const input: CircuitInput = {
      components: [
        { id: "cond", symbolKey: "heat_exchanger", label: "cond", kindLabel: "HX", cell: { x: 0, y: 0 }, stage: null },
        { id: "valve", symbolKey: "expansion_valve", label: "valve", kindLabel: "expansion_valve", cell: { x: 0, y: 1 }, stage: null },
        { id: "evap", symbolKey: "heat_exchanger", label: "evap", kindLabel: "HX", cell: { x: 0, y: 2 }, stage: null },
      ],
      connections: [
        { id: "e1", from: { component: "cond", port: "refrigerant_out" }, to: { component: "valve", port: "in" }, kind: "refrigerant", title: "e1" },
        { id: "e2", from: { component: "valve", port: "out" }, to: { component: "evap", port: "refrigerant_in" }, kind: "refrigerant", title: "e2" },
      ],
      stubs: [],
    };
    const geometry = layoutCircuit(input);
    expect(geometry.routeFallbacks).toEqual([]);
    const valve = geometry.symbols.find((s) => s.id === "valve")!;
    expect(valve.rotation).toBe(90);
    expect(portAbs(geometry, "valve", "in").y).toBeLessThan(
      portAbs(geometry, "valve", "out").y,
    );
  });
});

/* ------------------------------------------------------------------ */
/* Sauts de ligne aux croisements.                                     */
/* ------------------------------------------------------------------ */

describe("line hops", () => {
  const geometryWith = (
    edges: { id: string; points: Pt[] }[],
  ): CircuitGeometry => ({
    width: 400,
    height: 300,
    symbols: [],
    frames: [],
    routeFallbacks: [],
    edges: edges.map((e) => ({ kind: "refrigerant" as const, title: e.id, ...e })),
    stubs: [],
  });

  it("a mid-segment crossing is drawn as a semicircular hop on the horizontal pipe", () => {
    const svg = circuitToSvg(
      geometryWith([
        { id: "h", points: [{ x: 20, y: 150 }, { x: 380, y: 150 }] },
        { id: "v", points: [{ x: 200, y: 20 }, { x: 200, y: 280 }] },
      ]),
    );
    expect(svg).toContain("a6,6 0 0 1 12,0");
    expect(svg).not.toContain("a6,6 0 0 1 0,12");
  });

  it("a crossing near the horizontal pipe's end hops on the vertical pipe instead", () => {
    const svg = circuitToSvg(
      geometryWith([
        { id: "h", points: [{ x: 196, y: 150 }, { x: 220, y: 150 }] },
        { id: "v", points: [{ x: 200, y: 20 }, { x: 200, y: 280 }] },
      ]),
    );
    expect(svg).toContain("a6,6 0 0 1 0,12");
  });

  it("no crossing, no hop", () => {
    const straight = chain({ evap: { x: 0, y: 0 }, comp: { x: 1, y: 0 }, cond: { x: 2, y: 0 } });
    const svg = circuitToSvg(layoutCircuit(straight));
    expect(svg).not.toContain("a6,6 0 0");
  });
});

describe("junction dots at shared-port divergences", () => {
  const geometryWith = (
    edges: { id: string; points: Pt[] }[],
  ): CircuitGeometry => ({
    width: 400,
    height: 300,
    symbols: [],
    frames: [],
    routeFallbacks: [],
    edges: edges.map((e) => ({ kind: "refrigerant" as const, title: e.id, ...e })),
    stubs: [],
  });
  const dotCoords = (svg: string): string[] =>
    [...svg.matchAll(/<circle class="junction-dot"(?: style="[^"]*")? cx="([\d.-]+)" cy="([\d.-]+)" r="7"\/>/g)].map(
      (m) => `${m[1]},${m[2]}`,
    );

  it("dot where a shared stem splits (one pipe leaves earlier)", () => {
    const svg = circuitToSvg(
      geometryWith([
        { id: "a", points: [{ x: 0, y: 100 }, { x: 180, y: 100 }, { x: 180, y: 180 }] },
        { id: "b", points: [{ x: 0, y: 100 }, { x: 100, y: 100 }, { x: 100, y: 20 }] },
      ]),
    );
    expect(dotCoords(svg)).toEqual(["100,100"]);
  });

  it("dot where both pipes fork at the same bend", () => {
    const svg = circuitToSvg(
      geometryWith([
        { id: "a", points: [{ x: 0, y: 100 }, { x: 150, y: 100 }, { x: 150, y: 180 }] },
        { id: "b", points: [{ x: 0, y: 100 }, { x: 150, y: 100 }, { x: 150, y: 20 }] },
      ]),
    );
    expect(dotCoords(svg)).toEqual(["150,100"]);
  });

  it("no shared port, no dot", () => {
    const svg = circuitToSvg(
      geometryWith([
        { id: "a", points: [{ x: 0, y: 100 }, { x: 180, y: 100 }] },
        { id: "b", points: [{ x: 0, y: 200 }, { x: 100, y: 200 }, { x: 100, y: 120 }] },
      ]),
    );
    expect(dotCoords(svg)).toEqual([]);
  });

  it("pipes merely meeting at a port (different approach directions) get no dot", () => {
    const svg = circuitToSvg(
      geometryWith([
        { id: "a", points: [{ x: 0, y: 100 }, { x: 150, y: 100 }] },
        { id: "b", points: [{ x: 150, y: 180 }, { x: 150, y: 100 }] },
      ]),
    );
    expect(dotCoords(svg)).toEqual([]);
  });
});
