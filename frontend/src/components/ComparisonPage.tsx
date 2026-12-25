/**
 * Page Comparative en thème sombre OpenFLUME (fond #000000, cartes LAYER_01).
 * Compare jusqu'à 8 cycles R718 dans les mêmes conditions ; les COP de bases
 * différentes ne sont jamais classés ensemble. Toutes les conversions passent
 * par src/units.ts (règle 15) et aucune valeur n'apparaît si status !== "ok".
 */

import { useEffect, useState } from "react";

import { ApiError, NetworkError } from "../api/client";
import type { CompareRequest, CompareResponse, CycleClient, Preset, TopologySpec } from "../api/client";
import { CATEGORICAL_SERIES } from "../state/tokens";
import { celsiusToKelvin, formatSig, kelvinToCelsius, kilowattsToWatts, wattsToKilowatts, wueLitersPerKwh } from "../units";
import {
  MAX_SELECTED,
  PRESET_ID,
  PRESET_SCENARIO,
  basisOf,
  buildCompareParams,
  copOf,
  type BarDatum,
  type CompareConditions,
} from "./compareHelpers";

function describeError(error: unknown): string {
  if (error instanceof ApiError) return `API error ${error.status} (${error.code}): ${error.message}`;
  if (error instanceof NetworkError) return `Network error: ${error.message}`;
  return error instanceof Error ? error.message : String(error);
}

export interface ComparisonPageProps {
  client: CycleClient;
}

export function ComparisonPage({ client }: ComparisonPageProps): React.JSX.Element {
  const [topologies, setTopologies] = useState<TopologySpec[]>([]);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [selected, setSelected] = useState<string[]>(["c1_return_pump_tespy", "ejector_expansion"]);
  const [conditions, setConditions] = useState<CompareConditions>({ T_evap_C: 5, T_cond_C: 45, Q_evap_kW: 1 });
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

  const toggle = (id: string): void => {
    setSelected((curr) =>
      curr.includes(id) ? curr.filter((x) => x !== id) : curr.length >= MAX_SELECTED ? curr : [...curr, id],
    );
  };

  async function runCompare(): Promise<void> {
    if (computing || selected.length === 0) return;
    const preset = presets.find((c) => c.id === PRESET_ID) ?? presets[0];
    const items = selected.flatMap((id) => {
      const spec = topologies.find((t) => t.id === id);
      return spec === undefined ? [] : [{ topology_id: spec.id, params: buildCompareParams(spec, preset, conditions) }];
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
    groups.set(basis, [...(groups.get(basis) ?? []), { label: item.label, cop }]);
  }

  return (
    <div className="of-page-scroll">
      <div className="of-results-page">
        <h1 className="of-page-title">Compare R718 Cycles</h1>

        <section className="of-card">
          <div className="of-card-head">
            <h2>Select topologies ({selected.length}/{MAX_SELECTED})</h2>
          </div>
          {metaLoading ? (
            <p className="of-muted">Loading topologies…</p>
          ) : metaError !== null ? (
            <div className="of-notice tone-error">{metaError}</div>
          ) : (
            <div className="of-compare-grid">
              {topologies.map((t) => {
                const checked = selected.includes(t.id);
                const disabled = !checked && selected.length >= MAX_SELECTED;
                return (
                  <label key={t.id} className={disabled ? "of-check-row disabled" : "of-check-row"}>
                    <input type="checkbox" checked={checked} disabled={disabled} onChange={() => toggle(t.id)} />
                    <span>{t.id}</span>
                    <span className="of-muted">{t.family}</span>
                  </label>
                );
              })}
            </div>
          )}
        </section>

        <section className="of-card">
          <div className="of-card-head"><h2>Shared conditions</h2></div>
          <div className="of-compare-conds">
            <div className="of-prop-row">
              <label className="of-prop-label" htmlFor="cmp-tevap">T_evap</label>
              <div className="of-field of-field-xs">
                <input id="cmp-tevap" type="number" step={0.5} value={conditions.T_evap_C} onChange={(e) => setConditions((c) => ({ ...c, T_evap_C: Number(e.target.value) }))} />
                <span className="of-field-unit">°C</span>
              </div>
            </div>
            <div className="of-prop-row">
              <label className="of-prop-label" htmlFor="cmp-tcond">T_cond</label>
              <div className="of-field of-field-xs">
                <input id="cmp-tcond" type="number" step={0.5} value={conditions.T_cond_C} onChange={(e) => setConditions((c) => ({ ...c, T_cond_C: Number(e.target.value) }))} />
                <span className="of-field-unit">°C</span>
              </div>
            </div>
            <div className="of-prop-row">
              <label className="of-prop-label" htmlFor="cmp-qevap">Q_evap</label>
              <div className="of-field of-field-xs">
                <input id="cmp-qevap" type="number" step={0.1} value={conditions.Q_evap_kW} onChange={(e) => setConditions((c) => ({ ...c, Q_evap_kW: Number(e.target.value) }))} />
                <span className="of-field-unit">kW</span>
              </div>
            </div>
            <div className="of-prop-row">
              <label className="of-prop-label" htmlFor="cmp-rej">Heat rejection</label>
              <div className="of-field of-field-xs of-field-select">
                <select id="cmp-rej" value={rejectionMode} onChange={(e) => setRejectionMode(e.target.value as "dry" | "wet")}>
                  <option value="wet">Wet cooler (WUE &gt; 0)</option>
                  <option value="dry">Dry cooler (WUE = 0)</option>
                </select>
              </div>
            </div>
            <button type="button" className="of-btn-primary" disabled={metaLoading || computing || selected.length === 0} onClick={() => void runCompare()}>
              {computing ? "Comparing…" : "Compare selected"}
            </button>
          </div>
        </section>

        {(response !== null || compareError !== null) ? (
          <section className="of-card">
            <div className="of-card-head"><h2>Comparison results</h2></div>
            {compareError !== null ? <div className="of-notice tone-error">{compareError}</div> : null}
            {response !== null ? (
              <>
                <div className="of-table-wrap">
                  <table className="of-table">
                    <thead>
                      <tr>
                        <th>Topology</th><th>Basis</th><th>Status</th><th>COP</th>
                        <th>W_el [kW]</th><th>PUE</th><th>WUE [L/kWh]</th><th>Exergy eff.</th>
                      </tr>
                    </thead>
                    <tbody>
                      {response.items.map((item) => {
                        const vals = item.criteria?.values;
                        const elecKw = item.result.electric_power_W != null ? wattsToKilowatts(item.result.electric_power_W) : null;
                        return (
                          <tr key={item.topology_id}>
                            <td>{item.label}</td>
                            <td><span className="of-mini-tag">{basisOf(item)}</span></td>
                            <td>{item.result.status}</td>
                            {item.result.status === "ok" ? (
                              <>
                                <td className="num">{formatSig(copOf(item), 3)}</td>
                                <td className="num">{formatSig(elecKw, 3)}</td>
                                <td className="num">{formatSig(elecKw !== null && conditions.Q_evap_kW > 0 ? 1 + elecKw / conditions.Q_evap_kW : null, 3)}</td>
                                <td className="num">{rejectionMode === "dry" ? "0.000" : formatSig(item.result.flows?.Q_cond_W != null && conditions.Q_evap_kW > 0 ? wueLitersPerKwh(item.result.flows.Q_cond_W, conditions.Q_evap_kW) : null, 3)}</td>
                                <td className="num">{formatSig(vals?.["exergy_efficiency"], 3)}</td>
                              </>
                            ) : (
                              <td colSpan={5} className="tone-err">{item.result.reason ?? "no reason given"}</td>
                            )}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="of-cop-bars">
                  {[...groups.entries()].map(([basis, bars], gIdx) => {
                    const max = Math.max(...bars.map((b) => b.cop), 1e-9);
                    const barColor = CATEGORICAL_SERIES[gIdx % CATEGORICAL_SERIES.length] ?? "#33b1ff";
                    return (
                      <div key={basis} className="of-bar-group">
                        <div className="of-bar-basis">Basis: {basis}</div>
                        {bars.map((b) => (
                          <div key={b.label} className="of-bar-row">
                            <span className="of-bar-label">{b.label}</span>
                            <div className="of-bar-track">
                              <div className="of-bar-fill" style={{ width: `${(b.cop / max) * 100}%`, background: barColor }} />
                            </div>
                            <span className="of-bar-val">{b.cop.toFixed(3)}</span>
                          </div>
                        ))}
                      </div>
                    );
                  })}
                </div>
                {response.criteria_provenance != null ? (
                  <p className="of-muted">
                    T0 = {kelvinToCelsius(response.criteria_provenance.T0_K).toFixed(2)} °C · preset = {response.criteria_provenance.preset_id ?? "n/a"}
                  </p>
                ) : null}
              </>
            ) : null}
          </section>
        ) : null}
      </div>
    </div>
  );
}
