import type { ParameterSpec } from "../api/client";
import {
  choiceOptionsFor,
  filterActiveParameters,
  stepForParameter,
} from "../state/parameterFilter";
import { displayUnitFor, useAppStore } from "../state/store";

const GROUP_LABELS: Record<ParameterSpec["group"], string> = {
  compressor: "Compressor",
  ejector: "Ejector",
  generator: "Generator",
  heat_exchanger: "Heat exchanger",
  pump: "Pump",
  cycle: "Cycle",
};

const GROUP_ORDER: ParameterSpec["group"][] = [
  "compressor",
  "ejector",
  "generator",
  "heat_exchanger",
  "pump",
  "cycle",
];

export function ParameterPanel(): React.JSX.Element | null {
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const params = useAppStore((s) => s.params);
  const setParam = useAppStore((s) => s.setParam);
  const simulate = useAppStore((s) => s.simulate);

  const spec = topologies.find((t) => t.id === selectedTopologyId);
  if (spec === undefined) return null;
  const visibleParameters = filterActiveParameters(spec.parameters, params);

  const grouped = GROUP_ORDER.map((group) => ({
    group,
    title: GROUP_LABELS[group],
    items: visibleParameters.filter((p) => p.group === group),
  })).filter((section) => section.items.length > 0);

  return (
    <section className="panel">
      <h2>
        <span>Parameters</span>
        <span className="pill-version">{visibleParameters.length}</span>
      </h2>
      <p className="muted">
        Badge “illustrative” marks parameters with no verified source.
      </p>
      <div className="param-groups">
        {grouped.map((section) => (
          <details className="param-group" key={section.group} open>
            <summary className="param-group-summary">
              <span>{section.title}</span>
              <span className="pill-version">{section.items.length}</span>
            </summary>
            <div className="param-group-body">
              {section.items.map((parameter) => {
                const value = params[parameter.name];
                const choices = choiceOptionsFor(parameter);
                return (
                  <div className="row" key={parameter.name}>
                    <label htmlFor={`param-${parameter.name}`} title={parameter.description}>
                      {parameter.label}
                      {parameter.required ? <span className="required"> *</span> : null}
                      {parameter.illustrative ? (
                        <span className="badge-illustrative" title="not a literature value">
                          illustrative
                        </span>
                      ) : null}
                    </label>
                    <span className="value">
                      {choices !== null ? (
                        <select
                          id={`param-${parameter.name}`}
                          value={value ?? parameter.default ?? 0}
                          onChange={(event) => {
                            const next = Number(event.target.value);
                            if (!Number.isInteger(next)) return;
                            setParam(parameter.name, next);
                            void simulate();
                          }}
                        >
                          {choices.map((option) => (
                            <option key={option.value} value={option.value}>
                              {option.label}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <>
                          <input
                            id={`param-${parameter.name}`}
                            type="number"
                            step={stepForParameter(parameter)}
                            min={parameter.name.startsWith("eta_") ? 0 : undefined}
                            max={parameter.name.startsWith("eta_") ? 1 : undefined}
                            value={value ?? ""}
                            onChange={(event) => {
                              const next = Number(event.target.value);
                              if (event.target.value === "" || Number.isNaN(next)) return;
                              setParam(parameter.name, next);
                              void simulate();
                            }}
                          />{" "}
                          {displayUnitFor(spec, parameter.name)}
                        </>
                      )}
                    </span>
                  </div>
                );
              })}
            </div>
          </details>
        ))}
      </div>
      {spec.dynamic_parameters.length > 0 ? (
        <p className="muted">
          Intermediate pressures (P_int_k_Pa) are not exposed in this version.
        </p>
      ) : null}
    </section>
  );
}
