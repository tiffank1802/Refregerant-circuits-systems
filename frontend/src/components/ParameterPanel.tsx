import { displayUnitFor, useAppStore } from "../state/store";

export function ParameterPanel(): React.JSX.Element | null {
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const params = useAppStore((s) => s.params);
  const setParam = useAppStore((s) => s.setParam);
  const simulate = useAppStore((s) => s.simulate);

  const spec = topologies.find((t) => t.id === selectedTopologyId);
  if (spec === undefined) return null;

  return (
    <section className="panel">
      <h2>Parameters</h2>
      <p className="muted">
        Starting values are illustrative (not literature values). Badge
        {" "}“illustrative” marks parameters with no verified source.
      </p>
      {spec.parameters.map((parameter) => {
        const value = params[parameter.name];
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
              <input
                id={`param-${parameter.name}`}
                type="number"
                step="any"
                value={value ?? ""}
                onChange={(event) => {
                  const next = Number(event.target.value);
                  if (event.target.value === "" || Number.isNaN(next)) return;
                  setParam(parameter.name, next);
                  void simulate();
                }}
              />{" "}
              {displayUnitFor(spec, parameter.name)}
            </span>
          </div>
        );
      })}
      {spec.dynamic_parameters.length > 0 ? (
        <p className="muted">
          Intermediate pressures (P_int_k_Pa) are not exposed in this version.
        </p>
      ) : null}
    </section>
  );
}
