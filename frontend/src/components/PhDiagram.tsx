import type { SaturationOut, SimulateResponse, StatePointOut } from "../api/client";
import { jPerKgToKjPerKg, pascalToKilopascal } from "../units";

export interface PhDiagramProps {
  response: SimulateResponse | null;
  saturation: SaturationOut | null;
}

const W = 480;
const H = 320;
const M = { top: 20, right: 20, bottom: 44, left: 62 };
const PLOT_W = W - M.left - M.right;
const PLOT_H = H - M.top - M.bottom;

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
  if (abs !== 0 && (abs >= 1000 || abs < 0.01)) return value.toExponential(1);
  if (abs >= 100) return value.toFixed(0);
  if (abs >= 10) return value.toFixed(1);
  if (abs >= 1) return value.toFixed(2);
  return value.toPrecision(2);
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

function ticks(min: number, max: number): [number, number, number] {
  return [min, min + (max - min) / 2, max];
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
        minHeight: 200,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        color: "#6b7280",
        fontSize: 13,
        padding: 16,
        textAlign: "center",
      }}
    >
      {message}
    </div>
  );
}

export function PhDiagram(props: PhDiagramProps): React.JSX.Element {
  const { response, saturation } = props;

  let content: React.JSX.Element;
  if (response === null) {
    content = <Placeholder message="No simulation result yet." />;
  } else if (response.result.status !== "ok") {
    const reason = response.result.reason ?? "no reason given";
    content = <Placeholder message={`Status: ${response.result.status} — ${reason}`} />;
  } else if (saturation === null) {
    content = <Placeholder message="No saturation data." />;
  } else {
    content = <PhSvg response={response} saturation={saturation} />;
  }

  return (
    <figure
      style={{
        margin: 0,
        border: "1px solid #e5e7eb",
        borderRadius: 8,
        padding: 12,
        background: "#ffffff",
      }}
    >
      <figcaption style={{ fontWeight: 600, marginBottom: 8, fontSize: 14, color: "#111827" }}>
        p-h diagram
      </figcaption>
      {content}
      <div style={{ color: "#6b7280", fontSize: 11, marginTop: 6 }}>
        dome: saturation curve · points: numbered state points
      </div>
    </figure>
  );
}

function PhSvg({
  response,
  saturation,
}: {
  response: SimulateResponse;
  saturation: SaturationOut;
}): React.JSX.Element {
  const points = response.result.state_points.filter(hasRequiredPointFields);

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
    const yLog = Math.log10(pKpa);
    const xL = jPerKgToKjPerKg(hf);
    const xV = jPerKgToKjPerKg(hg);
    if (!isFiniteNumber(yLog) || !isFiniteNumber(xL) || !isFiniteNumber(xV)) continue;
    domeLiquid.push({ x: xL, y: yLog });
    domeVapor.push({ x: xV, y: yLog });
  }

  const pointXY: { sp: StatePointOut; x: number; y: number }[] = [];
  for (const sp of points) {
    if (sp.P_Pa == null || sp.h_J_per_kg == null) continue;
    const pKpa = pascalToKilopascal(sp.P_Pa);
    const x = jPerKgToKjPerKg(sp.h_J_per_kg);
    const y = pKpa > 0 ? Math.log10(pKpa) : Number.NaN;
    if (isFiniteNumber(x) && isFiniteNumber(y)) pointXY.push({ sp, x, y });
  }

  const xValues = [...domeLiquid.map((p) => p.x), ...domeVapor.map((p) => p.x), ...pointXY.map((p) => p.x)];
  const yValues = [...domeLiquid.map((p) => p.y), ...domeVapor.map((p) => p.y), ...pointXY.map((p) => p.y)];

  if (xValues.length === 0 || yValues.length === 0) {
    return (
      <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }}>
        <text x={W / 2} y={H / 2} textAnchor="middle" fill="#6b7280" fontSize="13">
          No plottable data.
        </text>
      </svg>
    );
  }

  const xExt = extent(xValues);
  const yExt = extent(yValues);
  const xTicks = ticks(xExt.min, xExt.max);
  const yTicks = ticks(yExt.min, yExt.max);

  const sx = (x: number): number => M.left + ((x - xExt.min) / (xExt.max - xExt.min)) * PLOT_W;
  const sy = (y: number): number => M.top + PLOT_H - ((y - yExt.min) / (yExt.max - yExt.min)) * PLOT_H;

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

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }} role="img" aria-label="p-h diagram">
      <rect x={0} y={0} width={W} height={H} fill="#ffffff" />
      {/* Grid / ticks */}
      {xTicks.map((t) => {
        const x = sx(t);
        return (
          <g key={`xt-${t}`}>
            <line x1={x} y1={M.top} x2={x} y2={M.top + PLOT_H} stroke="#e5e7eb" strokeWidth={1} />
            <text x={x} y={M.top + PLOT_H + 16} textAnchor="middle" fontSize="10" fill="#4b5563">
              {formatTick(t)}
            </text>
          </g>
        );
      })}
      {yTicks.map((t) => {
        const y = sy(t);
        const pKpa = Math.pow(10, t);
        return (
          <g key={`yt-${t}`}>
            <line x1={M.left} y1={y} x2={M.left + PLOT_W} y2={y} stroke="#e5e7eb" strokeWidth={1} />
            <text x={M.left - 6} y={y + 3} textAnchor="end" fontSize="10" fill="#4b5563">
              {formatTick(pKpa)}
            </text>
          </g>
        );
      })}
      {/* Axes */}
      <line x1={M.left} y1={M.top} x2={M.left} y2={M.top + PLOT_H} stroke="#374151" strokeWidth={1} />
      <line x1={M.left} y1={M.top + PLOT_H} x2={M.left + PLOT_W} y2={M.top + PLOT_H} stroke="#374151" strokeWidth={1} />
      <text x={M.left + PLOT_W / 2} y={H - 6} textAnchor="middle" fontSize="11" fill="#111827">
        h [kJ/kg]
      </text>
      <text
        x={14}
        y={M.top + PLOT_H / 2}
        textAnchor="middle"
        fontSize="11"
        fill="#111827"
        transform={`rotate(-90 14 ${M.top + PLOT_H / 2})`}
      >
        p [kPa]
      </text>
      {/* Dome */}
      {domePath !== "" ? (
        <path d={domePath} fill="#dbeafe" fillOpacity={0.4} stroke="#2563eb" strokeWidth={1.2} />
      ) : null}
      {/* State points */}
      {pointXY.map(({ sp, x, y }) => {
        const cx = sx(x);
        const cy = sy(y);
        const color = roleColor(sp.role);
        return (
          <g key={`pt-${sp.index}`}>
            <circle cx={cx} cy={cy} r={4} fill={color} stroke="#ffffff" strokeWidth={1} />
            <text x={cx + 6} y={cy - 6} fontSize="10" fill={color} fontWeight={600}>
              {sp.index}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
