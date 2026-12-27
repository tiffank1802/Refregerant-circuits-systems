/**
 * OpenFLUME reproduit en WASM : la coque historique (barre
 * d'outils + Run, dock cycles à gauche, onglets Model / Setup /
 * Results, canvas circuit) alimentée par le solveur tesrust
 * compilé en WebAssembly — aucun appel au backend Python.
 *
 * Slice WASM-1 : cycle `simple_stage` eau sur backend pur-Rust
 * IF97 de tesrust. Le module WASM (`/tesrust.wasm`) se construit
 * par `scripts/build-tesrust-wasm.sh` ; absent, la page affiche
 * l'instruction au lieu d'inventer des nombres.
 */

import { useCallback, useEffect, useRef, useState } from "react";

import { Icon } from "./openflume/Icons";
import { solveTesrustJson, type TesrustSolveResult } from "../wasm/tesrust";
import {
  interpretSimpleStage,
  simpleStageTesrustNetwork,
  type SimpleStageWasmResult,
} from "../wasm/simpleStage";

export interface OpenFlumeWasmProps {
  /** Retour au Studio. */
  onExit: () => void;
  /** Solveur injectable (tests) ; défaut : module tesrust.wasm. */
  solve?: (payload: unknown) => Promise<TesrustSolveResult>;
}

type Tab = "model" | "setup" | "results";

const TABS: { id: Tab; label: string }[] = [
  { id: "model", label: "Model" },
  { id: "setup", label: "Setup" },
  { id: "results", label: "Results" },
];

function parseInput(raw: string): number | null {
  const value = Number(raw.replace(",", "."));
  return Number.isFinite(value) ? value : null;
}

function fmt(value: number | null, digits = 4): string {
  return value === null ? "—" : value.toFixed(digits);
}

export function OpenFlumeWasm({ onExit, solve }: OpenFlumeWasmProps): React.JSX.Element {
  const solveJson = solve ?? ((payload: unknown) => solveTesrustJson(payload));
  const [tab, setTab] = useState<Tab>("model");
  const [tEvapC, setTEvapC] = useState("5");
  const [tCondC, setTCondC] = useState("45");
  const [qEvapKw, setQEvapKw] = useState("1000");
  const [etaIs, setEtaIs] = useState("0.7");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<SimpleStageWasmResult | null>(null);
  const runToken = useRef(0);

  const run = useCallback(async (): Promise<void> => {
    const token = ++runToken.current;
    const tEvap = parseInput(tEvapC);
    const tCond = parseInput(tCondC);
    const qEvap = parseInput(qEvapKw);
    const eta = parseInput(etaIs);
    if (tEvap === null || tCond === null || qEvap === null || eta === null) {
      setError("Setup: numeric values required (T_evap °C, T_cond °C, Q_evap kW, eta_is).");
      setResult(null);
      return;
    }
    const conditions = {
      T_evap_K: tEvap + 273.15,
      T_cond_K: tCond + 273.15,
      Q_evap_W: qEvap * 1000,
    };
    let payload: Record<string, unknown>;
    try {
      payload = simpleStageTesrustNetwork(conditions, eta);
    } catch (adapterError) {
      setError(adapterError instanceof Error ? adapterError.message : String(adapterError));
      setResult(null);
      return;
    }
    setRunning(true);
    setError(null);
    try {
      const solved = await solveJson(payload);
      if (runToken.current !== token) return;
      if (!solved.ok) {
        setError(`tesrust WASM: ${solved.error}`);
        setResult(null);
        return;
      }
      setResult(interpretSimpleStage(solved, conditions.Q_evap_W));
    } catch (solveError) {
      if (runToken.current !== token) return;
      setError(solveError instanceof Error ? solveError.message : String(solveError));
      setResult(null);
    } finally {
      if (runToken.current === token) setRunning(false);
    }
  }, [tEvapC, tCondC, qEvapKw, etaIs, solveJson]);

  useEffect(() => {
    void run();
    // Premier lancement au montage (comme la coque historique).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const statusPill =
    running ? (
      <span className="of-pill tone-accent">Solving…</span>
    ) : result !== null && result.cop !== null ? (
      <span className="of-pill tone-ok">Converged · ok</span>
    ) : error !== null ? (
      <span className="of-pill tone-error">Error</span>
    ) : (
      <span className="of-pill">Ready</span>
    );

  return (
    <div className="ofwasm-shell">
      <div className="studio-toolbar">
        <strong>OpenFLUME</strong>
        <span className="of-pill">WASM · tesrust</span>
        <span className="studio-toolbar-label">simple_stage (eau, IF97)</span>
        <span className="studio-toolbar-spacer" />
        {statusPill}
        <button type="button" className="of-btn-primary" disabled={running} onClick={() => void run()}>
          <Icon name="play" size={12} /> Run
        </button>
        <button type="button" className="of-btn-secondary" onClick={onExit}>
          Back to Studio
        </button>
      </div>

      {error !== null ? (
        <div className="of-banner-error" role="alert">
          <span>{error}</span>
          <button type="button" className="of-ghost-btn-xs" onClick={() => setError(null)}>
            Dismiss
          </button>
        </div>
      ) : null}

      <div className="ofwasm-body">
        <aside className="ofwasm-dock" aria-label="Cycles (WASM)">
          <div className="studio-palette-group">Cycles — WASM</div>
          <div className="studio-palette-item" aria-current="true">
            simple_stage — vapour compression
          </div>
          <p className="studio-muted">
            Slice WASM-1 : seul simple_stage (eau) est reproduit en WASM. Les autres cycles
            restent dans la Legacy (backend Python).
          </p>
        </aside>

        <main className="ofwasm-main">
          <div className="studio-bottom-tabs" role="tablist" aria-label="OpenFLUME WASM">
            {TABS.map(({ id, label }) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={tab === id}
                className={tab === id ? "studio-bottom-tab is-active" : "studio-bottom-tab"}
                onClick={() => setTab(id)}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "model" ? (
            <div className="ofwasm-canvas">
              {result !== null && result.circuitSvg !== "" ? (
                <div dangerouslySetInnerHTML={{ __html: result.circuitSvg }} />
              ) : (
                <p className="studio-muted">
                  {running ? "Solving…" : "Run to draw the circuit (tesrust P&ID SVG)."}
                </p>
              )}
            </div>
          ) : tab === "setup" ? (
            <div className="ofwasm-setup">
              <label className="studio-toolbar-label">
                T_evap [°C]
                <input aria-label="T_evap [°C]" value={tEvapC} onChange={(e) => setTEvapC(e.target.value)} />
              </label>
              <label className="studio-toolbar-label">
                T_cond [°C]
                <input aria-label="T_cond [°C]" value={tCondC} onChange={(e) => setTCondC(e.target.value)} />
              </label>
              <label className="studio-toolbar-label">
                Q_evap [kW]
                <input aria-label="Q_evap [kW]" value={qEvapKw} onChange={(e) => setQEvapKw(e.target.value)} />
              </label>
              <label className="studio-toolbar-label">
                eta_is (compressor)
                <input aria-label="eta_is" value={etaIs} onChange={(e) => setEtaIs(e.target.value)} />
              </label>
              <button type="button" className="of-btn-primary" disabled={running} onClick={() => void run()}>
                <Icon name="play" size={12} /> Run
              </button>
            </div>
          ) : (
            <div className="ofwasm-results">
              {result === null || result.cop === null ? (
                <p className="studio-muted">No converged result yet — press Run.</p>
              ) : (
                <>
                  <p>
                    COP <strong>{fmt(result.cop, 3)}</strong> · P_work{" "}
                    {fmt(result.electricPower_W !== null ? result.electricPower_W / 1000 : null, 3)} kW ·
                    Q_cond {fmt(result.condenserDuty_W !== null ? result.condenserDuty_W / 1000 : null, 3)} kW ·
                    ṁ {fmt(result.massFlow_kg_per_s, 5)} kg/s
                  </p>
                  <table className="ofwasm-table">
                    <thead>
                      <tr>
                        <th>point</th>
                        <th>ṁ [kg/s]</th>
                        <th>p [bar]</th>
                        <th>h [kJ/kg]</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.points.map((point) => (
                        <tr key={point.label}>
                          <td>{point.label}</td>
                          <td>{fmt(point.m_kg_per_s, 5)}</td>
                          <td>{fmt(point.p_Pa / 1e5, 4)}</td>
                          <td>{fmt(point.h_J_per_kg / 1000, 2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="studio-muted">
                    Points contigus 1..4 (1 sortie évaporateur, 2 refoulement compresseur, 3 sortie condenseur,
                    4 sortie détendeur) — même échelle linéaire que le backend TESPy depuis le débit de référence.
                  </p>
                </>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
