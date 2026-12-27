/**
 * Chargeur du module tesrust compilé en WebAssembly
 * (`frontend/public/tesrust.wasm`, produit par
 * `scripts/build-tesrust-wasm.sh` depuis tiffank1802/tesrust).
 *
 * Protocole mémoire du module `wasm` de tesrust
 * (`wasm32-unknown-unknown`, zéro dépendance) :
 * `wasm_in_ptr(len)` alloue le tampon d'entrée, l'appelant y écrit le
 * JSON du réseau, `wasm_solve_json(len)` résout, puis
 * `wasm_out_ptr()`/`wasm_out_len()` donnent le JSON de sortie
 * (connexions résolues + SVG circuit/log(p)-h/T-s). Le tampon de
 * mémoire est relu après chaque appel FFI (il peut avoir été
 * détaché par une croissance de la mémoire).
 */

export interface TesrustConnectionResult {
  label: string;
  m: number | null;
  p_bar: number | null;
  h_kj: number | null;
}

export interface TesrustSolveOk {
  ok: true;
  status: string;
  connections: TesrustConnectionResult[];
  circuit_svg: string;
  ph_svg: string;
  ts_svg: string;
}

export interface TesrustSolveErr {
  ok: false;
  error: string;
}

export type TesrustSolveResult = TesrustSolveOk | TesrustSolveErr;

/** Exports attendus du module tesrust.wasm. */
export interface TesrustWasmExports {
  memory: WebAssembly.Memory;
  wasm_in_ptr(len: number): number;
  wasm_solve_json(len: number): number;
  wasm_out_ptr(): number;
  wasm_out_len(): number;
}

export interface TesrustSolver {
  solveJson(payload: unknown): Promise<TesrustSolveResult>;
}

/** Résout un réseau JSON tesrust sur un module déjà instancié. */
export function createTesrustSolver(exports: TesrustWasmExports): TesrustSolver {
  return {
    async solveJson(payload: unknown): Promise<TesrustSolveResult> {
      const bytes = new TextEncoder().encode(JSON.stringify(payload));
      const inPtr = exports.wasm_in_ptr(bytes.length);
      new Uint8Array(exports.memory.buffer, inPtr, bytes.length).set(bytes);
      exports.wasm_solve_json(bytes.length);
      const outPtr = exports.wasm_out_ptr();
      const outLen = exports.wasm_out_len();
      const outBytes = new Uint8Array(exports.memory.buffer, outPtr, outLen).slice();
      return JSON.parse(new TextDecoder().decode(outBytes)) as TesrustSolveResult;
    },
  };
}

let instancePromise: Promise<TesrustWasmExports> | null = null;

/** Charge et instancie tesrust.wasm (une seule fois, retry après échec). */
export function loadTesrustWasm(url = "/tesrust.wasm"): Promise<TesrustWasmExports> {
  if (instancePromise === null) {
    instancePromise = (async (): Promise<TesrustWasmExports> => {
      let response: Response;
      try {
        response = await fetch(url);
      } catch {
        throw new Error(
          "tesrust.wasm inaccessible — construisez-le : scripts/build-tesrust-wasm.sh",
        );
      }
      if (!response.ok) {
        throw new Error(
          `tesrust.wasm introuvable (HTTP ${response.status}) — construisez-le : scripts/build-tesrust-wasm.sh`,
        );
      }
      const bytes = await response.arrayBuffer();
      let instance: WebAssembly.Instance;
      try {
        instance = (await WebAssembly.instantiate(bytes, {})).instance;
      } catch (error) {
        throw new Error(
          `instanciation de tesrust.wasm impossible : ${error instanceof Error ? error.message : String(error)}`,
        );
      }
      return instance.exports as unknown as TesrustWasmExports;
    })();
    instancePromise.catch(() => {
      instancePromise = null;
    });
  }
  return instancePromise;
}

/** Résout un réseau JSON tesrust via le module WASM chargé. */
export async function solveTesrustJson(payload: unknown, url?: string): Promise<TesrustSolveResult> {
  const exports = await loadTesrustWasm(url);
  return createTesrustSolver(exports).solveJson(payload);
}
