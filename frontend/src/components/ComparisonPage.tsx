/**
 * Page Comparative en thème sombre OpenFLUME (fond #000000, cartes LAYER_01).
 * Compare jusqu'à 8 cycles R718 dans les mêmes conditions ; les COP de bases
 * différentes ne sont jamais classés ensemble. Toutes les conversions passent
 * par src/units.ts (règle 15) et aucune valeur n'apparaît si status !== "ok".
 */

import { useEffect, useState } from "react";

import { ApiError, NetworkError } from "../api/client";
import type { CompareRequest, CompareResponse, CycleClient, Preset, TopologySpec } from "../api/client";
import { celsiusToKelvin, formatSig, kelvinToCelsius, kilowattsToWatts } from "../units";
import {
  MAX_SELECTED,
  PRESET_ID,
  PRESET_SCENARIO,
  basisOf,
  buildCompareParams,
  compareRowValues,
  type CompareConditions,
  type CompareRowValues,
} from "./compareHelpers";
import { CompareChart, type CompareChartGroup } from "./CompareChart";
import { download } from "./StudioDiagram";

function describeError(error: unknown): string {
  if (error instanceof ApiError) return `API error ${error.status} (${error.code}): ${error.message}`;
  if (error instanceof NetworkError) return `Network error: ${error.message}`;
  return error instanceof Error ? error.message : String(error);
}

type CompareQuantityKey = keyof CompareRowValues;

const QUANTITY_DEFS: { key: CompareQuantityKey; header: string; chartTitle: string }[] = [
  { key: "cop", header: "COP", chartTitle: "COP" },
  { key: "welKw", header: "W_el [kW]", chartTitle: "Electric power W_el [kW]" },
  { key: "pue", header: "PUE", chartTitle: "PUE" },
  { key: "wue", header: "WUE [L/kWh]", chartTitle: "Water usage effectiveness [L/kWh]" },
  { key: "exergy", header: "Exergy eff.", chartTitle: "Exergy efficiency" },
];

function csvCell(value: string | number | null): string {
  const text = value === null ? "" : String(value);
  return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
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
  const [chartQuantity, setChartQuantity] = useState<CompareQuantityKey>("cop");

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

  // Lignes du tableau (une par configuration) : valeurs partagées par
  // la table, le graphique et le CSV via compareRowValues.
  const rows = (response?.items ?? []).map((item) => ({
    item,
    basis: basisOf(item),
    values: compareRowValues(item, conditions.Q_evap_kW, rejectionMode),
  }));
  const chartGroups: CompareChartGroup[] = [];
  for (const row of rows) {
    if (row.item.result.status !== "ok") continue;
    const value = row.values[chartQuantity];
    if (value === null || !Number.isFinite(value)) continue;
    let group = chartGroups.find((g) => g.basis === row.basis);
    if (group === undefined) {
      group = { basis: row.basis, bars: [] };
      chartGroups.push(group);
    }
    group.bars.push({ label: row.item.label, value, formatted: formatSig(value, 3) });
  }
  const excludedCount = rows.filter((r) => r.item.result.status !== "ok").length;

  const exportCsv = (): void => {
    const lines = ["configuration,basis,status,cop,wel_kw,pue,wue_l_per_kwh,exergy_efficiency,reason"];
    for (const row of rows) {
      const ok = row.item.result.status === "ok";
      const v = row.values;
      lines.push(
        [
          row.item.label,
          row.basis,
          row.item.result.status,
          ok ? v.cop : null,
          ok ? v.welKw : null,
          ok ? v.pue : null,
          ok ? v.wue : null,
          ok ? v.exergy : null,
          ok ? "" : (row.item.result.reason ?? ""),
        ]
          .map(csvCell)
          .join(","),
      );
    }
    download("comparison.csv", new Blob([lines.join("\n")], { type: "text/csv" }));
  };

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
          <section className="of-card of-glass-panel of-compare-results">
            <div className="of-card-head of-compare-head">
              <h2>Comparison results</h2>
              {response !== null ? (
                <button type="button" className="of-btn-secondary" onClick={exportCsv}>
                  CSV
                </button>
              ) : null}
            </div>
            {compareError !== null ? <div className="of-notice tone-error">{compareError}</div> : null}
            {response !== null ? (
              <>
                <div className="of-table-wrap">
                  <table className="of-table">
                    <thead>
                      <tr>
                        <th>Topology</th>
                        <th>Basis</th>
                        <th>Status</th>
                        {QUANTITY_DEFS.map((q) => (
                          <th key={q.key} className="num">
                            <button
                              type="button"
                              className={chartQuantity === q.key ? "of-col-btn is-active" : "of-col-btn"}
                              aria-pressed={chartQuantity === q.key}
                              title={`Chart: ${q.chartTitle}`}
                              onClick={() => setChartQuantity(q.key)}
                            >
                              {q.header}
                            </button>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((row) => {
                        const ok = row.item.result.status === "ok";
                        return (
                          <tr key={row.item.topology_id}>
                            <td>
                              <div>{row.item.label}</div>
                              {!ok && row.item.result.reason ? (
                                <div className="of-muted of-cell-reason">{row.item.result.reason}</div>
                              ) : null}
                            </td>
                            <td>
                              <span className="of-mini-tag">{row.basis}</span>
                            </td>
                            <td>
                              <span className={ok ? "of-pill tone-ok" : "of-pill tone-error"}>
                                {row.item.result.status}
                              </span>
                            </td>
                            {ok
                              ? QUANTITY_DEFS.map((q) => (
                                  <td key={q.key} className="num">
                                    {formatSig(row.values[q.key], 3)}
                                  </td>
                                ))
                              : QUANTITY_DEFS.map((q) => (
                                  <td key={q.key} className="num of-cell-empty">
                                    —
                                  </td>
                                ))}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <CompareChart
                  title={QUANTITY_DEFS.find((q) => q.key === chartQuantity)!.chartTitle}
                  groups={chartGroups}
                  excludedCount={excludedCount}
                />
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
