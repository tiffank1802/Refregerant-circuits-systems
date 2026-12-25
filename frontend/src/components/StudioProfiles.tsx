/**
 * Profils de grandeurs le long du circuit (Studio) : une série par
 * branche, connexions ordonnées par le graphe (parcours
 * `computeBranches`, jamais par nom), grandeur au choix parmi celles
 * présentes dans les résultats (descripteurs `CONNECTION_QUANTITIES`
 * de `units.ts` — conversions et formats centralisés). Le survol d'un
 * point surligne la connexion sur le schéma via la sélection du
 * Studio, et réciproquement ; la sélection d'origine est restaurée à
 * la sortie du survol. Exports SVG/CSV. Aucune valeur n'est rendue
 * sans résolution ``ok`` (l'appelant passe alors des valeurs vides).
 */

import { useMemo, useRef, useState } from "react";

import type { CircuitBranch } from "../state/branches";
import { CATEGORICAL_SERIES } from "../state/tokens";
import { CONNECTION_QUANTITIES, type ConnectionQuantity } from "../units";
import { download, formatTick, niceTicks, VIEW_H, VIEW_W } from "./StudioDiagram";

const MARGIN = { top: 36, right: 16, bottom: 44, left: 66 };
const PLOT_W = VIEW_W - MARGIN.left - MARGIN.right;
const PLOT_H = VIEW_H - MARGIN.top - MARGIN.bottom;
const ACCENT = "#2563eb";

export interface StudioProfilesProps {
  branches: CircuitBranch[];
  values: Readonly<Record<string, Readonly<Record<string, number | null>>>>;
  selectedConnectionId: string | null;
  onSelectConnection: (id: string | null) => void;
}

interface ProfilePoint {
  connectionId: string;
  step: number;
  siValue: number;
  displayValue: number;
}

export function StudioProfiles({
  branches,
  values,
  selectedConnectionId,
  onSelectConnection,
}: StudioProfilesProps): React.JSX.Element {
  const [quantityKey, setQuantityKey] = useState<string>("p");
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const savedSelection = useRef<string | null | undefined>(undefined);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const available = useMemo(
    () =>
      CONNECTION_QUANTITIES.filter((q) =>
        branches.some((b) => b.connectionIds.some((id) => values[id]?.[q.key] != null)),
      ),
    [branches, values],
  );
  const quantity: ConnectionQuantity | undefined =
    available.find((q) => q.key === quantityKey) ?? available[0];

  const series = useMemo(() => {
    if (quantity === undefined) return [] as ProfilePoint[][];
    return branches.map((branch) =>
      branch.connectionIds
        .map((connectionId, step) => {
          const si = values[connectionId]?.[quantity.key];
          return si == null
            ? null
            : { connectionId, step, siValue: si, displayValue: quantity.toDisplay(si) };
        })
        .filter((p): p is ProfilePoint => p !== null),
    );
  }, [branches, quantity, values]);

  const activeId = hoveredId ?? selectedConnectionId;

  const enterPoint = (id: string): void => {
    if (savedSelection.current === undefined) savedSelection.current = selectedConnectionId;
    setHoveredId(id);
    onSelectConnection(id);
  };
  const leavePoint = (): void => {
    if (savedSelection.current !== undefined) {
      onSelectConnection(savedSelection.current);
      savedSelection.current = undefined;
    }
    setHoveredId(null);
  };
  const clickPoint = (id: string): void => {
    savedSelection.current = undefined;
    setHoveredId(null);
    onSelectConnection(id);
  };

  if (branches.length === 0) {
    return <p className="studio-muted">No circuit loaded.</p>;
  }
  if (quantity === undefined) {
    return <p className="studio-muted">Run Solve to see connection profiles.</p>;
  }

  const allValues = series.flatMap((s) => s.map((p) => p.displayValue));
  const dataMin = allValues.length > 0 ? Math.min(...allValues) : 0;
  const dataMax = allValues.length > 0 ? Math.max(...allValues) : 1;
  const ticks = niceTicks(dataMin, dataMax);
  let yMin = ticks[0] ?? dataMin;
  let yMax = ticks[ticks.length - 1] ?? dataMax;
  if (yMin === yMax) {
    yMin -= 1;
    yMax += 1;
  }
  const maxStep = Math.max(0, ...branches.map((b) => b.connectionIds.length - 1));
  const xFor = (step: number): number =>
    maxStep === 0 ? MARGIN.left + PLOT_W / 2 : MARGIN.left + (PLOT_W * step) / maxStep;
  const yFor = (value: number): number =>
    MARGIN.top + ((yMax - value) / (yMax - yMin)) * PLOT_H;

  const exportSvg = (): void => {
    const node = svgRef.current;
    if (node === null) return;
    const clone = node.cloneNode(true) as SVGSVGElement;
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", String(VIEW_W));
    clone.setAttribute("height", String(VIEW_H));
    download(
      `profiles-${quantity.key}.svg`,
      new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml" }),
    );
  };

  const exportCsv = (): void => {
    const lines = [`branch,step,connection,${quantity.key} (${quantity.unit})`];
    branches.forEach((branch, branchIndex) => {
      for (const point of series[branchIndex]!) {
        lines.push(`${branch.id},${point.step},${point.connectionId},${point.displayValue}`);
      }
    });
    download(`profiles-${quantity.key}.csv`, new Blob([lines.join("\n")], { type: "text/csv" }));
  };

  return (
    <div className="studio-profiles">
      <div className="studio-profiles-controls">
        <label className="studio-profiles-quantity">
          Quantity
          <select value={quantity.key} onChange={(e) => setQuantityKey(e.target.value)}>
            {available.map((q) => (
              <option key={q.key} value={q.key}>
                {q.label} [{q.unit}]
              </option>
            ))}
          </select>
        </label>
        <div className="studio-profiles-actions">
          <button type="button" onClick={exportSvg}>
            SVG
          </button>
          <button type="button" onClick={exportCsv}>
            CSV
          </button>
        </div>
      </div>

      <ul className="studio-profiles-legend" aria-label="Branches">
        {branches.map((branch, index) => {
          const color = CATEGORICAL_SERIES[index % CATEGORICAL_SERIES.length]!;
          const first = branch.connectionIds[0]!;
          const last = branch.connectionIds[branch.connectionIds.length - 1]!;
          return (
            <li key={branch.id}>
              <span className="studio-profiles-swatch" style={{ background: color }} />
              {branch.connectionIds.length > 1 ? `${first} … ${last}` : first}
            </li>
          );
        })}
      </ul>

      <svg
        ref={svgRef}
        className="studio-profiles-svg"
        viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
        role="img"
        aria-label={`Connection ${quantity.label} profile along the circuit`}
      >
        <title>{`Connection ${quantity.label} along the circuit`}</title>
        <rect x="0" y="0" width={VIEW_W} height={VIEW_H} fill="#ffffff" />
        {ticks.map((tick) => (
          <g key={tick}>
            <line
              x1={MARGIN.left}
              x2={MARGIN.left + PLOT_W}
              y1={yFor(tick)}
              y2={yFor(tick)}
              stroke="#e5e7eb"
              strokeWidth="1"
            />
            <text x={MARGIN.left - 8} y={yFor(tick) + 4} textAnchor="end" fontSize="11" fill="#4b5563">
              {formatTick(tick)}
            </text>
          </g>
        ))}
        <text x={MARGIN.left} y={22} fontSize="12" fill="#111827">
          {`${quantity.label} [${quantity.unit}]`}
        </text>
        <text
          x={MARGIN.left + PLOT_W}
          y={VIEW_H - 12}
          textAnchor="end"
          fontSize="11"
          fill="#4b5563"
        >
          step along branch
        </text>
        {series.map((points, branchIndex) => {
          const color = CATEGORICAL_SERIES[branchIndex % CATEGORICAL_SERIES.length]!;
          return (
            <g key={branches[branchIndex]!.id}>
              {points.slice(1).map((point, i) => {
                const prev = points[i]!;
                if (point.step !== prev.step + 1) return null;
                return (
                  <line
                    key={`${prev.connectionId}-${point.connectionId}`}
                    x1={xFor(prev.step)}
                    y1={yFor(prev.displayValue)}
                    x2={xFor(point.step)}
                    y2={yFor(point.displayValue)}
                    stroke={color}
                    strokeWidth="2"
                  />
                );
              })}
              {points.map((point) => {
                const active = point.connectionId === activeId;
                return (
                  <circle
                    key={point.connectionId}
                    className="studio-profiles-point"
                    cx={xFor(point.step)}
                    cy={yFor(point.displayValue)}
                    r={active ? 6 : 4}
                    fill={color}
                    stroke={active ? ACCENT : "#ffffff"}
                    strokeWidth={active ? 2.5 : 1.2}
                    tabIndex={0}
                    role="button"
                    aria-label={`${point.connectionId}: ${quantity.format(point.siValue)} ${quantity.unit}`}
                    onMouseEnter={() => enterPoint(point.connectionId)}
                    onMouseLeave={leavePoint}
                    onFocus={() => enterPoint(point.connectionId)}
                    onBlur={leavePoint}
                    onClick={() => clickPoint(point.connectionId)}
                  >
                    <title>{`${point.connectionId} · ${quantity.label} = ${quantity.format(point.siValue)} ${quantity.unit}`}</title>
                  </circle>
                );
              })}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
