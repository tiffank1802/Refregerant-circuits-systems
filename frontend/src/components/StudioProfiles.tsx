/**
 * Profils de grandeurs le long du circuit (Studio) : les états sont
 * des points de connexion ordonnés par le flux (parcours
 * `computeBranches`, jamais par nom), positionnés à leur abscisse
 * curviligne sur le tracé dessiné — aucune valeur n'est inventée à
 * l'intérieur d'un composant : entre deux connexions, le trait relie
 * simplement les deux points d'état voisins. Au clic sur un tuyau,
 * seule sa branche (le chemin complet qui le contient) est tracée ;
 * sans sélection, toutes les branches sont réduites en évidence.
 * Grandeur au choix parmi les propriétés rapportées par le backend
 * (descripteurs `CONNECTION_QUANTITIES` de `units.ts` — propriétés
 * CoolProp dérivées incluses, absentes quand indéfinies : le point
 * est alors omis, jamais zéro). Le survol d'un point surligne la
 * connexion sur le schéma via la sélection du Studio, et
 * réciproquement. Exports SVG/CSV. Aucune valeur n'est rendue sans
 * résolution ``ok`` (l'appelant passe alors des valeurs vides).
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

export interface ConnectionLengths {
  /** Longueur totale du tracé dessiné de la connexion. */
  total: number;
  /** Distance du départ du tracé au point d'état (milieu du tuyau). */
  mid: number;
}

export interface StudioProfilesProps {
  branches: CircuitBranch[];
  values: Readonly<Record<string, Readonly<Record<string, number | string | null>>>>;
  /** Longueurs dessinées par connexion (abscisse curviligne) ; repli sur l'indice si absent. */
  lengths?: Readonly<Record<string, ConnectionLengths>> | undefined;
  selectedConnectionId: string | null;
  onSelectConnection: (id: string | null) => void;
}

interface ProfilePoint {
  connectionId: string;
  /** Rang dans la branche (ordre de flux). */
  step: number;
  /** Abscisse curviligne le long du chemin dessiné. */
  dist: number;
  siValue: number;
  displayValue: number;
}

export function StudioProfiles({
  branches,
  values,
  lengths,
  selectedConnectionId,
  onSelectConnection,
}: StudioProfilesProps): React.JSX.Element {
  const [quantityKey, setQuantityKey] = useState<string>("p");
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const savedSelection = useRef<string | null | undefined>(undefined);

  const numericAt = (connectionId: string, key: string): number | null => {
    const raw = values[connectionId]?.[key];
    return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
  };

  const available = useMemo(
    () =>
      CONNECTION_QUANTITIES.filter((q) =>
        branches.some((b) => b.connectionIds.some((id) => numericAt(id, q.key) !== null)),
      ),
    // numericAt est stable par structure (valeurs en dépendance).
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [branches, values],
  );
  const quantity: ConnectionQuantity | undefined =
    available.find((q) => q.key === quantityKey) ?? available[0];

  // Branche focalisée par le tuyau cliqué, sinon toutes les branches.
  const focusIndex =
    selectedConnectionId !== null
      ? branches.findIndex((b) => b.connectionIds.includes(selectedConnectionId))
      : -1;

  const series = useMemo(() => {
    if (quantity === undefined) return [] as ProfilePoint[][];
    return branches.map((branch) => {
      const points: ProfilePoint[] = [];
      let offset = 0;
      branch.connectionIds.forEach((connectionId, step) => {
        const len = lengths?.[connectionId];
        const si = numericAt(connectionId, quantity.key);
        if (si !== null) {
          points.push({
            connectionId,
            step,
            dist: offset + (lengths !== undefined ? Math.min(len?.mid ?? 0, len?.total ?? 0) : step),
            siValue: si,
            displayValue: quantity.toDisplay(si),
          });
        }
        offset += lengths !== undefined ? (len?.total ?? 0) : 1;
      });
      return points;
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [branches, quantity, values, lengths]);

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

  const shownIndexes =
    focusIndex >= 0
      ? [focusIndex]
      : branches.map((_, index) => index);

  const shownPoints = shownIndexes.flatMap((i) => series[i] ?? []);
  const allValues = shownPoints.map((p) => p.displayValue);
  const dataMin = allValues.length > 0 ? Math.min(...allValues) : 0;
  const dataMax = allValues.length > 0 ? Math.max(...allValues) : 1;
  const ticks = niceTicks(dataMin, dataMax);
  let yMin = ticks[0] ?? dataMin;
  let yMax = ticks[ticks.length - 1] ?? dataMax;
  if (yMin === yMax) {
    yMin -= 1;
    yMax += 1;
  }
  const allDist = shownPoints.map((p) => p.dist);
  const xMinRaw = allDist.length > 0 ? Math.min(...allDist) : 0;
  const xMaxRaw = allDist.length > 0 ? Math.max(...allDist) : 1;
  const xTicks = niceTicks(xMinRaw, xMaxRaw);
  const xMin = xTicks[0] ?? xMinRaw;
  const xMax = (xTicks[xTicks.length - 1] ?? xMaxRaw) === xMin ? xMin + 1 : (xTicks[xTicks.length - 1] ?? xMaxRaw);
  const xFor = (dist: number): number =>
    MARGIN.left + ((dist - xMin) / (xMax - xMin)) * PLOT_W;
  const yFor = (value: number): number =>
    MARGIN.top + ((yMax - value) / (yMax - yMin)) * PLOT_H;

  const exportSvg = (): void => {
    const node = document.getElementById("studio-profiles-svg");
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
    const lines = [`branch,step,connection,distance,${quantity.key} (${quantity.unit})`];
    shownIndexes.forEach((branchIndex) => {
      for (const point of series[branchIndex]!) {
        lines.push(
          `${branches[branchIndex]!.id},${point.step},${point.connectionId},${point.dist},${point.displayValue}`,
        );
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
        {shownIndexes.map((branchIndex) => {
          const branch = branches[branchIndex]!;
          const color =
            focusIndex >= 0 ? ACCENT : CATEGORICAL_SERIES[branchIndex % CATEGORICAL_SERIES.length]!;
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
        id="studio-profiles-svg"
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
        {xTicks.map((tick) => (
          <text
            key={tick}
            x={xFor(tick)}
            y={VIEW_H - 26}
            textAnchor="middle"
            fontSize="11"
            fill="#4b5563"
          >
            {formatTick(tick)}
          </text>
        ))}
        <text
          x={MARGIN.left + PLOT_W}
          y={VIEW_H - 12}
          textAnchor="end"
          fontSize="11"
          fill="#4b5563"
        >
          distance along path
        </text>
        {shownIndexes.map((branchIndex) => {
          const points = series[branchIndex]!;
          const color =
            focusIndex >= 0 ? ACCENT : CATEGORICAL_SERIES[branchIndex % CATEGORICAL_SERIES.length]!;
          return (
            <g key={branches[branchIndex]!.id}>
              {points.slice(1).map((point, i) => {
                const prev = points[i]!;
                if (point.step !== prev.step + 1) return null;
                return (
                  <line
                    key={`${prev.connectionId}-${point.connectionId}`}
                    x1={xFor(prev.dist)}
                    y1={yFor(prev.displayValue)}
                    x2={xFor(point.dist)}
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
                    cx={xFor(point.dist)}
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
      {focusIndex >= 0 ? (
        <p className="studio-muted">
          Path of <span className="studio-mono">{selectedConnectionId}</span> — connection states
          in flow order; nothing is interpolated inside components.
        </p>
      ) : null}
    </div>
  );
}
