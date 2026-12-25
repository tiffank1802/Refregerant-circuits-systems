/**
 * Diagramme thermodynamique p-h en thème sombre OpenFLUME (fond #000000,
 * grille discrète, palette catégorielle CVD-safe IBM Carbon).
 *
 * Règle 13 : segments dérivés exclusivement du graphe servi par le backend.
 * Règle 14 : aucune valeur numérique affichée si result.status !== "ok".
 */

import type { SaturationOut, SimulateResponse, StatePointOut } from "../api/client";
import { TOKENS } from "../state/tokens";
import {
  jPerKgToKjPerKg,
  kelvinToCelsius,
  pascalToKilopascal,
} from "../units";
import { buildDiagramSegments, phaseLabel, segmentColor } from "./diagramSegments";

export interface PhDiagramProps {
  response: SimulateResponse | null;
  saturation: SaturationOut | null;
  expanded?: boolean;
  compact?: boolean;
  highlightRole?: string | null;
  onExpand?: () => void;
}

const M = { top: 14, right: 18, bottom: 36, left: 58 };

const DARK_SEGMENT_COLORS: Partial<Record<string, string>> = {
  compressor: "#33b1ff",
  condenser: "#fa4d56",
  intercooler: "#ff9230",
  evaporator: "#08bdba",
  generator: "#d2a106",
  expansion_valve: "#a2a9b0",
  pump: "#8a3ffc",
  ejector: "#ff7eb6",
  flash_tank: "#d4bbff",
  separator: "#d4bbff",
};

function darkSegmentColor(nodeType: Parameters<typeof segmentColor>[0]): string {
  return DARK_SEGMENT_COLORS[nodeType] ?? segmentColor(nodeType);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function formatTick(value: number): string {
  if (!Number.isFinite(value)) return "–";
  const abs = Math.abs(value);
  if (abs !== 0 && (abs >= 10000 || abs < 0.01)) return value.toExponential(0);
  if (abs >= 100) return value.toFixed(0);
  if (abs >= 10) return Number(value.toFixed(1)).toString();
  if (abs >= 1) return Number(value.toFixed(2)).toString();
  return Number(value.toPrecision(2)).toString();
}

function extent(values: number[]): { min: number; max: number } {
  let min = values[0] ?? 0;
  let max = values[0] ?? 1;
  for (const v of values) {
    if (v < min) min = v;
    if (v > max) max = v;
  }
  if (min === max) {
    const span = Math.abs(min) > 0 ? Math.abs(min) * 0.1 : 1;
    return { min: min - span, max: max + span };
  }
  const pad = (max - min) * 0.06;
  return { min: min - pad, max: max + pad };
}

function niceLinearTicks(min: number, max: number, targetCount = 6): number[] {
  const span = max - min;
  if (!(span > 0)) return [min];
  const rawStep = span / Math.max(2, targetCount - 1);
  const mag = Math.pow(10, Math.floor(Math.log10(rawStep)));
  const norm = rawStep / mag;
  const step = norm <= 1.5 ? mag : norm <= 3.5 ? 2 * mag : norm <= 7.5 ? 5 * mag : 10 * mag;
  const first = Math.ceil(min / step) * step;
  const major: number[] = [];
  for (let v = first; v <= max + step * 1e-6; v += step) major.push(Number(v.toPrecision(10)));
  return major;
}

function niceLogTicks(logMin: number, logMax: number): number[] {
  const dMin = Math.floor(logMin);
  const dMax = Math.ceil(logMax);
  const major: number[] = [];
  for (let d = dMin; d <= dMax; d += 1) {
    if (d >= logMin - 1e-6 && d <= logMax + 1e-6) major.push(d);
  }
  if (major.length < 2) return [logMin, (logMin + logMax) / 2, logMax];
  return major;
}

function hasPointFields(
  sp: StatePointOut,
): sp is StatePointOut & { h_J_per_kg: number; P_Pa: number; s_J_per_kgK: number; T_K: number } {
  return (
    isFiniteNumber(sp.h_J_per_kg) &&
    isFiniteNumber(sp.P_Pa) &&
    isFiniteNumber(sp.s_J_per_kgK) &&
    isFiniteNumber(sp.T_K)
  );
}

export function PhDiagram({
  response,
  saturation,
  expanded = false,
  compact = false,
  highlightRole = null,
  onExpand,
}: PhDiagramProps): React.JSX.Element {
  const w = expanded ? 760 : 520;
  const h = compact ? 176 : expanded ? 440 : 310;
  const showHeader = !compact;

  let body: React.JSX.Element;
  if (response === null) {
    body = <div className="of-plot-placeholder">Run simulation to plot the p-h diagram.</div>;
  } else if (response.result.status !== "ok") {
    // Règle 14 : jamais de valeur numérique si status !== "ok".
    body = (
      <div className="of-plot-placeholder tone-err">
        <strong>Status: {response.result.status}</strong>
        <span>{response.result.reason ?? "No valid thermodynamic state points."}</span>
      </div>
    );
  } else if (saturation === null) {
    body = <div className="of-plot-placeholder">Water saturation curve unavailable.</div>;
  } else {
    const plotW = w - M.left - M.right;
    const plotH = h - M.top - M.bottom;
    const points = response.result.state_points.filter(hasPointFields);

    const domeLiquid: { x: number; y: number }[] = [];
    const domeVapor: { x: number; y: number }[] = [];
    const n = Math.min(
      saturation.P_Pa.length,
      saturation.hf_J_per_kg.length,
      saturation.hg_J_per_kg.length,
    );
    for (let i = 0; i < n; i += 1) {
      const pPa = saturation.P_Pa[i];
      const hf = saturation.hf_J_per_kg[i];
      const hg = saturation.hg_J_per_kg[i];
      if (!isFiniteNumber(pPa) || !isFiniteNumber(hf) || !isFiniteNumber(hg) || pPa <= 0) continue;
      const pKpa = pascalToKilopascal(pPa);
      if (!isFiniteNumber(pKpa) || pKpa <= 0) continue;
      domeLiquid.push({ x: jPerKgToKjPerKg(hf), y: Math.log10(pKpa) });
      domeVapor.push({ x: jPerKgToKjPerKg(hg), y: Math.log10(pKpa) });
    }

    const pointXY: { sp: StatePointOut; x: number; y: number }[] = [];
    for (const sp of points) {
      const pKpa = pascalToKilopascal(sp.P_Pa);
      const x = jPerKgToKjPerKg(sp.h_J_per_kg);
      const y = pKpa > 0 ? Math.log10(pKpa) : Number.NaN;
      if (isFiniteNumber(x) && isFiniteNumber(y)) pointXY.push({ sp, x, y });
    }

    const xValues = [...domeLiquid.map((p) => p.x), ...domeVapor.map((p) => p.x), ...pointXY.map((p) => p.x)];
    const yValues = [...domeLiquid.map((p) => p.y), ...domeVapor.map((p) => p.y), ...pointXY.map((p) => p.y)];

    if (xValues.length === 0 || yValues.length === 0) {
      body = <div className="of-plot-placeholder">No plottable state points.</div>;
    } else {
      const xExt = extent(xValues);
      const yExt = extent(yValues);
      const xTicks = niceLinearTicks(xExt.min, xExt.max, expanded ? 9 : 6);
      const yTicks = niceLogTicks(yExt.min, yExt.max);
      const sx = (x: number): number => M.left + ((x - xExt.min) / (xExt.max - xExt.min)) * plotW;
      const sy = (y: number): number => M.top + plotH - ((y - yExt.min) / (yExt.max - yExt.min)) * plotH;

      const domeParts: string[] = [];
      domeLiquid.forEach((p, i) => domeParts.push(`${i === 0 ? "M" : "L"} ${sx(p.x).toFixed(1)} ${sy(p.y).toFixed(1)}`));
      for (let i = domeVapor.length - 1; i >= 0; i -= 1) {
        const p = domeVapor[i];
        if (p) domeParts.push(`L ${sx(p.x).toFixed(1)} ${sy(p.y).toFixed(1)}`);
      }
      if (domeParts.length > 0) domeParts.push("Z");
      const domePath = domeParts.join(" ");

      const byRole = new Map(pointXY.map((p) => [p.sp.role, p]));
      const segments = buildDiagramSegments(response.graph, points);

      body = (
        <svg viewBox={`0 0 ${w} ${h}`} className="of-plot-svg" role="img" aria-label="p-h diagram">
          <rect x={0} y={0} width={w} height={h} fill="#000000" />
          {xTicks.map((t) => {
            const x = sx(t);
            return (
              <g key={`xt-${t}`}>
                <line x1={x} y1={M.top} x2={x} y2={M.top + plotH} stroke={TOKENS.diagramGridMinor} strokeWidth={1} />
                <text x={x} y={M.top + plotH + 15} textAnchor="middle" fontSize="10" fill={TOKENS.textSecondary}>
                  {formatTick(t)}
                </text>
              </g>
            );
          })}
          {yTicks.map((t) => {
            const y = sy(t);
            return (
              <g key={`yt-${t}`}>
                <line x1={M.left} y1={y} x2={M.left + plotW} y2={y} stroke={TOKENS.diagramGridMinor} strokeWidth={1} />
                <text x={M.left - 7} y={y + 3} textAnchor="end" fontSize="10" fill={TOKENS.textSecondary}>
                  {formatTick(Math.pow(10, t))}
                </text>
              </g>
            );
          })}
          <line x1={M.left} y1={M.top} x2={M.left} y2={M.top + plotH} stroke="rgba(84,84,88,0.6)" strokeWidth={1} />
          <line x1={M.left} y1={M.top + plotH} x2={M.left + plotW} y2={M.top + plotH} stroke="rgba(84,84,88,0.6)" strokeWidth={1} />
          <text x={M.left + plotW / 2} y={h - 5} textAnchor="middle" fontSize="10.5" fill={TOKENS.textSecondary}>
            h (kJ/kg)
          </text>
          <text
            x={13}
            y={M.top + plotH / 2}
            textAnchor="middle"
            fontSize="10.5"
            fill={TOKENS.textSecondary}
            transform={`rotate(-90 13 ${M.top + plotH / 2})`}
          >
            p (kPa, log)
          </text>
          {domePath !== "" ? (
            <path d={domePath} fill="#33b1ff" fillOpacity={0.1} stroke="#33b1ff" strokeOpacity={0.55} strokeWidth={1.2} />
          ) : null}
          {segments.map((seg) => {
            const a = byRole.get(seg.fromRole);
            const b = byRole.get(seg.toRole);
            if (a === undefined || b === undefined) return null;
            const color = darkSegmentColor(seg.nodeType);
            return (
              <line
                key={`${seg.fromRole}-${seg.toRole}-${seg.nodeType}`}
                x1={sx(a.x)}
                y1={sy(a.y)}
                x2={sx(b.x)}
                y2={sy(b.y)}
                stroke={color}
                strokeWidth={expanded ? 2.2 : 1.8}
                strokeDasharray={seg.dashed ? "4 3" : undefined}
              />
            );
          })}
          {pointXY.map(({ sp, x, y }) => {
            const active = highlightRole !== null && sp.role === highlightRole;
            const cx = sx(x);
            const cy = sy(y);
            return (
              <g key={`pt-${sp.index}`}>
                <title>
                  {`#${sp.index} ${sp.label || sp.role} (${phaseLabel(sp)}) · h=${x.toFixed(1)} kJ/kg · p=${pascalToKilopascal(sp.P_Pa ?? 0).toFixed(2)} kPa · T=${kelvinToCelsius(sp.T_K ?? 273.15).toFixed(1)} °C`}
                </title>
                <circle
                  cx={cx}
                  cy={cy}
                  r={active ? 5 : 3.5}
                  fill={active ? TOKENS.accent40 : "#ffffff"}
                  stroke={TOKENS.bgBase}
                  strokeWidth={1.4}
                />
                <text x={cx + 5} y={cy - 4} fontSize="10" fill={TOKENS.textPrimary} fontWeight={600}>
                  {sp.index}
                </text>
              </g>
            );
          })}
        </svg>
      );
    }
  }

  return (
    <figure className={compact ? "of-plot-figure compact" : "of-plot-figure"}>
      {showHeader ? (
        <figcaption className="of-plot-header">
          <span>p-h diagram (R718)</span>
          {onExpand !== undefined && !expanded ? (
            <button type="button" className="of-ghost-btn-xs" onClick={onExpand}>
              Expand
            </button>
          ) : null}
        </figcaption>
      ) : null}
      {body}
    </figure>
  );
}
