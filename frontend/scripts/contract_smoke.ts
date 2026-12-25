/**
 * Test de fumée de contrat pour l'API R718 (docs/contract.md, « HTTP API »).
 *
 * Avec le backend démarré, exerce le client typé sur toutes les topologies
 * enregistrées (y compris C1 TESPy V2 avec Elbel 0D et HEM 1D, ejector_expansion
 * avec HEM 1D et Elbel 0D, et les 5 cycles ouverts SERENADE) et vérifie :
 * - result.status === "ok" pour chaque cas de test ;
 * - chaque state_role d'arête frigorigène existe dans result.state_points ;
 * - aucun NaN ni Infinity n'atteint le client.
 *
 * Usage (depuis frontend/) : démarrer le backend puis
 *   npm run smoke:contract
 *   API_BASE=http://host/api/v1 npm run smoke:contract
 */

import { ApiClient, type SimulateResponse } from "../src/api/client";

declare const process: { env: Record<string, string | undefined>; exitCode?: number };

const API_BASE = process.env["API_BASE"] ?? "http://localhost:8000/api/v1";

const CONDITIONS = {
  T_evap_K: 278.15,
  T_cond_K: 318.15,
  Q_evap_W: 1000.0,
  T_source_K: null,
} as const;

// Rendements de test — TODO: verify source avant emploi hors tests.
const EJECTOR_FIXTURES = { eta_nozzle: 0.9, eta_mix: 0.95, eta_diffuser: 0.9 };
const OPEN_FIXTURES = {
  eta_is: 0.7,
  T_cold_return_K: 293.15,
  T_hot_return_K: 305.15,
  P_cold_loop_Pa: 101325,
  P_hot_loop_Pa: 101325,
  eta_pump_cold: 0.3,
  eta_pump_hot: 0.28,
};
const C1_TESPY_BASE = {
  eta_is: 0.7,
  pump_pr: 1.05,
  pump_eta_s: 0.7,
  return_pump_eta_s: 0.7,
  discharge_to_evap_pressure_ratio: 1.3,
};

interface SmokeCase {
  topology_id: string;
  suffix?: string;
  conditions?: { T_evap_K: number; T_cond_K: number; Q_evap_W: number; T_source_K: null };
  params: Record<string, number>;
}

const CASES: SmokeCase[] = [
  { topology_id: "simple_stage", params: { eta_is: 0.7 } },
  {
    topology_id: "two_stage_flash_tank",
    params: { eta_is: 0.7, P_int_Pa: 2893.502584922537 },
  },
  {
    topology_id: "two_stage_intercooler",
    params: {
      eta_is: 0.7,
      P_int_Pa: 2893.502584922537,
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
    suffix: "hem",
    params: { ejector_model: 0, eta_is: 0.7, ...EJECTOR_FIXTURES },
  },
  {
    topology_id: "ejector_expansion",
    suffix: "elbel_0d",
    params: { ejector_model: 1, eta_is: 0.7, eta_elbel: 0.65 },
  },
  {
    topology_id: "c1_return_pump_tespy",
    suffix: "elbel_0d",
    params: { ...C1_TESPY_BASE, ejector_model: 0, eta_elbel: 0.65 },
  },
  {
    topology_id: "c1_return_pump_tespy",
    suffix: "hem_tespy",
    params: { ...C1_TESPY_BASE, ejector_model: 1, ...EJECTOR_FIXTURES },
  },
  {
    topology_id: "ejector_boost",
    params: {
      eta_is: 0.7,
      ...EJECTOR_FIXTURES,
      eta_pump: 0.7,
      T_gen_K: 393.15,
      P_mid_Pa: 2893.502584922537,
    },
  },
  ...[
    "open_base",
    "open_ejector_evap",
    "open_ejector_evap_two_stage",
    "open_ejector_evap_cond",
    "open_ejector_expansion",
  ].map((id) => ({
    topology_id: id,
    conditions: { T_evap_K: 278.15, T_cond_K: 308.15, Q_evap_W: 1000.0, T_source_K: null },
    params: {
      ...OPEN_FIXTURES,
      ...(id.includes("ejector") ? EJECTOR_FIXTURES : {}),
      ...(id === "open_ejector_evap_two_stage"
        ? { P_int_Pa: 3000, T_int_out_K: 313.15, T_sink_K: 308.15 }
        : {}),
    },
  })),
];

function fail(message: string): never {
  throw new Error(message);
}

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
    if (role === null) fail(`${caseId}: refrigerant edge ${edge.id} has no state_role`);
    else if (!roles.has(role)) fail(`${caseId}: edge ${edge.id} references unknown role ${edge.state_role}`);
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
      conditions: smokeCase.conditions ?? { ...CONDITIONS },
      params: smokeCase.params,
    });
    const base =
      smokeCase.params["n_stages"] !== undefined
        ? `${smokeCase.topology_id} N=${smokeCase.params["n_stages"]}`
        : smokeCase.topology_id;
    const label = smokeCase.suffix !== undefined ? `${base} [${smokeCase.suffix}]` : base;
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
