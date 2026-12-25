/**
 * Onglet Results OpenFLUME (fond noir #000000) : synthèse KPI, diagrammes
 * p-h et T-s côte à côte, table des points d'état 1..N, bilans de flux et
 * diagnostics détaillés (y compris éjecteur). Règle 14 stricte : aucune
 * valeur numérique affichée lorsque status !== "ok".
 */

import { useState } from "react";

import type { SaturationOut, TopologySpec } from "../../api/client";
import { activeEjectorLabel, shortEjectorBadge } from "../../state/cyclesCatalog";
import { useAppStore } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import {
  fmtDensity,
  fmtDimensionless,
  fmtEnthalpyKjPerKg,
  fmtEntropyKjPerKgK,
  fmtMassFlowKgPerS,
  fmtPowerKW,
  fmtPressureKPa,
  fmtTempC,
  formatSig,
} from "../../units";
import { phaseLabel } from "../diagramSegments";
import { PhDiagram } from "../PhDiagram";
import { TsDiagram } from "../TsDiagram";
import { Icon } from "./Icons";

export interface ResultsTabViewProps {
  spec: TopologySpec | null;
  saturation: SaturationOut | null;
}

export function ResultsTabView({ spec, saturation }: ResultsTabViewProps): React.JSX.Element {
  const result = useAppStore((s) => s.result);
  const phase = useAppStore((s) => s.phase);
  const error = useAppStore((s) => s.error);
  const params = useAppStore((s) => s.params);
  const runCount = useAppStore((s) => s.runCount);
  const selectedStateRole = useWorkspaceStore((s) => s.selectedStateRole);
  const selectStateRole = useWorkspaceStore((s) => s.selectStateRole);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);
  const [expandedPlot, setExpandedPlot] = useState<"ph" | "ts" | null>(null);

  const ejBadge = shortEjectorBadge(activeEjectorLabel(spec, params, result));

  if (phase === "loading") {
    return (
      <div className="of-page-scroll">
        <div className="of-floating-card">
          <strong>Computing R718 cycle…</strong>
          <p className="of-muted">Solving thermodynamic equilibrium via backend API.</p>
        </div>
      </div>
    );
  }

  if (phase === "error" || error !== null || result === null) {
    return (
      <div className="of-page-scroll">
        <div className={error !== null ? "of-notice tone-error" : "of-floating-card"}>
          {error !== null ? (
            <>
              <strong>{error.kind === "network" ? "Backend unreachable" : `Error (${error.code ?? "rejected"})`}</strong>
              <p>{error.message}</p>
              <p className="of-muted">Start the API server on port 8000 and press Run.</p>
            </>
          ) : (
            <>
              <strong>No simulation results yet</strong>
              <p className="of-muted">Press Run in the toolbar (Ctrl+Enter) to compute the selected cycle.</p>
            </>
          )}
        </div>
      </div>
    );
  }

  const r = result.result;

  // Règle 14 : aucune sortie numérique si status !== "ok".
  if (r.status !== "ok") {
    return (
      <div className="of-page-scroll">
        <div className="of-setup-sheet">
          <h1 className="of-page-title">Results · {spec?.id ?? r.topology_id}</h1>
          <div className="of-notice tone-error">
            <strong>Solver status: {r.status}</strong>
            <p>{r.reason ?? "No valid thermodynamic solution for these operating conditions."}</p>
          </div>
          <div className="of-form-actions">
            <button type="button" className="of-btn-secondary" onClick={() => setActiveTab("setup")}>
              Adjust Setup parameters
            </button>
            <button type="button" className="of-btn-primary" onClick={() => setActiveTab("model")}>
              Return to Model
            </button>
          </div>
        </div>
      </div>
    );
  }

  const diagEntries = Object.entries(r.diagnostics);
  const flowEntries = Object.entries(r.flows ?? {}).filter(([, v]) => typeof v === "number" && Number.isFinite(v));
  const warnings = [...r.warnings, ...(result.criteria?.warnings ?? [])];

  return (
    <div className="of-page-scroll">
      <div className="of-results-page">
        <div className="of-results-page-head">
          <div>
            <h1 className="of-page-title">
              {spec?.label ?? r.topology_id}
              {runCount > 0 ? <span className="of-run-num">Run {runCount}</span> : null}
            </h1>
            <p className="of-muted">
              basis: {r.cop_basis} · status: ok · {r.state_points.length} state points · {result.graph.nodes.length} nodes
            </p>
          </div>
          {ejBadge !== null ? <span className="of-pill tone-accent"><Icon name="ejector" size={13} />{ejBadge}</span> : null}
        </div>

        {/* KPI strip */}
        <div className="of-kpi-strip">
          <div className="of-kpi-card primary">
            <span className="of-kpi-label">COP ({r.cop_basis})</span>
            <strong className="of-kpi-val">{r.COP == null ? "–" : r.COP.toFixed(3)}</strong>
          </div>
          <div className="of-kpi-card">
            <span className="of-kpi-label">Electric power</span>
            <strong className="of-kpi-val">{fmtPowerKW(r.electric_power_W)}</strong>
          </div>
          {r.thermal_input_W !== null && r.thermal_input_W !== undefined && r.thermal_input_W > 0 ? (
            <div className="of-kpi-card">
              <span className="of-kpi-label">Thermal input</span>
              <strong className="of-kpi-val">{fmtPowerKW(r.thermal_input_W)}</strong>
            </div>
          ) : null}
          <div className="of-kpi-card">
            <span className="of-kpi-label">Condenser duty</span>
            <strong className="of-kpi-val">{fmtPowerKW(r.flows?.Q_cond_W)}</strong>
          </div>
          <div className="of-kpi-card">
            <span className="of-kpi-label">Discharge T</span>
            <strong className="of-kpi-val">{fmtTempC(r.discharge_temperature_K)}</strong>
          </div>
          {typeof r.diagnostics["w_entrainment_ratio"] === "number" ? (
            <div className="of-kpi-card">
              <span className="of-kpi-label">Entrainment w</span>
              <strong className="of-kpi-val">{fmtDimensionless(r.diagnostics["w_entrainment_ratio"], 4)}</strong>
            </div>
          ) : null}
          {result.criteria?.values["exergy_efficiency"] !== undefined ? (
            <div className="of-kpi-card">
              <span className="of-kpi-label">Exergy eff.</span>
              <strong className="of-kpi-val">{formatSig(result.criteria.values["exergy_efficiency"], 3)}</strong>
            </div>
          ) : null}
        </div>

        {warnings.length > 0 ? (
          <div className="of-notice tone-warn">
            <strong>Warnings ({warnings.length})</strong>
            <ul className="of-warn-list">
              {warnings.map((w, i) => <li key={i}>{w}</li>)}
            </ul>
          </div>
        ) : null}

        {/* Side-by-side thermodynamic plots */}
        <div className="of-plots-grid">
          <PhDiagram response={result} saturation={saturation} highlightRole={selectedStateRole} onExpand={() => setExpandedPlot("ph")} />
          <TsDiagram response={result} saturation={saturation} highlightRole={selectedStateRole} onExpand={() => setExpandedPlot("ts")} />
        </div>

        {/* State points table */}
        <section className="of-card">
          <div className="of-card-head">
            <h2>State points ({r.state_points.length})</h2>
            <span className="of-muted">Click a row to highlight in diagrams</span>
          </div>
          <div className="of-table-wrap">
            <table className="of-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Role</th>
                  <th>Phase</th>
                  <th>T [°C]</th>
                  <th>P [kPa]</th>
                  <th>h [kJ/kg]</th>
                  <th>s [kJ/(kg·K)]</th>
                  <th>ρ [kg/m³]</th>
                  <th>x</th>
                  <th>ṁ [kg/s]</th>
                </tr>
              </thead>
              <tbody>
                {r.state_points.map((sp) => (
                  <tr
                    key={sp.index}
                    className={sp.role === selectedStateRole ? "selected" : undefined}
                    onClick={() => selectStateRole(sp.role)}
                  >
                    <td className="num">{sp.index}</td>
                    <td>{sp.label || sp.role}</td>
                    <td>{phaseLabel(sp)}</td>
                    <td className="num">{fmtTempC(sp.T_K).replace(" °C", "")}</td>
                    <td className="num">{fmtPressureKPa(sp.P_Pa).replace(" kPa", "")}</td>
                    <td className="num">{fmtEnthalpyKjPerKg(sp.h_J_per_kg).replace(" kJ/kg", "")}</td>
                    <td className="num">{fmtEntropyKjPerKgK(sp.s_J_per_kgK).replace(" kJ/(kg·K)", "")}</td>
                    <td className="num">{fmtDensity(sp.rho_kg_per_m3).replace(" kg/m³", "")}</td>
                    <td className="num">{sp.x == null ? "–" : sp.x.toFixed(3)}</td>
                    <td className="num">{fmtMassFlowKgPerS(sp.mass_flow_kg_per_s).replace(" kg/s", "")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* Flows & Diagnostics */}
        <div className="of-two-col">
          <section className="of-card">
            <div className="of-card-head"><h2>Energy &amp; power flows</h2></div>
            <div className="of-prop-list">
              {flowEntries.map(([key, val]) => (
                <div className="of-prop-row" key={key}>
                  <span className="of-prop-label">{key}</span>
                  <span className="of-prop-value">
                    <span className="of-prop-num">
                      {key.endsWith("_W") && typeof val === "number" ? fmtPowerKW(val).replace(" kW", "") : formatSig(typeof val === "number" ? val : null, 4)}
                    </span>
                    <span className="of-prop-unit">{key.endsWith("_W") ? "kW" : ""}</span>
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="of-card">
            <div className="of-card-head"><h2>Diagnostics &amp; ejector metrics</h2></div>
            <div className="of-prop-list">
              {diagEntries.length === 0 ? (
                <p className="of-muted">No extra diagnostics reported for this cycle.</p>
              ) : (
                diagEntries.map(([key, val]) => (
                  <div className="of-prop-row" key={key}>
                    <span className="of-prop-label">{key}</span>
                    <span className="of-prop-value">
                      <span className="of-prop-num">{formatSig(typeof val === "number" ? val : null, 4)}</span>
                    </span>
                  </div>
                ))
              )}
            </div>
          </section>
        </div>
      </div>

      {expandedPlot !== null ? (
        <div className="of-modal-scrim" role="dialog" aria-modal="true" onClick={() => setExpandedPlot(null)}>
          <div className="of-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="of-modal-head">
              <strong>{expandedPlot === "ph" ? "p-h diagram" : "T-s diagram"}</strong>
              <button type="button" className="of-icon-btn" onClick={() => setExpandedPlot(null)}>
                <Icon name="close" size={14} />
              </button>
            </div>
            {expandedPlot === "ph" ? (
              <PhDiagram response={result} saturation={saturation} expanded highlightRole={selectedStateRole} />
            ) : (
              <TsDiagram response={result} saturation={saturation} expanded highlightRole={selectedStateRole} />
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
