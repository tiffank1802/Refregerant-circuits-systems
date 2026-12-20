import { useAppStore } from "../state/store";
import { kelvinToCelsius, wattsToKilowatts } from "../units";

function sig(value: number | null | undefined, digits: number): string {
  if (value == null || !Number.isFinite(value)) return "–";
  return Number(value.toPrecision(digits)).toString();
}

export function StatusPanel(): React.JSX.Element {
  const phase = useAppStore((s) => s.phase);
  const error = useAppStore((s) => s.error);
  const result = useAppStore((s) => s.result);

  if (phase === "idle") {
    return (
      <section className="panel">
        <h2>Result</h2>
        <p className="muted">Select a topology to simulate.</p>
      </section>
    );
  }
  if (phase === "loading") {
    return (
      <section className="panel">
        <h2>Result</h2>
        <p className="muted">Computing…</p>
      </section>
    );
  }
  if (phase === "error" || result === null || error !== null) {
    const isNetwork = error?.kind === "network";
    return (
      <section className="panel">
        <h2>Result</h2>
        <div className="error-block">
          <strong>{isNetwork ? "Backend unreachable" : "Request rejected"}</strong>
          {error?.code != null ? <div>code: {error.code}</div> : null}
          {error?.field != null ? <div>field: {error.field}</div> : null}
          <div>{error?.message ?? "unknown error"}</div>
          {isNetwork ? (
            <div className="muted">
              Start it with <code>uv run uvicorn api.app:create_app --factory</code> from
              backend/.
            </div>
          ) : null}
        </div>
      </section>
    );
  }

  const r = result.result;
  return (
    <section className="panel">
      <h2>
        Result <span className="badge-basis">{r.cop_basis}</span>
      </h2>
      {r.status !== "ok" ? (
        // AGENTS.md Rule 14: no numeric output for a non-ok status.
        <div className="error-block">
          <strong>status: {r.status}</strong>
          <div>{r.reason ?? "no reason given"}</div>
        </div>
      ) : (
        <>
          <div className="kpi-hero">
            <span className="kpi-hero-label">COP ({r.cop_basis})</span>
            <span className="kpi-hero-value">{r.COP == null ? "–" : r.COP.toFixed(3)}</span>
          </div>
          <dl className="metrics">
            <dt>Electric power</dt>
            <dd>{sig(r.electric_power_W == null ? null : wattsToKilowatts(r.electric_power_W), 3)} kW</dd>
            {r.thermal_input_W ? (
              <>
                <dt>Thermal input</dt>
                <dd>{sig(wattsToKilowatts(r.thermal_input_W), 3)} kW</dd>
              </>
            ) : null}
            <dt>Condenser duty</dt>
            <dd>{sig(r.flows?.Q_cond_W == null ? null : wattsToKilowatts(r.flows.Q_cond_W), 3)} kW</dd>
            <dt>Discharge temperature</dt>
            <dd>
              {r.discharge_temperature_K == null
                ? "–"
                : `${kelvinToCelsius(r.discharge_temperature_K).toFixed(1)} °C`}
            </dd>
            <dt>Suction volume flow</dt>
            <dd>{sig(r.suction_volume_flow_m3_per_s, 4)} m3/s</dd>
          </dl>
        </>
      )}
      {r.warnings.length > 0 ? (
        <ul className="warnings">
          {r.warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
