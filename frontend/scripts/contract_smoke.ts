/**
 * Contract smoke test for the R718 API (docs/contract.md, "HTTP API").
 *
 * With the backend running, it exercises the typed client for all eight
 * registered topologies (the two cascades at N = 1..5) and asserts:
 * - result.status === "ok" for every fixture case;
 * - every refrigerant edge state_role exists in result.state_points
 *   (heat/work edges carry state_role = null);
 * - no NaN or Infinity reaches the client anywhere in the payload.
 *
 * Efficiencies are fixtures, not literature values (AGENTS.md Rule 12).
 *
 * Usage (from frontend/): start the backend first, then
 *   npm run smoke:contract          (default http://localhost:8000/api/v1)
 *   API_BASE=http://host/api/v1 npm run smoke:contract
 */

import { ApiClient, type SimulateResponse } from "../src/api/client";

// Minimal Node globals (the project does not ship @types/node).
declare const process: { env: Record<string, string | undefined>; exitCode?: number };

const API_BASE = process.env["API_BASE"] ?? "http://localhost:8000/api/v1";

// Fixture conditions: 5/45 C, 1 kW cooling (as in the backend goldens).
const CONDITIONS = {
  T_evap_K: 278.15,
  T_cond_K: 318.15,
  Q_evap_W: 1000.0,
  T_source_K: null,
} as const;

// Fixture efficiencies — TODO: verify source before use as defaults.
const EJECTOR_FIXTURES = { eta_nozzle: 0.9, eta_mix: 0.95, eta_diffuser: 0.9 };
const P_GEOMETRIC_MEAN_PA = 2893.502584922537; // sqrt(P_evap*P_cond) at 5/45 C

interface SmokeCase {
  topology_id: string;
  params: Record<string, number>;
}

const CASES: SmokeCase[] = [
  { topology_id: "simple_stage", params: { eta_is: 0.7 } },
  {
    topology_id: "two_stage_flash_tank",
    params: { eta_is: 0.7, P_int_Pa: P_GEOMETRIC_MEAN_PA },
  },
  {
    topology_id: "two_stage_intercooler",
    params: {
      eta_is: 0.7,
      P_int_Pa: P_GEOMETRIC_MEAN_PA,
      T_int_out_K: 313.15,
      T_sink_K: 308.15,
    },
  },
  ...[1, 2, 3, 4, 5].flatMap((n) => [
    { topology_id: "n_stage_flash_cascade", params: { eta_is: 0.7, n_stages: n } },
    {
      topology_id: "n_stage_intercooler",
      params: { eta_is: 0.7, n_stages: n, T_int_out_K: 313.15, T_sink_K: 308.15 },
    },
  ]),
  {
    topology_id: "steam_jet_single",
    params: { ...EJECTOR_FIXTURES, eta_pump: 0.7, T_gen_K: 393.15 },
  },
  {
    topology_id: "ejector_expansion",
    params: { eta_is: 0.7, ...EJECTOR_FIXTURES },
  },
  {
    topology_id: "ejector_boost",
    params: {
      eta_is: 0.7,
      ...EJECTOR_FIXTURES,
      eta_pump: 0.7,
      T_gen_K: 393.15,
      P_mid_Pa: P_GEOMETRIC_MEAN_PA,
    },
  },
];

function fail(message: string): never {
  throw new Error(message);
}

/** Recursively assert every number in the payload is finite (no NaN/Infinity). */
function assertNoBadNumbers(value: unknown, path: string): void {
  if (typeof value === "number") {
    if (!Number.isFinite(value)) fail(`${path}: non-finite number ${String(value)}`);
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((item, index) => assertNoBadNumbers(item, `${path}[${index}]`));
    return;
  }
  if (value !== null && typeof value === "object") {
    for (const [key, item] of Object.entries(value)) {
      assertNoBadNumbers(item, `${path}.${key}`);
    }
  }
}

function checkGraphRoles(response: SimulateResponse, caseId: string): void {
  const roles = new Set(response.result.state_points.map((sp) => sp.role));
  for (const edge of response.graph.edges) {
    if (edge.kind !== "refrigerant") {
      if ((edge.state_role ?? null) !== null) {
        fail(`${caseId}: ${edge.kind} edge ${edge.id} carries state_role`);
      }
      continue;
    }
    const role = edge.state_role ?? null;
    if (role === null) {
      fail(`${caseId}: refrigerant edge ${edge.id} has no state_role`);
    } else if (!roles.has(role)) {
      fail(`${caseId}: edge ${edge.id} references unknown role ${edge.state_role}`);
    }
  }
}

async function main(): Promise<void> {
  const client = new ApiClient(API_BASE);
  const listing = await client.getTopologies();
  const registered = new Set(listing.topologies.map((t) => t.id));
  const covered = new Set(CASES.map((c) => c.topology_id));
  for (const id of registered) {
    if (!covered.has(id)) fail(`case list does not cover registered topology ${id}`);
  }
  for (const id of covered) {
    if (!registered.has(id)) fail(`case list references unknown topology ${id}`);
  }

  for (const smokeCase of CASES) {
    const response = await client.simulate({
      topology_id: smokeCase.topology_id,
      conditions: { ...CONDITIONS },
      params: smokeCase.params,
    });
    const label =
      smokeCase.params["n_stages"] !== undefined
        ? `${smokeCase.topology_id} N=${smokeCase.params["n_stages"]}`
        : smokeCase.topology_id;
    if (response.result.status !== "ok") {
      fail(`${label}: status ${response.result.status} — ${response.result.reason}`);
    }
    checkGraphRoles(response, label);
    assertNoBadNumbers(response, label);
    const cop = response.result.COP ?? null;
    console.log(
      `ok ${label}: status=ok basis=${response.result.cop_basis} ` +
        `COP=${cop === null ? "n/a" : cop.toFixed(3)} ` +
        `nodes=${response.graph.nodes.length} edges=${response.graph.edges.length}`,
    );
  }
  console.log(`\nsmoke passed: ${CASES.length} cases, all statuses ok, roles consistent, no NaN`);
}

main().catch((error: unknown) => {
  console.error(`SMOKE FAILED: ${error instanceof Error ? error.message : String(error)}`);
  process.exitCode = 1;
});
