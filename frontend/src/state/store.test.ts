import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  NetworkError,
  type CycleClient,
  type PresetList,
  type SimulateRequest,
  type SimulateResponse,
  type TopologyList,
  type TopologySpec,
} from "../api/client";
import { buildRequestBody, createStore, DEBOUNCE_MS, displayUnitFor } from "./store";

interface PendingCall {
  body: SimulateRequest;
  signal?: AbortSignal | undefined;
  resolve: (response: SimulateResponse) => void;
  reject: (error: unknown) => void;
}

class FakeClient implements CycleClient {
  readonly calls: PendingCall[] = [];

  getTopologies(): Promise<TopologyList> {
    return Promise.resolve({
      contract_version: "1.1",
      topologies: [SPEC_SIMPLE, SPEC_COMPLEX],
    });
  }

  getPresetList(): Promise<PresetList> {
    const preset = {
      efficiencies: {
        eta_is: { value: 0.7, illustrative: true, source: null },
        eta_nozzle: { value: 0.9, illustrative: true, source: null },
        eta_mix: { value: 0.95, illustrative: true, source: null },
        eta_diffuser: { value: 0.9, illustrative: true, source: null },
        eta_pump: { value: 0.7, illustrative: true, source: null },
      },
    };
    // The store only reads presets[0].efficiencies; the rest is not needed.
    return Promise.resolve(
      { contract_version: "1.1", presets: [preset] },
    ) as unknown as Promise<PresetList>;
  }

  compare(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getSaturation(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getMaps(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getMap(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getModelCatalog(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getModelTemplates(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getModelTemplate(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getModelFluids(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getModelConditions(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  applyConditions(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  validateModel(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  analyzeModel(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getModelDiagram(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  solveModel(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  startModelSweep(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  getModelSweep(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  cancelModelSweep(): Promise<never> {
    return Promise.reject(new Error("not used in store tests"));
  }

  simulate(body: SimulateRequest, signal?: AbortSignal): Promise<SimulateResponse> {
    return new Promise<SimulateResponse>((resolve, reject) => {
      this.calls.push({ body, signal, resolve, reject });
    });
  }
}

function parameter(
  name: string,
  unit: string,
  overrides: Partial<TopologySpec["parameters"][number]> = {},
): TopologySpec["parameters"][number] {
  return {
    name,
    label: name,
    unit,
    kind: "float",
    required: true,
    description: "test parameter",
    illustrative: false,
    source: null,
    group: "cycle",
    ...overrides,
  };
}

const SPEC_SIMPLE: TopologySpec = {
  contract_version: "1.1",
  id: "simple_stage",
  label: "Simple",
  description: "test",
  family: "electric",
  parameters: [parameter("eta_is", "dimensionless", { illustrative: true, group: "compressor" })],
  dynamic_parameters: [],
  conditions_used: ["T_evap_K", "T_cond_K", "Q_evap_W"],
};

const SPEC_COMPLEX: TopologySpec = {
  ...SPEC_SIMPLE,
  id: "ejector_boost",
  family: "hybrid",
  parameters: [
    parameter("eta_is", "dimensionless", { illustrative: true, group: "compressor" }),
    parameter("eta_pump", "dimensionless", { illustrative: true, group: "pump" }),
    parameter("n_stages", "count", { kind: "int" }),
    parameter("T_gen_K", "K", { group: "generator" }),
    parameter("P_mid_Pa", "Pa"),
    parameter("motive_superheat_K", "K", { required: false, default: 0.0, group: "generator" }),
  ],
};

function fakeResponse(marker: number): SimulateResponse {
  // The store stores the response opaquely; tests only check identity.
  return { marker } as unknown as SimulateResponse;
}

function abortError(): Error {
  const error = new Error("aborted");
  error.name = "AbortError";
  return error;
}

describe("parameter prefill and unit conversion", () => {
  it("prefills efficiencies from the preset and starting values elsewhere", async () => {
    const store = createStore(new FakeClient());
    await store.getState().loadMeta();
    store.getState().selectTopology("ejector_boost");
    expect(store.getState().params).toEqual({
      eta_is: 0.7, // from the preset
      eta_pump: 0.7, // from the preset
      n_stages: 2, // UI starting value
      T_gen_K: 120, // 393.15 K displayed in °C
      P_mid_Pa: 3, // 3000 Pa displayed in kPa
      motive_superheat_K: 0, // definitional default, a delta stays in K
    });
  });

  it("reports display units per parameter", () => {
    expect(displayUnitFor(SPEC_COMPLEX, "eta_is")).toBe("dimensionless");
    expect(displayUnitFor(SPEC_COMPLEX, "n_stages")).toBe("count");
    expect(displayUnitFor(SPEC_COMPLEX, "T_gen_K")).toBe("°C");
    expect(displayUnitFor(SPEC_COMPLEX, "motive_superheat_K")).toBe("K"); // a delta stays in K
    expect(displayUnitFor(SPEC_COMPLEX, "P_mid_Pa")).toBe("kPa");
  });

  it("sends SI units in the request body", () => {
    const body = buildRequestBody(SPEC_COMPLEX, { T_evap_C: 5, T_cond_C: 45, Q_evap_kW: 1 }, {
      eta_is: 0.7,
      n_stages: 2,
      T_gen_K: 120,
      P_mid_Pa: 3,
      motive_superheat_K: 0,
    });
    expect(body.conditions).toEqual({
      T_evap_K: 278.15,
      T_cond_K: 318.15,
      Q_evap_W: 1000,
      T_source_K: null,
    });
    expect(body.params).toEqual({
      eta_is: 0.7,
      n_stages: 2,
      T_gen_K: 393.15,
      P_mid_Pa: 3000,
      motive_superheat_K: 0,
    });
    expect(body.topology_id).toBe("ejector_boost");
  });

  it("ignores inactive parameters when applying a saved configuration", async () => {
    const client = new FakeClient();
    const specWithDep: TopologySpec = {
      ...SPEC_SIMPLE,
      parameters: [
        parameter("compressor_model", "count", {
          kind: "int",
          required: false,
          default: 0,
          group: "compressor",
          choices: ["M0", "M1"],
        }),
        parameter("eta_is", "dimensionless", {
          illustrative: true,
          group: "compressor",
          depends_on: "compressor_model",
          active_values: [0],
        }),
        parameter("eta_poly", "dimensionless", {
          illustrative: true,
          group: "compressor",
          depends_on: "compressor_model",
          active_values: [1],
        }),
      ],
    };
    client.getTopologies = () =>
      Promise.resolve({ contract_version: "1.1", topologies: [specWithDep] });
    const store = createStore(client);
    await store.getState().loadMeta();
    store.getState().applyConfig({
      topology_id: "simple_stage",
      conditions: { T_evap_C: 5, T_cond_C: 45, Q_evap_kW: 1 },
      params: { compressor_model: 0, eta_is: 0.7, eta_poly: 0.8 },
    });
    expect(store.getState().params).toEqual({ compressor_model: 0, eta_is: 0.7 });
  });
});

describe("simulate: debounce and stale responses", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("debounces: two quick calls produce one request", async () => {
    const client = new FakeClient();
    const store = createStore(client);
    await store.getState().loadMeta();
    store.getState().selectTopology("simple_stage");

    const first = store.getState().simulate();
    const second = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);
    expect(client.calls).toHaveLength(1);
    client.calls[0]?.resolve(fakeResponse(1));
    await Promise.all([first, second]);
  });

  it("only the latest response updates the store, whatever the resolution order", async () => {
    const client = new FakeClient();
    const store = createStore(client);
    await store.getState().loadMeta();
    store.getState().selectTopology("simple_stage");

    const first = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);
    const second = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);
    expect(client.calls).toHaveLength(2);

    client.calls[1]?.resolve(fakeResponse(2));
    await second;
    client.calls[0]?.resolve(fakeResponse(1)); // arrives late, must be discarded
    await first;
    expect(store.getState().phase).toBe("ok");
    expect(store.getState().result).toEqual({ marker: 2 });
  });

  it("discards a stale failure and stays loading until the latest settles", async () => {
    const client = new FakeClient();
    const store = createStore(client);
    await store.getState().loadMeta();
    store.getState().selectTopology("simple_stage");

    const first = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);
    const second = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);

    client.calls[0]?.reject(new NetworkError("stale network failure"));
    await first;
    expect(store.getState().phase).toBe("loading"); // stale error ignored
    client.calls[1]?.resolve(fakeResponse(2));
    await second;
    expect(store.getState().phase).toBe("ok");
  });

  it("aborts the previous request when a newer one starts", async () => {
    const client = new FakeClient();
    const store = createStore(client);
    await store.getState().loadMeta();
    store.getState().selectTopology("simple_stage");

    const first = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);
    const second = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);
    expect(client.calls[0]?.signal?.aborted).toBe(true);

    client.calls[0]?.reject(abortError()); // real client behaviour on abort
    await first;
    expect(store.getState().phase).toBe("loading");
    client.calls[1]?.resolve(fakeResponse(2));
    await second;
    expect(store.getState().phase).toBe("ok");
  });
});

describe("simulate: error classification", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  async function runOneCall(): Promise<{
    store: ReturnType<typeof createStore>;
    client: FakeClient;
    done: Promise<void>;
  }> {
    const client = new FakeClient();
    const store = createStore(client);
    await store.getState().loadMeta();
    store.getState().selectTopology("simple_stage");
    const done = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);
    return { store, client, done };
  }

  it("distinguishes an API error with code and field", async () => {
    const { store, client, done } = await runOneCall();
    client.calls[0]?.reject(new ApiError(422, "out_of_bounds", "params.eta_is", "too high"));
    await done;
    expect(store.getState().phase).toBe("error");
    expect(store.getState().error).toEqual({
      kind: "api",
      code: "out_of_bounds",
      field: "params.eta_is",
      message: "too high",
    });
    expect(store.getState().result).toBeNull();
  });

  it("distinguishes a network failure from the backend", async () => {
    const { store, client, done } = await runOneCall();
    client.calls[0]?.reject(new NetworkError("backend unreachable at http://x/api/v1"));
    await done;
    expect(store.getState().phase).toBe("error");
    expect(store.getState().error?.kind).toBe("network");
    expect(store.getState().error?.code).toBeNull();
  });

  it("resets to loading on a new request", async () => {
    const { store, client, done } = await runOneCall();
    client.calls[0]?.reject(new ApiError(404, "unknown_topology", "topology_id", "nope"));
    await done;
    expect(store.getState().phase).toBe("error");
    const next = store.getState().simulate();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS + 20);
    expect(store.getState().phase).toBe("loading");
    expect(store.getState().error).toBeNull();
    client.calls[1]?.resolve(fakeResponse(1));
    await next;
    expect(store.getState().phase).toBe("ok");
  });
});
