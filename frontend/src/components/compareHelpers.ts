/**
 * Aides pures pour la page Comparative OpenFLUME (paramètres de départ,
 * regroupement par cop_basis et calculs passant par src/units.ts).
 */

import type {
  CompareResponse,
  Preset,
  TopologySpec,
} from "../api/client";
import {
  celsiusToKelvin,
  kelvinToCelsius,
  wattsToKilowatts,
  wueLitersPerKwh,
} from "../units";

export const MAX_SELECTED = 8;
export const PRESET_ID = "illustrative_v1";
export const PRESET_SCENARIO = "boiler";

/** Valeurs de départ UI en unités SI (illustratives — TODO: verify source). */
export const COMPARE_START_VALUES_SI: Record<string, number> = {
  n_stages: 2,
  T_gen_K: 393.15,
  T_int_out_K: 313.15,
  T_sink_K: 308.15,
  P_mid_Pa: 3000,
  P_int_Pa: 3000,
  P_cold_loop_Pa: 200000,
  P_hot_loop_Pa: 101325,
  eta_pump_cold: 0.7,
  eta_pump_hot: 0.7,
  eta_elbel: 0.65,
  pump_pr: 1.05,
  pump_eta_s: 0.7,
  return_pump_eta_s: 0.7,
  discharge_to_evap_pressure_ratio: 1.3,
};

export interface CompareConditions {
  T_evap_C: number;
  T_cond_C: number;
  Q_evap_kW: number;
}

export interface BarDatum {
  label: string;
  cop: number;
}

export function buildCompareParams(
  spec: TopologySpec,
  preset: Preset | undefined,
  conditions: CompareConditions,
): Record<string, number> {
  const params: Record<string, number> = {};
  const dynamicStarts: Record<string, number> = {
    T_cold_return_K: celsiusToKelvin(conditions.T_evap_C) + 5.0,
    T_hot_return_K: celsiusToKelvin(conditions.T_cond_C) - 8.0,
  };
  for (const parameter of spec.parameters) {
    const efficiency = preset?.efficiencies[parameter.name];
    const start = dynamicStarts[parameter.name] ?? COMPARE_START_VALUES_SI[parameter.name];
    if (efficiency !== undefined) params[parameter.name] = efficiency.value;
    else if (start !== undefined) params[parameter.name] = start;
    else if (parameter.default !== null && parameter.default !== undefined) {
      params[parameter.name] = parameter.default;
    }
  }
  return params;
}

export type CompareItem = CompareResponse["items"][number];

export function basisOf(item: CompareItem): string {
  return item.criteria?.cop_basis ?? item.result.cop_basis;
}

export function copOf(item: CompareItem): number | null {
  return item.criteria?.values["COP"] ?? item.result.COP ?? null;
}

export function formatProvenanceT0(t0K: number): string {
  return `${kelvinToCelsius(t0K).toFixed(2)} °C`;
}

export interface CompareRowValues {
  cop: number | null;
  welKw: number | null;
  pue: number | null;
  wue: number | null;
  exergy: number | null;
}

/**
 * Valeurs affichées d'une ligne de comparaison (table, graphique, CSV
 * partagent ce calcul). Les lignes non-``ok`` ne sont jamais lues par
 * l'appelante — aucune valeur ne doit en sortir.
 */
export function compareRowValues(
  item: CompareItem,
  qEvapKw: number,
  rejectionMode: "dry" | "wet",
): CompareRowValues {
  const elecKw =
    item.result.electric_power_W != null ? wattsToKilowatts(item.result.electric_power_W) : null;
  const qCondW = item.result.flows?.Q_cond_W ?? null;
  return {
    cop: copOf(item),
    welKw: elecKw,
    pue: elecKw !== null && qEvapKw > 0 ? 1 + elecKw / qEvapKw : null,
    wue:
      rejectionMode === "dry"
        ? 0
        : qCondW != null && qEvapKw > 0
          ? wueLitersPerKwh(qCondW, qEvapKw)
          : null,
    exergy: item.criteria?.values?.["exergy_efficiency"] ?? null,
  };
}

/** Échappe une cellule CSV (guillemets doublés, champ cité si besoin). */
export function csvCell(value: string | number | null): string {
  const text = value === null ? "" : String(value);
  return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}
