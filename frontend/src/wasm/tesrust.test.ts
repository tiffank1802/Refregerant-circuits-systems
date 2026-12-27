import { describe, expect, it, vi } from "vitest";

import { createTesrustSolver, type TesrustWasmExports } from "./tesrust";

describe("createTesrustSolver (protocole mémoire tesrust.wasm)", () => {
  it("writes the JSON input, calls wasm_solve_json, reads the JSON output", () => {
    const buffer = new ArrayBuffer(4096);
    const canned = {
      ok: true,
      status: "Ok",
      connections: [{ label: "1", m: 1, p_bar: 0.087, h_kj: 2500 }],
      circuit_svg: "<svg/>",
      ph_svg: "",
      ts_svg: "",
    };
    let captured = "";
    let outLen = 0;
    const exports: TesrustWasmExports = {
      memory: { buffer } as WebAssembly.Memory,
      wasm_in_ptr: vi.fn((_len: number) => 16),
      wasm_solve_json: vi.fn((len: number) => {
        captured = new TextDecoder().decode(new Uint8Array(buffer, 16, len));
        const bytes = new TextEncoder().encode(JSON.stringify(canned));
        new Uint8Array(buffer, 256).set(bytes);
        outLen = bytes.length;
        return outLen;
      }),
      wasm_out_ptr: () => 256,
      wasm_out_len: () => outLen,
    };

    return createTesrustSolver(exports)
      .solveJson({ Network: { backend: "IF97" } })
      .then((result) => {
        expect(captured).toBe('{"Network":{"backend":"IF97"}}');
        expect(exports.wasm_solve_json).toHaveBeenCalledWith(captured.length);
        expect(result).toEqual(canned);
      });
  });
});
