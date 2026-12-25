/**
 * Onglet Setup OpenFLUME (calqué sur le spécimen « Setup form » d'OpenFLUME) :
 * fluide de travail, conditions opératoires, sélecteur de modèle d'éjecteur
 * (Elbel 0D TESPy vs HEM 1D) et paramètres groupés.
 */

import type { ParameterSpec, TopologySpec } from "../../api/client";
import { activeEjectorLabel, shortEjectorBadge } from "../../state/cyclesCatalog";
import { choiceOptionsFor } from "../../state/parameterFilter";
import { useAppStore } from "../../state/store";
import { Icon } from "./Icons";
import { FieldNumber, ParameterSetupRow } from "./SetupFieldRow";

const GROUP_LABELS: Record<ParameterSpec["group"], string> = {
  compressor: "Compressor",
  ejector: "Ejector component",
  generator: "Thermal generator",
  heat_exchanger: "Heat exchangers & loops",
  pump: "Pumps",
  cycle: "Cycle & stage structure",
};

const GROUP_ORDER: ParameterSpec["group"][] = [
  "ejector",
  "compressor",
  "pump",
  "generator",
  "heat_exchanger",
  "cycle",
];

export interface SetupFormProps {
  spec: TopologySpec | null;
}

export function SetupForm({ spec }: SetupFormProps): React.JSX.Element {
  const conditions = useAppStore((s) => s.conditions);
  const setCondition = useAppStore((s) => s.setCondition);
  const params = useAppStore((s) => s.params);
  const setParam = useAppStore((s) => s.setParam);
  const simulate = useAppStore((s) => s.simulate);
  const simulateNow = useAppStore((s) => s.simulateNow);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const result = useAppStore((s) => s.result);

  if (spec === null) {
    return (
      <div className="of-page-scroll">
        <div className="of-floating-card">
          <strong>No cycle selected</strong>
          <p className="of-muted">Pick a cycle from the left Outline dock.</p>
        </div>
      </div>
    );
  }

  const ejLabel = activeEjectorLabel(spec, params, result);
  const ejBadge = shortEjectorBadge(ejLabel);
  const ejectorParam = spec.parameters.find((p) => p.name === "ejector_model") ?? null;
  const otherParams = spec.parameters.filter((p) => p.name !== "ejector_model");
  const grouped = GROUP_ORDER.map((group) => ({
    group,
    title: GROUP_LABELS[group],
    items: otherParams.filter((p) => p.group === group),
  })).filter((sec) => sec.items.length > 0);

  return (
    <div className="of-page-scroll">
      <div className="of-setup-sheet">
        <h1 className="of-page-title">{spec.label}</h1>

        <div className="of-notice tone-info">
          <strong>{spec.id}</strong>
          <p>{spec.description}</p>
        </div>

        <section className="of-form-section">
          <div className="of-section-header">
            <h2>Working fluid</h2>
            <p>Thermodynamic properties evaluated via CoolProp on the backend (SI internally).</p>
          </div>
          <div className="of-form-row">
            <label htmlFor="setup-fluid">Fluid</label>
            <div className="of-field of-field-select">
              <select id="setup-fluid" value="R718" disabled>
                <option value="R718">Water (R718 · CoolProp HEOS)</option>
              </select>
            </div>
          </div>
          <div className="of-form-row">
            <label>Simulation mode</label>
            <span className="of-static-val">Steady-state design cycle · Contract v1.1</span>
          </div>
        </section>

        <section className="of-form-section">
          <div className="of-section-header">
            <h2>Operating conditions</h2>
            <p>Displayed in °C and kW; converted to K and W in units.ts before API call.</p>
          </div>
          {(
            [
              { id: "cond-tevap", label: "Evaporating temperature", unit: "°C", key: "T_evap_C", v: conditions.T_evap_C, inc: 0.5 },
              { id: "cond-tcond", label: "Condensing temperature", unit: "°C", key: "T_cond_C", v: conditions.T_cond_C, inc: 0.5 },
              { id: "cond-qevap", label: "Cooling duty Q_evap", unit: "kW", key: "Q_evap_kW", v: conditions.Q_evap_kW, inc: 0.1 },
            ] as const
          ).map((row) => (
            <div className="of-form-row" key={row.id}>
              <label htmlFor={row.id}>{row.label}</label>
              <FieldNumber
                id={row.id}
                value={row.v}
                unit={row.unit}
                step={row.inc}
                onChange={(next) => { setCondition({ [row.key]: next }); void simulate(); }}
              />
            </div>
          ))}
        </section>

        {ejectorParam !== null ? (
          <section className="of-form-section">
            <div className="of-section-header">
              <h2>Ejector component</h2>
              <p>Swaps the wired ejector component immediately and re-solves the cycle.</p>
            </div>
            <div className="of-form-row">
              <label htmlFor="setup-ejector-model">Active ejector model</label>
              <div className="of-field of-field-select">
                <select
                  id="setup-ejector-model"
                  value={params["ejector_model"] ?? ejectorParam.default ?? 0}
                  onChange={(e) => { setParam("ejector_model", Number(e.target.value)); void simulateNow(); }}
                >
                  {(choiceOptionsFor(ejectorParam) ?? []).map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
              </div>
            </div>
            {ejBadge !== null ? (
              <div className="of-form-help-row">
                <span className="of-mini-tag">{ejBadge}</span>
                <span className="of-helper-text">{ejectorParam.description}</span>
              </div>
            ) : null}
          </section>
        ) : null}

        {grouped.map((section) => (
          <section className="of-form-section" key={section.group}>
            <div className="of-section-header"><h2>{section.title}</h2></div>
            {section.items.map((parameter) => (
              <ParameterSetupRow
                key={parameter.name}
                parameter={parameter}
                spec={spec}
                params={params}
                onParamChange={(name, val, immediate) => {
                  setParam(name, val);
                  if (immediate) void simulateNow();
                  else void simulate();
                }}
              />
            ))}
          </section>
        ))}

        <div className="of-form-actions">
          <button type="button" className="of-btn-secondary" onClick={() => { selectTopology(spec.id); void simulateNow(); }}>
            Reset to defaults
          </button>
          <button type="button" className="of-btn-primary" onClick={() => void simulateNow()}>
            <Icon name="play" size={13} />
            Apply &amp; Run
          </button>
        </div>
      </div>
    </div>
  );
}
