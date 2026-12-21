/**
 * Application state (Zustand).
 *
 * Responsibilities:
 * - hold the topology list, the selected topology, the display conditions and
 *   the display parameters of the selected topology;
 * - prefill parameters from the illustrative preset and the sensible starting
 *   values below;
 * - run /simulate with a 300 ms debounce, guarded so that only the latest
 *   request updates the store (AbortController + request id);
 * - keep the phase ("idle" | "loading" | "ok" | "error") and the error, with
 *   a network failure distinguished from an API 4xx/5xx.
 *
 * All unit conversions go through src/units.ts (AGENTS.md Rule 13).
 */

import { create } from "zustand";

import {
  ApiClient,
  ApiError,
  NetworkError,
  type CycleClient,
  type Preset,
  type SimulateRequest,
  type SimulateResponse,
  type TopologySpec,
} from "../api/client";
import type { SavedConfig } from "./config";
import { stripInactiveParams } from "./parameterFilter";
import {
  celsiusToKelvin,
  kelvinToCelsius,
  kilopascalToPascal,
  kilowattsToWatts,
  pascalToKilopascal,
} from "../units";

const API_BASE: string =
  (import.meta.env.VITE_API_BASE as string | undefined) ?? "http://localhost:8000/api/v1";

export const DEBOUNCE_MS = 300;

/** Parameters whose K value is an absolute temperature (displayed in °C). */
const ABSOLUTE_TEMPERATURE_PARAMS = new Set([
  "T_gen_K",
  "T_int_out_K",
  "T_sink_K",
  "T_cold_return_K",
  "T_hot_return_K",
]);

/**
 * UI-chosen starting values (illustrative, not literature values).
 * Pressures start at 3 kPa on a log-scale slider (0.1..100 kPa).
 */
const START_VALUES_SI: Record<string, number> = {
  n_stages: 2,
  T_gen_K: 393.15,
  T_int_out_K: 313.15,
  T_sink_K: 308.15,
  P_mid_Pa: 3000,
  P_int_Pa: 3000,
  T_cold_return_K: 293.15, // 20 °C (SERENADE fig. 7 illustrative)
  T_hot_return_K: 305.15, // 32 °C (SERENADE fig. 7 illustrative)
  P_cold_loop_Pa: 101325, // 101.325 kPa (illustrative — TODO: verify source)
  P_hot_loop_Pa: 101325, // 101.325 kPa (illustrative — TODO: verify source)
  eta_pump_cold: 0.3, // illustrative — TODO: verify source
  eta_pump_hot: 0.28, // illustrative — TODO: verify source
};

export interface ConditionsDisplay {
  T_evap_C: number;
  T_cond_C: number;
  Q_evap_kW: number;
}

export type Phase = "idle" | "loading" | "ok" | "error";

export interface UiError {
  kind: "network" | "api";
  code: string | null;
  field: string | null;
  message: string;
}

export interface AppState {
  client: CycleClient;
  topologies: TopologySpec[];
  presetEfficiencies: Record<string, number>;
  selectedTopologyId: string | null;
  conditions: ConditionsDisplay;
  /** Parameter values in display units (°C, kPa, or dimensionless). */
  params: Record<string, number>;
  result: SimulateResponse | null;
  phase: Phase;
  error: UiError | null;

  loadMeta(): Promise<void>;
  selectTopology(topologyId: string): void;
  setCondition(patch: Partial<ConditionsDisplay>): void;
  setParam(name: string, value: number): void;
  applyConfig(config: SavedConfig): void;
  simulate(): Promise<void>;
}

function toUiError(error: unknown): UiError {
  if (error instanceof ApiError) {
    return { kind: "api", code: error.code, field: error.field, message: error.message };
  }
  if (error instanceof NetworkError) {
    return { kind: "network", code: null, field: null, message: error.message };
  }
  return {
    kind: "network",
    code: null,
    field: null,
    message: error instanceof Error ? error.message : String(error),
  };
}

function displayValue(spec: TopologySpec, name: string, siValue: number): number {
  const parameter = spec.parameters.find((p) => p.name === name);
  if (parameter?.unit === "K" && ABSOLUTE_TEMPERATURE_PARAMS.has(name)) {
    return kelvinToCelsius(siValue);
  }
  if (parameter?.unit === "Pa") return pascalToKilopascal(siValue);
  return siValue;
}

/**
 * Display unit of a parameter: absolute temperatures in °C, pressures in
 * kPa, everything else in its contract unit. The store keeps display
 * values; conversions to SI happen in buildRequestBody via units.ts.
 */
export function displayUnitFor(spec: TopologySpec, name: string): string {
  const parameter = spec.parameters.find((p) => p.name === name);
  if (parameter?.unit === "K" && ABSOLUTE_TEMPERATURE_PARAMS.has(name)) return "°C";
  if (parameter?.unit === "Pa") return "kPa";
  return parameter?.unit ?? "";
}

function siValue(
  spec: TopologySpec,
  name: string,
  display: number,
): number {
  const parameter = spec.parameters.find((p) => p.name === name);
  if (parameter?.unit === "K" && ABSOLUTE_TEMPERATURE_PARAMS.has(name)) {
    return celsiusToKelvin(display);
  }
  if (parameter?.unit === "Pa") return kilopascalToPascal(display);
  return display;
}

function prefillParams(
  spec: TopologySpec,
  presetEfficiencies: Record<string, number>,
): Record<string, number> {
  const out: Record<string, number> = {};
  for (const parameter of spec.parameters) {
    let value: number | undefined;
    if (parameter.name.startsWith("eta_")) {
      value = presetEfficiencies[parameter.name];
    }
    if (value === undefined) value = START_VALUES_SI[parameter.name];
    if (value === undefined && parameter.default !== null) value = parameter.default;
    if (value === undefined) continue; // leave the input empty
    out[parameter.name] = displayValue(spec, parameter.name, value);
  }
  return out;
}

export function buildRequestBody(
  spec: TopologySpec,
  conditions: ConditionsDisplay,
  params: Record<string, number>,
): SimulateRequest {
  const activeParams = stripInactiveParams(spec.parameters, params);
  const converted: Record<string, number> = {};
  for (const [name, value] of Object.entries(activeParams)) {
    converted[name] = siValue(spec, name, value);
  }
  return {
    topology_id: spec.id,
    conditions: {
      T_evap_K: celsiusToKelvin(conditions.T_evap_C),
      T_cond_K: celsiusToKelvin(conditions.T_cond_C),
      Q_evap_W: kilowattsToWatts(conditions.Q_evap_kW),
      T_source_K: null,
    },
    params: converted,
  };
}

export function createStore(client: CycleClient) {
  let requestId = 0;
  let controller: AbortController | null = null;
  let cancelPending: (() => void) | null = null;

  return create<AppState>((set, get) => ({
    client,
    topologies: [],
    presetEfficiencies: {},
    selectedTopologyId: null,
    conditions: { T_evap_C: 5, T_cond_C: 45, Q_evap_kW: 1 },
    params: {},
    result: null,
    phase: "idle",
    error: null,

    async loadMeta() {
      try {
        const [topologyList, presetList] = await Promise.all([
          client.getTopologies(),
          client.getPresetList(),
        ]);
        const preset: Preset | undefined = presetList.presets[0];
        const efficiencies: Record<string, number> = {};
        if (preset !== undefined) {
          for (const [name, value] of Object.entries(preset.efficiencies)) {
            efficiencies[name] = value.value;
          }
        }
        set({ topologies: topologyList.topologies, presetEfficiencies: efficiencies });
      } catch (error) {
        set({ phase: "error", error: toUiError(error) });
      }
    },

    selectTopology(topologyId) {
      const spec = get().topologies.find((t) => t.id === topologyId);
      set({
        selectedTopologyId: topologyId,
        params: spec === undefined ? {} : prefillParams(spec, get().presetEfficiencies),
        result: null,
        phase: "idle",
        error: null,
      });
    },

    setCondition(patch) {
      set({ conditions: { ...get().conditions, ...patch } });
    },

    setParam(name, value) {
      set({ params: { ...get().params, [name]: value } });
    },

    applyConfig(config) {
      const spec = get().topologies.find((t) => t.id === config.topology_id);
      const nextParams =
        spec === undefined
          ? { ...config.params }
          : stripInactiveParams(spec.parameters, config.params);
      set({
        selectedTopologyId: config.topology_id,
        conditions: { ...config.conditions },
        params: nextParams,
        result: null,
        phase: "idle",
        error: null,
      });
    },

    async simulate() {
      const state = get();
      const spec = state.topologies.find((t) => t.id === state.selectedTopologyId);
      if (spec === undefined) return;

      // Debounce: only the last call within DEBOUNCE_MS reaches the API;
      // any earlier waiting call is cancelled and makes no request.
      cancelPending?.();
      let cancelled = false;
      await new Promise<void>((resolve) => {
        cancelPending = () => {
          cancelled = true;
          resolve();
        };
        setTimeout(() => {
          cancelPending = null;
          resolve();
        }, DEBOUNCE_MS);
      });
      if (cancelled) return;

      controller?.abort();
      const localController = new AbortController();
      controller = localController;
      const localRequestId = ++requestId;
      set({ phase: "loading", error: null });

      try {
        const response = await client.simulate(
          buildRequestBody(spec, state.conditions, state.params),
          localController.signal,
        );
        if (localRequestId !== requestId) return; // stale: a newer request won
        set({ result: response, phase: "ok", error: null });
      } catch (error) {
        if (localRequestId !== requestId) return; // stale: discard
        if (error instanceof Error && error.name === "AbortError") return;
        set({ result: null, phase: "error", error: toUiError(error) });
      }
    },
  }));
}

export const useAppStore = createStore(new ApiClient(API_BASE));
