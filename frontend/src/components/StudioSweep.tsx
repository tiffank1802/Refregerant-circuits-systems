/**
 * Étude paramétrique du Studio : une entrée variée du modèle sur une
 * plage bornée, résolue côté backend en tâche annulable (copie du
 * modèle par point, démarrage à chaud, bornes de points/temps — voir
 * ``modeler.sweep``). Les points en échec apparaissent comme des
 * interruptions de courbe portant leur statut et comme « — » dans le
 * tableau : jamais interpolés, jamais de valeur inventée. Graphique
 * SVG (segments entre points ``ok`` consécutifs, croix aux échecs) et
 * table ``StudioTable`` partagent les mêmes valeurs ; exports
 * CSV/SVG. Unités : descripteurs de ``units.ts`` et paires du
 * catalogue via ``state/sweep.ts``.
 */

import { useEffect, useMemo, useRef, useState, type RefObject } from "react";

import type { CycleClient } from "../api/client";
import type {
  ModelCatalog,
  ModelConditions,
  ModelJson,
  TemplateConditionsDecl,
} from "../state/modeler";
import {
  listSweepOutputs,
  listSweepVariables,
  sweepOutputKey,
  sweepOutputSiValue,
  sweepValues,
  type SweepOutputOption,
  type SweepPointResult,
  type SweepSnapshot,
  type SweepVariableOption,
} from "../state/sweep";
import { csvCell } from "./compareHelpers";
import { download, formatTick, niceTicks, VIEW_H, VIEW_W } from "./StudioDiagram";
import { StudioTable, type StudioColumn, type StudioRow } from "./StudioTable";

const MARGIN = { top: 36, right: 16, bottom: 44, left: 72 };
const PLOT_W = VIEW_W - MARGIN.left - MARGIN.right;
const PLOT_H = VIEW_H - MARGIN.top - MARGIN.bottom;
const ACCENT = "#2563eb";
const MAX_POINTS = 64;

interface ChartDatum {
  index: number;
  x: number;
  /** Valeur d'affichage de la sortie (conversion de ``siY``). */
  y: number | null;
  /** Valeur SI de la sortie (formatage des infobulles). */
  siY: number | null;
  status: string;
  reason: string | null;
}

export interface SweepChartProps {
  points: readonly SweepPointResult[];
  variable: SweepVariableOption;
  output: SweepOutputOption | null;
  svgRef?: RefObject<SVGSVGElement | null>;
}

/**
 * Courbe d'une sortie du balayage : segments entre points ``ok``
 * consécutifs porteurs d'une valeur ; croix aux points sans valeur
 * (statut en infobulle) — aucune interpolation par-dessus un échec.
 */
export function SweepChart({ points, variable, output, svgRef }: SweepChartProps): React.JSX.Element {
  const data: ChartDatum[] = points.map((point) => {
    const si = output === null ? null : sweepOutputSiValue(point, output.output);
    return {
      index: point.index,
      x: variable.toDisplay(point.value),
      y: si === null || output === null ? null : output.toDisplay(si),
      siY: si,
      status: point.status,
      reason: point.reason,
    };
  });
  const xValues = data.map((d) => d.x);
  const yValues = data.flatMap((d) => (d.y === null ? [] : [d.y]));
  const xTicks = niceTicks(
    xValues.length > 0 ? Math.min(...xValues) : 0,
    xValues.length > 0 ? Math.max(...xValues) : 1,
  );
  let xMin = xTicks[0] ?? 0;
  let xMax = xTicks[xTicks.length - 1] ?? 1;
  if (xMin === xMax) {
    xMin -= 1;
    xMax += 1;
  }
  const yTicks = niceTicks(
    yValues.length > 0 ? Math.min(...yValues) : 0,
    yValues.length > 0 ? Math.max(...yValues) : 1,
  );
  let yMin = yTicks[0] ?? 0;
  let yMax = yTicks[yTicks.length - 1] ?? 1;
  if (yMin === yMax) {
    yMin -= 1;
    yMax += 1;
  }
  const xFor = (x: number): number => MARGIN.left + ((x - xMin) / (xMax - xMin)) * PLOT_W;
  const yFor = (y: number): number => MARGIN.top + ((yMax - y) / (yMax - yMin)) * PLOT_H;

  const runs: ChartDatum[][] = [];
  let currentRun: ChartDatum[] = [];
  for (const datum of data) {
    if (datum.y === null) {
      if (currentRun.length > 0) runs.push(currentRun);
      currentRun = [];
    } else {
      currentRun.push(datum);
    }
  }
  if (currentRun.length > 0) runs.push(currentRun);

  return (
    <svg
      ref={svgRef}
      data-testid="sweep-chart"
      className="studio-sweep-svg"
      viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
      role="img"
      aria-label={`Sweep chart of ${output?.label ?? "output"} against ${variable.label}`}
    >
      <title>{`Sweep: ${variable.label} -> ${output?.label ?? ""}`}</title>
      <rect x="0" y="0" width={VIEW_W} height={VIEW_H} fill="#ffffff" />
      {yTicks.map((tick) => (
        <g key={`y${tick}`}>
          <line x1={MARGIN.left} x2={MARGIN.left + PLOT_W} y1={yFor(tick)} y2={yFor(tick)} stroke="#e5e7eb" strokeWidth="1" />
          <text x={MARGIN.left - 8} y={yFor(tick) + 4} textAnchor="end" fontSize="11" fill="#4b5563">
            {formatTick(tick)}
          </text>
        </g>
      ))}
      {xTicks.map((tick) => (
        <text
          key={`x${tick}`}
          x={xFor(tick)}
          y={VIEW_H - 26}
          textAnchor="middle"
          fontSize="11"
          fill="#4b5563"
        >
          {formatTick(tick)}
        </text>
      ))}
      <text x={MARGIN.left} y={22} fontSize="12" fill="#111827">
        {output !== null ? `${output.label} [${output.unit}]` : ""}
      </text>
      <text x={MARGIN.left + PLOT_W} y={VIEW_H - 8} textAnchor="end" fontSize="11" fill="#4b5563">
        {`${variable.label} [${variable.unit}]`}
      </text>
      {runs.map((run, runIndex) =>
        run.length > 1 ? (
          <polyline
            key={`run${runIndex}`}
            points={run.map((d) => `${xFor(d.x)},${yFor(d.y!)}`).join(" ")}
            fill="none"
            stroke={ACCENT}
            strokeWidth="2"
          />
        ) : null,
      )}
      {data.map((datum) => {
        if (datum.y !== null) {
          return (
            <circle
              key={`p${datum.index}`}
              cx={xFor(datum.x)}
              cy={yFor(datum.y)}
              r="4"
              fill={ACCENT}
              stroke="#ffffff"
              strokeWidth="1.2"
            >
              <title>
                {`${variable.label} = ${formatTick(datum.x)} ${variable.unit} · ${output?.label ?? ""} = ${output !== null ? output.formatSi(datum.siY) : ""} ${output?.unit ?? ""}`}
              </title>
            </circle>
          );
        }
        const reason =
          datum.status !== "ok"
            ? `point ${datum.index}: ${datum.status}${datum.reason !== null ? ` — ${datum.reason}` : ""}`
            : `point ${datum.index}: no value`;
        const color = datum.status !== "ok" ? "#b91c1c" : "#6b7280";
        const cx = xFor(datum.x);
        const cy = yFor(yMin);
        const r = 5;
        return (
          <g key={`f${datum.index}`} className="studio-sweep-failed" stroke={color} strokeWidth="2">
            <title>{reason}</title>
            <line x1={cx - r} y1={cy - r} x2={cx + r} y2={cy + r} />
            <line x1={cx - r} y1={cy + r} x2={cx + r} y2={cy - r} />
          </g>
        );
      })}
      {yValues.length === 0 ? (
        <text x={MARGIN.left + PLOT_W / 2} y={MARGIN.top + PLOT_H / 2} textAnchor="middle" fontSize="13" fill="#4b5563">
          No ok point for this output yet
        </text>
      ) : null}
    </svg>
  );
}

interface RunContext {
  variable: SweepVariableOption;
  outputs: SweepOutputOption[];
}

export interface StudioSweepProps {
  client: CycleClient;
  model: ModelJson;
  catalog: ModelCatalog | null;
  conditionDecl?: TemplateConditionsDecl | null;
  baseConditionsSi?: ModelConditions | null;
}

export function StudioSweep({
  client,
  model,
  catalog,
  conditionDecl,
  baseConditionsSi,
}: StudioSweepProps): React.JSX.Element {
  const [variableKey, setVariableKey] = useState<string | null>(null);
  const [minText, setMinText] = useState("");
  const [maxText, setMaxText] = useState("");
  const [nText, setNText] = useState("9");
  const [selectedOutputKeys, setSelectedOutputKeys] = useState<string[]>([]);
  const [chartOutputKey, setChartOutputKey] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [snapshot, setSnapshot] = useState<SweepSnapshot | null>(null);
  const [runContext, setRunContext] = useState<RunContext | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const outputsTouched = useRef(false);
  const prefilledFor = useRef<string | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const variableOptions = useMemo(
    () => listSweepVariables(model, catalog, conditionDecl ?? null, baseConditionsSi ?? null),
    [model, catalog, conditionDecl, baseConditionsSi],
  );
  const outputOptions = useMemo(() => listSweepOutputs(model, catalog), [model, catalog]);
  const variable: SweepVariableOption | undefined =
    variableOptions.find((o) => o.key === variableKey) ?? variableOptions[0];
  const selectedOutputs = outputOptions.filter((o) => selectedOutputKeys.includes(o.key));
  const running = snapshot !== null && snapshot.status === "running";

  // Pré-remplissage min/max à chaque changement d'entrée variée.
  useEffect(() => {
    if (variable === undefined || prefilledFor.current === variable.key) return;
    prefilledFor.current = variable.key;
    const span = variable.siValue !== 0 ? Math.abs(variable.siValue) * 0.2 : 1;
    setMinText(variable.formatSi(variable.siValue));
    setMaxText(variable.formatSi(variable.siValue + span));
  }, [variable]);

  // Sorties par défaut : les indicateurs du modèle (tant que l'utilisateur n'a pas choisi).
  useEffect(() => {
    if (outputsTouched.current) return;
    setSelectedOutputKeys(
      outputOptions.filter((o) => o.output.kind === "performance").map((o) => o.key),
    );
  }, [outputOptions]);

  // Interrogation de la tâche jusqu'à un statut terminal.
  useEffect(() => {
    if (jobId === null) return;
    let stopped = false;
    let interval: ReturnType<typeof setInterval> | undefined;
    const tick = async (): Promise<void> => {
      try {
        const snap = await client.getModelSweep(jobId);
        if (stopped) return;
        setSnapshot(snap);
        if (snap.status !== "running" && interval !== undefined) clearInterval(interval);
      } catch {
        if (interval !== undefined) clearInterval(interval);
      }
    };
    interval = setInterval(() => void tick(), 400);
    void tick();
    return () => {
      stopped = true;
      if (interval !== undefined) clearInterval(interval);
    };
  }, [client, jobId]);

  const toggleOutput = (key: string, checked: boolean): void => {
    outputsTouched.current = true;
    setSelectedOutputKeys((previous) =>
      checked ? [...previous, key] : previous.filter((k) => k !== key),
    );
  };

  const run = async (): Promise<void> => {
    if (variable === undefined) return;
    if (variable.blockedByCondition !== null) {
      setErrorMessage(variable.blockedByCondition);
      return;
    }
    if (variable.vary.kind === "condition" && (baseConditionsSi === null || baseConditionsSi === undefined)) {
      setErrorMessage("Set the operating conditions in the Conditions block before sweeping a condition.");
      return;
    }
    const minDisplay = Number(minText);
    const maxDisplay = Number(maxText);
    const n = Number(nText);
    if (!Number.isFinite(minDisplay) || !Number.isFinite(maxDisplay)) {
      setErrorMessage(`Enter a min and a max in ${variable.unit}.`);
      return;
    }
    if (!Number.isInteger(n) || n < 2 || n > MAX_POINTS) {
      setErrorMessage(`Points must be an integer between 2 and ${MAX_POINTS}.`);
      return;
    }
    setErrorMessage(null);
    setRunContext({ variable, outputs: selectedOutputs });
    setChartOutputKey(null);
    setSnapshot(null);
    setJobId(null);
    try {
      const snap = await client.startModelSweep({
        model,
        vary: variable.vary,
        values: sweepValues(variable.fromDisplay(minDisplay), variable.fromDisplay(maxDisplay), n),
        ...(variable.vary.kind === "condition" ? { conditions: baseConditionsSi ?? undefined } : {}),
      });
      setSnapshot(snap);
      setJobId(snap.sweep_id);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : String(error));
    }
  };

  const cancel = async (): Promise<void> => {
    if (jobId === null) return;
    try {
      setSnapshot(await client.cancelModelSweep(jobId));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : String(error));
    }
  };

  const chartOutput: SweepOutputOption | undefined =
    runContext?.outputs.find((o) => o.key === chartOutputKey) ?? runContext?.outputs[0];

  const exportSvg = (): void => {
    const node = svgRef.current;
    if (node === null || chartOutput === undefined) return;
    const clone = node.cloneNode(true) as SVGSVGElement;
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", String(VIEW_W));
    clone.setAttribute("height", String(VIEW_H));
    const name = `sweep-${sweepOutputKey(chartOutput.output).replace(/[^a-zA-Z0-9_-]+/g, "-")}.svg`;
    download(name, new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml" }));
  };

  const exportCsv = (): void => {
    if (snapshot === null || runContext === null) return;
    const { variable: runVar, outputs } = runContext;
    const header = [
      `${runVar.label} [${runVar.unit}]`,
      ...outputs.map((o) => `${o.label} [${o.unit}]`),
      "status",
      "reason",
    ];
    const lines = [header.map(csvCell).join(",")];
    for (const point of snapshot.points) {
      const cells: (string | number | null)[] = [runVar.toDisplay(point.value)];
      for (const output of outputs) {
        const si = sweepOutputSiValue(point, output.output);
        cells.push(si === null ? null : output.toDisplay(si));
      }
      cells.push(point.status, point.reason ?? "");
      lines.push(cells.map(csvCell).join(","));
    }
    download("sweep.csv", new Blob([lines.join("\n")], { type: "text/csv" }));
  };

  const tableColumns: StudioColumn[] =
    runContext === null
      ? []
      : [
          { key: "x", header: runContext.variable.label, unit: runContext.variable.unit, numeric: true },
          ...runContext.outputs.map((o) => ({ key: o.key, header: o.label, unit: o.unit, numeric: true })),
          { key: "status", header: "status", numeric: false },
        ];
  const tableRows: StudioRow[] =
    snapshot === null || runContext === null
      ? []
      : snapshot.points.map((point) => {
          const values: StudioRow["values"] = { x: runContext.variable.toDisplay(point.value) };
          for (const output of runContext.outputs) {
            const si = sweepOutputSiValue(point, output.output);
            values[output.key] = si === null ? null : output.toDisplay(si);
          }
          values["status"] = point.status;
          return { id: `pt${point.index}`, label: `#${point.index}`, values };
        });

  const outputGroup = (kind: SweepOutputOption["output"]["kind"], title: string): React.JSX.Element => (
    <div className="studio-sweep-output-group">
      <h5 className="studio-sub-title">{title}</h5>
      {outputOptions
        .filter((o) => o.output.kind === kind)
        .map((o) => (
          <label key={o.key} className="studio-sweep-output-row">
            <input
              type="checkbox"
              checked={selectedOutputKeys.includes(o.key)}
              onChange={(e) => toggleOutput(o.key, e.target.checked)}
            />
            <span className="studio-mono">{o.label}</span>
            <span className="studio-muted">[{o.unit}]</span>
          </label>
        ))}
    </div>
  );

  if (variableOptions.length === 0) {
    return (
      <p className="studio-muted">
        No set input to vary in this model — set a component parameter or a connection
        constraint first.
      </p>
    );
  }

  return (
    <div className="studio-sweep">
      <div className="studio-sweep-controls">
        <label className="studio-sweep-field">
          Variable
          <select
            value={variable?.key ?? ""}
            onChange={(e) => setVariableKey(e.target.value)}
          >
            {variableOptions.map((o) => (
              <option key={o.key} value={o.key}>
                {o.label} ({o.detail})
                {o.blockedByCondition !== null ? " — owned by conditions" : ""}
              </option>
            ))}
          </select>
        </label>
        <label className="studio-sweep-field">
          Min <span className="studio-muted">[{variable?.unit}]</span>
          <input type="text" inputMode="decimal" value={minText} onChange={(e) => setMinText(e.target.value)} />
        </label>
        <label className="studio-sweep-field">
          Max <span className="studio-muted">[{variable?.unit}]</span>
          <input type="text" inputMode="decimal" value={maxText} onChange={(e) => setMaxText(e.target.value)} />
        </label>
        <label className="studio-sweep-field">
          Points (2–{MAX_POINTS})
          <input type="text" inputMode="numeric" value={nText} onChange={(e) => setNText(e.target.value)} />
        </label>
        <div className="studio-sweep-actions">
          <button
            type="button"
            className="of-btn-primary"
            disabled={running || variable === undefined || variable?.blockedByCondition != null}
            onClick={() => void run()}
          >
            Run sweep
          </button>
          {running ? (
            <button type="button" className="of-btn-secondary" onClick={() => void cancel()}>
              Cancel
            </button>
          ) : null}
        </div>
      </div>

      <div className="studio-sweep-outputs">
        {outputGroup("performance", "Performance indicators")}
        {outputGroup("connection", "Connection quantities")}
        {outputGroup("component", "Component quantities")}
      </div>

      {errorMessage !== null ? (
        <p className="studio-reason" role="alert">
          {errorMessage}
        </p>
      ) : null}

      {snapshot !== null && runContext !== null ? (
        <>
          <p className="studio-muted studio-sweep-status" role="status">
            Sweep {snapshot.status} · {snapshot.points.length}/{snapshot.n_points} points
            {snapshot.error !== null ? ` · ${snapshot.error}` : ""}
          </p>
          {runContext.outputs.length > 0 ? (
            <div className="studio-sweep-chart-head">
              <label className="studio-sweep-field">
                Chart output
                <select
                  value={chartOutput?.key ?? ""}
                  onChange={(e) => setChartOutputKey(e.target.value)}
                >
                  {runContext.outputs.map((o) => (
                    <option key={o.key} value={o.key}>
                      {o.label} [{o.unit}]
                    </option>
                  ))}
                </select>
              </label>
              <div className="studio-sweep-actions">
                <button type="button" className="of-btn-secondary" disabled={chartOutput === undefined} onClick={exportSvg}>
                  SVG
                </button>
                <button type="button" className="of-btn-secondary" onClick={exportCsv}>
                  CSV
                </button>
              </div>
            </div>
          ) : null}
          <SweepChart
            points={snapshot.points}
            variable={runContext.variable}
            output={chartOutput ?? null}
            svgRef={svgRef}
          />
          <StudioTable
            caption="Sweep results"
            firstColumnHeader="point"
            columns={tableColumns}
            rows={tableRows}
          />
        </>
      ) : (
        <p className="studio-muted">
          Vary one input over a bounded range; failed points stay gaps with their status.
        </p>
      )}
    </div>
  );
}
