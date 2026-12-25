import { describe, expect, it } from "vitest";

import { computeBranches, type BranchConnection } from "./branches";

const c = (id: string, fromComponent: string, toComponent: string): BranchConnection => ({
  id,
  fromComponent,
  toComponent,
});

describe("computeBranches", () => {
  it("returns one branch around a pure cycle, in graph order", () => {
    const branches = computeBranches([c("ab", "A", "B"), c("bc", "B", "C"), c("ca", "C", "A")]);
    expect(branches).toEqual([{ id: "ab", connectionIds: ["ab", "bc", "ca"] }]);
  });

  it("splits at branch points and covers every connection once", () => {
    const branches = computeBranches([
      c("ab", "A", "B"),
      c("bc", "B", "C"),
      c("ca", "C", "A"),
      c("bd", "B", "D"),
      c("db", "D", "B"),
    ]);
    expect(branches.map((b) => b.connectionIds)).toEqual([
      ["bc", "ca", "ab"],
      ["bd", "db"],
    ]);
    const all = branches.flatMap((b) => b.connectionIds).sort();
    expect(all).toEqual(["ab", "bc", "bd", "ca", "db"]);
  });

  it("isolates a side connection (power feed) as its own branch", () => {
    const branches = computeBranches([c("ab", "A", "B"), c("ba", "B", "A"), c("pa", "P", "A")]);
    expect(branches.map((b) => b.connectionIds)).toEqual([["ab", "ba"], ["pa"]]);
  });

  it("handles a linear chain and empty input", () => {
    expect(computeBranches([c("ab", "A", "B"), c("bc", "B", "C")]).map((b) => b.connectionIds)).toEqual([
      ["ab", "bc"],
    ]);
    expect(computeBranches([])).toEqual([]);
  });

  it("starts a free cycle at the compressor suction", () => {
    const connections = [
      c("dis", "comp", "cond"),
      c("liq", "cond", "expv"),
      c("evi", "expv", "evap"),
      c("suc", "evap", "comp"),
    ];
    const components = [
      { id: "comp", type: "Compressor" },
      { id: "cond", type: "HeatExchanger" },
      { id: "expv", type: "Valve" },
      { id: "evap", type: "HeatExchanger" },
    ];
    expect(computeBranches(connections, components)).toEqual([
      { id: "suc", connectionIds: ["suc", "dis", "liq", "evi"] },
    ]);
  });

  it("starts a free cycle at the pump suction", () => {
    const connections = [
      c("d1", "pump", "hx"),
      c("f1", "hx", "tank"),
      c("s1", "tank", "pump"),
    ];
    const components = [
      { id: "pump", type: "Pump" },
      { id: "hx", type: "HeatExchanger" },
      { id: "tank", type: "SimpleHeatExchanger" },
    ];
    expect(computeBranches(connections, components)).toEqual([
      { id: "s1", connectionIds: ["s1", "d1", "f1"] },
    ]);
  });

  it("puts the cycle closer last on an anchored cycle", () => {
    const branches = computeBranches([
      c("feed", "src", "T"),
      c("ta", "T", "A"),
      c("ab", "A", "B"),
      c("bt", "B", "T"),
      c("tout", "T", "y"),
    ]);
    expect(branches.map((b) => b.connectionIds)).toEqual([["feed"], ["ta", "ab", "bt"], ["tout"]]);
    const loop = branches.find((b) => b.connectionIds.includes("ta"))!;
    expect(loop.connectionIds[loop.connectionIds.length - 1]).toBe("bt");
  });

  it("is invariant under shuffled connection order", () => {
    const connections = [
      // Boucle libre avec compresseur.
      c("dis", "comp", "cond"),
      c("liq", "cond", "expv"),
      c("evi", "expv", "evap"),
      c("suc", "evap", "comp"),
      // Boucle ancrée sur un tee + alimentation et sortie.
      c("feed", "src", "T"),
      c("ta", "T", "A"),
      c("ab", "A", "B"),
      c("bt", "B", "T"),
      c("tout", "T", "y"),
    ];
    const components = [
      { id: "comp", type: "Compressor" },
      { id: "cond", type: "HeatExchanger" },
      { id: "expv", type: "Valve" },
      { id: "evap", type: "HeatExchanger" },
    ];
    const expected = computeBranches(connections, components);
    expect(expected.map((b) => b.connectionIds)).toEqual([
      ["feed"],
      ["suc", "dis", "liq", "evi"],
      ["ta", "ab", "bt"],
      ["tout"],
    ]);
    const permutations: BranchConnection[][] = [
      [...connections].reverse(),
      [...connections.slice(1), connections[0]!],
      [...connections.slice(4), ...connections.slice(0, 4)],
      connections.filter((_, i) => i % 2 === 0).concat(connections.filter((_, i) => i % 2 === 1)),
      [...connections.slice(7), ...connections.slice(0, 7)],
    ];
    for (const shuffled of permutations) {
      expect(computeBranches(shuffled, components)).toEqual(expected);
    }
  });
});
