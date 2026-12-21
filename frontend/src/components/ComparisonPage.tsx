/**
 * Comparison page: compares several R718 topologies under shared conditions.
 * Loads topologies and presets through the injected client, lets the user pick
 * at most 8 topologies and shared conditions (°C, kW), then POSTs /compare.
 * Results: table, COP bars grouped by cop_basis, criteria provenance and
 * per-item warnings. COPs of different bases are never ranked against each
 * other: bars are normalised within their own basis group only.
 * All unit conversions go through src/units.ts (AGENTS.md Rule 13).
 */

import { useEffect, useState } from "react";

import { ApiError, NetworkError } from "../api/client";
import type { CompareRequest, CompareResponse, CycleClient, Preset, TopologySpec } from "../api/client";
import { celsiusToKelvin, kelvinToCelsius, kilowattsToWatts } from "../units";

const MAX_SELECTED = 8;
const PRESET_ID = "illustrative_v1";
const PRESET_SCENARIO = "boiler";

/** UI starting values in SI units (illustrative, not literature values). */
const START_VALUES: Record<string, number> = {
  n_stages: 2, T_gen_K: 393.15, T_int_out_K: 313.15,
  T_sink_K: 308.15, P_mid_Pa: 3000, P_int_Pa: 3000,
  P_cold_loop_Pa: 200000, P_hot_loop_Pa: 101325,
  eta_pump_cold: 0.7, eta_pump_hot: 0.7,
};

const CATEGORIES: { key: string; label: string; match: (t: TopologySpec) => boolean }[] = [
  {
    key: "open_serenade",
    label: "Cycle ouvert — Contact direct (SERENADE)",
    match: (t) => t.id.startsWith("open_"),
  },
  {
    key: "closed_electric",
    label: "Cycle fermé — Compression électrique",
    match: (t) => t.family === "electric" && !t.id.startsWith("open_"),
  },
  {
    key: "thermal_hybrid",
    label: "Thermique & Hybride",
    match: (t) => t.family === "thermal" || t.family === "hybrid",
  },
];

/** One colour per cop_basis group; unknown bases fall back to grey. */
const BASIS_COLORS: Record<string, string> = { electric: "#4f46e5", thermal: "#b45309", hybrid: "#047857" };

type Conditions = { T_evap_C: number; T_cond_C: number; Q_evap_kW: number };

const CONDITION_ROWS: { key: keyof Conditions; label: string; unit: string; step: number }[] = [
  { key: "T_evap_C", label: "Evaporating temperature", unit: "°C", step: 0.5 },
  { key: "T_cond_C", label: "Condensing temperature", unit: "°C", step: 0.5 },
  { key: "Q_evap_kW", label: "Cooling duty", unit: "kW", step: 0.1 },
];

interface BarDatum { label: string; cop: number }

type CompareItem = CompareResponse["items"][number];

const CELL: React.CSSProperties = { padding: "4px 6px", borderBottom: "1px solid #e5e7eb", textAlign: "left" };
const HEAD: React.CSSProperties = { ...CELL, borderBottom: "2px solid #d1d5db" };
const BAR_ROW: React.CSSProperties = { display: "flex", alignItems: "center", gap: 8, fontSize: 12, marginBottom: 3 };
const BAR_TRACK: React.CSSProperties = { flex: 1, height: 10, borderRadius: 3, background: "#e5e7eb" };
const BAR_VALUE: React.CSSProperties = { width: 52, textAlign: "right", fontVariantNumeric: "tabular-nums" };

function describeError(error: unknown): string {
  if (error instanceof ApiError) return `API error ${error.status} (${error.code}): ${error.message}`;
  if (error instanceof NetworkError) return `Network error: ${error.message}`;
  return error instanceof Error ? error.message : String(error);
}

/** Declared parameters only: preset efficiency first, then the UI start value. */
function buildParams(
  spec: TopologySpec,
  preset: Preset | undefined,
  conditions: Conditions,
): Record<string, number> {
  const params: Record<string, number> = {};
  const dynamicStarts: Record<string, number> = {
    T_cold_return_K: celsiusToKelvin(conditions.T_evap_C) + 5.0,
    T_hot_return_K: celsiusToKelvin(conditions.T_cond_C) - 8.0,
  };
  for (const parameter of spec.parameters) {
    const efficiency = preset?.efficiencies[parameter.name];
    const start = dynamicStarts[parameter.name] ?? START_VALUES[parameter.name];
    if (efficiency !== undefined) params[parameter.name] = efficiency.value;
    else if (start !== undefined) params[parameter.name] = start;
  }
  return params;
}

function basisOf(item: CompareItem): string { return item.criteria?.cop_basis ?? item.result.cop_basis; }

// criteria.values has no COP entry in this backend: fall back to the cycle COP.
function copOf(item: CompareItem): number | null { return item.criteria?.values["COP"] ?? item.result.COP ?? null; }

const formatMetric = (value: number | null | undefined): string =>
  value === null || value === undefined ? "n/a" : value.toFixed(3);

const basisColor = (basis: string): string => BASIS_COLORS[basis] ?? "#6b7280";

/** COP bars, one group per cop_basis, each normalised against its own group max. */
function CopBars({ groups }: { groups: Map<string, BarDatum[]> }): React.JSX.Element {
  return (
    <div style={{ marginTop: 12 }}>
      <p className="muted" style={{ margin: "0 0 6px" }}>COP compared only within the same basis</p>
      {[...groups.entries()].map(([basis, bars]) => {
        const max = Math.max(...bars.map((bar) => bar.cop));
        return (
          <div key={basis} style={{ marginBottom: 10 }}>
            <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>{basis}</div>
            {bars.map((bar) => (
              <div key={bar.label} style={BAR_ROW}>
                <span style={{ width: 170, flexShrink: 0 }}>{bar.label}</span>
                <div style={BAR_TRACK}>
                  <div style={{ height: "100%", borderRadius: 3, background: basisColor(basis), width: `${max > 0 ? (bar.cop / max) * 100 : 0}%` }} />
                </div>
                <span style={BAR_VALUE}>{bar.cop.toFixed(3)}</span>
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}

export interface ComparisonPageProps {
  client: CycleClient;
}

export function ComparisonPage(props: ComparisonPageProps): React.JSX.Element {
  const { client } = props;
  const [topologies, setTopologies] = useState<TopologySpec[]>([]);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [selected, setSelected] = useState<string[]>(["simple_stage"]);
  const [conditions, setConditions] = useState<Conditions>({ T_evap_C: 5, T_cond_C: 45, Q_evap_kW: 1 });
  const [metaLoading, setMetaLoading] = useState(true);
  const [computing, setComputing] = useState(false);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [rejectionMode, setRejectionMode] = useState<"dry" | "wet">("wet");
  const [response, setResponse] = useState<CompareResponse | null>(null);

  useEffect(() => {
    let active = true;
    setMetaLoading(true);
    setMetaError(null);
    Promise.all([client.getTopologies(), client.getPresetList()])
      .then(([topologyList, presetList]) => {
        if (!active) return;
        setTopologies(topologyList.topologies);
        setPresets(presetList.presets);
      })
      .catch((error: unknown) => { if (active) setMetaError(describeError(error)); })
      .finally(() => { if (active) setMetaLoading(false); });
    return () => { active = false; };
  }, [client]);

  function toggleTopology(id: string): void {
    setSelected((current) => {
      if (current.includes(id)) return current.filter((item) => item !== id);
      if (current.length >= MAX_SELECTED) return current;
      return [...current, id];
    });
  }

  function updateCondition(key: keyof Conditions, value: number): void {
    if (Number.isNaN(value)) return;
    setConditions((current) => ({ ...current, [key]: value }));
  }

  async function runCompare(): Promise<void> {
    if (computing || selected.length === 0) return;
    const preset = presets.find((candidate) => candidate.id === PRESET_ID) ?? presets[0];
    const items = selected.flatMap((id) => {
      const spec = topologies.find((topology) => topology.id === id);
      return spec === undefined ? [] : [{ topology_id: spec.id, params: buildParams(spec, preset, conditions) }];
    });
    if (items.length === 0) { setCompareError("No known topology selected."); return; }
    const request: CompareRequest = {
      items,
      conditions: {
        T_evap_K: celsiusToKelvin(conditions.T_evap_C),
        T_cond_K: celsiusToKelvin(conditions.T_cond_C),
        Q_evap_W: kilowattsToWatts(conditions.Q_evap_kW),
        T_source_K: null,
      },
      preset: { preset_id: PRESET_ID, scenario: PRESET_SCENARIO },
    };
    setComputing(true);
    setCompareError(null);
    try {
      setResponse(await client.compare(request));
    } catch (error) {
      setResponse(null);
      setCompareError(describeError(error));
    } finally {
      setComputing(false);
    }
  }

  const groups = new Map<string, BarDatum[]>();
  for (const item of response?.items ?? []) {
    if (item.result.status !== "ok") continue;
    const cop = copOf(item);
    if (cop === null) continue;
    const basis = basisOf(item);
    const bucket = groups.get(basis) ?? [];
    bucket.push({ label: item.label, cop });
    groups.set(basis, bucket);
  }

  return (
    <div style={{ display: "grid", gap: 12 }}>
      <section className="panel">
        <h2>Topologies</h2>
        {metaLoading ? (
          <p className="muted" aria-live="polite">Loading topologies and presets…</p>
        ) : metaError !== null ? (
          <div className="error-block">{metaError}</div>
        ) : (
          <>
            <div style={{ display: "grid", gap: 10 }}>
              {CATEGORIES.map((category) => {
                const items = topologies.filter(category.match);
                if (items.length === 0) return null;
                return (
                  <div key={category.key} style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: "var(--text-secondary)", marginBottom: 2 }}>
                      {category.label}
                    </div>
                    {items.map((topology) => {
                      const checked = selected.includes(topology.id);
                      const disabled = !checked && selected.length >= MAX_SELECTED;
                      return (
                        <label key={topology.id} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13, opacity: disabled ? 0.5 : 1, paddingLeft: 8 }}>
                          <input type="checkbox" checked={checked} disabled={disabled} onChange={() => toggleTopology(topology.id)} />
                          <span>{topology.label}</span> <span className="muted" style={{ margin: 0 }}>{topology.family}</span>
                        </label>
                      );
                    })}
                  </div>
                );
              })}
            </div>
            {selected.length >= MAX_SELECTED && <p className="muted">At most 8 topologies can be compared.</p>}
          </>
        )}
      </section>

      <section className="panel">
        <h2>Conditions</h2>
        {CONDITION_ROWS.map((row) => (
          <div className="row" key={row.key}>
            <label htmlFor={`cmp-${row.key}`}>{row.label}</label>
            <input id={`cmp-${row.key}`} type="number" step={row.step} value={conditions[row.key]} onChange={(event) => updateCondition(row.key, Number(event.target.value))} />
            <span className="muted">{row.unit}</span>
          </div>
        ))}
        <div className="row">
          <label htmlFor="cmp-rejection">Heat rejection (WUE)</label>
          <select id="cmp-rejection" value={rejectionMode} onChange={(e) => setRejectionMode(e.target.value as "dry" | "wet")}>
            <option value="wet">Tour humide / adiabatique (WUE &gt; 0)</option>
            <option value="dry">Dry cooler sec (WUE = 0)</option>
          </select>
          <span className="muted" />
        </div>
        <button type="button" disabled={metaLoading || computing || selected.length === 0} onClick={() => void runCompare()}>
          Compare
        </button>
        {computing && <p className="muted" aria-live="polite">Computing…</p>}
      </section>

      {(response !== null || compareError !== null) && (
        <section className="panel">
          <h2>Results</h2>
          {compareError !== null && <div className="error-block">{compareError}</div>}
          {response !== null && (
            <>
              <table style={{ borderCollapse: "collapse", width: "100%", fontSize: 13 }}>
                <thead>
                  <tr>
                    <th style={HEAD}>Topology</th><th style={HEAD}>Basis</th><th style={HEAD}>Status</th>
                    <th style={HEAD}>COP</th><th style={HEAD}>Elec (kW)</th><th style={HEAD}>PUE</th><th style={HEAD}>WUE (L/kWh)</th><th style={HEAD}>Exergy eff.</th><th style={HEAD}>Primary COP</th>
                  </tr>
                </thead>
                <tbody>
                  {response.items.map((item) => {
                    const values = item.criteria?.values;
                    return (
                      <tr key={item.topology_id}>
                        <td style={CELL}>{item.label}</td>
                        <td style={CELL}><span className="badge-basis">{basisOf(item)}</span></td>
                        <td style={CELL}>{item.result.status}</td>
                        {item.result.status === "ok" ? (
                          <>
                            <td style={CELL}>{formatMetric(values?.["COP"] ?? item.result.COP)}</td>
                            <td style={CELL}>{formatMetric(item.result.electric_power_W !== null && item.result.electric_power_W !== undefined ? item.result.electric_power_W / 1000 : null)}</td>
                            <td style={CELL}>{formatMetric(item.result.electric_power_W !== null && item.result.electric_power_W !== undefined && conditions.Q_evap_kW > 0 ? 1 + (item.result.electric_power_W / 1000) / conditions.Q_evap_kW : null)}</td>
                            <td style={CELL}>{rejectionMode === "dry" ? "0.000" : formatMetric(item.result.flows?.Q_cond_W !== null && item.result.flows?.Q_cond_W !== undefined && conditions.Q_evap_kW > 0 ? ((item.result.flows.Q_cond_W / 2.4e6) * 3600) / conditions.Q_evap_kW : null)}</td>
                            <td style={CELL}>{formatMetric(values?.["exergy_efficiency"])}</td>
                            <td style={CELL}>{formatMetric(values?.["primary_cop"])}</td>
                          </>
                        ) : (
                          <td style={CELL} colSpan={6}>{item.result.reason ?? "no reason given"}</td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {groups.size > 0 && <CopBars groups={groups} />}
              {response.criteria_provenance != null && (
                <p className="muted" style={{ marginTop: 10 }}>
                  T0 = {kelvinToCelsius(response.criteria_provenance.T0_K).toFixed(2)} °C · preset = {response.criteria_provenance.preset_id ?? "n/a"} · scenario = {response.criteria_provenance.scenario ?? "n/a"}
                  {response.criteria_provenance.illustrative === true && <span className="badge-illustrative">illustrative</span>}
                </p>
              )}
              {response.items.map((item) => {
                const warnings = [...item.result.warnings, ...(item.criteria?.warnings ?? [])];
                if (warnings.length === 0) return null;
                return (
                  <ul key={item.topology_id} className="warnings">
                    {warnings.map((warning, index) => <li key={index}>{item.label}: {warning}</li>)}
                  </ul>
                );
              })}
            </>
          )}
        </section>
      )}
    </div>
  );
}
