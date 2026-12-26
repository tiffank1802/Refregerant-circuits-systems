/**
 * Planche de style « bold » du renderer de circuit : tous les symboles,
 * plus simple_stage et un circuit éjecteur, rendus par le vrai chemin
 * (layoutCircuit + circuitToSvg, style "bold"). Aucun fond peint : le
 * SVG est transparent et se pose sur le fond de la page.
 *
 * Usage : npx tsx scripts/make-style-sheet.ts
 * Sortie : docs/circuit-style-sheet.svg
 */

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { circuitFromStudioModel, type CircuitInput } from "../src/components/circuit/adapters";
import { layoutCircuit } from "../src/components/circuit/circuitCore";
import { circuitToSvg } from "../src/components/circuit/circuitSvg";
import {
  BOLD_SYMBOLS,
  emptyDeclaredPorts,
  type DeclaredPorts,
} from "../src/components/circuit/symbols";
import type { ModelJson } from "../src/state/modeler";

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, "../..");

function loadCase(name: string): ModelJson {
  const path = resolve(repoRoot, "backend/r718_cycles/modeler/cases", `${name}.json`);
  return JSON.parse(readFileSync(path, "utf-8")) as ModelJson;
}

function declaredFromDef(key: string): DeclaredPorts {
  const declared = emptyDeclaredPorts();
  for (const port of BOLD_SYMBOLS[key]!.ports) {
    const list =
      port.kind === "work"
        ? port.dir === "in"
          ? declared.powerIn
          : declared.powerOut
        : port.dir === "in"
          ? declared.fluidIn
          : declared.fluidOut;
    list.push(port.id);
  }
  return declared;
}

interface Tile {
  label: string;
  svg: string;
  width: number;
  height: number;
}

function renderBold(input: CircuitInput, label: string): Tile {
  const geometry = layoutCircuit(input, { style: "bold" });
  return {
    label,
    svg: circuitToSvg(geometry, { style: "bold" }),
    width: geometry.width,
    height: geometry.height,
  };
}

const SYMBOL_TILES: ReadonlyArray<readonly [string, string]> = [
  ["heat_exchanger", "heat exchanger"],
  ["compressor", "compressor"],
  ["pump", "pump"],
  ["expansion_valve", "valve"],
  ["ejector", "ejector"],
  ["separator", "separator"],
  ["mixer", "merge (mixer)"],
  ["splitter", "splitter"],
  ["powerbus", "power bus"],
  ["fallback", "generic (fallback)"],
];

const tiles: Tile[] = SYMBOL_TILES.map(([key, label]) =>
  renderBold(
    {
      components: [
        {
          id: key,
          symbolKey: key,
          label: key,
          kindLabel: key,
          cell: { x: 0, y: 0 },
          stage: null,
          declaredPorts: declaredFromDef(key),
        },
      ],
      connections: [],
      stubs: [],
    },
    label,
  ),
);

const simpleStage = renderBold(
  circuitFromStudioModel(loadCase("simple_stage")),
  "simple_stage",
);
const ejectorCircuit = renderBold(
  circuitFromStudioModel(loadCase("c1_ejector")),
  "c1_ejector — ejector circuit",
);

const TARGET_WIDTH = 1680;
const GAP_X = 28;
const LABEL_H = 30;
const SECTION_GAP = 56;
const HEADER_H = 74;

function nest(svg: string, x: number, y: number): string {
  return svg.replace("<svg ", `<svg x="${x}" y="${y}" `);
}

function text(x: number, y: number, content: string, anchor: "start" | "middle" = "middle"): string {
  return (
    `<text x="${x}" y="${y}" text-anchor="${anchor}" font-family="Segoe UI, Helvetica, Arial, sans-serif" ` +
    `font-size="17" fill="#5a6575">${content}</text>`
  );
}

// Rangées de symboles, étiquette sous chaque vignette.
const rows: Tile[][] = [];
let row: Tile[] = [];
let rowWidth = 0;
for (const tile of tiles) {
  if (row.length > 0 && rowWidth + GAP_X + tile.width > TARGET_WIDTH) {
    rows.push(row);
    row = [];
    rowWidth = 0;
  }
  rowWidth += (row.length > 0 ? GAP_X : 0) + tile.width;
  row.push(tile);
}
if (row.length > 0) rows.push(row);

// Circuits empilés sous les symboles.
const contentWidth = Math.max(
  TARGET_WIDTH,
  simpleStage.width,
  ejectorCircuit.width,
);
const parts: string[] = [];
let cursorY = HEADER_H;
const sheetWidth = contentWidth;
parts.push(
  text(0, 34, "Circuit renderer — bold style sheet", "start"),
  text(0, 60, "Symbols ~2× · stroke 4 · pipes 6 · transparent background (classic views unchanged pending approval)", "start"),
);
for (const r of rows) {
  const rowHeight = Math.max(...r.map((t) => t.height));
  let cursorX = 0;
  for (const tile of r) {
    parts.push(nest(tile.svg, cursorX, cursorY));
    parts.push(text(cursorX + tile.width / 2, cursorY + rowHeight + 22, tile.label));
    cursorX += tile.width + GAP_X;
  }
  cursorY += rowHeight + LABEL_H + SECTION_GAP;
}
for (const circuit of [simpleStage, ejectorCircuit]) {
  parts.push(text(0, cursorY + 22, circuit.label, "start"));
  parts.push(nest(circuit.svg, 0, cursorY + LABEL_H));
  cursorY += LABEL_H + circuit.height + SECTION_GAP;
}
const sheetHeight = cursorY - SECTION_GAP + 8;

const sheet =
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${sheetWidth} ${sheetHeight}" ` +
  `width="${sheetWidth}" height="${sheetHeight}" role="img">` +
  `<title>Circuit renderer bold style sheet</title>` +
  parts.join("\n") +
  `</svg>`;

const target = resolve(repoRoot, "docs/circuit-style-sheet.svg");
writeFileSync(target, `${sheet}\n`, "utf-8");
console.log(
  `wrote ${target} (${sheetWidth}×${sheetHeight}, ${tiles.length} symbols + 2 circuits)`,
);
