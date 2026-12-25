/**
 * Exporte un SVG par topologie backend (14) en utilisant le MÊME code
 * de rendu que les canvas Studio et OpenFLUME — aucun rendu séparé.
 * Les graphes viennent de ``graphFixtures.json`` (sérialisation exacte
 * de l'API, régénérés par ``scripts/gen_circuit_fixtures.py``).
 *
 * Usage : npx tsx scripts/export-circuits.ts [dossier-sortie]
 * Défaut : ../exports/
 */

import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { circuitFromGraph } from "../src/components/circuit/adapters";
import { layoutCircuit } from "../src/components/circuit/circuitCore";
import { circuitToSvg } from "../src/components/circuit/circuitSvg";
import type { GraphOut } from "../src/api/client";

const here = dirname(fileURLToPath(import.meta.url));
const fixturesPath = join(here, "../src/components/circuit/graphFixtures.json");
const outDir = resolve(process.argv[2] ?? join(here, "../../exports"));

if (!existsSync(fixturesPath)) {
  throw new Error(`Fixtures introuvables : ${fixturesPath} — lancer scripts/gen_circuit_fixtures.py`);
}
const fixtures = JSON.parse(readFileSync(fixturesPath, "utf8")) as Record<string, GraphOut>;
mkdirSync(outDir, { recursive: true });

const ids = Object.keys(fixtures).sort();
for (const id of ids) {
  const geometry = layoutCircuit(circuitFromGraph(fixtures[id]!));
  const svg = circuitToSvg(geometry, { title: id });
  const file = join(outDir, `${id}.svg`);
  writeFileSync(file, svg);
  console.log(`${id}: ${geometry.symbols.length} symbols, ${geometry.edges.length} edges, ${geometry.stubs.length} stubs -> ${file}`);
}
console.log(`Exported ${ids.length} topologies.`);
