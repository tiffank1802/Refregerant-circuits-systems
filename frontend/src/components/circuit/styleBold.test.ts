/**
 * Style « bold » du renderer : tailles de symboles imposées (échangeur
 * 200×72 au zigzag épais, cercle compresseur r=48, vanne 56×80), grille
 * élargie, tuyaux 6 px pleins, flèches et points de port grandis, fond
 * transparent. Le style classic reste le défaut et ne doit pas bouger.
 */

import { describe, expect, it } from "vitest";

import type { CircuitInput } from "./adapters";
import { layoutCircuit } from "./circuitCore";
import { circuitToSvg } from "./circuitSvg";
import { BOLD_SYMBOLS } from "./symbols";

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

describe("bold symbol proportions", () => {
  it("heat exchanger is 200x72 with a thick internal zigzag", () => {
    const def = BOLD_SYMBOLS["heat_exchanger"]!;
    expect(def.boxW).toBe(200);
    expect(def.boxH).toBe(72);
    expect(def.body).toContain("<polyline");
    expect(def.body).toContain('stroke-width="7"');
  });

  it("compressor is a r=48 circle with two converging lines", () => {
    const def = BOLD_SYMBOLS["compressor"]!;
    expect(def.body).toContain('r="48"');
    expect(def.body).toContain("M14,20 L48,48 L14,76");
  });

  it("valve bowtie is 56x80", () => {
    const def = BOLD_SYMBOLS["expansion_valve"]!;
    expect(def.boxW).toBe(56);
    expect(def.boxH).toBe(80);
  });
});

describe("bold rendering", () => {
  it("lays out on a wider pitch than classic", () => {
    const bold = layoutCircuit(TWO_HX, { style: "bold" });
    const classic = layoutCircuit(TWO_HX);
    const boldGap = bold.symbols[1]!.x - bold.symbols[0]!.x;
    const classicGap = classic.symbols[1]!.x - classic.symbols[0]!.x;
    expect(boldGap).toBe(300);
    expect(classicGap).toBe(168);
    expect(bold.symbols[0]!.def.boxW).toBe(200);
  });

  it("draws 6px solid pipes, large arrows, 6px port dots, no painted background", () => {
    const svg = circuitToSvg(layoutCircuit(TWO_HX, { style: "bold" }), { style: "bold" });
    expect(svg).toContain("stroke-width:6");
    expect(svg).toContain('markerWidth="26"');
    expect(svg).toContain('r="6"');
    expect(svg).not.toContain('fill="#ffffff"');
    expect(svg).toContain('stroke-width="7"');
  });

  it("classic style is unchanged: painted background, thin pipes, small dots", () => {
    const svg = circuitToSvg(layoutCircuit(TWO_HX));
    expect(svg).toContain('fill="#ffffff"');
    expect(svg).toContain("stroke-width:1.9");
    expect(svg).toContain('r="2.4"');
    expect(svg).not.toContain('markerWidth="26"');
  });
});
