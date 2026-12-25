/**
 * Sérialisation SVG de la géométrie de circuit : l'UNIQUE chemin de
 * rendu. Le même code produit le SVG exporté (fichier), le contenu du
 * canvas React des deux vues (Studio et OpenFLUME) et la géométrie
 * vérifiée par les tests — impossible de diverger.
 *
 * Fond clair, traits normalisés ; aucun nom ni valeur sur le schéma :
 * les libellés vivent dans les <title> (infobulles) et l'inspecteur.
 */

import type { CircuitGeometry, PlacedSymbol, Pt } from "./circuitCore";
import { axisNormal, type FlowKind } from "./symbols";

const INK = "#20242e";
const HEAT = "#b91c1c";
const WORK = "#1d4ed8";
const ACCENT = "#2563eb";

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
  const x1 = port.x + n.dx * length;
  const y1 = port.y + n.dy * length;
  return (
    `<line class="tick" x1="${num(port.x)}" y1="${num(port.y)}" ` +
    `x2="${num(x1)}" y2="${num(y1)}"/>`
  );
}

function portDot(portId: string, symbol: PlacedSymbol): string {
  const port = symbol.def.ports.find((p) => p.id === portId);
  if (port === undefined) return "";
  return `<circle class="port-dot" cx="${num(port.x)}" cy="${num(port.y)}" r="2.4"/>`;
}

function markers(): string {
  const arrow = (id: string, color: string): string =>
    `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="11" ` +
    `markerHeight="11" orient="auto-start-reverse" markerUnits="userSpaceOnUse">` +
    `<path d="M1,1 L9,5 L1,9 z" fill="${color}"/></marker>`;
  return (
    "<defs>" +
    (["refrigerant", "heat", "work"] as FlowKind[])
      .map((kind) => arrow(`arr-${kind}`, KIND_STROKE[kind]) + arrow(`arr-${kind}-sel`, ACCENT))
      .join("") +
    "</defs>"
  );
}

const STYLE = `<style>
.sym{fill:none;stroke:${INK};stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round}
.sym .fill{fill:${INK};stroke:none}
.tick{stroke:${INK};stroke-width:1.8;stroke-linecap:round}
.port-dot{fill:${INK}}
.edge-refrigerant{fill:none;stroke:${INK};stroke-width:1.9}
.edge-heat{fill:none;stroke:${HEAT};stroke-width:1.7;stroke-dasharray:6 3}
.edge-work{fill:none;stroke:${WORK};stroke-width:1.7;stroke-dasharray:2.5 2.5}
.edge-refrigerant.sel,.edge-heat.sel,.edge-work.sel{stroke:${ACCENT};stroke-width:2.6;stroke-dasharray:none}
.node{cursor:pointer}
.node:hover .sym,.node:focus .sym,.node:hover .tick{stroke:${ACCENT}}
.node:focus{outline:none}
.node.sel .sym,.node.sel .tick{stroke:${ACCENT}}
.node.sel .port-dot{fill:${ACCENT}}
</style>`;

export interface CircuitSvgOptions {
  selectedNodeId?: string | null;
  selectedEdgeId?: string | null;
  title?: string;
}

/** Géométrie → chaîne SVG autonome (export et canvas partagent ce code). */
export function circuitToSvg(geometry: CircuitGeometry, options: CircuitSvgOptions = {}): string {
  const { selectedNodeId = null, selectedEdgeId = null, title } = options;
  const parts: string[] = [];
  parts.push(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${num(geometry.width)} ${num(geometry.height)}" ` +
      `width="${num(geometry.width)}" height="${num(geometry.height)}" role="img">`,
  );
  if (title !== undefined) parts.push(`<title>${esc(title)}</title>`);
  parts.push(STYLE, markers());
  parts.push(
    `<rect x="0" y="0" width="${num(geometry.width)}" height="${num(geometry.height)}" fill="#ffffff"/>`,
  );

  for (const edge of geometry.edges) {
    const selected = edge.id === selectedEdgeId;
    const marker = `arr-${edge.kind}${selected ? "-sel" : ""}`;
    parts.push(
      `<path class="edge-${edge.kind}${selected ? " sel" : ""}" data-edge-id="${esc(edge.id)}" ` +
        `d="${pathData(edge.points)}" marker-end="url(#${marker})"><title>${esc(edge.title)}</title></path>`,
    );
  }
  for (const stub of geometry.stubs) {
    const selected = stub.id === selectedEdgeId;
    const marker = `arr-${stub.kind}${selected ? "-sel" : ""}`;
    parts.push(
      `<path class="edge-${stub.kind}${selected ? " sel" : ""}" data-stub-id="${esc(stub.id)}" ` +
        `d="${pathData(stub.points)}" marker-end="url(#${marker})"><title>${esc(stub.title)}</title></path>`,
    );
  }

  for (const symbol of geometry.symbols) {
    const selected = symbol.id === selectedNodeId;
    const label = `${symbol.label} (${symbol.kindLabel})`;
    const used = [...symbol.usedPortIds];
    parts.push(
      `<g class="node${selected ? " sel" : ""}" data-component-id="${esc(symbol.id)}" ` +
        `transform="translate(${num(symbol.x)},${num(symbol.y)})" tabindex="0" role="button" ` +
        `aria-label="${esc(label)}"><title>${esc(label)}</title>` +
        `<g class="sym">${symbol.def.body}</g>` +
        used.map((portId) => portTick(symbol, portId)).join("") +
        used.map((portId) => portDot(portId, symbol)).join("") +
        "</g>",
    );
  }

  parts.push("</svg>");
  return parts.join("");
}
