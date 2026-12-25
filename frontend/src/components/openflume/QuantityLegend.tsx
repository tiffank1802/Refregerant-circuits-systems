/**
 * Sélecteur de grandeur et barre de dégradé continue OpenFLUME pour l'en-tête
 * du canvas (None / P / T / ṁ / x + échelle log pour P + légende Viridis /
 * Cool-Warm / Magma).
 */

import { computeQuantityDomain } from "../../state/canvasColor";
import {
  colorMapForQuantity,
  colormapCssGradient,
  type QuantityKey,
} from "../../state/tokens";
import { useWorkspaceStore } from "../../state/workspaceStore";
import type { SimulateResponse } from "../../api/client";

const OPTIONS: { key: QuantityKey; short: string; title: string }[] = [
  { key: "none", short: "Off", title: "Default component colors" },
  { key: "P", short: "P", title: "Pressure (log scale, Viridis)" },
  { key: "T", short: "T", title: "Temperature (cool-warm)" },
  { key: "m", short: "ṁ", title: "Mass flow (Viridis)" },
  { key: "x", short: "x", title: "Vapor quality (Magma)" },
];

export interface QuantityLegendProps {
  response: SimulateResponse | null;
}

export function QuantityLegend({ response }: QuantityLegendProps): React.JSX.Element {
  const colorBy = useWorkspaceStore((s) => s.colorBy);
  const logScale = useWorkspaceStore((s) => s.logScale);
  const setColorBy = useWorkspaceStore((s) => s.setColorBy);
  const setLogScale = useWorkspaceStore((s) => s.setLogScale);

  const domain = computeQuantityDomain(response, colorBy, logScale);
  const mapKind = colorMapForQuantity(colorBy);
  const supportsLog = colorBy === "P" || colorBy === "m";

  return (
    <div className="of-qlegend" aria-label="Colour canvas by quantity">
      <span className="of-qlegend-title">Colour:</span>
      <div className="of-segmented" role="radiogroup" aria-label="Color quantity">
        {OPTIONS.map((opt) => {
          const active = colorBy === opt.key;
          return (
            <button
              key={opt.key}
              type="button"
              role="radio"
              aria-checked={active}
              className={active ? "of-seg-btn active" : "of-seg-btn"}
              onClick={() => setColorBy(opt.key)}
              title={opt.title}
            >
              {opt.short}
            </button>
          );
        })}
      </div>

      {colorBy !== "none" ? (
        <div className="of-colorbar-wrap">
          {domain.hasData ? (
            <>
              <span className="of-colorbar-val">{domain.displayMin}</span>
              <div
                className="of-colorbar"
                style={{ backgroundImage: colormapCssGradient(mapKind) }}
                title={`${colorBy}: ${domain.displayMin} – ${domain.displayMax} ${domain.unit}${logScale && supportsLog ? " (log)" : ""}`}
              />
              <span className="of-colorbar-val">
                {domain.displayMax}
                {domain.unit ? ` ${domain.unit}` : ""}
              </span>
              {supportsLog ? (
                <button
                  type="button"
                  className={logScale ? "of-log-btn active" : "of-log-btn"}
                  onClick={() => setLogScale(!logScale)}
                  title={logScale ? "Logarithmic scale active — click for linear" : "Linear scale — click for logarithmic"}
                >
                  {logScale ? "log" : "lin"}
                </button>
              ) : null}
            </>
          ) : (
            <span className="of-colorbar-empty">No numeric result</span>
          )}
        </div>
      ) : null}
    </div>
  );
}
