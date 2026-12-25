/**
 * Section dédiée au composant éjecteur dans l'inspecteur droit OpenFLUME :
 * bascule instantanée Elbel 0D TESPy (Elbel0DEjector) vs HEM 1D et affichage
 * des métriques d'éjecteur lorsque status === "ok" (règle 14).
 */

import type { ParameterSpec, ResultOut } from "../../api/client";
import { choiceOptionsFor } from "../../state/parameterFilter";
import { useAppStore } from "../../state/store";
import { fmtDimensionless, fmtPressureKPa } from "../../units";
import { Icon } from "./Icons";

export interface EjectorInspectorSectionProps {
  ejParam: ParameterSpec;
  ejBadge: string | null;
  result: ResultOut | null;
  responseOk: boolean;
}

export function EjectorInspectorSection({
  ejParam,
  ejBadge,
  result,
  responseOk,
}: EjectorInspectorSectionProps): React.JSX.Element {
  const params = useAppStore((s) => s.params);
  const setParam = useAppStore((s) => s.setParam);
  const simulateNow = useAppStore((s) => s.simulateNow);

  const diag = result?.diagnostics ?? {};

  return (
    <section className="of-insp-section">
      <div className="of-insp-head">
        <span>Ejector model</span>
        {ejBadge !== null ? <span className="of-mini-tag">{ejBadge}</span> : null}
      </div>
      <div className="of-prop-row">
        <label className="of-prop-label" htmlFor="insp-ejector-model">Component</label>
        <div className="of-field of-field-xs of-field-select">
          <select
            id="insp-ejector-model"
            value={params["ejector_model"] ?? ejParam.default ?? 0}
            onChange={(e) => {
              setParam("ejector_model", Number(e.target.value));
              void simulateNow();
            }}
          >
            {(choiceOptionsFor(ejParam) ?? []).map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>
      {responseOk && typeof diag["w_entrainment_ratio"] === "number" ? (
        <div className="of-prop-row">
          <span className="of-prop-label">Entrainment w</span>
          <span className="of-prop-value">
            <span className="of-prop-num">{fmtDimensionless(diag["w_entrainment_ratio"], 4)}</span>
          </span>
        </div>
      ) : null}
      {responseOk && typeof diag["ejector_discharge_pressure_Pa"] === "number" ? (
        <div className="of-prop-row">
          <span className="of-prop-label">Discharge p_d</span>
          <span className="of-prop-value">
            <span className="of-prop-num">{fmtPressureKPa(diag["ejector_discharge_pressure_Pa"])}</span>
          </span>
        </div>
      ) : null}
      {responseOk && typeof diag["pressure_lift_Pa"] === "number" ? (
        <div className="of-prop-row">
          <span className="of-prop-label">Lift Δp</span>
          <span className="of-prop-value">
            <span className="of-prop-num">{fmtPressureKPa(diag["pressure_lift_Pa"])}</span>
          </span>
        </div>
      ) : null}
      <p className="of-insp-hint">
        <Icon name="ejector" size={12} /> Elbel 0D TESPy vs HEM 1D — re-solves immediately.
      </p>
    </section>
  );
}
