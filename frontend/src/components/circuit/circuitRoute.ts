/**
 * Routage orthogonal des arêtes sur grille de Hanan (lignes issues des
 * coordonnées de ports et des bords des boîtes d'encre ± marge).
 * Dijkstra sur (intersection, direction d'arrivée) : longueur + coudes
 * + croisements avec les tracés déjà posés. Contraintes DUR : aucun
 * segment ne pénètre l'intérieur d'un symbole ni ne longe son bord,
 * aucun ne passe par le point d'un port tiers, aucun ne se superpose
 * à un tracé déjà posé (hors tige de jonction d'un port physiquement
 * partagé) ; premier pas selon la normale du port source,
 * arrivée face à la normale du port cible. Le repli en L de dernier
 * recours est signalé (`fellBack`) — jamais silencieux : les tests
 * d'acceptation exigent qu'aucune route ne l'emprunte.
 */

import type { PlacedPort, PlacedSymbol, Pt } from "./circuitCore";
import { axisNormal } from "./symbols";

export interface Box {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

/**
 * Obstacle de routage : la boîte d'encre, ou — quand un contour
 * d'encre convexe est fourni (trapézoïde) — ce polygone, dont les
 * vides de boîte deviennent traversables (jamais l'encre elle-même).
 */
export interface Obstacle extends Box {
  polygon?: Pt[];
}

const BEND_COST = 14;
const GRID_MARGIN = 12;

/** Vrai si le segment (orthogonal) pénètre l'intérieur de la boîte. */
function segmentHitsBoxInterior(a: Pt, b: Pt, box: Box): boolean {
  if (a.y === b.y) {
    return box.y0 < a.y && a.y < box.y1 && Math.max(a.x, b.x) > box.x0 && Math.min(a.x, b.x) < box.x1 && Math.max(Math.min(a.x, b.x), box.x0) < Math.min(Math.max(a.x, b.x), box.x1);
  }
  if (a.x === b.x) {
    return box.x0 < a.x && a.x < box.x1 && Math.max(Math.min(a.y, b.y), box.y0) < Math.min(Math.max(a.y, b.y), box.y1);
  }
  return true;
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

function segmentsProperlyCross(a: Pt, b: Pt, c: Pt, d: Pt): boolean {
  const orient = (p: Pt, q: Pt, r: Pt): number =>
    Math.sign((q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x));
  const o1 = orient(a, b, c);
  const o2 = orient(a, b, d);
  const o3 = orient(c, d, a);
  const o4 = orient(c, d, b);
  return o1 !== 0 && o2 !== 0 && o3 !== 0 && o4 !== 0 && o1 !== o2 && o3 !== o4;
}

function segmentOverlapsSegment(a: Pt, b: Pt, c: Pt, d: Pt): boolean {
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
}

/**
 * Vrai si le segment pénètre l'intérieur du polygone convexe, ou
 * longe l'un de ses bords sur une longueur positive. Toucher le bord
 * en un point (arrivée par la normale à un port) reste permis.
 */
function segmentHitsPolygonInterior(a: Pt, b: Pt, polygon: Pt[]): boolean {
  if (pointInPolygonStrict(a, polygon) || pointInPolygonStrict(b, polygon)) {
    return true;
  }
  const mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
  if (pointInPolygonStrict(mid, polygon)) return true;
  for (let i = 0; i < polygon.length; i += 1) {
    const c = polygon[i]!;
    const d = polygon[(i + 1) % polygon.length]!;
    if (segmentsProperlyCross(a, b, c, d)) return true;
    if (segmentOverlapsSegment(a, b, c, d)) return true;
  }
  return false;
}

function segmentHitsInterior(a: Pt, b: Pt, obstacle: Obstacle): boolean {
  if (obstacle.polygon !== undefined) {
    return segmentHitsPolygonInterior(a, b, obstacle.polygon);
  }
  return segmentHitsBoxInterior(a, b, obstacle);
}

function pathClear(points: Pt[], obstacles: Obstacle[]): boolean {
  for (let i = 0; i + 1 < points.length; i += 1) {
    const a = points[i]!;
    const b = points[i + 1]!;
    if (a.x === b.x && a.y === b.y) continue;
    for (const box of obstacles) {
      if (segmentHitsInterior(a, b, box)) return false;
    }
  }
  return true;
}

/**
 * Vrai si le segment orthogonal longe le bord d'une boîte sur une
 * longueur positive (un tuyau ne doit jamais suivre le trait d'un
 * symbole ; le franchir en un point — départ/arrivée par la normale —
 * reste permis).
 */
function segmentRunsAlongEdge(a: Pt, b: Pt, obstacles: Obstacle[]): boolean {
  for (const box of obstacles) {
    if (a.y === b.y) {
      if (
        (a.y === box.y0 || a.y === box.y1) &&
        Math.min(Math.max(a.x, b.x), box.x1) > Math.max(Math.min(a.x, b.x), box.x0)
      ) {
        return true;
      }
    } else if (a.x === b.x) {
      if (
        (a.x === box.x0 || a.x === box.x1) &&
        Math.min(Math.max(a.y, b.y), box.y1) > Math.max(Math.min(a.y, b.y), box.y0)
      ) {
        return true;
      }
    } else {
      return true;
    }
  }
  return false;
}

function simplify(points: Pt[]): Pt[] {
  const out: Pt[] = [];
  for (const point of points) {
    const last = out[out.length - 1];
    if (last !== undefined && last.x === point.x && last.y === point.y) continue;
    if (out.length >= 2) {
      const prev = out[out.length - 2]!;
      const cur = out[out.length - 1]!;
      const straight =
        (prev.x === cur.x && cur.x === point.x) || (prev.y === cur.y && cur.y === point.y);
      if (straight) {
        out[out.length - 1] = point;
        continue;
      }
    }
    out.push(point);
  }
  return out;
}

export interface RouteOptions {
  /** Coût par crossing avec un tracé déjà posé (absent/0 = ignorés). */
  crossingCost?: number;
}

export interface RouteResult {
  points: Pt[];
  /** Vrai si le repli en L a été utilisé (Dijkstra sans chemin). */
  fellBack: boolean;
}

/**
 * Routage orthogonal sur grille de Hanan : lignes verticales/horizontales
 * issues des coordonnées de ports et des bords des boîtes d'encre
 * (± marge). Dijkstra sur (intersection, direction d'arrivée) : coût =
 * longueur + pénalité de coude + croisements ; superposition, passage
 * par un port tiers, traversée ou longeage d'un symbole interdits en
 * dur. Le premier pas suit la normale du port source, le dernier
 * arrive selon la normale du port cible.
 */
export function routeEdge(
  p1: PlacedPort,
  p2: PlacedPort,
  obstacles: Obstacle[],
  symbols: PlacedSymbol[],
  previous: Pt[][],
  options: RouteOptions = {},
): RouteResult {
  const xs = new Set<number>([p1.x, p2.x]);
  const ys = new Set<number>([p1.y, p2.y]);
  for (const symbol of symbols) {
    const b = symbol.def.bodyBox;
    xs.add(symbol.x + b.x0 - GRID_MARGIN);
    xs.add(symbol.x + b.x1 + GRID_MARGIN);
    ys.add(symbol.y + b.y0 - GRID_MARGIN);
    ys.add(symbol.y + b.y1 + GRID_MARGIN);
    for (const port of symbol.def.ports) {
      xs.add(symbol.x + port.x);
      ys.add(symbol.y + port.y);
    }
  }
  // Lignes de dégagement des ports d'extrémité (8px le long de la
  // normale, côté accessible) : première sortie/dernière entrée
  // possibles même pour un port sur la frontière de la grille, et
  // jonction courte sur les ports partagés (tés). Lignes de frontière
  // au-delà des coordonnées extrêmes.
  const n1 = axisNormal(p1.axis);
  const n2 = axisNormal(p2.axis);
  if (n1.dx !== 0) xs.add(p1.x + n1.dx * 8);
  else ys.add(p1.y + n1.dy * 8);
  if (n2.dx !== 0) xs.add(p2.x + n2.dx * 8);
  else ys.add(p2.y + n2.dy * 8);
  xs.add(Math.min(...xs) - GRID_MARGIN);
  xs.add(Math.max(...xs) + GRID_MARGIN);
  ys.add(Math.min(...ys) - GRID_MARGIN);
  ys.add(Math.max(...ys) + GRID_MARGIN);
  const xList = [...xs].sort((a, b) => a - b);
  const yList = [...ys].sort((a, b) => a - b);
  const startXi = xList.indexOf(p1.x);
  const startYi = yList.indexOf(p1.y);
  const goalXi = xList.indexOf(p2.x);
  const goalYi = yList.indexOf(p2.y);

  // Points de ports tiers : les coordonnées sont des lignes de la
  // grille, donc interdire le nœud suffit à interdire le passage.
  const foreignPorts = new Set<string>();
  for (const symbol of symbols) {
    for (const port of symbol.def.ports) {
      foreignPorts.add(`${symbol.x + port.x},${symbol.y + port.y}`);
    }
  }
  foreignPorts.delete(`${p1.x},${p1.y}`);
  foreignPorts.delete(`${p2.x},${p2.y}`);

  const segClear = new Map<string, boolean>();
  const isClear = (ax: number, ay: number, bx: number, by: number): boolean => {
    const key = `${ax},${ay}-${bx},${by}`;
    let clear = segClear.get(key);
    if (clear === undefined) {
      const a = { x: ax, y: ay };
      const b = { x: bx, y: by };
      clear =
        pathClear([a, b], obstacles) && !segmentRunsAlongEdge(a, b, obstacles);
      segClear.set(key, clear);
    }
    return clear;
  };
  // Index des segments déjà routés par ligne : superposition et
  // croisements ne concernent que les parallèles sur la même ligne —
  // lookup sur les seuls segments de la ligne, pas de balayage total.
  const hByY = new Map<number, { lo: number; hi: number }[]>();
  const vByX = new Map<number, { lo: number; hi: number }[]>();
  for (const path of previous) {
    for (let j = 0; j + 1 < path.length; j += 1) {
      const c = path[j]!;
      const d = path[j + 1]!;
      if (c.y === d.y && c.x !== d.x) {
        const list = hByY.get(c.y) ?? [];
        list.push({ lo: Math.min(c.x, d.x), hi: Math.max(c.x, d.x) });
        hByY.set(c.y, list);
      } else if (c.x === d.x && c.y !== d.y) {
        const list = vByX.get(c.x) ?? [];
        list.push({ lo: Math.min(c.y, d.y), hi: Math.max(c.y, d.y) });
        vByX.set(c.x, list);
      }
    }
  }
  interface OverlapInterval { axis: "h" | "v"; at: number; lo: number; hi: number }
  const overlapsOf = (ax: number, ay: number, bx: number, by: number): OverlapInterval[] => {
    const out: OverlapInterval[] = [];
    if (ay === by) {
      const lo = Math.min(ax, bx);
      const hi = Math.max(ax, bx);
      for (const r of hByY.get(ay) ?? []) {
        const oLo = Math.max(lo, r.lo);
        const oHi = Math.min(hi, r.hi);
        if (oHi > oLo) out.push({ axis: "h", at: ay, lo: oLo, hi: oHi });
      }
      return out;
    }
    const lo = Math.min(ay, by);
    const hi = Math.max(ay, by);
    for (const r of vByX.get(ax) ?? []) {
      const oLo = Math.max(lo, r.lo);
      const oHi = Math.min(hi, r.hi);
      if (oHi > oLo) out.push({ axis: "v", at: ax, lo: oLo, hi: oHi });
    }
    return out;
  };
  /**
   * Tige de jonction : intervalle le long de la normale d'un port
   * d'extrémité déjà couvert par un tracé incident au même port
   * (té physiquement partagé — seule superposition tolérée).
   */
  const stemAt = (
    port: Pt,
    normal: { dx: number; dy: number },
  ): OverlapInterval | null => {
    let maxLen = 0;
    for (const path of previous) {
      for (let j = 0; j + 1 < path.length; j += 1) {
        const c = path[j]!;
        const d = path[j + 1]!;
        const other =
          c.x === port.x && c.y === port.y
            ? d
            : d.x === port.x && d.y === port.y
              ? c
              : null;
        if (other === null) continue;
        const vx = other.x - port.x;
        const vy = other.y - port.y;
        if (vx * normal.dx + vy * normal.dy <= 0) continue;
        if (normal.dx !== 0 && vy !== 0) continue;
        if (normal.dy !== 0 && vx !== 0) continue;
        maxLen = Math.max(maxLen, Math.abs(vx) + Math.abs(vy));
      }
    }
    if (maxLen === 0) return null;
    return normal.dx !== 0
      ? {
          axis: "h",
          at: port.y,
          lo: Math.min(port.x, port.x + normal.dx * maxLen),
          hi: Math.max(port.x, port.x + normal.dx * maxLen),
        }
      : {
          axis: "v",
          at: port.x,
          lo: Math.min(port.y, port.y + normal.dy * maxLen),
          hi: Math.max(port.y, port.y + normal.dy * maxLen),
        };
  };
  const stem1 = stemAt(p1, n1);
  const stem2 = stemAt(p2, n2);
  const onStem = (interval: OverlapInterval): boolean => {
    for (const stem of [stem1, stem2]) {
      if (
        stem !== null &&
        stem.axis === interval.axis &&
        stem.at === interval.at &&
        interval.lo >= stem.lo &&
        interval.hi <= stem.hi
      ) {
        return true;
      }
    }
    return false;
  };
  // Croisements comptés une fois, au nœud d'arrivée du pas (un pas
  // vertical arrive sur la ligne y=by, un pas horizontal sur x=bx) ;
  // intérieur strict au segment croisé.
  const crossingsOf = (ax: number, ay: number, bx: number, by: number): number => {
    let total = 0;
    if (ax === bx) {
      for (const r of hByY.get(by) ?? []) if (r.lo < ax && ax < r.hi) total += 1;
    } else {
      for (const r of vByX.get(bx) ?? []) if (r.lo < ay && ay < r.hi) total += 1;
    }
    return total;
  };

  // État : (xi, yi, dir) avec dir 0=départ, 1=horizontal, 2=vertical.
  const stateKey = (xi: number, yi: number, dir: number): string => `${xi},${yi},${dir}`;
  const dist = new Map<string, number>();
  const prev = new Map<string, string>();
  const startKey = stateKey(startXi, startYi, 0);
  dist.set(startKey, 0);
  // File de priorité (distance, séquence d'insertion) : même départage
  // des égalités que l'ancien balayage linéaire, en O(log n) par pas.
  const heap: { d: number; seq: number; key: string }[] = [];
  let heapSeq = 0;
  const heapLess = (a: { d: number; seq: number }, b: { d: number; seq: number }): boolean =>
    a.d !== b.d ? a.d < b.d : a.seq < b.seq;
  const heapPush = (d: number, key: string): void => {
    heap.push({ d, seq: heapSeq, key });
    heapSeq += 1;
    let i = heap.length - 1;
    while (i > 0) {
      const parent = (i - 1) >> 1;
      if (!heapLess(heap[i]!, heap[parent]!)) break;
      [heap[i], heap[parent]] = [heap[parent]!, heap[i]!];
      i = parent;
    }
  };
  const heapPop = (): { d: number; key: string } => {
    const top = heap[0]!;
    const last = heap.pop()!;
    if (heap.length > 0) {
      heap[0] = last;
      let i = 0;
      for (;;) {
        const left = 2 * i + 1;
        const right = left + 1;
        let smallest = i;
        if (left < heap.length && heapLess(heap[left]!, heap[smallest]!)) smallest = left;
        if (right < heap.length && heapLess(heap[right]!, heap[smallest]!)) smallest = right;
        if (smallest === i) break;
        [heap[i], heap[smallest]] = [heap[smallest]!, heap[i]!];
        i = smallest;
      }
    }
    return top;
  };
  heapPush(0, startKey);
  let goalKey: string | null = null;

  const at = (key: string): { xi: number; yi: number; dir: number } => {
    const [xi, yi, dir] = key.split(",").map(Number);
    return { xi: xi!, yi: yi!, dir: dir! };
  };

  while (heap.length > 0) {
    const { d: currentDist, key: current } = heapPop();
    if (currentDist !== dist.get(current)) continue; // entrée périmée
    const { xi, yi, dir } = at(current);
    if (xi === goalXi && yi === goalYi && dir !== 0) {
      goalKey = current;
      break;
    }
    const moves: { nxi: number; nyi: number; ndir: number; dx: number; dy: number }[] = [];
    if (xi > 0) moves.push({ nxi: xi - 1, nyi: yi, ndir: 1, dx: -1, dy: 0 });
    if (xi + 1 < xList.length) moves.push({ nxi: xi + 1, nyi: yi, ndir: 1, dx: 1, dy: 0 });
    if (yi > 0) moves.push({ nxi: xi, nyi: yi - 1, ndir: 2, dx: 0, dy: -1 });
    if (yi + 1 < yList.length) moves.push({ nxi: xi, nyi: yi + 1, ndir: 2, dx: 0, dy: 1 });
    for (const move of moves) {
      // Premier pas : uniquement selon la normale du port source.
      if (dir === 0 && (move.dx !== n1.dx || move.dy !== n1.dy)) continue;
      // Arrivée au port cible : uniquement face à sa normale.
      const isGoal = move.nxi === goalXi && move.nyi === goalYi;
      if (isGoal && (move.dx !== -n2.dx || move.dy !== -n2.dy)) continue;
      const ax = xList[xi]!;
      const ay = yList[yi]!;
      const bx = xList[move.nxi]!;
      const by = yList[move.nyi]!;
      if (!isClear(ax, ay, bx, by)) continue;
      // Contraintes dures : jamais sur un port tiers, jamais en
      // superposition d'un tracé déjà posé — hors tige de jonction
      // d'un port physiquement partagé.
      if (foreignPorts.has(`${bx},${by}`)) continue;
      if (overlapsOf(ax, ay, bx, by).some((interval) => !onStem(interval))) continue;
      const length = Math.abs(bx - ax) + Math.abs(by - ay);
      const bend = dir !== 0 && dir !== move.ndir ? BEND_COST : 0;
      const crossings =
        options.crossingCost !== undefined && options.crossingCost > 0
          ? crossingsOf(ax, ay, bx, by)
          : 0;
      const cost =
        currentDist + length + bend + (options.crossingCost ?? 0) * crossings;
      const nextKey = stateKey(move.nxi, move.nyi, move.ndir);
      if (cost < (dist.get(nextKey) ?? Number.POSITIVE_INFINITY)) {
        dist.set(nextKey, cost);
        prev.set(nextKey, current);
        heapPush(cost, nextKey);
      }
    }
  }

  if (goalKey === null) {
    // Repli : L orthogonal, signalé — les tests d'acceptation exigent
    // son absence sur toutes les topologies couvertes.
    const mid = { x: p2.x, y: p1.y };
    return { points: simplify([{ x: p1.x, y: p1.y }, mid, { x: p2.x, y: p2.y }]), fellBack: true };
  }
  const points: Pt[] = [];
  let key: string | undefined = goalKey;
  while (key !== undefined) {
    const { xi, yi } = at(key);
    points.push({ x: xList[xi]!, y: yList[yi]! });
    key = prev.get(key);
  }
  points.reverse();
  return { points: simplify(points), fellBack: false };
}

