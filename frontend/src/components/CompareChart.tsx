/**
 * Graphique en barres SVG de la page Comparative : une barre par
 * configuration ``ok``, groupes par base (les COP de bases différentes
 * ne sont jamais classés ensemble — échelle propre à chaque groupe),
 * animation de croissance à l'ouverture, export SVG autonome. Les
 * configurations non-``ok`` sont exclues et comptées, jamais tracées.
 */

import { useRef } from "react";

import { CATEGORICAL_SERIES } from "../state/tokens";
import { download } from "./StudioDiagram";

export interface CompareChartBar {
  label: string;
  value: number;
  formatted: string;
}

export interface CompareChartGroup {
  basis: string;
  bars: CompareChartBar[];
}

interface CompareChartProps {
  title: string;
  groups: CompareChartGroup[];
  excludedCount: number;
}

const W = 760;
const LABEL_W = 196;
const VALUE_W = 72;
const PAD = 10;
const BAR_H = 18;
const BAR_GAP = 5;
const GROUP_HEAD = 20;
const GROUP_GAP = 16;
const TRACK_W = W - LABEL_W - PAD - VALUE_W;
const INK = "#e8eaed";
const MUTED = "#9aa3ad";

function truncate(label: string, max = 30): string {
  return label.length > max ? `${label.slice(0, max - 1)}…` : label;
}

export function CompareChart({ title, groups, excludedCount }: CompareChartProps): React.JSX.Element {
  const svgRef = useRef<SVGSVGElement | null>(null);

  const height =
    groups.reduce((acc, g) => acc + GROUP_HEAD + g.bars.length * (BAR_H + BAR_GAP), 0) +
    Math.max(0, groups.length - 1) * GROUP_GAP +
    8;

  const exportSvg = (): void => {
    const node = svgRef.current;
    if (node === null) return;
    const clone = node.cloneNode(true) as SVGSVGElement;
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", String(W));
    clone.setAttribute("height", String(height));
    const slug = title.toLowerCase().replaceAll(/[^a-z0-9]+/g, "-").replaceAll(/^-|-$/g, "");
    download(
      `comparison-${slug || "chart"}.svg`,
      new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml" }),
    );
  };

  let y = 8;
  return (
    <div className="of-chart-block">
      <div className="of-chart-head">
        <h3>{title}</h3>
        <button
          type="button"
          className="of-btn-secondary"
          disabled={groups.length === 0}
          onClick={exportSvg}
        >
          SVG
        </button>
      </div>
      {groups.length === 0 ? (
        <p className="of-muted">No ok configuration to chart.</p>
      ) : (
        <svg
          ref={svgRef}
          viewBox={`0 0 ${W} ${height}`}
          width="100%"
          role="img"
          aria-label={title}
        >
          <title>{title}</title>
          <rect x="0" y="0" width={W} height={height} fill="#0b0e13" />
          {groups.map((group, groupIndex) => {
            const color = CATEGORICAL_SERIES[groupIndex % CATEGORICAL_SERIES.length]!;
            const max = Math.max(...group.bars.map((b) => b.value), 1e-9);
            const groupTop = y;
            y += GROUP_HEAD + group.bars.length * (BAR_H + BAR_GAP) + GROUP_GAP;
            return (
              <g key={group.basis}>
                <text x={LABEL_W + PAD} y={groupTop + 13} fontSize="11" fill={MUTED}>
                  {`Basis: ${group.basis}`}
                </text>
                {group.bars.map((bar, barIndex) => {
                  const barY = groupTop + GROUP_HEAD + barIndex * (BAR_H + BAR_GAP);
                  const barW = Math.max(2, (bar.value / max) * TRACK_W);
                  return (
                    <g key={bar.label}>
                      <text x={LABEL_W} y={barY + BAR_H - 5} textAnchor="end" fontSize="11" fill={INK}>
                        {truncate(bar.label)}
                      </text>
                      <rect
                        className="of-chart-bar"
                        x={LABEL_W + PAD}
                        y={barY}
                        width={barW}
                        height={BAR_H}
                        rx="4"
                        fill={color}
                        style={{ animationDelay: `${groupIndex * 120 + barIndex * 55}ms` }}
                      />
                      <text
                        x={LABEL_W + PAD + barW + 8}
                        y={barY + BAR_H - 5}
                        fontSize="11"
                        fill={INK}
                      >
                        {bar.formatted}
                      </text>
                    </g>
                  );
                })}
              </g>
            );
          })}
        </svg>
      )}
      {groups.length > 1 ? (
        <p className="of-muted">Scaled within each basis group.</p>
      ) : null}
      {excludedCount > 0 ? (
        <p className="of-muted">{excludedCount} non-ok configuration(s) excluded.</p>
      ) : null}
    </div>
  );
}
