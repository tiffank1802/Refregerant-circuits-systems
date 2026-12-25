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
});
