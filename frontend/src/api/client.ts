/**
 * Typed client for the R718 API (contract v1.0, prefix /api/v1).
 *
 * Types are generated from the committed OpenAPI snapshot (npm run
 * gen:types) so the client cannot drift from the contract silently.
 *
 * Error semantics (docs/contract.md, "HTTP API"):
 * - a 4xx/5xx JSON body {"error": {code, message, field}} becomes ApiError;
 * - an unreachable backend (or unparseable body) becomes NetworkError;
 * - an aborted request rethrows the DOM AbortError untouched, so callers
 *   can discard stale responses.
 */

import type { components } from "./generated";
import type {
  ApplyConditionsResponse,
  ConditionsResponse,
  DiagramRequest,
  DiagramResponse,
  ModelAnalysisResponse,
  ModelCatalog,
  ModelConditions,
  ModelJson,
  ModelSolveResponse,
  ModelValidateResponse,
} from "../state/modeler";
import type { SweepSnapshot, SweepStartRequest } from "../state/sweep";

export type TopologySpec = components["schemas"]["TopologySpecOut"];
export type TopologyList = components["schemas"]["TopologyListOut"];
export type PresetList = components["schemas"]["PresetListOut"];
export type Preset = components["schemas"]["PresetOut"];
export type SimulateRequest = components["schemas"]["SimulateRequest"];
export type SimulateResponse = components["schemas"]["SimulateResponse"];
export type ResultOut = components["schemas"]["ResultOut"];
export type GraphOut = components["schemas"]["GraphOut"];
export type StatePointOut = components["schemas"]["StatePointOut"];
export type ParameterSpec = components["schemas"]["ParameterSpecOut"];
export type CompareRequest = components["schemas"]["CompareRequest"];
export type CompareResponse = components["schemas"]["CompareResponse"];
export type SaturationOut = components["schemas"]["SaturationOut"];
export type MapIndexOut = components["schemas"]["MapIndexOut"];
export type MapEntryOut = components["schemas"]["MapEntryOut"];
export type NodeOut = components["schemas"]["NodeOut"];
export type EdgeOut = components["schemas"]["EdgeOut"];

export interface CycleClient {
  getTopologies(): Promise<TopologyList>;
  getPresetList(): Promise<PresetList>;
  simulate(body: SimulateRequest, signal?: AbortSignal): Promise<SimulateResponse>;
  compare(body: CompareRequest, signal?: AbortSignal): Promise<CompareResponse>;
  getSaturation(T_min_K: number, T_max_K: number, n: number): Promise<SaturationOut>;
  getMaps(): Promise<MapIndexOut>;
  getMap(name: string): Promise<Record<string, unknown>>;
  getModelCatalog(): Promise<ModelCatalog>;
  getModelTemplates(): Promise<{ templates: string[] }>;
  getModelTemplate(name: string): Promise<ModelJson>;
  getModelFluids(): Promise<{ fluids: string[] }>;
  applyConditions(model: ModelJson, conditions: ModelConditions): Promise<ApplyConditionsResponse>;
  getModelConditions(): Promise<ConditionsResponse>;
  validateModel(model: ModelJson): Promise<ModelValidateResponse>;
  solveModel(model: ModelJson): Promise<ModelSolveResponse>;
  analyzeModel(model: ModelJson): Promise<ModelAnalysisResponse>;
  getModelDiagram(request: DiagramRequest): Promise<DiagramResponse>;
  startModelSweep(body: SweepStartRequest): Promise<SweepSnapshot>;
  getModelSweep(sweepId: string): Promise<SweepSnapshot>;
  cancelModelSweep(sweepId: string): Promise<SweepSnapshot>;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly field: string | null;

  constructor(status: number, code: string, field: string | null, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.field = field;
  }
}

export class NetworkError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NetworkError";
  }
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string; field?: string | null };
}

export class ApiClient implements CycleClient {
  private readonly baseUrl: string;
  private readonly fetchImpl: typeof fetch;

  constructor(
    baseUrl: string,
    fetchImpl: typeof fetch = (input, init) => globalThis.fetch(input, init),
  ) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.fetchImpl = fetchImpl;
  }

  getTopologies(): Promise<TopologyList> {
    return this.request("GET", "/topologies") as Promise<TopologyList>;
  }

  getPresetList(): Promise<PresetList> {
    return this.request("GET", "/presets") as Promise<PresetList>;
  }

  simulate(body: SimulateRequest, signal?: AbortSignal): Promise<SimulateResponse> {
    return this.request("POST", "/simulate", body, signal) as Promise<SimulateResponse>;
  }

  compare(body: CompareRequest, signal?: AbortSignal): Promise<CompareResponse> {
    return this.request("POST", "/compare", body, signal) as Promise<CompareResponse>;
  }

  getSaturation(T_min_K: number, T_max_K: number, n: number): Promise<SaturationOut> {
    const query = `?T_min_K=${T_min_K}&T_max_K=${T_max_K}&n=${n}`;
    return this.request("GET", `/water/saturation${query}`) as Promise<SaturationOut>;
  }

  getMaps(): Promise<MapIndexOut> {
    return this.request("GET", "/maps") as Promise<MapIndexOut>;
  }

  getMap(name: string): Promise<Record<string, unknown>> {
    return this.request("GET", `/maps/${encodeURIComponent(name)}`) as Promise<
      Record<string, unknown>
    >;
  }

  getModelCatalog(): Promise<ModelCatalog> {
    return this.request("GET", "/model/catalog") as Promise<ModelCatalog>;
  }

  getModelTemplates(): Promise<{ templates: string[] }> {
    return this.request("GET", "/model/templates") as Promise<{ templates: string[] }>;
  }

  getModelTemplate(name: string): Promise<ModelJson> {
    return this.request(
      "GET",
      `/model/template/${encodeURIComponent(name)}`,
    ) as Promise<ModelJson>;
  }

  getModelFluids(): Promise<{ fluids: string[] }> {
    return this.request("GET", "/model/fluids") as Promise<{ fluids: string[] }>;
  }

  applyConditions(
    model: ModelJson,
    conditions: ModelConditions,
  ): Promise<ApplyConditionsResponse> {
    return this.request("POST", "/model/apply-conditions", {
      model,
      conditions,
    }) as Promise<ApplyConditionsResponse>;
  }

  getModelConditions(): Promise<ConditionsResponse> {
    return this.request("GET", "/model/conditions") as Promise<ConditionsResponse>;
  }

  validateModel(model: ModelJson): Promise<ModelValidateResponse> {
    return this.request("POST", "/model/validate", model) as Promise<ModelValidateResponse>;
  }

  solveModel(model: ModelJson): Promise<ModelSolveResponse> {
    return this.request("POST", "/model/solve", model) as Promise<ModelSolveResponse>;
  }

  analyzeModel(model: ModelJson): Promise<ModelAnalysisResponse> {
    return this.request("POST", "/model/analysis", model) as Promise<ModelAnalysisResponse>;
  }

  getModelDiagram(request: DiagramRequest): Promise<DiagramResponse> {
    return this.request("POST", "/model/diagram", request) as Promise<DiagramResponse>;
  }

  startModelSweep(body: SweepStartRequest): Promise<SweepSnapshot> {
    return this.request("POST", "/model/sweep", body) as Promise<SweepSnapshot>;
  }

  getModelSweep(sweepId: string): Promise<SweepSnapshot> {
    return this.request("GET", `/model/sweep/${encodeURIComponent(sweepId)}`) as Promise<SweepSnapshot>;
  }

  cancelModelSweep(sweepId: string): Promise<SweepSnapshot> {
    return this.request(
      "POST",
      `/model/sweep/${encodeURIComponent(sweepId)}/cancel`,
    ) as Promise<SweepSnapshot>;
  }

  private async request(
    method: string,
    path: string,
    body?: unknown,
    signal?: AbortSignal,
  ): Promise<unknown> {
    let response: Response;
    const init: RequestInit = { method, headers: { "Content-Type": "application/json" } };
    if (body !== undefined) init.body = JSON.stringify(body);
    if (signal !== undefined) init.signal = signal;
    try {
      const fetchFn = this.fetchImpl;
      response = await fetchFn(this.baseUrl + path, init);
    } catch (error) {
      if (error instanceof Error && error.name === "AbortError") throw error;
      throw new NetworkError(`backend unreachable at ${this.baseUrl}`);
    }
    const text = await response.text();
    let data: unknown = null;
    if (text.length > 0) {
      try {
        data = JSON.parse(text);
      } catch {
        data = null;
      }
    }
    if (!response.ok) {
      const envelope = (data as ErrorEnvelope | null)?.error;
      throw new ApiError(
        response.status,
        envelope?.code ?? `http_${response.status}`,
        envelope?.field ?? null,
        envelope?.message ?? text.slice(0, 200) ?? response.statusText,
      );
    }
    if (data === null) throw new NetworkError(`empty or invalid body from ${path}`);
    return data;
  }
}
