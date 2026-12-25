/**
 * Dock Results repliable sous le canvas OpenFLUME (calqué sur app-surfaces.png) :
 * en-tête 32 px sur LAYER_01 avec état de calcul, indicateurs clés (uniquement
 * si status === "ok" — règle 14), pastilles de vue (p-h, T-s, States, Criteria)
 * et zone de tracé/tableau sur fond noir #000000.
 */

import type { SaturationOut, TopologySpec } from "../../api/client";
import { activeEjectorLabel, shortEjectorBadge } from "../../state/cyclesCatalog";
import { useAppStore } from "../../state/store";
import { useWorkspaceStore, type ResultsDockView } from "../../state/workspaceStore";
import { fmtPowerKW, fmtPressureKPa, fmtTempC } from "../../units";
import { PhDiagram } from "../PhDiagram";
import { TsDiagram } from "../TsDiagram";
import { Icon } from "./Icons";

const DOCK_VIEWS: { id: ResultsDockView; label: string }[] = [
  { id: "ph", label: "p-h" },
  { id: "ts", label: "T-s" },
  { id: "states", label: "States" },
  { id: "criteria", label: "Criteria" },
];

export interface ResultsDockProps {
  spec: TopologySpec | null;
  saturation: SaturationOut | null;
}

export function ResultsDock({ spec, saturation }: ResultsDockProps): React.JSX.Element {
  const result = useAppStore((s) => s.result);
  const phase = useAppStore((s) => s.phase);
  const error = useAppStore((s) => s.error);
  const params = useAppStore((s) => s.params);
  const runCount = useAppStore((s) => s.runCount);

  const open = useWorkspaceStore((s) => s.resultsDockOpen);
  const setOpen = useWorkspaceStore((s) => s.setResultsDockOpen);
  const height = useWorkspaceStore((s) => s.resultsDockHeight);
  const view = useWorkspaceStore((s) => s.resultsDockView);
  const setView = useWorkspaceStore((s) => s.setResultsDockView);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);
  const selectedStateRole = useWorkspaceStore((s) => s.selectedStateRole);
  const selectStateRole = useWorkspaceStore((s) => s.selectStateRole);

  const ok = result !== null && result.result.status === "ok";
  const r = result?.result ?? null;
  const ejBadge = shortEjectorBadge(activeEjectorLabel(spec, params, result));

  const statusLabel =
    phase === "loading"
      ? "solving…"
      : phase === "error" || error !== null
        ? "error"
        : r === null
          ? "idle"
          : r.status;

  const statusClass =
    statusLabel === "ok" ? "ok" : statusLabel === "idle" || statusLabel === "solving…" ? "neutral" : "err";

  return (
    <section
      className={open ? "of-results-dock open" : "of-results-dock collapsed"}
      style={open ? { height } : undefined}
      aria-label="Results dock"
    >
      <div className="of-results-dock-header">
        <div className="of-results-dock-left">
          <button
            type="button"
            className="of-icon-btn-xs"
            onClick={() => setOpen(!open)}
            title={open ? "Collapse Results dock" : "Expand Results dock"}
            aria-label="Toggle Results dock"
          >
            <Icon name={open ? "chevronDown" : "chevronRight"} size={13} />
          </button>
          <span className="of-dock-title">Results</span>
          {runCount > 0 ? <span className="of-run-num">Run {runCount}</span> : null}
          <span className={`of-run-status tone-${statusClass}`}>{statusLabel}</span>
          {ejBadge !== null ? <span className="of-mini-tag">{ejBadge}</span> : null}

          {open ? (
            <div className="of-chips-row" role="tablist" aria-label="Results dock view">
              {DOCK_VIEWS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  aria-selected={view === item.id}
                  className={view === item.id ? "of-chip active" : "of-chip"}
                  onClick={() => setView(item.id)}
                >
                  {item.label}
                </button>
              ))}
            </div>
          ) : null}
        </div>

        <div className="of-results-dock-right">
          {/* Règle 14 : aucune valeur numérique si status !== "ok". */}
          {ok && r !== null ? (
            <div className="of-dock-kpis">
              <span>COP <strong>{r.COP == null ? "–" : r.COP.toFixed(3)}</strong></span>
              <span>W<sub>el</sub> <strong>{fmtPowerKW(r.electric_power_W)}</strong></span>
              {r.flows?.Q_cond_W != null ? (
                <span>Q<sub>cond</sub> <strong>{fmtPowerKW(r.flows.Q_cond_W)}</strong></span>
              ) : null}
            </div>
          ) : null}
          <button
            type="button"
            className="of-icon-btn-xs"
            onClick={() => setActiveTab("results")}
            title="Open full Results tab"
            aria-label="Open full Results tab"
          >
            <Icon name="expand" size={13} />
          </button>
        </div>
      </div>

      {open ? (
        <div className="of-results-dock-body">
          {!ok || result === null || r === null ? (
            <div className="of-plot-placeholder">
              {phase === "error" && error !== null ? (
                <>
                  <strong>{error.kind === "network" ? "Backend unreachable" : error.code ?? "Error"}</strong>
                  <span>{error.message}</span>
                </>
              ) : phase === "loading" ? (
                <span>Simulating cycle…</span>
              ) : r !== null ? (
                <>
                  <strong>Status: {r.status}</strong>
                  <span>{r.reason ?? "No numeric results available."}</span>
                </>
              ) : (
                <span>Press Run (Ctrl+Enter) to inspect p-h / T-s diagrams and state points.</span>
              )}
            </div>
          ) : view === "ph" ? (
            <PhDiagram response={result} saturation={saturation} compact highlightRole={selectedStateRole} />
          ) : view === "ts" ? (
            <TsDiagram response={result} saturation={saturation} compact highlightRole={selectedStateRole} />
          ) : view === "states" ? (
            <div className="of-table-wrap">
              <table className="of-table compact">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Role</th>
                    <th>T [°C]</th>
                    <th>P [kPa]</th>
                    <th>h [kJ/kg]</th>
                    <th>s [kJ/(kg·K)]</th>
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
                      <td className="num">{fmtTempC(sp.T_K).replace(" °C", "")}</td>
                      <td className="num">{fmtPressureKPa(sp.P_Pa).replace(" kPa", "")}</td>
                      <td className="num">{sp.h_J_per_kg == null ? "–" : (sp.h_J_per_kg / 1000).toFixed(1)}</td>
                      <td className="num">{sp.s_J_per_kgK == null ? "–" : (sp.s_J_per_kgK / 1000).toFixed(3)}</td>
                      <td className="num">{sp.x == null ? "–" : sp.x.toFixed(3)}</td>
                      <td className="num">{sp.mass_flow_kg_per_s == null ? "–" : sp.mass_flow_kg_per_s.toFixed(5)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="of-dock-criteria">
              {result.criteria ? (
                <div className="of-criteria-grid">
                  {Object.entries(result.criteria.values).map(([key, val]) => (
                    <div className="of-criteria-cell" key={key}>
                      <span>{key}</span>
                      <strong>{val === null || !Number.isFinite(val) ? "–" : val.toFixed(3)}</strong>
                    </div>
                  ))}
                </div>
              ) : (
                <span className="of-muted">No criteria payload returned for this cycle.</span>
              )}
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}
