/**
 * Gardes de type étroits et aides de rendu pour les cartes de sélection R718.
 */

export function asRecord(value: unknown): Record<string, unknown> | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  return value as Record<string, unknown>;
}

export function winnerHue(name: string): number {
  let sum = 0;
  for (const ch of name) sum += ch.charCodeAt(0);
  return sum % 360;
}

export function asMatrix(value: unknown): (string | number | null)[][] | null {
  if (!Array.isArray(value)) return null;
  const rows: (string | number | null)[][] = [];
  for (const row of value) {
    if (!Array.isArray(row)) return null;
    const cells: (string | number | null)[] = [];
    for (const cell of row) {
      if (cell === null || cell === undefined) cells.push(null);
      else if (typeof cell === "number") cells.push(cell);
      else if (typeof cell === "string") cells.push(cell);
      else return null;
    }
    rows.push(cells);
  }
  return rows;
}

export function extractNumericRange(matrix: (string | number | null)[][] | null): {
  minVal: number | null;
  maxVal: number | null;
} {
  if (!matrix) return { minVal: null, maxVal: null };
  const nums: number[] = [];
  for (const row of matrix) {
    for (const cell of row) {
      if (typeof cell === "number" && Number.isFinite(cell)) nums.push(cell);
    }
  }
  if (nums.length === 0) return { minVal: null, maxVal: null };
  return { minVal: Math.min(...nums), maxVal: Math.max(...nums) };
}

export function provenanceRows(prov: Record<string, unknown> | null): { key: string; value: string }[] {
  if (!prov) return [];
  const keys = [
    "criterion",
    "scenario",
    "constraint_set",
    "parsimony_tol",
    "quick",
    "git_commit",
    "git_dirty",
    "coolprop_version",
    "illustrative",
  ];
  return keys
    .filter((k) => k in prov)
    .map((k) => ({ key: k, value: prov[k] === null || prov[k] === undefined ? "–" : String(prov[k]) }));
}
