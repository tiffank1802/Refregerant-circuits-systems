/**
 * Sérialisation SVG de la géométrie de circuit : l'UNIQUE chemin de
 * rendu. Le même code produit le SVG exporté (fichier), le contenu du
 * canvas React des deux vues (Studio et OpenFLUME) et la géométrie
 * vérifiée par les tests — impossible de diverger.
 *
 * Traits 4 px, tuyaux 6 px pleins d'une seule couleur (les croisements
 * entre tuyaux se dessinent en saut de ligne), aucun fond peint :
 * le dessin se pose sur le fond de la page — encre via variables CSS
 * (--circuit-ink/--circuit-accent/--circuit-frame, repli clair pour les
 * fichiers autonomes) ; aucun nom ni valeur sur le schéma : les libellés
 * vivent dans les <title> (infobulles) et l'inspecteur. Coloration
 * optionnelle par arête (grandeur tracée, contraintes) en style inline —
 * elle remplace toujours la couleur unie.
 */

import type { CircuitGeometry, PlacedSymbol, Pt } from "./circuitCore";
import { SYMBOL_H, SYMBOL_W, axisNormal } from "./symbols";

/** Replis autonomes des variables d'encre (les pages fournissent les thèmes). */
const INK = "#20242e";
const ACCENT = "#2563eb";

function num(value: number): string {
  return String(Math.round(value * 10) / 10);
}

function esc(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

/** Rayon du saut de ligne dessiné aux croisements entre tuyaux. */
const HOP_RADIUS = 6;

interface Hop {
  /** Index du segment porteur du saut. */
  seg: number;
  horizontal: boolean;
  /** Abscisse (segment horizontal) ou ordonnée (segment vertical) du croisement. */
  at: number;
}

/**
 * Croisements intérieur-à-intérieur entre tuyaux distincts : l'un des
 * deux tuyaux saute par-dessus l'autre (demi-cercle plein, signe
 * conventionnel des schémas) — par convention le tuyau horizontal,
 * sauf s'il croise trop près d'un de ses coudes, auquel cas le
 * vertical saute. Trop près d'un coude des deux côtés : trait droit.
 */
function computeHops(paths: Pt[][]): Map<number, Hop[]> {
  const flat: { path: number; seg: number; a: Pt; b: Pt }[] = [];
  paths.forEach((points, pathIndex) => {
    for (let i = 0; i + 1 < points.length; i += 1) {
      flat.push({ path: pathIndex, seg: i, a: points[i]!, b: points[i + 1]! });
    }
  });
  const byPath = new Map<number, Hop[]>();
  const clear = HOP_RADIUS + 2;
  for (let i = 0; i < flat.length; i += 1) {
    for (let j = i + 1; j < flat.length; j += 1) {
      const s = flat[i]!;
      const t = flat[j]!;
      if (s.path === t.path) continue;
      const sVertical = s.a.x === s.b.x;
      const tVertical = t.a.x === t.b.x;
      if (sVertical === tVertical) continue;
      const v = sVertical ? s : t;
      const h = sVertical ? t : s;
      const cx = v.a.x;
      const cy = h.a.y;
      const hLo = Math.min(h.a.x, h.b.x);
      const hHi = Math.max(h.a.x, h.b.x);
      const vLo = Math.min(v.a.y, v.b.y);
      const vHi = Math.max(v.a.y, v.b.y);
      if (cx <= hLo || cx >= hHi || cy <= vLo || cy >= vHi) continue;
      const push = (path: number, seg: number, horizontal: boolean, at: number): void => {
        const list = byPath.get(path) ?? [];
        list.push({ seg, horizontal, at });
        byPath.set(path, list);
      };
      if (cx - hLo >= clear && hHi - cx >= clear) {
        push(h.path, h.seg, true, cx);
      } else if (cy - vLo >= clear && vHi - cy >= clear) {
        push(v.path, v.seg, false, cy);
      }
    }
  }
  return byPath;
}

function pathData(points: Pt[], hops: Hop[] = []): string {
  const bySeg = new Map<number, Hop[]>();
  for (const hop of hops) {
    const list = bySeg.get(hop.seg) ?? [];
    list.push(hop);
    bySeg.set(hop.seg, list);
  }
  let d = `M${num(points[0]!.x)},${num(points[0]!.y)}`;
  for (let i = 0; i + 1 < points.length; i += 1) {
    const a = points[i]!;
    const b = points[i + 1]!;
    const segHops = bySeg.get(i) ?? [];
    if (segHops.length > 0) {
      if (a.y === b.y) {
        const dir = b.x >= a.x ? 1 : -1;
        const ordered = segHops
          .filter((hop) => hop.horizontal)
          .sort((p, q) => (p.at - q.at) * dir);
        let last = a.x;
        for (const hop of ordered) {
          const start = hop.at - HOP_RADIUS * dir;
          if (Math.abs(start - last) <= 2) continue;
          d += `L${num(start)},${num(a.y)}`;
          d += `a${HOP_RADIUS},${HOP_RADIUS} 0 0 ${dir > 0 ? 1 : 0} ${num(2 * HOP_RADIUS * dir)},0`;
          last = hop.at + HOP_RADIUS * dir;
        }
      } else {
        const dir = b.y >= a.y ? 1 : -1;
        const ordered = segHops
          .filter((hop) => !hop.horizontal)
          .sort((p, q) => (p.at - q.at) * dir);
        let last = a.y;
        for (const hop of ordered) {
          const start = hop.at - HOP_RADIUS * dir;
          if (Math.abs(start - last) <= 2) continue;
          d += `L${num(a.x)},${num(start)}`;
          d += `a${HOP_RADIUS},${HOP_RADIUS} 0 0 ${dir > 0 ? 1 : 0} 0,${num(2 * HOP_RADIUS * dir)}`;
          last = hop.at + HOP_RADIUS * dir;
        }
      }
    }
    d += `L${num(b.x)},${num(b.y)}`;
  }
  return d;
}

function arrowMarker(id: string, color: string | null): string {
  // color null = encre de la page (classe .arr-ink, variable CSS).
  const fillAttr = color === null ? ` class="arr-ink"` : ` fill="${esc(color)}"`;
  return (
    `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="26" ` +
    `markerHeight="26" orient="auto-start-reverse" markerUnits="userSpaceOnUse">` +
    `<path d="M1,1 L9,5 L1,9 z"${fillAttr}/></marker>`
  );
}

/** Tronçon trait→port pour un port utilisé hors de la boîte d'encre. */
function portTick(symbol: PlacedSymbol, portId: string): string {
  const port = symbol.def.ports.find((p) => p.id === portId);
  if (port === undefined) return "";
  const n = axisNormal(port.axis);
  const box = symbol.def.bodyBox;
  let length = 0;
  if (port.axis === "left") length = box.x0 - port.x;
  else if (port.axis === "right") length = port.x - box.x1;
  else if (port.axis === "top") length = box.y0 - port.y;
  else length = port.y - box.y1;
  if (length <= 0) return "";
  const stroke = symbol.portColors[portId];
  const strokeAttr = stroke !== undefined ? ` style="stroke:${esc(stroke)}"` : "";
  return (
    `<line class="tick"${strokeAttr} x1="${num(port.x)}" y1="${num(port.y)}" ` +
    `x2="${num(port.x + n.dx * length)}" y2="${num(port.y + n.dy * length)}"/>`
  );
}

function portDot(symbol: PlacedSymbol, portId: string): string {
  const port = symbol.def.ports.find((p) => p.id === portId);
  if (port === undefined) return "";
  const fill = symbol.portColors[portId];
  const fillAttr = fill !== undefined ? ` style="fill:${esc(fill)}"` : "";
  return `<circle class="port-dot"${fillAttr} cx="${num(port.x)}" cy="${num(port.y)}" r="6"/>`;
}

const STYLE = `<style>
.sym{stroke:var(--circuit-ink,${INK});stroke-width:4;stroke-linejoin:round;stroke-linecap:round}
.sym .fill{fill:var(--circuit-ink,${INK});stroke:none}
.tick{stroke:var(--circuit-ink,${INK});stroke-width:4;stroke-linecap:round}
.port-dot{fill:var(--circuit-ink,${INK})}
.edge-refrigerant,.edge-heat,.edge-work{fill:none;stroke:var(--circuit-ink,${INK});stroke-width:6;stroke-linejoin:round;stroke-linecap:round}
.edge-refrigerant.sel,.edge-heat.sel,.edge-work.sel{stroke:var(--circuit-accent,${ACCENT});stroke-width:8;stroke-dasharray:none}
.arr-ink{fill:var(--circuit-ink,${INK})}
.frame{fill:rgba(120,130,145,0.07);stroke:var(--circuit-frame,#a7b0bc);stroke-width:2;stroke-dasharray:10 7}
.node{cursor:pointer}
.node:hover .sym,.node:focus .sym{stroke:var(--circuit-accent,${ACCENT})}
.node:hover .tick,.node:focus .tick{stroke:var(--circuit-accent,${ACCENT})}
.node:focus{outline:none}
.node.sel .sym,.node.sel .tick{stroke:var(--circuit-accent,${ACCENT})}
.node.sel .port-dot{fill:var(--circuit-accent,${ACCENT})}
</style>`;

export interface CircuitSvgOptions {
  selectedNodeId?: string | null;
  selectedEdgeId?: string | null;
  title?: string;
}

/** Géométrie → chaîne SVG autonome (export et canvas partagent ce code). */
export function circuitToSvg(geometry: CircuitGeometry, options: CircuitSvgOptions = {}): string {
  const { selectedNodeId = null, selectedEdgeId = null, title } = options;

  const colorIds = new Map<string, string>();
  for (const item of [...geometry.edges, ...geometry.stubs]) {
    if (item.stroke !== undefined && !colorIds.has(item.stroke)) {
      colorIds.set(item.stroke, `arr-c${colorIds.size}`);
    }
  }
  const markerFor = (stroke: string | undefined, selected: boolean): string => {
    if (stroke !== undefined) {
      const base = colorIds.get(stroke)!;
      return selected ? `${base}-sel` : base;
    }
    return selected ? "arr-sel" : "arr";
  };

  const parts: string[] = [];
  parts.push(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${num(geometry.width)} ${num(geometry.height)}" ` +
      `width="${num(geometry.width)}" height="${num(geometry.height)}" role="img">`,
  );
  if (title !== undefined) parts.push(`<title>${esc(title)}</title>`);
  const defs: string[] = [
    arrowMarker("arr", null),
    arrowMarker("arr-sel", ACCENT),
  ];
  for (const [color, id] of colorIds) {
    defs.push(arrowMarker(id, color));
    defs.push(arrowMarker(`${id}-sel`, ACCENT));
  }
  parts.push(STYLE, `<defs>${defs.join("")}</defs>`);

  for (const frame of geometry.frames) {
    parts.push(
      `<rect class="frame" x="${num(frame.x)}" y="${num(frame.y)}" width="${num(frame.width)}" ` +
        `height="${num(frame.height)}" rx="10"><title>Stage ${frame.stage}</title></rect>`,
    );
  }

  const hopsByPath = computeHops([
    ...geometry.edges.map((e) => e.points),
    ...geometry.stubs.map((s) => s.points),
  ]);
  geometry.edges.forEach((edge, index) => {
    const selected = edge.id === selectedEdgeId;
    const marker = markerFor(edge.stroke, selected);
    const strokeAttr = edge.stroke !== undefined ? ` style="stroke:${esc(edge.stroke)}"` : "";
    parts.push(
      `<path class="edge-${edge.kind}${selected ? " sel" : ""}" data-edge-id="${esc(edge.id)}"${strokeAttr} ` +
        `d="${pathData(edge.points, hopsByPath.get(index) ?? [])}" marker-end="url(#${marker})"><title>${esc(edge.title)}</title></path>`,
    );
  });
  geometry.stubs.forEach((stub, index) => {
    const selected = stub.id === selectedEdgeId;
    const marker = markerFor(stub.stroke, selected);
    const strokeAttr = stub.stroke !== undefined ? ` style="stroke:${esc(stub.stroke)}"` : "";
    parts.push(
      `<path class="edge-${stub.kind}${selected ? " sel" : ""}" data-stub-id="${esc(stub.id)}"${strokeAttr} ` +
        `d="${pathData(stub.points, hopsByPath.get(geometry.edges.length + index) ?? [])}" marker-end="url(#${marker})"><title>${esc(stub.title)}</title></path>`,
    );
  });

  for (const symbol of geometry.symbols) {
    const selected = symbol.id === selectedNodeId;
    const label =
      symbol.stage === null
        ? `${symbol.label} (${symbol.kindLabel})`
        : `${symbol.label} (${symbol.kindLabel}, stage ${symbol.stage})`;
    const used = [...symbol.usedPortIds];
    // Anneau = union boîte d'encre, ports et boîte nominale, +6 de marge :
    // identique à l'ancien 84×68 pour les symboles statiques, suit la
    // croissance des symboles à ports variables.
    const haloBox = symbol.def.bodyBox;
    const haloX0 = Math.min(haloBox.x0, 0, ...symbol.def.ports.map((port) => port.x)) - 6;
    const haloY0 = Math.min(haloBox.y0, 0, ...symbol.def.ports.map((port) => port.y)) - 6;
    const haloX1 =
      Math.max(
        haloBox.x1,
        symbol.def.boxW ?? SYMBOL_W,
        ...symbol.def.ports.map((port) => port.x),
      ) + 6;
    const haloY1 =
      Math.max(haloBox.y1, symbol.def.boxH ?? SYMBOL_H, ...symbol.def.ports.map((port) => port.y)) + 6;
    const halo =
      symbol.tone === undefined
        ? ""
        : `<rect x="${num(haloX0)}" y="${num(haloY0)}" width="${num(haloX1 - haloX0)}" height="${num(haloY1 - haloY0)}" rx="10" fill="none" stroke="${esc(symbol.tone)}" stroke-width="5"/>`;
    parts.push(
      `<g class="node${selected ? " sel" : ""}" data-component-id="${esc(symbol.id)}" ` +
        `transform="translate(${num(symbol.x)},${num(symbol.y)})" tabindex="0" role="button" ` +
        `aria-label="${esc(label)}"><title>${esc(label)}</title>${halo}` +
        `<g class="sym" fill="${esc(symbol.fill ?? "none")}">${symbol.def.body}</g>` +
        used.map((portId) => portTick(symbol, portId)).join("") +
        used.map((portId) => portDot(symbol, portId)).join("") +
        "</g>",
    );
  }

  parts.push("</svg>");
  return parts.join("");
}
