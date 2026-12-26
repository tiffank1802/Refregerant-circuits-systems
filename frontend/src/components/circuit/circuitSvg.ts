/**
 * Sérialisation SVG de la géométrie de circuit : l'UNIQUE chemin de
 * rendu. Le même code produit le SVG exporté (fichier), le contenu du
 * canvas React des deux vues (Studio et OpenFLUME) et la géométrie
 * vérifiée par les tests — impossible de diverger.
 *
 * Fond clair, traits normalisés ; aucun nom ni valeur sur le schéma :
 * les libellés vivent dans les <title> (infobulles) et l'inspecteur.
 * Coloration optionnelle par arête (grandeur tracée, erreurs) et par
 * symbole (remplissage, anneau d'état structurel, ports colorés).
 */

import type { CircuitGeometry, PlacedSymbol, Pt } from "./circuitCore";
import {
  SYMBOL_H,
  SYMBOL_W,
  axisNormal,
  type FlowKind,
  type RenderStyle,
} from "./symbols";

const INK = "#20242e";
const HEAT = "#b91c1c";
const WORK = "#1d4ed8";
const ACCENT = "#2563eb";
const FRAME = "#a7b0bc";

const KIND_STROKE: Record<FlowKind, string> = {
  refrigerant: INK,
  heat: HEAT,
  work: WORK,
};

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

function pathData(points: Pt[]): string {
  return points
    .map((point, index) => `${index === 0 ? "M" : "L"}${num(point.x)},${num(point.y)}`)
    .join(" ");
}

function arrowMarker(id: string, color: string, bold: boolean): string {
  const size = bold ? 26 : 11;
  return (
    `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="${size}" ` +
    `markerHeight="${size}" orient="auto-start-reverse" markerUnits="userSpaceOnUse">` +
    `<path d="M1,1 L9,5 L1,9 z" fill="${color}"/></marker>`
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
  const stroke = symbol.portColors[portId] ?? INK;
  return (
    `<line class="tick" stroke="${esc(stroke)}" x1="${num(port.x)}" y1="${num(port.y)}" ` +
    `x2="${num(port.x + n.dx * length)}" y2="${num(port.y + n.dy * length)}"/>`
  );
}

function portDot(symbol: PlacedSymbol, portId: string, bold: boolean): string {
  const port = symbol.def.ports.find((p) => p.id === portId);
  if (port === undefined) return "";
  const fill = symbol.portColors[portId] ?? INK;
  return `<circle class="port-dot" fill="${esc(fill)}" cx="${num(port.x)}" cy="${num(port.y)}" r="${bold ? 6 : 2.4}"/>`;
}

const STYLE = `<style>
.sym{stroke:${INK};stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round}
.sym .fill{fill:${INK};stroke:none}
.tick{stroke-width:1.8;stroke-linecap:round}
.edge-refrigerant{fill:none;stroke:${INK};stroke-width:1.9}
.edge-heat{fill:none;stroke:${HEAT};stroke-width:1.7;stroke-dasharray:6 3}
.edge-work{fill:none;stroke:${WORK};stroke-width:1.7;stroke-dasharray:2.5 2.5}
.edge-refrigerant.sel,.edge-heat.sel,.edge-work.sel{stroke:${ACCENT};stroke-width:2.6;stroke-dasharray:none}
.frame{fill:rgba(120,130,145,0.07);stroke:${FRAME};stroke-width:1.2;stroke-dasharray:5 4}
.node{cursor:pointer}
.node:hover .sym,.node:focus .sym{stroke:${ACCENT}}
.node:hover .tick,.node:focus .tick{stroke:${ACCENT}}
.node:focus{outline:none}
.node.sel .sym,.node.sel .tick{stroke:${ACCENT}}
.node.sel .port-dot{fill:${ACCENT}}
</style>`;

/**
 * Style « bold » : symboles 4 px, tuyaux 6 px pleins d'une seule couleur
 * (la couleur de grandeur tracée — attribut stroke — les remplace),
 * aucun fond peint : le dessin se pose sur le fond de la page (clair
 * ou sombre), sans boîte ni cadre d'habillage.
 */
const STYLE_BOLD = `<style>
.sym{stroke:${INK};stroke-width:4;stroke-linejoin:round;stroke-linecap:round}
.sym .fill{fill:${INK};stroke:none}
.tick{stroke-width:4;stroke-linecap:round}
.edge-refrigerant,.edge-heat,.edge-work{fill:none;stroke:${INK};stroke-width:6;stroke-linejoin:round;stroke-linecap:round}
.edge-refrigerant.sel,.edge-heat.sel,.edge-work.sel{stroke:${ACCENT};stroke-width:8;stroke-dasharray:none}
.frame{fill:rgba(120,130,145,0.07);stroke:${FRAME};stroke-width:2;stroke-dasharray:10 7}
.node{cursor:pointer}
.node:hover .sym,.node:focus .sym{stroke:${ACCENT}}
.node:hover .tick,.node:focus .tick{stroke:${ACCENT}}
.node:focus{outline:none}
.node.sel .sym,.node.sel .tick{stroke:${ACCENT}}
.node.sel .port-dot{fill:${ACCENT}}
</style>`;

export interface CircuitSvgOptions {
  selectedNodeId?: string | null;
  selectedEdgeId?: string | null;
  title?: string;
  /** Style de dessin ; absent = « classic » (fond blanc inclus). */
  style?: RenderStyle | undefined;
}

/** Géométrie → chaîne SVG autonome (export et canvas partagent ce code). */
export function circuitToSvg(geometry: CircuitGeometry, options: CircuitSvgOptions = {}): string {
  const { selectedNodeId = null, selectedEdgeId = null, title } = options;
  const bold = options.style === "bold";

  const colorIds = new Map<string, string>();
  for (const item of [...geometry.edges, ...geometry.stubs]) {
    if (item.stroke !== undefined && !colorIds.has(item.stroke)) {
      colorIds.set(item.stroke, `arr-c${colorIds.size}`);
    }
  }
  const markerFor = (kind: FlowKind, stroke: string | undefined, selected: boolean): string => {
    if (stroke !== undefined) {
      const base = colorIds.get(stroke)!;
      return selected ? `${base}-sel` : base;
    }
    return `arr-${kind}${selected ? "-sel" : ""}`;
  };

  const parts: string[] = [];
  parts.push(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${num(geometry.width)} ${num(geometry.height)}" ` +
      `width="${num(geometry.width)}" height="${num(geometry.height)}" role="img">`,
  );
  if (title !== undefined) parts.push(`<title>${esc(title)}</title>`);
  const defs: string[] = [];
  for (const kind of ["refrigerant", "heat", "work"] as FlowKind[]) {
    defs.push(arrowMarker(`arr-${kind}`, KIND_STROKE[kind], bold));
    defs.push(arrowMarker(`arr-${kind}-sel`, ACCENT, bold));
  }
  for (const [color, id] of colorIds) {
    defs.push(arrowMarker(id, color, bold));
    defs.push(arrowMarker(`${id}-sel`, ACCENT, bold));
  }
  parts.push(bold ? STYLE_BOLD : STYLE, `<defs>${defs.join("")}</defs>`);
  if (!bold) {
    parts.push(
      `<rect x="0" y="0" width="${num(geometry.width)}" height="${num(geometry.height)}" fill="#ffffff"/>`,
    );
  }

  for (const frame of geometry.frames) {
    parts.push(
      `<rect class="frame" x="${num(frame.x)}" y="${num(frame.y)}" width="${num(frame.width)}" ` +
        `height="${num(frame.height)}" rx="10"><title>Stage ${frame.stage}</title></rect>`,
    );
  }

  for (const edge of geometry.edges) {
    const selected = edge.id === selectedEdgeId;
    const marker = markerFor(edge.kind, edge.stroke, selected);
    const strokeAttr = edge.stroke !== undefined ? ` stroke="${esc(edge.stroke)}"` : "";
    parts.push(
      `<path class="edge-${edge.kind}${selected ? " sel" : ""}" data-edge-id="${esc(edge.id)}"${strokeAttr} ` +
        `d="${pathData(edge.points)}" marker-end="url(#${marker})"><title>${esc(edge.title)}</title></path>`,
    );
  }
  for (const stub of geometry.stubs) {
    const selected = stub.id === selectedEdgeId;
    const marker = markerFor(stub.kind, stub.stroke, selected);
    const strokeAttr = stub.stroke !== undefined ? ` stroke="${esc(stub.stroke)}"` : "";
    parts.push(
      `<path class="edge-${stub.kind}${selected ? " sel" : ""}" data-stub-id="${esc(stub.id)}"${strokeAttr} ` +
        `d="${pathData(stub.points)}" marker-end="url(#${marker})"><title>${esc(stub.title)}</title></path>`,
    );
  }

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
        : `<rect x="${num(haloX0)}" y="${num(haloY0)}" width="${num(haloX1 - haloX0)}" height="${num(haloY1 - haloY0)}" rx="10" fill="none" stroke="${esc(symbol.tone)}" stroke-width="${bold ? 5 : 2.4}"/>`;
    parts.push(
      `<g class="node${selected ? " sel" : ""}" data-component-id="${esc(symbol.id)}" ` +
        `transform="translate(${num(symbol.x)},${num(symbol.y)})" tabindex="0" role="button" ` +
        `aria-label="${esc(label)}"><title>${esc(label)}</title>${halo}` +
        `<g class="sym" fill="${esc(symbol.fill ?? "none")}">${symbol.def.body}</g>` +
        used.map((portId) => portTick(symbol, portId)).join("") +
        used.map((portId) => portDot(symbol, portId, bold)).join("") +
        "</g>",
    );
  }

  parts.push("</svg>");
  return parts.join("");
}
