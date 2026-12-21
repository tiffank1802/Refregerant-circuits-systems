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
  const diag = r.diagnostics ?? {};
  const copCycle = typeof diag["cop_cycle"] === "number" ? diag["cop_cycle"] : null;
  const compPowerW = typeof diag["compressor_power_W"] === "number" ? diag["compressor_power_W"] : null;
  const pumpPowerW = typeof diag["pump_power_W"] === "number" ? diag["pump_power_W"] : null;
  const isOpenCycle = r.topology_id === "open_base";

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
          <div
            className="kpi-hero"
            title={
              isOpenCycle
                ? "COP machine = Q_evap / (W_comp + W_pompes) : performance globale incluant le compresseur et les deux pompes de boucle."
                : `COP (${r.cop_basis}) : rapport entre la puissance frigorifique produite Q_evap et l'énergie motrice de la base ${r.cop_basis}.`
            }
          >
            <span className="kpi-hero-label">
              {isOpenCycle ? "COP machine" : `COP (${r.cop_basis})`} <span className="info-dot">ⓘ</span>
            </span>
            <span className="kpi-hero-value">{r.COP == null ? "–" : r.COP.toFixed(3)}</span>
          </div>
          <dl className="metrics">
            {copCycle !== null ? (
              <>
                <dt title="COP cycle = Q_evap / W_comp : performance thermodynamique du compresseur seul, hors pompes de boucle.">
                  COP cycle <span className="info-dot">ⓘ</span>
                </dt>
                <dd>{copCycle.toFixed(3)}</dd>
              </>
            ) : null}
            <dt title="Puissance électrique totale consommée (compresseur + pompes éventuelles).">
              Electric power <span className="info-dot">ⓘ</span>
            </dt>
            <dd>{sig(r.electric_power_W == null ? null : wattsToKilowatts(r.electric_power_W), 3)} kW</dd>
            {compPowerW !== null && pumpPowerW !== null ? (
              <>
                <dt title="Puissance électrique absorbée par le compresseur seul.">
                  Compressor power <span className="info-dot">ⓘ</span>
                </dt>
                <dd>{sig(wattsToKilowatts(compPowerW), 3)} kW</dd>
                <dt title="Puissance électrique cumulée des pompes de circulation / condensat.">
                  Pumps power <span className="info-dot">ⓘ</span>
                </dt>
                <dd>{sig(wattsToKilowatts(pumpPowerW), 3)} kW</dd>
              </>
            ) : null}
            {r.thermal_input_W ? (
              <>
                <dt title="Puissance thermique fournie au générateur de vapeur (cycles thermiques et hybrides).">
                  Thermal input <span className="info-dot">ⓘ</span>
                </dt>
                <dd>{sig(wattsToKilowatts(r.thermal_input_W), 3)} kW</dd>
              </>
            ) : null}
            <dt title="Puissance thermique totale rejetée au condenseur vers le puits chaud.">
              Condenser duty <span className="info-dot">ⓘ</span>
            </dt>
            <dd>{sig(r.flows?.Q_cond_W == null ? null : wattsToKilowatts(r.flows.Q_cond_W), 3)} kW</dd>
            <dt title="Température maximale de la vapeur en sortie du dernier étage de compression.">
              Discharge temperature <span className="info-dot">ⓘ</span>
            </dt>
            <dd>
              {r.discharge_temperature_K == null
                ? "–"
                : `${kelvinToCelsius(r.discharge_temperature_K).toFixed(1)} °C`}
            </dd>
            <dt title="Débit volumique de vapeur aspirée au compresseur (grandeur critique de dimensionnement en R718).">
              Suction volume flow <span className="info-dot">ⓘ</span>
            </dt>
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
