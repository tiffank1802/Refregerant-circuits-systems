/**
 * Barre d'état inférieure OpenFLUME (hauteur 24 px, LAYER_01, texte 12 px).
 * Affiche l'état de convergence (sans jamais afficher de valeur numérique si
 * status !== "ok" — règle 14), le fluide actif, le modèle d'éjecteur branché,
 * la durée du calcul et le contrat v1.1.
 */

import type { TopologySpec } from "../../api/client";
import { activeEjectorLabel, shortEjectorBadge } from "../../state/cyclesCatalog";
import { useAppStore } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { Icon } from "./Icons";

export interface StatusBarProps {
  spec: TopologySpec | null;
}

export function StatusBar({ spec }: StatusBarProps): React.JSX.Element {
  const phase = useAppStore((s) => s.phase);
  const error = useAppStore((s) => s.error);
  const result = useAppStore((s) => s.result);
  const params = useAppStore((s) => s.params);
  const lastRunMs = useAppStore((s) => s.lastRunMs);

  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);
  const setInspectorOpen = useWorkspaceStore((s) => s.setInspectorOpen);

  let statusTone: "ok" | "loading" | "warn" | "error" | "neutral" = "neutral";
  let statusText = "Ready · Run to solve";
  let warningCount = 0;

  if (phase === "loading") {
    statusTone = "loading";
    statusText = "Solving cycle…";
  } else if (phase === "error" || error !== null) {
    statusTone = "error";
    statusText = error?.kind === "network" ? "Backend unreachable" : `Error · ${error?.code ?? "rejected"}`;
  } else if (result !== null) {
    const r = result.result;
    warningCount = r.warnings.length + (result.criteria?.warnings.length ?? 0);
    if (r.status === "ok") {
      statusTone = "ok";
      statusText = `Converged · ok${lastRunMs !== null ? ` · ${lastRunMs} ms` : ""}`;
    } else if (r.status === "infeasible") {
      statusTone = "error";
      statusText = "Infeasible · check reason";
    } else if (r.status === "not_converged") {
      statusTone = "warn";
      statusText = "Not converged";
    } else {
      statusTone = "error";
      statusText = `Status · ${r.status}`;
    }
  }

  const ejLabel = activeEjectorLabel(spec, params, result);
  const ejBadge = shortEjectorBadge(ejLabel);

  return (
    <footer className="of-statusbar" role="contentinfo">
      <div className="of-statusbar-left">
        <button
          type="button"
          className={`of-status-item tone-${statusTone}`}
          onClick={() => setActiveTab("results")}
          title="Open Results view"
        >
          <span className="of-status-dot" />
          <span>{statusText}</span>
        </button>

        <button
          type="button"
          className={warningCount > 0 ? "of-status-item tone-warn" : "of-status-item"}
          onClick={() => setInspectorOpen(true)}
          title="Inspect diagnostics and warnings"
        >
          <Icon name={warningCount > 0 ? "warning" : "info"} size={13} />
          <span>{warningCount} {warningCount === 1 ? "warning" : "warnings"}</span>
        </button>

        <button
          type="button"
          className="of-status-item"
          onClick={() => setActiveTab("setup")}
          title="Working fluid and cycle setup"
        >
          <span>Water · R718 · Steady</span>
        </button>

        {ejBadge !== null ? (
          <button
            type="button"
            className="of-status-item tone-accent"
            onClick={() => {
              setInspectorOpen(true);
              setActiveTab("model");
            }}
            title="Active ejector model (click to inspect or switch in Inspector)"
          >
            <Icon name="ejector" size={13} />
            <span>{ejBadge}</span>
          </button>
        ) : null}
      </div>

      <div className="of-statusbar-right">
        <span className="of-status-static">Units: SI API · °C / kPa / kW UI</span>
        <span className="of-status-sep" />
        <span className="of-status-static">Contract v1.1</span>
      </div>
    </footer>
  );
}
