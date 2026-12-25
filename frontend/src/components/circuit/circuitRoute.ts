/**
 * Routage orthogonal des arêtes sur grille de Hanan (lignes issues des
 * coordonnées de ports et des bords des boîtes d'encre ± marge).
 * Dijkstra sur (intersection, direction d'arrivée) : longueur + coudes
 * + superposition avec les tracés déjà posés. Aucun segment ne pénètre
 * l'intérieur d'un symbole ; premier pas selon la normale du port
 * source, arrivée face à la normale du port cible. Le repli en L de
 * dernier recours est signalé (`fellBack`) — jamais silencieux : les
 * tests d'acceptation exigent qu'aucune route ne l'emprunte.
 */

import type { PlacedPort, PlacedSymbol, Pt } from "./circuitCore";
import { axisNormal } from "./symbols";

export interface Box {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

const BEND_COST = 14;
const OVERLAP_COST = 10000;
const GRID_MARGIN = 12;

/** Vrai si le segment (orthogonal) pénètre l'intérieur de la boîte. */
function segmentHitsInterior(a: Pt, b: Pt, box: Box): boolean {
  if (a.y === b.y) {
    return box.y0 < a.y && a.y < box.y1 && Math.max(a.x, b.x) > box.x0 && Math.min(a.x, b.x) < box.x1 && Math.max(Math.min(a.x, b.x), box.x0) < Math.min(Math.max(a.x, b.x), box.x1);
  }
  if (a.x === b.x) {
    return box.x0 < a.x && a.x < box.x1 && Math.max(Math.min(a.y, b.y), box.y0) < Math.min(Math.max(a.y, b.y), box.y1);
  }
  return true;
}

function pathClear(points: Pt[], obstacles: Box[]): boolean {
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
 * longueur + pénalité de coude + superposition avec les tracés déjà
 * posés. Le premier pas suit la normale du port source, le dernier
 * arrive selon la normale du port cible.
 */
export function routeEdge(
  p1: PlacedPort,
  p2: PlacedPort,
  obstacles: Box[],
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

  const segClear = new Map<string, boolean>();
  const isClear = (ax: number, ay: number, bx: number, by: number): boolean => {
    const key = `${ax},${ay}-${bx},${by}`;
    let clear = segClear.get(key);
    if (clear === undefined) {
      clear = pathClear([{ x: ax, y: ay }, { x: bx, y: by }], obstacles);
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
  const overlapOf = (ax: number, ay: number, bx: number, by: number): number => {
    if (ay === by) {
      const lo = Math.min(ax, bx);
      const hi = Math.max(ax, bx);
      let total = 0;
      for (const r of hByY.get(ay) ?? []) total += Math.max(0, Math.min(hi, r.hi) - Math.max(lo, r.lo));
      return total;
    }
    const lo = Math.min(ay, by);
    const hi = Math.max(ay, by);
    let total = 0;
    for (const r of vByX.get(ax) ?? []) total += Math.max(0, Math.min(hi, r.hi) - Math.max(lo, r.lo));
    return total;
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
      const length = Math.abs(bx - ax) + Math.abs(by - ay);
      const bend = dir !== 0 && dir !== move.ndir ? BEND_COST : 0;
      const crossings =
        options.crossingCost !== undefined && options.crossingCost > 0
          ? crossingsOf(ax, ay, bx, by)
          : 0;
      const cost =
        currentDist + length + bend + OVERLAP_COST * overlapOf(ax, ay, bx, by) +
        (options.crossingCost ?? 0) * crossings;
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

