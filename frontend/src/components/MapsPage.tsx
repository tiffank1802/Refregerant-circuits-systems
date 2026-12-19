/**
 * Maps page — displays selection maps for R718 cycles.
 *
 * Behaviour:
 *   - On mount: client.getMaps(). If maps_dir_exists is false → hint block.
 *   - Map select → client.getMap(name) → display matrix + provenance.
 *   - All JSON parsing uses narrow type guards; never throws on malformed JSON.
 */

import { useEffect, useState } from "react";
import type { CycleClient, MapIndexOut } from "../api/client";

// --- narrow type guards ---

function asRecord(value: unknown): Record<string, unknown> | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  return value as Record<string, unknown>;
}

// --- deterministic hue from a winner name ---

function winnerHue(name: string): number {
  let sum = 0;
  for (const ch of name) {
    sum += ch.charCodeAt(0);
  }
  return sum % 360;
}

// --- asMatrix type guard ---

function asMatrix(value: unknown): (string | number | null)[][] | null {
  if (!Array.isArray(value)) return null;
  const rows: (string | number | null)[][] = [];
  for (const row of value) {
    if (!Array.isArray(row)) return null;
    const cells: (string | number | null)[] = [];
    for (const cell of row) {
      if (cell === null || cell === undefined) {
        cells.push(null);
      } else if (typeof cell === "number") {
        cells.push(cell);
      } else if (typeof cell === "string") {
        cells.push(cell);
      } else {
        return null;
      }
    }
    rows.push(cells);
  }
  return rows;
}

// --- provenance items ---

function provenanceItems(prov: Record<string, unknown> | null): React.ReactNode {
  if (!prov) return null;
  const elements: React.ReactNode[] = [];
  const keys: (keyof Record<string, unknown>)[] = [
    "criterion",
    "scenario",
    "constraint_set",
    "parsimony_tol",
    "quick",
    "git_commit",
    "git_dirty",
    "coolprop_version",
  ];
  for (const k of keys) {
    const v = prov[k];
    let disp: string;
    if (v === null || v === undefined) {
      disp = "–";
    } else if (typeof v === "boolean") {
      disp = v ? "true" : "false";
    } else if (typeof v === "number") {
      disp = String(v);
    } else if (typeof v === "string") {
      disp = v;
    } else {
      disp = String(v);
    }
    elements.push(
      <li key={k} style={{ margin: "2px 0", fontSize: "12px" }}>
        <strong>{k}:</strong> {disp}
      </li>
    );
  }
  return <ul style={{ margin: "4px 0 0", padding: "0 8px", listStyle: "none" }}>{elements}</ul>;
}

// --- MapsPage component ---

export interface MapsPageProps {
  client: CycleClient;
}

export function MapsPage(props: MapsPageProps): React.JSX.Element {
  const { client } = props;

  // state
  const [mapsIndex, setMapsIndex] = useState<MapIndexOut | null>(null);
  const [selectedMapName, setSelectedMapName] = useState<string | null>(null);
  const [selectedMatrixKey, setSelectedMatrixKey] = useState<string | null>("winner");
  const [rawRecord, setRawRecord] = useState<Record<string, unknown> | null>(null);
  const [provenance, setProvenance] = useState<Record<string, unknown> | null>(null);
  const [matrixMinMax, setMatrixMinMax] = useState<{ minVal: number | null; maxVal: number | null }>({
    minVal: null,
    maxVal: null,
  });
  const [loadingMap, setLoadingMap] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [evapTemps, setEvapTemps] = useState<number[]>([]);
  const [condTemps, setCondTemps] = useState<number[]>([]);
  const [matrixKeys, setMatrixKeys] = useState<string[]>([]);
  const [matrixData, setMatrixData] = useState<(string | number | null)[][] | null>(null);

  // load map index on mount
  useEffect(() => {
    setError(null);
    void loadMaps();
  }, []);

  async function loadMaps() {
    try {
      const index: MapIndexOut = await client.getMaps();
      setMapsIndex(index);
      if (!index.maps_dir_exists) {
        setSelectedMapName(null);
        setRawRecord(null);
        setProvenance(null);
        setEvapTemps([]);
        setCondTemps([]);
        setMatrixKeys([]);
        setMatrixData(null);
        return;
      }
      if (!selectedMapName && index.maps.length > 0 && index.maps[0]) {
        setSelectedMapName(index.maps[0].name);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load maps");
    }
  }

  // load a specific map by name
  async function loadMap2(name: string) {
    setLoadingMap(true);
    setError(null);
    setRawRecord(null);
    setProvenance(null);
    setMatrixMinMax({ minVal: null, maxVal: null });
    setMatrixKeys([]);
    setMatrixData(null);
    try {
      const raw = await client.getMap(name);
      const record = asRecord(raw);
      if (!record) {
        setError("Map JSON has no recognizable provenance");
        return;
      }
      setRawRecord(record);

      const keys: string[] = [];
      for (const key of ["winner", "parsimonious_winner", "margin", "value", "n_compression_stages"]) {
        if (key in record) keys.push(key);
      }
      setMatrixKeys(keys);
      if (keys.length > 0) {
        setSelectedMatrixKey(keys[0]!);
      }

      const evap: number[] = [];
      if (Array.isArray(record["T_evap_C"])) {
        for (const v of record["T_evap_C"]) {
          if (typeof v === "number") evap.push(v);
        }
      }
      const cond: number[] = [];
      if (Array.isArray(record["T_cond_C"])) {
        for (const v of record["T_cond_C"]) {
          if (typeof v === "number") cond.push(v);
        }
      }
      setEvapTemps(evap);
      setCondTemps(cond);

      const matrixData_ = asMatrix(record[selectedMatrixKey!]);
      setMatrixData(matrixData_ ?? null);

      let nums: number[] = [];
      if (matrixData) {
        for (const row of matrixData) {
          for (const cell of row) {
            if (typeof cell === "number") nums.push(cell);
          }
        }
      }
      const minVal = nums.length > 0 ? Math.min(...nums) : null;
      const maxVal = nums.length > 0 ? Math.max(...nums) : null;
      setMatrixMinMax({ minVal, maxVal });

      const prov = record["provenance"] ? asRecord(record["provenance"]) : null;
      setProvenance(prov ?? null);

    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load map");
    } finally {
      setLoadingMap(false);
    }
  }

  // handle matrix key change
  function handleMatrixKeyChange(key: string) {
    setSelectedMatrixKey(key);
    const matrix = asMatrix(rawRecord?.[key]);
    setMatrixData(matrix ?? null);
    let nums: number[] = [];
    if (matrixData) {
      for (const row of matrixData) {
        for (const cell of row) {
          if (typeof cell === "number") nums.push(cell);
        }
      }
    }
    const minVal = nums.length > 0 ? Math.min(...nums) : null;
    const maxVal = nums.length > 0 ? Math.max(...nums) : null;
    setMatrixMinMax({ minVal, maxVal });
  }

  // load map when selection changes
  useEffect(() => {
    if (selectedMapName) {
      void loadMap2(selectedMapName);
    }
  }, [selectedMapName]);

  // build table
  function buildTable(): React.ReactNode | null {
    if (evapTemps.length === 0 || condTemps.length === 0 || matrixData === null) return null;
    return (
      <div style={{ marginTop: "8px", overflowX: "auto" }}>
        <table style={{ borderCollapse: "collapse", width: "auto" }}>
          <thead>
            <tr>
              <th
                colSpan={2}
                style={{
                  textAlign: "left",
                  padding: "4px 8px",
                  border: "1px solid #e5e7eb",
                  background: "#f9fafb",
                }}
              >
                T_evap°C / T_cond°C
              </th>
              {condTemps.map((t) => (
                <th key={t} style={{ padding: "4px 8px", border: "1px solid #e5e7eb", background: "#f9fafb" }}>
                  {t}°C
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {evapTemps.map((evapT, rowIdx) => (
              <tr key={rowIdx}>
                <th
                  style={{
                    padding: "4px 8px",
                    border: "1px solid #e5e7eb",
                    textAlign: "right",
                    background: "#f9fafb",
                    whiteSpace: "nowrap",
                  }}
                >
                  {evapT}°C
                </th>
                {condTemps.map((condT, colIdx) => {
                  const cell = matrixData[rowIdx]?.[colIdx];
                  // Determine cell display, background, and title
                  let display = "–";
                  let title = "";
                  let bg = "white";
                  let color = "#111827";
                  if (cell === null || cell === undefined) {
                    display = "–";
                    title = "";
                  } else if (typeof cell === "number") {
                    display = String(cell);
                    title = `Row: ${evapT}°C, Column: ${condT}°C\nValue: ${cell}`;
                    // Numeric shading
                    if (matrixMinMax.minVal != null && matrixMinMax.maxVal != null) {
                      if (matrixMinMax.minVal === matrixMinMax.maxVal) {
                        bg = cell > 0 ? "#eff6ff" : "#f3f4f6";
                        color = cell > 60 ? "#1d4ed8" : "#111827";
                      } else {
                        const ratio = (cell - matrixMinMax.minVal) / (matrixMinMax.maxVal - matrixMinMax.minVal);
                        const clamped = Math.max(0, Math.min(1, ratio));
                        const r = Math.round(239 + (29 - 239) * clamped);
                        const g = Math.round(246 + (78 - 246) * clamped);
                        const b = Math.round(255 + (28 - 255) * clamped);
                        bg = `rgb(${r},${g},${b})`;
                        const intensity = Math.sqrt(cell * cell);
                        color = intensity > 60 ? "#1d4ed8" : "#111827";
                      }
                    }
                  } else if (typeof cell === "string") {
                    display = cell;
                    title = `Row: ${evapT}°C, Column: ${condT}°C\nValue: ${cell}`;
                    // Winner background colour from hue
                    const hue = winnerHue(cell);
                    const s = 70;
                    const l = 85;
                    bg = `hsl(${hue} ${s}% ${l}%)`;
                    color = "#111827";
                  }
                  return (
                    <td
                      key={`${rowIdx}-${colIdx}`}
                      style={{
                        padding: "4px 8px",
                        border: "1px solid #e5e7eb",
                        background: bg,
                        color: color,
                      }}
                      title={title}
                    >
                      {display}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  const table = buildTable();

  // --- compute render pieces ---

  // map hint
  let hint: React.ReactNode | null = null;
  if (mapsIndex) {
    if (!mapsIndex.maps_dir_exists) {
      hint = (
        <div className="error-block">
          No maps found. Generate them with: <code>cd backend && uv run python ../scripts/build_maps.py</code>
        </div>
      );
    } else if (mapsIndex.maps.length === 0) {
      hint = <p className="muted" aria-live="polite">No maps available</p>;
    }
  }

  // map error
  const err: React.ReactNode | null = error ? <div className="error-block">{error}</div> : null;

  // map selector opts
  const opts: React.ReactNode[] = mapsIndex && mapsIndex.maps_dir_exists
    ? mapsIndex.maps.map((m) => {
        const name = m.name;
        const criterion = m.criterion ?? "";
        const scenario = m.scenario ?? "";
        const constraintSet = m.constraint_set ?? "";
        const parts: string[] = [name];
        if (criterion) parts.push(criterion);
        if (scenario) parts.push(scenario);
        if (constraintSet) parts.push(constraintSet);
        return <option key={name} value={name}>{parts.join(" ")}</option>;
      })
    : [];

  // illustrative banner
  const illustrative: React.ReactNode | null = rawRecord
    ? (rawRecord["provenance"] as Record<string, unknown> | null)?.illustrative === true && (
        <div
          style={{
            margin: "-12px -12px 12px",
            background: "#fbbf24",
            color: "#b45309",
            padding: "12px 12px",
            borderRadius: "8px 8px 0 0",
            fontSize: "12px",
            textTransform: "uppercase",
          }}
        >
          Illustrative inputs — not literature values
        </div>
      ) : null;

  // matrix key selector
  const matrixSelector: React.ReactNode | null = matrixKeys.length > 0 ? (
    <div className="row">
      <label htmlFor="matrix-selector">Matrix</label>
      <div
        style={{
          display: "flex",
          gap: "8px",
          alignItems: "center",
          flexWrap: "wrap",
        }}
      >
        {matrixKeys.map((key) => {
          const km: string = String(key);
          return (
            <label
              key={km}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "4px",
                border: "1px solid #d1d5db",
                borderRadius: "6px",
                padding: "6px 12px",
                cursor: "pointer",
                userSelect: "none",
              }}
            >
              <input
                type="radio"
                name="matrix-key"
                value={km}
                checked={selectedMatrixKey === km}
                onChange={() => handleMatrixKeyChange(km)}
                style={{ display: "none" }}
              />{km}
            </label>
          );
        })}
      </div>
    </div>
  ) : null;

  // return JSX
  const element: React.JSX.Element = (
    <section className="panel">
      <h2>Selection Maps</h2>

      {hint}
      {err}

      {mapsIndex && mapsIndex.maps_dir_exists && mapsIndex.maps.length > 0 && (
        <div className="row">
          <label htmlFor="map-selector">Map</label>
          <select
            id="map-selector"
            value={selectedMapName ?? ""}
            onChange={(e) => {
              const target = e.target as HTMLSelectElement;
              if (target.value !== undefined) {
                setSelectedMapName(target.value);
              }
            }}
          >
            {opts}
          </select>
        </div>
      )}

      {selectedMapName != null ? (
        <>
          {illustrative}

          {matrixSelector}

          {table}

          {provenance !== null && provenanceItems(provenance)}
        </>
      ) : null}

      {loadingMap ? (
        <p className="muted" aria-live="polite">Loading map…</p>
      ) : null}
    </section>
  );

  // load map when selection changes
  useEffect(() => {
    if (selectedMapName) {
      void loadMap2(selectedMapName);
    }
  }, [selectedMapName]);

  return element;
}
