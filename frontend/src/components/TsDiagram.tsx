import type { SaturationOut, SimulateResponse, StatePointOut } from "../api/client";
import { jPerKgKToKjPerKgK, kelvinToCelsius, pascalToKilopascal } from "../units";
import { buildDiagramSegments, phaseLabel, segmentColor } from "./diagramSegments";

export interface TsDiagramProps {
  response: SimulateResponse | null;
  saturation: SaturationOut | null;
  expanded?: boolean;
  onExpand?: () => void;
}

const W = 480;
const H = 330;
const M = { top: 18, right: 18, bottom: 44, left: 60 };

const ROLE_COLORS: Record<string, string> = {
  evap: "#0891b2",
  comp: "#2563eb",
  cond: "#dc2626",
};

function roleColor(role: string): string {
  for (const [key, color] of Object.entries(ROLE_COLORS)) {
    if (role.includes(key)) return color;
  }
  return "#7c3aed";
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
  const pad = (max - min) * 0.05;
  return { min: min - pad, max: max + pad };
}

function niceLinearTicks(min: number, max: number, targetCount = 6): { major: number[]; minor: number[] } {
  const span = max - min;
  if (!(span > 0)) return { major: [min], minor: [] };
  const rawStep = span / Math.max(2, targetCount - 1);
  const mag = Math.pow(10, Math.floor(Math.log10(rawStep)));
  const norm = rawStep / mag;
  const step = norm <= 1.5 ? mag : norm <= 3.5 ? 2 * mag : norm <= 7.5 ? 5 * mag : 10 * mag;

  const first = Math.ceil(min / step) * step;
  const major: number[] = [];
  for (let v = first; v <= max + step * 1e-6; v += step) {
    major.push(Number(v.toPrecision(10)));
  }
  const minorStep = step / 2;
  const minor: number[] = [];
  for (let v = Math.ceil(min / minorStep) * minorStep; v <= max + minorStep * 1e-6; v += minorStep) {
    const rounded = Number(v.toPrecision(10));
    if (!major.some((m) => Math.abs(m - rounded) < step * 1e-4)) {
      minor.push(rounded);
    }
  }
  return { major, minor };
}

function hasRequiredPointFields(sp: StatePointOut): sp is StatePointOut & {
  h_J_per_kg: number;
  P_Pa: number;
  s_J_per_kgK: number;
  T_K: number;
} {
  return (
    isFiniteNumber(sp.h_J_per_kg) &&
    isFiniteNumber(sp.P_Pa) &&
    isFiniteNumber(sp.s_J_per_kgK) &&
    isFiniteNumber(sp.T_K)
  );
}

function Placeholder({ message }: { message: string }): React.JSX.Element {
  return (
    <div
      style={{
        minHeight: 180,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        color: "#6b7280",
        fontSize: 12.5,
        padding: 14,
        textAlign: "center",
      }}
    >
      {message}
    </div>
  );
}

export function TsDiagram(props: TsDiagramProps): React.JSX.Element {
  const { response, saturation, expanded = false, onExpand } = props;

  let content: React.JSX.Element;
  if (response === null) {
    content = <Placeholder message="No simulation result yet." />;
  } else if (response.result.status !== "ok") {
    const reason = response.result.reason ?? "no reason given";
    content = <Placeholder message={`Status: ${response.result.status} — ${reason}`} />;
  } else if (saturation === null) {
    content = <Placeholder message="No saturation data." />;
  } else {
    content = <TsSvg response={response} saturation={saturation} expanded={expanded} />;
  }

  return (
    <figure className={expanded ? "panel diagram-card diagram-card-large" : "panel diagram-card"}>
      <figcaption className="diagram-header">
        <span>T-s diagram</span>
        {onExpand !== undefined && !expanded ? (
          <button
            type="button"
            className="diagram-expand-btn"
            onClick={onExpand}
            title="Agrandir le diagramme T-s"
            aria-label="Agrandir le diagramme T-s"
          >
            ⤢ Agrandir
          </button>
        ) : null}
      </figcaption>
      {content}
      <div className="muted" style={{ fontSize: 10.5, marginTop: 4 }}>
        dome: saturation · lines: cycle (dashed: expansion / mixing) · hover points for values
      </div>
    </figure>
  );
}

function TsSvg({
  response,
  saturation,
  expanded,
}: {
  response: SimulateResponse;
  saturation: SaturationOut;
  expanded: boolean;
}): React.JSX.Element {
  const w = expanded ? 760 : W;
  const h = expanded ? 480 : H;
  const plotW = w - M.left - M.right;
  const plotH = h - M.top - M.bottom;
  const points = response.result.state_points.filter(hasRequiredPointFields);

  const domeLiquid: { x: number; y: number }[] = [];
  const domeVapor: { x: number; y: number }[] = [];
  const n = Math.min(
    saturation.T_K.length,
    saturation.sf_J_per_kgK.length,
    saturation.sg_J_per_kgK.length,
  );
  for (let i = 0; i < n; i += 1) {
    const tK = saturation.T_K[i];
    const sf = saturation.sf_J_per_kgK[i];
    const sg = saturation.sg_J_per_kgK[i];
    if (!isFiniteNumber(tK) || !isFiniteNumber(sf) || !isFiniteNumber(sg)) continue;
    const tC = kelvinToCelsius(tK);
    const xL = jPerKgKToKjPerKgK(sf);
    const xV = jPerKgKToKjPerKgK(sg);
    if (!isFiniteNumber(tC) || !isFiniteNumber(xL) || !isFiniteNumber(xV)) continue;
    domeLiquid.push({ x: xL, y: tC });
    domeVapor.push({ x: xV, y: tC });
  }

  const pointXY: { sp: StatePointOut; x: number; y: number }[] = [];
  for (const sp of points) {
    if (sp.s_J_per_kgK == null || sp.T_K == null) continue;
    const x = jPerKgKToKjPerKgK(sp.s_J_per_kgK);
    const y = kelvinToCelsius(sp.T_K);
    if (isFiniteNumber(x) && isFiniteNumber(y)) pointXY.push({ sp, x, y });
  }

  const xValues = [...domeLiquid.map((p) => p.x), ...domeVapor.map((p) => p.x), ...pointXY.map((p) => p.x)];
  const yValues = [...domeLiquid.map((p) => p.y), ...domeVapor.map((p) => p.y), ...pointXY.map((p) => p.y)];

  if (xValues.length === 0 || yValues.length === 0) {
    return (
      <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", height: "auto" }}>
        <text x={w / 2} y={h / 2} textAnchor="middle" fill="#6b7280" fontSize="13">
          No plottable data.
        </text>
      </svg>
    );
  }

  const xExt = extent(xValues);
  const yExt = extent(yValues);
  const xTicks = niceLinearTicks(xExt.min, xExt.max, expanded ? 10 : 6);
  const yTicks = niceLinearTicks(yExt.min, yExt.max, expanded ? 9 : 6);

  const sx = (x: number): number => M.left + ((x - xExt.min) / (xExt.max - xExt.min)) * plotW;
  const sy = (y: number): number => M.top + plotH - ((y - yExt.min) / (yExt.max - yExt.min)) * plotH;

  const domePath = (() => {
    if (domeLiquid.length === 0 && domeVapor.length === 0) return "";
    const parts: string[] = [];
    domeLiquid.forEach((p, i) => {
      parts.push(`${i === 0 ? "M" : "L"} ${sx(p.x).toFixed(2)} ${sy(p.y).toFixed(2)}`);
    });
    for (let i = domeVapor.length - 1; i >= 0; i -= 1) {
      const p = domeVapor[i];
      if (p) parts.push(`L ${sx(p.x).toFixed(2)} ${sy(p.y).toFixed(2)}`);
    }
    if (parts.length > 0) parts.push("Z");
    return parts.join(" ");
  })();

  const byRole = new Map(pointXY.map((p) => [p.sp.role, p]));
  const segments = buildDiagramSegments(response.graph, points);

  return (
    <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", height: "auto" }} role="img" aria-label="T-s diagram">
      <defs>
        <marker id={expanded ? "ts-arrow-lg" : "ts-arrow"} viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="context-stroke" />
        </marker>
      </defs>
      <rect x={0} y={0} width={w} height={h} fill="#ffffff" />
      {xTicks.minor.map((t) => {
        const x = sx(t);
        return (
          <g key={`xmn-${t}`}>
            <line x1={x} y1={M.top} x2={x} y2={M.top + plotH} stroke="#f1f5f9" strokeWidth={1} />
            <line x1={x} y1={M.top + plotH} x2={x} y2={M.top + plotH + 3} stroke="#94a3b8" strokeWidth={1} />
          </g>
        );
      })}
      {yTicks.minor.map((t) => {
        const y = sy(t);
        return (
          <g key={`ymn-${t}`}>
            <line x1={M.left} y1={y} x2={M.left + plotW} y2={y} stroke="#f1f5f9" strokeWidth={1} />
            <line x1={M.left - 3} y1={y} x2={M.left} y2={y} stroke="#94a3b8" strokeWidth={1} />
          </g>
        );
      })}
      {xTicks.major.map((t) => {
        const x = sx(t);
        return (
          <g key={`xt-${t}`}>
            <line x1={x} y1={M.top} x2={x} y2={M.top + plotH} stroke="#e2e8f0" strokeWidth={1} />
            <line x1={x} y1={M.top + plotH} x2={x} y2={M.top + plotH + 5} stroke="#334155" strokeWidth={1} />
            <text x={x} y={M.top + plotH + 17} textAnchor="middle" fontSize="9.5" fill="#475569">
              {formatTick(t)}
            </text>
          </g>
        );
      })}
      {yTicks.major.map((t) => {
        const y = sy(t);
        return (
          <g key={`yt-${t}`}>
            <line x1={M.left} y1={y} x2={M.left + plotW} y2={y} stroke="#e2e8f0" strokeWidth={1} />
            <line x1={M.left - 5} y1={y} x2={M.left} y2={y} stroke="#334155" strokeWidth={1} />
            <text x={M.left - 8} y={y + 3} textAnchor="end" fontSize="9.5" fill="#475569">
              {formatTick(t)}
            </text>
          </g>
        );
      })}
      <line x1={M.left} y1={M.top} x2={M.left} y2={M.top + plotH} stroke="#334155" strokeWidth={1.2} />
      <line x1={M.left} y1={M.top + plotH} x2={M.left + plotW} y2={M.top + plotH} stroke="#334155" strokeWidth={1.2} />
      <text x={M.left + plotW / 2} y={h - 6} textAnchor="middle" fontSize="10.5" fontWeight={600} fill="#0f172a">
        s [kJ/(kg·K)]
      </text>
      <text
        x={14}
        y={M.top + plotH / 2}
        textAnchor="middle"
        fontSize="10.5"
        fontWeight={600}
        fill="#0f172a"
        transform={`rotate(-90 14 ${M.top + plotH / 2})`}
      >
        T [°C]
      </text>
      {domePath !== "" ? (
        <path d={domePath} fill="#fde2e2" fillOpacity={0.34} stroke="#dc2626" strokeWidth={1.2} />
      ) : null}
      {segments.map((seg) => {
        const a = byRole.get(seg.fromRole);
        const b = byRole.get(seg.toRole);
        if (a === undefined || b === undefined) return null;
        const x1 = sx(a.x);
        const y1 = sy(a.y);
        const x2 = sx(b.x);
        const y2 = sy(b.y);
        const mx = (x1 + x2) / 2;
        const my = (y1 + y2) / 2;
        const color = segmentColor(seg.nodeType);
        return (
          <g key={`seg-${seg.fromRole}-${seg.toRole}-${seg.nodeType}`}>
            <path
              d={`M ${x1.toFixed(2)} ${y1.toFixed(2)} L ${mx.toFixed(2)} ${my.toFixed(2)} L ${x2.toFixed(2)} ${y2.toFixed(2)}`}
              fill="none"
              stroke={color}
              strokeWidth={expanded ? 2.2 : 1.8}
              strokeDasharray={seg.dashed ? "4 3" : undefined}
              markerMid={expanded ? "url(#ts-arrow-lg)" : "url(#ts-arrow)"}
            />
          </g>
        );
      })}
      {pointXY.map(({ sp, x, y }) => {
        const cx = sx(x);
        const cy = sy(y);
        const color = roleColor(sp.role);
        const pKpa = sp.P_Pa != null ? pascalToKilopascal(sp.P_Pa).toFixed(2) : "–";
        return (
          <g key={`pt-${sp.index}`}>
            <title>{`#${sp.index} ${sp.role} (${phaseLabel(sp)}) · s=${x.toFixed(3)} kJ/(kg·K) · T=${y.toFixed(1)} °C · p=${pKpa} kPa`}</title>
            <circle cx={cx} cy={cy} r={4} fill={color} stroke="#ffffff" strokeWidth={1.2} />
            <text x={cx + 6} y={cy - 5} fontSize="10" fill={color} fontWeight={700}>
              {sp.index}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
