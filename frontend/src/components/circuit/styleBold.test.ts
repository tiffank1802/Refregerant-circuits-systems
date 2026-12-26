/**
 * Style du renderer (unique, ex-« bold ») : tailles de symboles imposées
 * (échangeur 200×72 au zigzag épais, cercle compresseur r=48, vanne
 * 56×80), grille 300×200, tuyaux 6 px pleins d'une seule couleur,
 * flèches et points de port grandis, aucun fond peint, encre par
 * variables CSS de thème. Les couleurs de grandeur/contrainte passent
 * en style inline et remplacent toujours la couleur unie.
 */

import { describe, expect, it } from "vitest";

import type { CircuitInput } from "./adapters";
import { PITCH_X, layoutCircuit } from "./circuitCore";
import { circuitToSvg } from "./circuitSvg";
import { SYMBOLS } from "./symbols";

const TWO_HX: CircuitInput = {
  components: [
    { id: "evap", symbolKey: "heat_exchanger", label: "evap", kindLabel: "HX", cell: { x: 0, y: 0 }, stage: null },
    { id: "cond", symbolKey: "heat_exchanger", label: "cond", kindLabel: "HX", cell: { x: 1, y: 0 }, stage: null },
  ],
  connections: [
    {
      id: "link",
      from: { component: "evap", port: "refrigerant_out" },
      to: { component: "cond", port: "refrigerant_in" },
      kind: "refrigerant",
      title: "link",
    },
  ],
  stubs: [],
};

describe("symbol proportions", () => {
  it("heat exchanger is 200x72 with a thick internal zigzag", () => {
    const def = SYMBOLS["heat_exchanger"]!;
    expect(def.boxW).toBe(200);
    expect(def.boxH).toBe(72);
    expect(def.body).toContain("<polyline");
    expect(def.body).toContain('stroke-width="7"');
  });

  it("compressor is the standard trapezoid (suction on the small side)", () => {
    const def = SYMBOLS["compressor"]!;
    expect(def.body).toContain('<polygon points="16,26 84,8 84,88 16,70"/>');
    const suction = def.ports.find((p) => p.id === "suction")!;
    const discharge = def.ports.find((p) => p.id === "discharge")!;
    expect(suction.x).toBe(16);
    expect(discharge.x).toBe(84);
  });

  it("valve bowtie is 56x80", () => {
    const def = SYMBOLS["expansion_valve"]!;
    expect(def.boxW).toBe(56);
    expect(def.boxH).toBe(80);
  });
});

describe("rendering", () => {
  it("lays out on the 300px pitch by default", () => {
    const geometry = layoutCircuit(TWO_HX);
    expect(PITCH_X).toBe(300);
    expect(geometry.symbols[1]!.x - geometry.symbols[0]!.x).toBe(300);
    expect(geometry.symbols[0]!.def.boxW).toBe(200);
  });

  it("draws 6px solid pipes, 26px arrows, r=6 port dots, no painted background", () => {
    const svg = circuitToSvg(layoutCircuit(TWO_HX));
    expect(svg).toContain("stroke-width:6");
    expect(svg).toContain('markerWidth="26"');
    expect(svg).toContain('r="6"');
    expect(svg).not.toContain('fill="#ffffff"');
    expect(svg).toContain('stroke-width="7"');
    // Encre thématisable (les pages fournissent les variables).
    expect(svg).toContain("var(--circuit-ink,#20242e)");
  });

  it("quantity/constraint colours override the single pipe colour (inline style)", () => {
    const stroked: CircuitInput = {
      ...TWO_HX,
      connections: TWO_HX.connections.map((c) => ({ ...c, stroke: "#e5534b" })),
    };
    const svg = circuitToSvg(layoutCircuit(stroked));
    expect(svg).toContain('style="stroke:#e5534b"');
    expect(svg).toContain('id="arr-c0"');
  });
});
