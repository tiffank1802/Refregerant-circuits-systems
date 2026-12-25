/**
 * Exporte les SVG des circuits validés (simple_stage, c1_ejector) par le
 * renderer partagé — mêmes modules que les canvas Studio/OpenFLUME
 * (adapters + circuitCore + circuitSvg), aucune géométrie propre.
 *
 * Usage : npx tsx scripts/export-circuits.ts  (depuis frontend/)
 * Sortie : <racine du dépôt>/exports/simple_stage.svg et c1_ejector.svg
 */

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { circuitFromStudioModel } from "../src/components/circuit/adapters";
import { layoutCircuit } from "../src/components/circuit/circuitCore";
import { circuitToSvg } from "../src/components/circuit/circuitSvg";
import type { ModelJson } from "../src/state/modeler";

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = join(here, "..", "..");
const casesDir = join(repoRoot, "backend", "r718_cycles", "modeler", "cases");
const outDir = join(repoRoot, "exports");

for (const name of ["simple_stage", "c1_ejector"] as const) {
  const model = JSON.parse(readFileSync(join(casesDir, `${name}.json`), "utf8")) as ModelJson;
  const geometry = layoutCircuit(circuitFromStudioModel(model));
  const svg = circuitToSvg(geometry, { title: `${name} — circuit diagram` });
  const outPath = join(outDir, `${name}.svg`);
  writeFileSync(outPath, svg + "\n", "utf8");
  console.log(`wrote ${outPath} (${geometry.symbols.length} symbols, ${geometry.edges.length} edges, ${geometry.stubs.length} stubs)`);
}
