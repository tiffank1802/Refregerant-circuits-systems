/**
 * Side panel for a selected graph node.
 *
 * Shows the node header (label, type, stage) and one row per editable
 * parameter that the topology spec also declares. Values come in display
 * units (see src/units.ts); the unit suffix of each row comes from
 * displayUnitFor in the store.
 */

import type { NodeOut, ParameterSpec, TopologySpec } from "../api/client";
import {
  choiceOptionsFor,
  isParameterActive,
  stepForParameter,
} from "../state/parameterFilter";
import { displayUnitFor } from "../state/store";

export interface NodeSidePanelProps {
  node: NodeOut | null;
  spec: TopologySpec | null;
  params: Record<string, number>; // display units
  onChange(name: string, value: number): void;
  onReset(): void;
}

interface EditableRow {
  name: string;
  parameter: ParameterSpec;
}

export function NodeSidePanel(props: NodeSidePanelProps): React.JSX.Element | null {
  const { node, spec, params, onChange, onReset } = props;
  if (node === null || spec === null) return null;

  const stage = node.stage ?? null;
  const editableNames = node.editable_params;
  const rows: EditableRow[] = [];
  for (const name of editableNames) {
    const parameter = spec.parameters.find((p) => p.name === name);
    if (
      parameter !== undefined &&
      isParameterActive(parameter, spec.parameters, params)
    ) {
      rows.push({ name, parameter });
    }
  }
  const hasDynamicPressures = editableNames.some((name) => name.startsWith("P_int_"));

  return (
    <section className="panel">
      <h2>{node.label}</h2>
      <p className="muted">
        {node.type}
        {stage !== null ? ` · stage ${stage}` : ""}
      </p>
      {editableNames.length === 0 ? (
        <p className="muted">This component has no editable parameters.</p>
      ) : null}
      {rows.map(({ name, parameter }) => {
        const value = params[name] ?? "";
        const choices = choiceOptionsFor(parameter);
        return (
          <div className="row" key={name}>
            <label htmlFor={`node-${node.id}-${name}`} title={parameter.description}>
              {parameter.label}
              {parameter.illustrative ? (
                <span className="badge-illustrative" title="not a literature value">
                  illustrative
                </span>
              ) : null}
            </label>
            <span className="value">
              {choices !== null ? (
                <select
                  id={`node-${node.id}-${name}`}
                  title={parameter.description}
                  value={params[name] ?? parameter.default ?? 0}
                  onChange={(event) => {
                    const next = Number(event.target.value);
                    if (!Number.isInteger(next)) return;
                    onChange(name, next);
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
                    id={`node-${node.id}-${name}`}
                    type="number"
                    step={stepForParameter(parameter)}
                    min={parameter.name.startsWith("eta_") ? 0 : undefined}
                    max={parameter.name.startsWith("eta_") ? 1 : undefined}
                    title={parameter.description}
                    value={value}
                    onChange={(event) => {
                      const raw = event.target.value;
                      if (raw === "") return;
                      const next = Number(raw);
                      if (Number.isNaN(next)) return;
                      if (parameter.kind === "int" && !Number.isInteger(next)) return;
                      onChange(name, next);
                    }}
                  />{" "}
                  {displayUnitFor(spec, name)}
                </>
              )}
            </span>
          </div>
        );
      })}
      {hasDynamicPressures ? (
        <p className="muted">Dynamic pressures are applied when the graph is rebuilt.</p>
      ) : null}
      <button onClick={onReset}>Reset to defaults</button>
    </section>
  );
}
