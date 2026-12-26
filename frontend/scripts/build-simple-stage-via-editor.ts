/**
 * Écrit la fixture backend du test d'acceptation éditeur : le JSON de
 * simple_stage construit par les actions d'édition (voir
 * src/state/editorAcceptanceBuild.ts).
 *
 * Usage : npx tsx scripts/build-simple-stage-via-editor.ts
 */

import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { buildSimpleStageViaEditor } from "../src/state/editorAcceptanceBuild";

const here = dirname(fileURLToPath(import.meta.url));
const target = resolve(here, "../../backend/tests/fixtures/simple_stage_via_editor.json");
writeFileSync(target, `${JSON.stringify(buildSimpleStageViaEditor(), null, 1)}\n`, "utf-8");
console.log(`wrote ${target}`);
