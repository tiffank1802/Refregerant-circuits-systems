/**
 * Diagrammes thermodynamiques du Studio (p–h / T–s), qualité publication.
 *
 * Les familles de courbes (dôme de saturation, titres, isobares,
 * isothermes, isentropes, isenthalpes, isochores) viennent de
 * ``POST /model/diagram`` pour le fluide du modèle ; chaque famille
 * est basculable et chaque ligne est étiquetée sur le graphe. Zoom
 * molette + panoramique glissé, graduations adaptatives ; un zoom
 * prononcé redemande des courbes affinées sur le domaine resserré.
 * Export SVG/PNG/CSV sur fond clair (le rendu est clair par
 * construction). Les points d'état ne sont dessinés que lorsque le
 * Studio les reçoit (résolution ``ok`` uniquement).
 */

import { useEffect, useMemo, useRef, useState } from "react";

import type { CycleClient } from "../api/client";
import type { DiagramResponse } from "../state/modeler";

export interface DiagramStatePoint {
  id: string;
  index: number;
  p_pa: number;
  h_j_per_kg: number;
  s_j_per_kgk: number;
  t_k: number;
}

interface StudioDiagramProps {
  client: CycleClient;
  fluid: string;
  diagram: "ph" | "ts";
  points: DiagramStatePoint[] | null;
}

export const VIEW_W = 780;
export const VIEW_H = 520;
const MARGIN = { top: 34, right: 18, bottom: 44, left: 66 };
const PLOT_W = VIEW_W - MARGIN.left - MARGIN.right;
const PLOT_H = VIEW_H - MARGIN.top - MARGIN.bottom;

const FAMILY_ORDER = [
  "dome",
  "quality",
  "isobars",
  "isotherms",
  "isentropes",
  "isenthalps",
  "isochores",
] as const;

const FAMILY_COLORS: Record<string, string> = {
  dome: "#111827",
  quality: "#2563eb",
  isobars: "#dc2626",
  isotherms: "#059669",
  isentropes: "#7c3aed",
  isenthalps: "#d97706",
  isochores: "#db2777",
};

interface Domain {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

type DisplayPoint = [number, number];

function toDisplay(diagram: "ph" | "ts", x: number, y: number): DisplayPoint {
  if (diagram === "ph") {
    return [Math.log10(Math.max(x, 1e-12)), y / 1000];
  }
  return [x / 1000, y - 273.15];
}

export function niceTicks(min: number, max: number, targetCount = 7): number[] {
  const span = max - min;
  if (!(span > 0) || !Number.isFinite(span)) return [min];
  const rawStep = span / Math.max(2, targetCount - 1);
  const mag = 10 ** Math.floor(Math.log10(rawStep));
  const norm = rawStep / mag;
  const step = (norm >= 5 ? 5 : norm >= 2 ? 2 : 1) * mag;
  const first = Math.ceil(min / step) * step;
  const ticks: number[] = [];
  for (let value = first; value <= max + step * 1e-9; value += step) {
    ticks.push(Number(value.toPrecision(10)));
  }
  return ticks;
}

function logTicks(min: number, max: number): { major: number[]; minor: number[] } {
  const major: number[] = [];
  const minor: number[] = [];
  for (let decade = Math.ceil(min); decade <= Math.floor(max); decade += 1) {
    major.push(decade);
    for (let digit = 2; digit <= 9; digit += 1) {
      const value = decade + Math.log10(digit);
      if (value > min && value < max) minor.push(value);
    }
  }
  return { major, minor };
}

export function formatTick(value: number): string {
  const abs = Math.abs(value);
  if (abs !== 0 && (abs >= 100000 || abs < 0.01)) return value.toExponential(0);
  if (abs >= 100) return value.toFixed(0);
  if (abs >= 10) return Number(value.toFixed(1)).toString();
  return Number(value.toFixed(2)).toString();
}

export function download(filename: string, blob: Blob): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export function StudioDiagram({
  client,
  fluid,
  diagram,
  points,
}: StudioDiagramProps): React.JSX.Element {
  const [data, setData] = useState<DiagramResponse | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [enabled, setEnabled] = useState<Set<string>>(new Set(FAMILY_ORDER));
  const [view, setView] = useState<Domain | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const dragRef = useRef<{ px: number; py: number; view: Domain } | null>(null);
  const fetchedRangesRef = useRef<DiagramResponse["ranges"]>(undefined);

  useEffect(() => {
    let cancelled = false;
    setView(null);
    setLoadError(null);
    client
      .getModelDiagram({ fluid, diagram })
      .then((response) => {
        if (cancelled) return;
        fetchedRangesRef.current = response.ranges;
        setData(response.status === "ok" ? response : null);
        if (response.status !== "ok") {
          setLoadError(response.reason ?? "diagram unavailable");
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setData(null);
          setLoadError(error instanceof Error ? error.message : String(error));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [client, fluid, diagram]);

  // Segments convertis une fois (affichage) : ph -> (log10 p, h kJ/kg), ts -> (s kJ/kgK, T °C).
  const converted = useMemo(() => {
    if (data === null) return null;
    const families: Record<string, { label: string; lines: { key: string; label: string; segments: DisplayPoint[][] }[] }> = {};
    const all: DisplayPoint[] = [];
    for (const name of FAMILY_ORDER) {
      const family = data.families[name];
      if (family === undefined) continue;
      families[name] = {
        label: family.label,
        lines: family.lines.map((line) => ({
          key: line.key,
          label: line.label,
          segments: line.segments.map((segment) => {
            const convertedSegment = segment.map(([x, y]) => {
              const point = toDisplay(diagram, x, y);
              all.push(point);
              return point;
            });
            return convertedSegment;
          }),
        })),
      };
    }
    return { families, all };
  }, [data, diagram]);

  const autoDomain = useMemo<Domain | null>(() => {
    if (converted === null || converted.all.length === 0) return null;
    let x0 = Infinity;
    let x1 = -Infinity;
    let y0 = Infinity;
    let y1 = -Infinity;
    for (const [x, y] of converted.all) {
      x0 = Math.min(x0, x);
      x1 = Math.max(x1, x);
      y0 = Math.min(y0, y);
      y1 = Math.max(y1, y);
    }
    const pad = (lo: number, hi: number): [number, number] => {
      const span = hi - lo;
      const margin = span > 0 ? span * 0.04 : 1;
      return [lo - margin, hi + margin];
    };
    const [px0, px1] = pad(x0, x1);
    const [py0, py1] = pad(y0, y1);
    return { x0: px0, x1: px1, y0: py0, y1: py1 };
  }, [converted]);

  const domain = view ?? autoDomain;
  const fetchedRanges = fetchedRangesRef.current;

  // Zoom prononcé : redemander des courbes affinées sur le domaine visible.
  useEffect(() => {
    if (view === null || domain === null || fetchedRanges === undefined) return;
    const timer = window.setTimeout(() => {
      const ranges = fetchedRangesRef.current;
      if (ranges === undefined) return;
      let refine: DiagramRequestDomain | null = null;
      if (diagram === "ph") {
        const pLo = 10 ** view.x0;
        const pHi = 10 ** view.x1;
        if (pHi < ranges.p_hi_pa * 0.6 || pLo > ranges.p_lo_pa * 1.7) {
          refine = { p_lo_pa: pLo / 1.25, p_hi_pa: pHi * 1.25 };
        }
      } else {
        const tLo = view.y0 + 273.15;
        const tHi = view.y1 + 273.15;
        const span = ranges.t_hi_k - ranges.t_lo_k;
        if (tHi - tLo < span * 0.6) {
          refine = {
            t_lo_k: Math.max(tLo - span * 0.05, ranges.t_lo_k),
            t_hi_k: Math.min(tHi + span * 0.05, ranges.t_hi_k),
          };
        }
      }
      if (refine === null) return;
      client
        .getModelDiagram({ fluid, diagram, n_points: 96, domain: refine })
        .then((response) => {
          if (response.status === "ok") {
            fetchedRangesRef.current = response.ranges;
            setData(response);
          }
        })
        .catch(() => undefined);
    }, 600);
    return () => window.clearTimeout(timer);
  }, [client, diagram, fluid, view, domain]);

  const scaleX = (value: number): number =>
    domain === null ? 0 : MARGIN.left + ((value - domain.x0) / (domain.x1 - domain.x0)) * PLOT_W;
  const scaleY = (value: number): number =>
    domain === null
      ? 0
      : MARGIN.top + (1 - (value - domain.y0) / (domain.y1 - domain.y0)) * PLOT_H;

  const toDataCoords = (event: { clientX: number; clientY: number }): DisplayPoint | null => {
    const svg = svgRef.current;
    if (svg === null || domain === null) return null;
    const rect = svg.getBoundingClientRect();
    const px = ((event.clientX - rect.left) / rect.width) * VIEW_W;
    const py = ((event.clientY - rect.top) / rect.height) * VIEW_H;
    return [
      domain.x0 + ((px - MARGIN.left) / PLOT_W) * (domain.x1 - domain.x0),
      domain.y0 + (1 - (py - MARGIN.top) / PLOT_H) * (domain.y1 - domain.y0),
    ];
  };

  useEffect(() => {
    const svg = svgRef.current;
    if (svg === null) return;
    const onWheel = (event: WheelEvent): void => {
      if (domain === null || autoDomain === null) return;
      event.preventDefault();
      const anchor = toDataCoords(event);
      if (anchor === null) return;
      const factor = event.deltaY > 0 ? 1.2 : 1 / 1.2;
      const zoomAxis = (lo: number, hi: number, at: number, autoLo: number, autoHi: number): [number, number] => {
        const autoSpan = autoHi - autoLo;
        let span = (hi - lo) * factor;
        span = Math.min(Math.max(span, autoSpan * 0.02), autoSpan * 1.3);
        let nextLo = at - ((at - lo) / (hi - lo)) * span;
        let nextHi = nextLo + span;
        if (nextLo < autoLo) {
          nextLo = autoLo;
          nextHi = nextLo + span;
        }
        if (nextHi > autoHi) {
          nextHi = autoHi;
          nextLo = nextHi - span;
        }
        return [nextLo, nextHi];
      };
      const [nx0, nx1] = zoomAxis(domain.x0, domain.x1, anchor[0], autoDomain.x0, autoDomain.x1);
      const [ny0, ny1] = zoomAxis(domain.y0, domain.y1, anchor[1], autoDomain.y0, autoDomain.y1);
      setView({ x0: nx0, x1: nx1, y0: ny0, y1: ny1 });
    };
    svg.addEventListener("wheel", onWheel, { passive: false });
    return () => svg.removeEventListener("wheel", onWheel);
  });

  const onPointerDown = (event: React.PointerEvent<SVGSVGElement>): void => {
    if (domain === null) return;
    dragRef.current = { px: event.clientX, py: event.clientY, view: domain };
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const onPointerMove = (event: React.PointerEvent<SVGSVGElement>): void => {
    const drag = dragRef.current;
    const svg = svgRef.current;
    if (drag === null || svg === null || autoDomain === null) return;
    const rect = svg.getBoundingClientRect();
    const dxData = ((event.clientX - drag.px) / rect.width) * VIEW_W;
    const dyData = ((event.clientY - drag.py) / rect.height) * VIEW_H;
    const xSpan = drag.view.x1 - drag.view.x0;
    const ySpan = drag.view.y1 - drag.view.y0;
    let nx0 = drag.view.x0 - (dxData / PLOT_W) * xSpan;
    let ny0 = drag.view.y0 + (dyData / PLOT_H) * ySpan;
    nx0 = Math.min(Math.max(nx0, autoDomain.x0 - xSpan * 0.1), autoDomain.x1 - xSpan * 0.9);
    ny0 = Math.min(Math.max(ny0, autoDomain.y0 - ySpan * 0.1), autoDomain.y1 - ySpan * 0.9);
    setView({ x0: nx0, x1: nx0 + xSpan, y0: ny0, y1: ny0 + ySpan });
  };

  const endDrag = (): void => {
    dragRef.current = null;
  };

  const toggleFamily = (name: string): void => {
    setEnabled((previous) => {
      const next = new Set(previous);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  };

  const serializeSvg = (): string | null => {
    const svg = svgRef.current;
    if (svg === null) return null;
    const clone = svg.cloneNode(true) as SVGSVGElement;
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", String(VIEW_W));
    clone.setAttribute("height", String(VIEW_H));
    return new XMLSerializer().serializeToString(clone);
  };

  const exportSvg = (): void => {
    const text = serializeSvg();
    if (text !== null) download(`studio-${diagram}.svg`, new Blob([text], { type: "image/svg+xml" }));
  };

  const exportPng = (): void => {
    const text = serializeSvg();
    if (text === null) return;
    const url = URL.createObjectURL(new Blob([text], { type: "image/svg+xml" }));
    const image = new Image();
    image.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = VIEW_W * 2;
      canvas.height = VIEW_H * 2;
      const context = canvas.getContext("2d");
      if (context !== null) {
        context.fillStyle = "#ffffff";
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        canvas.toBlob((blob) => {
          if (blob !== null) download(`studio-${diagram}.png`, blob);
        }, "image/png");
      }
      URL.revokeObjectURL(url);
    };
    image.src = url;
  };

  const exportCsv = (): void => {
    if (converted === null) return;
    const [xUnit, yUnit] = diagram === "ph" ? ["p_kPa_log10", "h_kJ_per_kg"] : ["s_kJ_per_kgK", "T_C"];
    const lines: string[] = [
      `# ${diagram} diagram, fluid=${data?.fluid ?? fluid}`,
      `family,line,x_${xUnit},y_${yUnit}`,
    ];
    for (const name of FAMILY_ORDER) {
      const family = converted.families[name];
      if (family === undefined) continue;
      for (const line of family.lines) {
        for (const segment of line.segments) {
          for (const [x, y] of segment) {
            lines.push(`${name},${line.label},${x},${y}`);
          }
        }
      }
    }
    download(`studio-${diagram}.csv`, new Blob([lines.join("\n")], { type: "text/csv" }));
  };

  const xTicks: { major: number[]; minor: number[] } | null =
    domain === null || diagram !== "ph" ? null : logTicks(domain.x0, domain.x1);
  const xLinearTicks = domain === null || diagram !== "ts" ? [] : niceTicks(domain.x0, domain.x1);
  const yTicks = domain === null ? [] : niceTicks(domain.y0, domain.y1);
  const xTitle = diagram === "ph" ? "p [kPa] (log)" : "s [kJ/kg·K]";
  const yTitle = diagram === "ph" ? "h [kJ/kg]" : "T [°C]";
  const chartTitle = `${data?.fluid ?? fluid} — ${diagram === "ph" ? "p–h" : "T–s"} diagram`;

  const statePoints = (points ?? []).filter((point) =>
    diagram === "ph"
      ? Number.isFinite(point.p_pa) && Number.isFinite(point.h_j_per_kg)
      : Number.isFinite(point.s_j_per_kgk) && Number.isFinite(point.t_k),
  );

  return (
    <div className="studio-diagram">
      <div className="studio-diagram-toolbar">
        {FAMILY_ORDER.map((name) => (
          <button
            key={name}
            type="button"
            className="studio-diagram-chip"
            aria-pressed={enabled.has(name)}
            onClick={() => toggleFamily(name)}
            style={enabled.has(name) ? { borderColor: FAMILY_COLORS[name], color: FAMILY_COLORS[name] } : undefined}
          >
            <span className="studio-diagram-chip-dot" style={{ background: FAMILY_COLORS[name] }} />
            {converted?.families[name]?.label ?? name}
          </button>
        ))}
        <span className="studio-diagram-spacer" />
        <button type="button" className="of-btn-secondary" onClick={() => setView(null)}>
          Reset view
        </button>
        <button type="button" className="of-btn-secondary" onClick={exportSvg} disabled={data === null}>
          SVG
        </button>
        <button type="button" className="of-btn-secondary" onClick={exportPng} disabled={data === null}>
          PNG
        </button>
        <button type="button" className="of-btn-secondary" onClick={exportCsv} disabled={data === null}>
          CSV
        </button>
      </div>
      {loadError !== null ? (
        <p className="studio-warn">Diagram unavailable: {loadError}</p>
      ) : null}
      <svg
        ref={svgRef}
        viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
        className="studio-diagram-svg"
        role="img"
        aria-label={chartTitle}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={endDrag}
        onPointerCancel={endDrag}
        onDoubleClick={() => setView(null)}
        fontFamily="Arial, Helvetica, sans-serif"
      >
        <rect x={0} y={0} width={VIEW_W} height={VIEW_H} fill="#ffffff" />
        <text x={MARGIN.left} y={22} fontSize={14} fontWeight={600} fill="#111827">
          {chartTitle}
        </text>
        {domain !== null ? (
          <>
            <clipPath id={`studio-diagram-clip-${diagram}`}>
              <rect x={MARGIN.left} y={MARGIN.top} width={PLOT_W} height={PLOT_H} />
            </clipPath>
            <g clipPath={`url(#studio-diagram-clip-${diagram})`}>
              {yTicks.map((tick) => (
                <line key={`gy-${tick}`} x1={MARGIN.left} x2={MARGIN.left + PLOT_W} y1={scaleY(tick)} y2={scaleY(tick)} stroke="#e5e7eb" strokeWidth={0.7} />
              ))}
              {(xTicks?.minor ?? []).map((tick) => (
                <line key={`gxm-${tick}`} x1={scaleX(tick)} x2={scaleX(tick)} y1={MARGIN.top} y2={MARGIN.top + PLOT_H} stroke="#f3f4f6" strokeWidth={0.7} />
              ))}
              {(xTicks?.major ?? xLinearTicks).map((tick) => (
                <line key={`gx-${tick}`} x1={scaleX(tick)} x2={scaleX(tick)} y1={MARGIN.top} y2={MARGIN.top + PLOT_H} stroke="#e5e7eb" strokeWidth={0.7} />
              ))}
              {converted !== null
                ? FAMILY_ORDER.filter((name) => enabled.has(name)).map((name) => (
                    <g key={name}>
                      {(converted.families[name]?.lines ?? []).flatMap((line) =>
                        line.segments.map((segment, segmentIndex) => (
                          <path
                            key={`${line.key}-${segmentIndex}`}
                            d={segment.map((point, i) => `${i === 0 ? "M" : "L"}${scaleX(point[0]).toFixed(2)},${scaleY(point[1]).toFixed(2)}`).join(" ")}
                            fill="none"
                            stroke={FAMILY_COLORS[name]}
                            strokeWidth={name === "dome" ? 1.8 : 1.1}
                            strokeLinejoin="round"
                          />
                        )),
                      )}
                    </g>
                  ))
                : null}
            </g>
            <rect x={MARGIN.left} y={MARGIN.top} width={PLOT_W} height={PLOT_H} fill="none" stroke="#374151" strokeWidth={1} />
            {yTicks.map((tick) => (
              <text key={`ty-${tick}`} x={MARGIN.left - 8} y={scaleY(tick) + 3} fontSize={10} fill="#4b5563" textAnchor="end">
                {formatTick(tick)}
              </text>
            ))}
            {(xTicks?.major ?? xLinearTicks).map((tick) => (
              <text key={`tx-${tick}`} x={scaleX(tick)} y={MARGIN.top + PLOT_H + 16} fontSize={10} fill="#4b5563" textAnchor="middle">
                {diagram === "ph" ? formatTick(10 ** tick / 1000) : formatTick(tick)}
              </text>
            ))}
            <text x={MARGIN.left + PLOT_W / 2} y={VIEW_H - 6} fontSize={11} fontWeight={600} fill="#1f2937" textAnchor="middle">
              {xTitle}
            </text>
            <text x={16} y={MARGIN.top + PLOT_H / 2} fontSize={11} fontWeight={600} fill="#1f2937" textAnchor="middle" transform={`rotate(-90 16 ${MARGIN.top + PLOT_H / 2})`}>
              {yTitle}
            </text>
            {converted !== null
              ? FAMILY_ORDER.filter((name) => enabled.has(name)).flatMap((name) =>
                  (converted.families[name]?.lines ?? []).map((line) => {
                    const longest = line.segments.reduce<DisplayPoint[]>(
                      (best, segment) => (segment.length > best.length ? segment : best),
                      [],
                    );
                    const end = longest[longest.length - 1];
                    if (end === undefined) return null;
                    const px = scaleX(end[0]);
                    const py = scaleY(end[1]);
                    if (px < MARGIN.left || px > MARGIN.left + PLOT_W || py < MARGIN.top || py > MARGIN.top + PLOT_H) {
                      return null;
                    }
                    return (
                      <text key={`lbl-${line.key}`} x={px + 4} y={py - 4} fontSize={9} fill={FAMILY_COLORS[name]}>
                        {line.label}
                      </text>
                    );
                  }),
                )
              : null}
            {statePoints.map((point) => {
              const display = diagram === "ph"
                ? toDisplay("ph", point.p_pa, point.h_j_per_kg)
                : toDisplay("ts", point.s_j_per_kgk, point.t_k);
              const px = scaleX(display[0]);
              const py = scaleY(display[1]);
              if (px < MARGIN.left || px > MARGIN.left + PLOT_W || py < MARGIN.top || py > MARGIN.top + PLOT_H) {
                return null;
              }
              return (
                <g key={point.id}>
                  <circle cx={px} cy={py} r={5} fill="#ffffff" stroke="#111827" strokeWidth={1.6}>
                    <title>{point.id}</title>
                  </circle>
                  <text x={px + 8} y={py - 7} fontSize={11} fontWeight={700} fill="#111827">
                    {point.index}
                  </text>
                </g>
              );
            })}
          </>
        ) : (
          <text x={VIEW_W / 2} y={VIEW_H / 2} fontSize={12} fill="#6b7280" textAnchor="middle">
            Computing curves…
          </text>
        )}
      </svg>
      <p className="studio-muted studio-diagram-hint">
        Scroll to zoom, drag to pan, double-click to reset. {fetchedRanges !== undefined && view !== null ? "Refined curves load automatically at deep zoom." : ""}
      </p>
    </div>
  );
}

type DiagramRequestDomain = { t_lo_k?: number; t_hi_k?: number; p_lo_pa?: number; p_hi_pa?: number };
