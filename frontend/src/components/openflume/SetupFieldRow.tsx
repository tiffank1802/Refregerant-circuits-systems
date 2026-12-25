/**
 * Ligne de champ de formulaire Setup OpenFLUME (libellé 192 px, champ enfoncé
 * avec unité intégrée, mention « illustrative », aide ou « No effect »).
 */

import type { ParameterSpec, TopologySpec } from "../../api/client";
import { choiceOptionsFor, isParameterActive, stepForParameter } from "../../state/parameterFilter";
import { displayUnitFor } from "../../state/store";
import { Icon } from "./Icons";

export interface FieldNumberProps {
  id: string;
  value: number | "";
  unit: string;
  step: number | "any";
  min?: number | undefined;
  max?: number | undefined;
  disabled?: boolean;
  onChange(next: number): void;
}

export function FieldNumber({
  id,
  value,
  unit,
  step,
  min,
  max,
  disabled = false,
  onChange,
}: FieldNumberProps): React.JSX.Element {
  return (
    <div className={disabled ? "of-field disabled" : "of-field"}>
      <input
        id={id}
        type="number"
        step={step}
        min={min}
        max={max}
        disabled={disabled}
        value={value}
        onChange={(e) => {
          const raw = e.target.value;
          if (raw === "") return;
          const next = Number(raw);
          if (!Number.isNaN(next)) onChange(next);
        }}
      />
      {unit !== "" ? <span className="of-field-unit">{unit}</span> : null}
    </div>
  );
}

export interface ParameterSetupRowProps {
  parameter: ParameterSpec;
  spec: TopologySpec;
  params: Record<string, number>;
  onParamChange(name: string, value: number, immediate: boolean): void;
}

export function ParameterSetupRow({
  parameter,
  spec,
  params,
  onParamChange,
}: ParameterSetupRowProps): React.JSX.Element {
  const active = isParameterActive(parameter, spec.parameters, params);
  const value = params[parameter.name];
  const choices = choiceOptionsFor(parameter);
  const unit = displayUnitFor(spec, parameter.name);
  const selectorParam = parameter.depends_on
    ? spec.parameters.find((p) => p.name === parameter.depends_on)
    : null;
  const selectorLabel =
    selectorParam && parameter.active_values
      ? parameter.active_values.map((v) => choiceOptionsFor(selectorParam)?.[v]?.label ?? String(v)).join(", ")
      : null;

  return (
    <div className={active ? "of-form-block" : "of-form-block no-effect"}>
      <div className="of-form-row">
        <label htmlFor={`setup-param-${parameter.name}`} title={parameter.description}>
          {parameter.label}
          {parameter.illustrative ? <span className="of-tag-illustrative" title="No verified literature source">illustrative</span> : null}
        </label>
        {choices !== null ? (
          <div className={active ? "of-field of-field-select" : "of-field of-field-select disabled"}>
            <select
              id={`setup-param-${parameter.name}`}
              disabled={!active}
              value={value ?? parameter.default ?? 0}
              onChange={(e) => {
                const next = Number(e.target.value);
                if (Number.isInteger(next)) onParamChange(parameter.name, next, true);
              }}
            >
              {choices.map((opt) => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
            </select>
          </div>
        ) : (
          <FieldNumber
            id={`setup-param-${parameter.name}`}
            value={value ?? ""}
            unit={unit}
            step={stepForParameter(parameter)}
            min={parameter.min ?? undefined}
            max={parameter.max ?? undefined}
            disabled={!active}
            onChange={(next) => {
              if (parameter.kind === "int" && !Number.isInteger(next)) return;
              onParamChange(parameter.name, next, false);
            }}
          />
        )}
      </div>
      {!active ? (
        <p className="of-helper-text">
          <Icon name="info" size={12} />{" "}
          No effect: active only when {selectorParam?.label ?? parameter.depends_on} is {selectorLabel ?? "selected option"}.
        </p>
      ) : (
        <p className="of-helper-text">{parameter.description}</p>
      )}
    </div>
  );
}
