/**
 * Adaptateur OpenFLUME -> tesrust (WASM) pour `simple_stage`.
 *
 * Transcription fidèle du réseau de référence backend
 * (`cycles_tespy/simple_stage_ref.py`) au format JSON d'export
 * tesrust (`io::network_from_dict`) : CycleCloser, évaporateur et
 * condenseur `SimpleHeatExchanger` (pr=1), compresseur `eta_s`,
 * détendeur `Valve` ; spécifications vapeur saturée en sortie
 * d'évaporateur (T_evap, x=1), liquide saturé en sortie de
 * condenseur (T_cond, x=0), débit de référence 1 kg/s en entrée de
 * cycle, fluide eau partout, backend pur-Rust `IF97`.
 *
 * L'interprétation des résultats reprend l'échelle linéaire du
 * backend : le réseau WASM ne rapporte que (m, p, h) par connexion,
 * donc le devoir évaporateur de référence est reconstruit par
 * bilan d'énergie m·(h1 − h4) et les débits/puissances sont
 * proportionnels à la capacité demandée Q_evap (réseau intensif,
 * aucun composant dimensionné). COP = Q_evap / P_compresseur.
 */

import type { TesrustSolveResult } from "./tesrust";

export interface SimpleStageConditionsSI {
  T_evap_K: number;
  T_cond_K: number;
  Q_evap_W: number;
}

const SPEC_NONE = {
  m: false,
  p: false,
  h: false,
  t: false,
  v: false,
  x: false,
  td_dew: false,
  td_bubble: false,
};

function checkConditions(conditions: SimpleStageConditionsSI, etaIs: number): void {
  for (const [name, value] of Object.entries({ ...conditions, eta_is: etaIs })) {
    if (!Number.isFinite(value)) throw new Error(`${name} must be finite, got ${value}`);
  }
  if (!(etaIs > 0 && etaIs <= 1)) throw new Error(`eta_is must lie in (0, 1], got ${etaIs}`);
  if (conditions.Q_evap_W <= 0) {
    throw new Error(`Q_evap_W must be positive, got ${conditions.Q_evap_W}`);
  }
  if (conditions.T_cond_K <= conditions.T_evap_K) {
    throw new Error(
      `T_cond_K must exceed T_evap_K (got ${conditions.T_cond_K} K, ${conditions.T_evap_K} K)`,
    );
  }
  if (conditions.T_evap_K < 273.16) {
    throw new Error(`T_evap_K is below the water triple point (273.16 K), got ${conditions.T_evap_K}`);
  }
}

/** Réseau JSON tesrust de `simple_stage` aux conditions SI données. */
export function simpleStageTesrustNetwork(
  conditions: SimpleStageConditionsSI,
  etaIs: number,
): Record<string, unknown> {
  checkConditions(conditions, etaIs);
  const fluid = { water: 1.0 };
  const connection = (
    label: string,
    sourceComp: string,
    sourcePort: string,
    targetComp: string,
    targetPort: string,
    specs: Record<string, unknown>,
  ): Record<string, unknown> => ({
    label,
    source_comp: sourceComp,
    source_port: sourcePort,
    target_comp: targetComp,
    target_port: targetPort,
    fluid,
    ...specs,
  });
  return {
    Network: {
      backend: "IF97",
      component_order: ["cycle closer", "evaporator", "compressor", "condenser", "expansion valve"],
      connection_order: ["4", "1", "2", "3", "4b"],
    },
    Component: {
      "cycle closer": { label: "cycle closer", class: "CycleCloser", params: {} },
      evaporator: {
        label: "evaporator",
        class: "SimpleHeatExchanger",
        params: { pr: 1.0 },
      },
      compressor: { label: "compressor", class: "Compressor", params: { eta_s: etaIs } },
      condenser: {
        label: "condenser",
        class: "SimpleHeatExchanger",
        params: { pr: 1.0 },
      },
      "expansion valve": { label: "expansion valve", class: "Valve", params: {} },
    },
    Connection: {
      "4": connection("4", "cycle closer", "out1", "evaporator", "in1", {
        m: 1.0,
        spec: { ...SPEC_NONE, m: true },
      }),
      "1": connection("1", "evaporator", "out1", "compressor", "in1", {
        t_spec: conditions.T_evap_K,
        x_spec: 1.0,
        spec: { ...SPEC_NONE, t: true, x: true },
      }),
      "2": connection(
        "2",
        "compressor",
        "out1",
        "condenser",
        "in1",
        { spec: { ...SPEC_NONE } },
      ),
      "3": connection("3", "condenser", "out1", "expansion valve", "in1", {
        t_spec: conditions.T_cond_K,
        x_spec: 0.0,
        spec: { ...SPEC_NONE, t: true, x: true },
      }),
      "4b": connection("4b", "expansion valve", "out1", "cycle closer", "in1", {
        spec: { ...SPEC_NONE },
      }),
    },
  };
}

export interface SimpleStagePoint {
  /** Libellé du point d'état backend (4b ramené à 4, sortie détendeur). */
  label: string;
  m_kg_per_s: number;
  p_Pa: number;
  h_J_per_kg: number;
}

export interface SimpleStageWasmResult {
  status: string;
  cop: number | null;
  electricPower_W: number | null;
  condenserDuty_W: number | null;
  massFlow_kg_per_s: number | null;
  points: SimpleStagePoint[];
  circuitSvg: string;
  phSvg: string;
  tsSvg: string;
}

function failed(status: string, result: TesrustSolveResult): SimpleStageWasmResult {
  return {
    status,
    cop: null,
    electricPower_W: null,
    condenserDuty_W: null,
    massFlow_kg_per_s: null,
    points: [],
    circuitSvg: result.ok ? result.circuit_svg : "",
    phSvg: result.ok ? result.ph_svg : "",
    tsSvg: result.ok ? result.ts_svg : "",
  };
}

/**
 * Traduit la sortie `wasm_solve_json` en résultat `simple_stage`
 * à la capacité demandée (échelle linéaire depuis le débit de
 * référence de 1 kg/s, comme le backend TESPy).
 */
export function interpretSimpleStage(
  result: TesrustSolveResult,
  qEvapW: number,
): SimpleStageWasmResult {
  if (!result.ok) return failed("not_converged", result);
  const byLabel = new Map(result.connections.map((c) => [c.label, c]));
  const needed = ["4", "1", "2", "3", "4b"] as const;
  for (const label of needed) {
    const conn = byLabel.get(label);
    if (
      conn === undefined ||
      conn.m === null ||
      conn.p_bar === null ||
      conn.h_kj === null ||
      !Number.isFinite(conn.m) ||
      !Number.isFinite(conn.p_bar) ||
      !Number.isFinite(conn.h_kj)
    ) {
      return failed("not_converged", result);
    }
  }
  const get = (label: string) => byLabel.get(label)!;
  const h = (label: string): number => get(label).h_kj! * 1000;
  const m = (label: string): number => get(label).m!;

  const qRef = m("4") * (h("1") - h("4"));
  if (!Number.isFinite(qRef) || qRef <= 0) return failed("not_converged", result);
  const scale = qEvapW / qRef;
  const power = m("1") * (h("2") - h("1")) * scale;
  if (!Number.isFinite(power) || power <= 0) return failed("not_converged", result);
  const condenserDuty = Math.abs(m("2") * (h("2") - h("3")) * scale);

  const point = (label: string, displayLabel: string): SimpleStagePoint => ({
    label: displayLabel,
    m_kg_per_s: get(label).m! * scale,
    p_Pa: get(label).p_bar! * 1e5,
    h_J_per_kg: h(label),
  });
  return {
    status: result.status,
    cop: qEvapW / power,
    electricPower_W: power,
    condenserDuty_W: condenserDuty,
    massFlow_kg_per_s: m("1") * scale,
    points: [point("1", "1"), point("2", "2"), point("3", "3"), point("4b", "4")],
    circuitSvg: result.circuit_svg,
    phSvg: result.ph_svg,
    tsSvg: result.ts_svg,
  };
}
