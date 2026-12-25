/**
 * Inspecteur droit dense OpenFLUME (largeur ~296 px, LAYER_01, lignes 24 px,
 * colonne d'étiquettes 128 px, nombres alignés à droite avec unité secondaire).
 *
 * Règle 14 : aucune valeur numérique n'est affichée lorsque status !== "ok".
 * Règle 15 : toutes les conversions passent par src/units.ts.
 */

import type { EdgeOut, NodeOut, ParameterSpec, TopologySpec } from "../../api/client";
import { activeEjectorLabel, shortEjectorBadge } from "../../state/cyclesCatalog";
import { choiceOptionsFor, isParameterActive, stepForParameter } from "../../state/parameterFilter";
import { displayUnitFor, useAppStore } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { fmtPowerKW, fmtTempC } from "../../units";
import { phaseLabel } from "../diagramSegments";
import { EjectorInspectorSection } from "./EjectorInspectorSection";
import { Icon } from "./Icons";

export interface InspectorDockProps {
  spec: TopologySpec | null;
}

function ReadOnlyValue({ label, value, unit }: { label: string; value: string; unit?: string }): React.JSX.Element {
  return (
    <div className="of-prop-row">
      <span className="of-prop-label">{label}</span>
      <span className="of-prop-value">
        <span className="of-prop-num">{value}</span>
        {unit ? <span className="of-prop-unit">{unit}</span> : null}
      </span>
    </div>
  );
}

export function InspectorDock({ spec }: InspectorDockProps): React.JSX.Element {
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const conditions = useAppStore((s) => s.conditions);
  const setCondition = useAppStore((s) => s.setCondition);
  const params = useAppStore((s) => s.params);
  const setParam = useAppStore((s) => s.setParam);
  const simulate = useAppStore((s) => s.simulate);
  const simulateNow = useAppStore((s) => s.simulateNow);
  const resetParams = useAppStore((s) => s.resetParams);
  const phase = useAppStore((s) => s.phase);
  const error = useAppStore((s) => s.error);
  const result = useAppStore((s) => s.result);

  const setInspectorOpen = useWorkspaceStore((s) => s.setInspectorOpen);
  const selectedNodeId = useWorkspaceStore((s) => s.selectedNodeId);
  const selectedEdgeId = useWorkspaceStore((s) => s.selectedEdgeId);

  const responseOk = result !== null && result.result.status === "ok";
  const node: NodeOut | null = result?.graph.nodes.find((n) => n.id === selectedNodeId) ?? null;
  const edge: EdgeOut | null = result?.graph.edges.find((e) => e.id === selectedEdgeId) ?? null;
  const edgeState =
    responseOk && edge?.state_role
      ? result.result.state_points.find((sp) => sp.role === edge.state_role) ?? null
      : null;

  const ejParam = spec?.parameters.find((p) => p.name === "ejector_model") ?? null;
  const ejBadge = shortEjectorBadge(activeEjectorLabel(spec, params, result));
  const showEjectorSection =
    ejParam !== null &&
    (node === null || node.type === "ejector" || node.editable_params.includes("ejector_model"));

  const relevantParams: ParameterSpec[] = (() => {
    if (spec === null) return [];
    if (node !== null) {
      const names = new Set(node.editable_params);
      return spec.parameters.filter((p) => names.has(p.name) || (node.type === "ejector" && p.group === "ejector"));
    }
    if (edge !== null) return [];
    return spec.parameters;
  })();

  const activeRelevant = relevantParams.filter((p) => isParameterActive(p, spec?.parameters ?? [], params));
  const inactiveRelevant = relevantParams.filter((p) => !isParameterActive(p, spec?.parameters ?? [], params));

  const headerTitle =
    node !== null
      ? `Node · ${node.label}`
      : edge !== null
        ? `Stream · ${edge.state_role ?? edge.label}`
        : spec !== null
          ? `Cycle · ${spec.id}`
          : "Inspector";

  const r = result?.result ?? null;
  const diag = r?.diagnostics ?? {};
  const warnings = r ? [...r.warnings, ...(result?.criteria?.warnings ?? [])] : [];

  return (
    <aside className="of-inspector" aria-label="Inspector">
      <div className="of-dock-header">
        <span className="of-inspector-title">{headerTitle}</span>
        <button type="button" className="of-icon-btn-xs" onClick={() => setInspectorOpen(false)} title="Hide Inspector" aria-label="Hide Inspector">
          <Icon name="inspector" size={14} />
        </button>
      </div>

      <div className="of-dock-scroll">
        {phase === "error" && error !== null ? (
          <div className="of-notice tone-error">
            <strong>{error.kind === "network" ? "Backend unreachable" : `Error (${error.code ?? "rejected"})`}</strong>
            <p>{error.message}</p>
          </div>
        ) : result !== null && r !== null && r.status !== "ok" ? (
          <div className="of-notice tone-error">
            <strong>Status: {r.status}</strong>
            <p>{r.reason ?? "No numeric result available."}</p>
          </div>
        ) : null}

        {responseOk && r !== null ? (
          <section className="of-insp-section">
            <div className="of-insp-head"><span>Results</span></div>
            {edgeState !== null ? (
              <>
                <ReadOnlyValue label="State #" value={String(edgeState.index)} />
                <ReadOnlyValue label="Phase" value={phaseLabel(edgeState)} />
                <ReadOnlyValue label="Pressure" value={fmtPressureKPaShort(edgeState.P_Pa)} unit="kPa" />
                <ReadOnlyValue label="Temperature" value={fmtTempC(edgeState.T_K).replace(" °C", "")} unit="°C" />
                <ReadOnlyValue label="Enthalpy" value={edgeState.h_J_per_kg == null ? "–" : (edgeState.h_J_per_kg / 1000).toFixed(1)} unit="kJ/kg" />
                <ReadOnlyValue label="Entropy" value={edgeState.s_J_per_kgK == null ? "–" : (edgeState.s_J_per_kgK / 1000).toFixed(3)} unit="kJ/(kg·K)" />
                <ReadOnlyValue label="Density" value={edgeState.rho_kg_per_m3 == null ? "–" : edgeState.rho_kg_per_m3.toPrecision(3)} unit="kg/m³" />
                <ReadOnlyValue label="Vapor quality" value={edgeState.x == null ? "–" : edgeState.x.toFixed(3)} />
                <ReadOnlyValue label="Mass flow" value={edgeState.mass_flow_kg_per_s == null ? "–" : edgeState.mass_flow_kg_per_s.toPrecision(3)} unit="kg/s" />
              </>
            ) : (
              <>
                <ReadOnlyValue label={`COP (${r.cop_basis})`} value={r.COP == null ? "–" : r.COP.toFixed(3)} />
                <ReadOnlyValue label="Electric power" value={fmtPowerKW(r.electric_power_W).replace(" kW", "")} unit="kW" />
                {typeof diag["compressor_power_W"] === "number" ? (
                  <ReadOnlyValue label="Compressor" value={fmtPowerKW(diag["compressor_power_W"]).replace(" kW", "")} unit="kW" />
                ) : null}
                {typeof diag["pump_power_W"] === "number" ? (
                  <ReadOnlyValue label="Pumps total" value={fmtPowerKW(diag["pump_power_W"]).replace(" kW", "")} unit="kW" />
                ) : null}
                <ReadOnlyValue label="Condenser duty" value={r.flows?.Q_cond_W == null ? "–" : fmtPowerKW(r.flows.Q_cond_W).replace(" kW", "")} unit="kW" />
                <ReadOnlyValue label="Discharge T" value={r.discharge_temperature_K == null ? "–" : fmtTempC(r.discharge_temperature_K).replace(" °C", "")} unit="°C" />
              </>
            )}
          </section>
        ) : null}

        <section className="of-insp-section">
          <div className="of-insp-head"><span>Identity</span></div>
          <div className="of-prop-row">
            <label className="of-prop-label" htmlFor="insp-topology">Cycle</label>
            <div className="of-field of-field-xs of-field-select">
              <select id="insp-topology" value={selectedTopologyId ?? ""} onChange={(e) => { selectTopology(e.target.value); void simulateNow(); }}>
                {topologies.map((t) => <option key={t.id} value={t.id}>{t.id}</option>)}
              </select>
            </div>
          </div>
          {node !== null ? (
            <>
              <ReadOnlyValue label="Label" value={node.label} />
              <ReadOnlyValue label="Type" value={node.type} />
              {node.stage !== null ? <ReadOnlyValue label="Stage" value={String(node.stage)} /> : null}
            </>
          ) : edge !== null ? (
            <>
              <ReadOnlyValue label="Kind" value={edge.kind} />
              <ReadOnlyValue label="From → To" value={`${edge.source} → ${edge.target}`} />
            </>
          ) : (
            <ReadOnlyValue label="Fluid" value="Water (R718)" />
          )}
        </section>

        {showEjectorSection && ejParam !== null ? (
          <EjectorInspectorSection ejParam={ejParam} ejBadge={ejBadge} result={r} responseOk={responseOk} />
        ) : null}

        {node === null || ["evaporator", "condenser", "load", "heat_sink"].includes(node.type) ? (
          <section className="of-insp-section">
            <div className="of-insp-head"><span>Conditions</span></div>
            {(
              [
                { id: "insp-tevap", label: "T_evap", unit: "°C", key: "T_evap_C", v: conditions.T_evap_C, inc: 0.5 },
                { id: "insp-tcond", label: "T_cond", unit: "°C", key: "T_cond_C", v: conditions.T_cond_C, inc: 0.5 },
                { id: "insp-qevap", label: "Q_evap", unit: "kW", key: "Q_evap_kW", v: conditions.Q_evap_kW, inc: 0.1 },
              ] as const
            ).map((row) => (
              <div className="of-prop-row" key={row.id}>
                <label className="of-prop-label" htmlFor={row.id}>{row.label}</label>
                <div className="of-field of-field-xs">
                  <input
                    id={row.id}
                    type="number"
                    step={row.inc}
                    value={row.v}
                    onChange={(e) => {
                      const next = Number(e.target.value);
                      if (!Number.isNaN(next)) { setCondition({ [row.key]: next }); void simulate(); }
                    }}
                  />
                  <span className="of-field-unit">{row.unit}</span>
                </div>
              </div>
            ))}
          </section>
        ) : null}

        {activeRelevant.length > 0 ? (
          <section className="of-insp-section">
            <div className="of-insp-head">
              <span>Parameters</span>
              <span className="of-insp-count">{activeRelevant.length}</span>
            </div>
            {activeRelevant
              .filter((p) => !(p.name === "ejector_model" && showEjectorSection))
              .map((parameter) => {
                const val = params[parameter.name];
                const unit = spec ? displayUnitFor(spec, parameter.name) : parameter.unit;
                const choices = choiceOptionsFor(parameter);
                return (
                  <div className="of-prop-row" key={parameter.name}>
                    <label className="of-prop-label" htmlFor={`insp-p-${parameter.name}`} title={parameter.description}>
                      {parameter.label}
                      {parameter.illustrative ? <span className="of-tag-illustrative">ill.</span> : null}
                    </label>
                    {choices !== null ? (
                      <div className="of-field of-field-xs of-field-select">
                        <select id={`insp-p-${parameter.name}`} value={val ?? parameter.default ?? 0} onChange={(e) => { setParam(parameter.name, Number(e.target.value)); void simulateNow(); }}>
                          {choices.map((opt) => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
                        </select>
                      </div>
                    ) : (
                      <div className="of-field of-field-xs">
                        <input
                          id={`insp-p-${parameter.name}`}
                          type="number"
                          step={stepForParameter(parameter)}
                          value={val ?? ""}
                          onChange={(e) => {
                            const next = Number(e.target.value);
                            if (e.target.value === "" || Number.isNaN(next)) return;
                            if (parameter.kind === "int" && !Number.isInteger(next)) return;
                            setParam(parameter.name, next);
                            void simulate();
                          }}
                        />
                        {unit !== "" ? <span className="of-field-unit">{unit}</span> : null}
                      </div>
                    )}
                  </div>
                );
              })}
            {inactiveRelevant.length > 0 ? (
              <p className="of-insp-hint">
                <Icon name="info" size={12} /> {inactiveRelevant.length} inactive parameter{inactiveRelevant.length > 1 ? "s" : ""} (no effect).
              </p>
            ) : null}
          </section>
        ) : null}

        {warnings.length > 0 ? (
          <div className="of-notice tone-warn">
            <strong>Warnings ({warnings.length})</strong>
            <ul className="of-warn-list">{warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
          </div>
        ) : null}

        <div className="of-insp-footer">
          <button type="button" className="of-btn-secondary-xs" disabled={spec === null} onClick={() => { resetParams(); void simulateNow(); }}>
            Reset defaults
          </button>
        </div>
      </div>
    </aside>
  );
}

import { fmtPressureKPa } from "../../units";
function fmtPressureKPaShort(pPa: number | null | undefined): string {
  return fmtPressureKPa(pPa).replace(" kPa", "");
}
