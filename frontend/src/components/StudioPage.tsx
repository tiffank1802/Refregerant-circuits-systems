/**
 * Studio (M2a) : ouverture d'un modèle de référence sur canvas, formulaires
 * générés depuis le catalogue (paramètres de composants et spécifications
 * de connexions avec unités et bornes, rien d'écrit par composant),
 * validation/résolution via /api/v1/model/*, sauvegarde/chargement JSON.
 *
 * Hors périmètre M2a : glisser-déposer (nœuds fixes, ``nodesDraggable``
 * désactivé) et création de modèle (aucun ajout de composant/connexion).
 * Valeurs affichées uniquement si le statut de résolution vaut ``ok`` ;
 * les erreurs structurées du backend colorent les éléments fautifs.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  BackgroundVariant,
  MarkerType,
  Panel,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import type { CycleClient } from "../api/client";
import {
  analysisIdSets,
  countSetStateProperties,
  errorIdSets,
  findComponent,
  findConnection,
  fluidEntries,
  formatBound,
  glyphKeyForType,
  modelFluidName,
  setComponentLabel,
  setComponentParameter,
  setConnectionGuess,
  setConnectionSpecification,
  setFluidFraction,
  unitLabel,
  type AnalysisSuggestion,
  type CatalogComponentEntry,
  type CatalogConnectionEntry,
  type CatalogPropertyEntry,
  type ModelAnalysisResponse,
  type ModelError,
  type ModelJson,
  type ModelSelection,
  type ModelSolveResponse,
} from "../state/modeler";
import { circuitFromStudioModel } from "./circuit/adapters";
import { CircuitCanvas } from "./circuit/CircuitCanvas";
import { SetupBlock } from "./SetupBlock";
import { StudioDiagram, type DiagramStatePoint } from "./StudioDiagram";
import { StudioTable, type StudioRow } from "./StudioTable";
import { GRID_X, GRID_Y, pickEdgeSides, type PortMap } from "./openflume/CanvasLayout";
import { CanvasControls } from "./openflume/CanvasControls";
import { OpenFlumeNodeView, type OpenFlumeNode } from "./openflume/CanvasNodeGlyph";
import { Icon } from "./openflume/Icons";
import { TOKENS } from "../state/tokens";

const nodeTypes: NodeTypes = { openflume: OpenFlumeNodeView };
const STUDIO_ERROR_COLOR = "#e5534b";
const STUDIO_UNDER_COLOR = "#3b82f6";
const STUDIO_WELL_COLOR = "#2ea043";
const DEFAULT_TEMPLATE = "simple_stage";
/** Circuits rendus par le nouveau renderer partagé (validation en cours). */
const SHARED_RENDERER_TEMPLATES = new Set(["simple_stage", "c1_ejector"]);

function positionsOf(model: ModelJson): Map<string, { x: number; y: number }> {
  const positions = new Map<string, { x: number; y: number }>();
  model.components.forEach((component, index) => {
    const cell = component.position ?? {
      x: index % 4,
      y: Math.floor(index / 4),
    };
    positions.set(component.id, { x: cell.x * GRID_X, y: cell.y * GRID_Y });
  });
  return positions;
}

function portsOf(model: ModelJson): Map<string, PortMap> {
  const positions = positionsOf(model);
  const ports = new Map<string, PortMap>();
  for (const component of model.components) {
    ports.set(component.id, { inPorts: {}, outPorts: {} });
  }
  for (const connection of model.connections) {
    const kind = connection.kind === "power" ? "work" : "refrigerant";
    const { sourceSide, targetSide } = pickEdgeSides(
      positions.get(connection.from.component),
      positions.get(connection.to.component),
    );
    const source = ports.get(connection.from.component);
    const target = ports.get(connection.to.component);
    if (source !== undefined) source.outPorts[sourceSide] = kind;
    if (target !== undefined) target.inPorts[targetSide] = kind;
  }
  return ports;
}

interface StudioCanvasProps {
  model: ModelJson;
  selection: ModelSelection | null;
  errorComponents: Set<string>;
  errorConnections: Set<string>;
  underComponents: Set<string>;
  overComponents: Set<string>;
  underConnections: Set<string>;
  overConnections: Set<string>;
  wellPosed: boolean;
  fitSignal: number;
  templateName: string;
  onSelect(selection: ModelSelection | null): void;
}

function StudioCanvas({
  model,
  selection,
  errorComponents,
  errorConnections,
  underComponents,
  overComponents,
  underConnections,
  overConnections,
  wellPosed,
  fitSignal,
  templateName,
  onSelect,
}: StudioCanvasProps): React.JSX.Element {
  const { fitView } = useReactFlow();

  useEffect(() => {
    if (fitSignal === 0) return;
    const id = window.setTimeout(() => void fitView({ padding: 0.22, duration: 180 }), 40);
    return () => window.clearTimeout(id);
  }, [fitSignal, fitView]);

  const { nodes, edges } = useMemo(() => {
    const positions = positionsOf(model);
    const ports = portsOf(model);
    const flowNodes: OpenFlumeNode[] = model.components.map((component) => {
      const isSelected =
        selection?.kind === "component" && selection.id === component.id;
      const hasError = errorComponents.has(component.id);
      const constraintTone = overComponents.has(component.id)
        ? "over"
        : underComponents.has(component.id)
          ? "under"
          : wellPosed
            ? "well"
            : undefined;
      return {
        id: component.id,
        type: "openflume",
        position: positions.get(component.id) ?? { x: 0, y: 0 },
        selected: isSelected,
        data: {
          label: component.label ?? component.id,
          nodeType: glyphKeyForType(component.type),
          stage: null,
          fillColor: hasError ? STUDIO_ERROR_COLOR : TOKENS.accent60,
          readout: "",
          selected: isSelected,
          showLabels: true,
          ports: ports.get(component.id) ?? { inPorts: {}, outPorts: {} },
          constraintTone,
        },
      };
    });
    const flowEdges: Edge[] = model.connections.map((connection) => {
      const { sourceSide, targetSide } = pickEdgeSides(
        positions.get(connection.from.component),
        positions.get(connection.to.component),
      );
      const isSelected =
        selection?.kind === "connection" && selection.id === connection.id;
      const hasError = errorConnections.has(connection.id);
      const isPower = connection.kind === "power";
      const isOver = overConnections.has(connection.id);
      const isUnder = underConnections.has(connection.id);
      const stroke = hasError
        ? STUDIO_ERROR_COLOR
        : isOver
          ? STUDIO_ERROR_COLOR
          : isUnder
            ? STUDIO_UNDER_COLOR
            : isSelected
              ? TOKENS.accent40
              : wellPosed
                ? STUDIO_WELL_COLOR
                : isPower
                  ? TOKENS.diagramBranch
                  : TOKENS.diagramFluid;
      return {
        id: connection.id,
        source: connection.from.component,
        target: connection.to.component,
        sourceHandle: `${sourceSide}-out`,
        targetHandle: `${targetSide}-in`,
        type: "smoothstep",
        className: "studio-edge",
        label: connection.id,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          width: 12,
          height: 12,
          color: stroke,
        },
        style: {
          stroke,
          strokeWidth: isSelected || hasError || isOver || isUnder ? 2.8 : 1.8,
          strokeDasharray: isPower ? "2 3" : undefined,
        },
        labelStyle: { fontSize: 10, fill: "#ebebf5", fontVariantNumeric: "tabular-nums" },
        labelBgStyle: {
          fill: "#1c1c1e",
          fillOpacity: 0.92,
          stroke: "rgba(84,84,88,0.6)",
          strokeWidth: 1,
        },
        labelBgPadding: [4, 2] as [number, number],
        labelBgBorderRadius: 4,
      };
    });
    return { nodes: flowNodes as Node[], edges: flowEdges };
  }, [
    model,
    selection,
    errorComponents,
    errorConnections,
    underComponents,
    overComponents,
    underConnections,
    overConnections,
    wellPosed,
  ]);

  if (SHARED_RENDERER_TEMPLATES.has(templateName)) {
    return (
      <CircuitCanvas
        input={circuitFromStudioModel(model)}
        selectedNodeId={selection?.kind === "component" ? selection.id : null}
        selectedEdgeId={selection?.kind === "connection" ? selection.id : null}
        onSelect={(picked) =>
          onSelect(
            picked === null
              ? null
              : picked.kind === "node"
                ? { kind: "component", id: picked.id }
                : { kind: "connection", id: picked.id },
          )
        }
        ariaLabel="Studio circuit (shared renderer)"
      />
    );
  }

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      fitView
      fitViewOptions={{ padding: 0.22 }}
      minZoom={0.25}
      maxZoom={2.2}
      nodesDraggable={false}
      nodesConnectable={false}
      elementsSelectable
      onNodeClick={(_event, node) => onSelect({ kind: "component", id: node.id })}
      onEdgeClick={(_event, edge) => onSelect({ kind: "connection", id: edge.id })}
      onPaneClick={() => onSelect(null)}
      proOptions={{ hideAttribution: true }}
    >
      <Background
        variant={BackgroundVariant.Lines}
        gap={24}
        size={1}
        color={TOKENS.diagramGridMinor}
      />
      <Panel position="bottom-left">
        <CanvasControls />
      </Panel>
    </ReactFlow>
  );
}

/** Triplet -> nombre : ``undefined`` = ignorer la frappe, ``null`` = effacer. */
function parseNumberInput(raw: string): number | null | undefined {
  if (raw === "") return null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : undefined;
}

interface StudioNumberRowProps {
  fieldId: string;
  name: string;
  prop: CatalogPropertyEntry;
  value: number | undefined;
  onSet(value: number | null): void;
}

function StudioNumberRow({
  fieldId,
  name,
  prop,
  value,
  onSet,
}: StudioNumberRowProps): React.JSX.Element {
  return (
    <div className="studio-field-row">
      <label className="studio-field-name" htmlFor={fieldId}>
        {name}
      </label>
      <div className="of-field">
        <input
          id={fieldId}
          type="number"
          step="any"
          value={value ?? ""}
          onChange={(event) => {
            const parsed = parseNumberInput(event.target.value);
            if (parsed !== undefined) onSet(parsed);
          }}
        />
        {unitLabel(prop) !== "" ? (
          <span className="of-field-unit">{unitLabel(prop)}</span>
        ) : null}
      </div>
      <span className="studio-field-bounds">
        {formatBound(prop.min)} … {formatBound(prop.max)}
      </span>
      <button
        type="button"
        className="of-ghost-btn-xs"
        title={value === undefined ? "Not set" : "Clear constraint"}
        disabled={value === undefined}
        onClick={() => onSet(null)}
      >
        ×
      </button>
    </div>
  );
}

interface FluidEditorProps {
  composition: [string, number][];
  fluidList: string[] | null;
  onSetFluid(fluid: string, fraction: number | null): void;
}

function FluidEditor({
  composition,
  fluidList,
  onSetFluid,
}: FluidEditorProps): React.JSX.Element {
  const [newFluid, setNewFluid] = useState("");
  const [newFraction, setNewFraction] = useState("");
  const parsed = parseNumberInput(newFraction);
  const canAdd = newFluid.trim() !== "" && typeof parsed === "number";
  return (
    <div className="studio-fluid">
      {fluidList !== null ? (
        <datalist id="studio-fluid-list">
          {fluidList.map((name) => (
            <option key={name} value={name} />
          ))}
        </datalist>
      ) : null}
      <div className="studio-fluid-head">
        <span className="studio-field-name">fluid</span>
        <span className="studio-field-bounds">composition (fractions)</span>
      </div>
      {composition.map(([fluid, fraction]) => (
        <div className="studio-fluid-row" key={fluid}>
          <span className="studio-fluid-name">{fluid}</span>
          <div className="of-field">
            <input
              aria-label={`fraction of ${fluid}`}
              type="number"
              step="any"
              min={0}
              value={fraction}
              onChange={(event) => {
                const next = parseNumberInput(event.target.value);
                if (typeof next === "number") onSetFluid(fluid, next);
              }}
            />
          </div>
          <button
            type="button"
            className="of-ghost-btn-xs"
            title={`Remove ${fluid}`}
            onClick={() => onSetFluid(fluid, null)}
          >
            ×
          </button>
        </div>
      ))}
      <div className="studio-fluid-row">
        <input
          className="studio-fluid-name-input"
          aria-label="new fluid name"
          type="text"
          list={fluidList !== null ? "studio-fluid-list" : undefined}
          placeholder="Search a CoolProp fluid (e.g. R134a)"
          value={newFluid}
          onChange={(event) => setNewFluid(event.target.value)}
        />
        <div className="of-field">
          <input
            aria-label="new fluid fraction"
            type="number"
            step="any"
            min={0}
            value={newFraction}
            onChange={(event) => setNewFraction(event.target.value)}
          />
        </div>
        <button
          type="button"
          className="of-ghost-btn-xs"
          disabled={!canAdd}
          onClick={() => {
            if (canAdd) {
              onSetFluid(newFluid.trim(), parsed);
              setNewFluid("");
              setNewFraction("");
            }
          }}
        >
          {"Add"}
        </button>
      </div>
    </div>
  );
}

interface ComponentInspectorProps {
  componentId: string;
  entry: CatalogComponentEntry | undefined;
  label: string;
  parameters: Record<string, number>;
  errorCount: number;
  onLabel(label: string): void;
  onParameter(name: string, value: number | null): void;
}

function ComponentInspector({
  componentId,
  entry,
  label,
  parameters,
  errorCount,
  onLabel,
  onParameter,
}: ComponentInspectorProps): React.JSX.Element {
  const errorBadge =
    errorCount > 0 ? { tone: "error" as const, label: String(errorCount) } : null;
  const portsSummary =
    entry === undefined
      ? "type not in catalog"
      : [
          `in: ${entry.fluid_inlets.join(", ") || "—"}`,
          `out: ${entry.fluid_outlets.join(", ") || "—"}`,
          `power in: ${entry.power_inlets.join(", ") || "—"}`,
          `power out: ${entry.power_outlets.join(", ") || "—"}`,
        ].join(" · ");
  return (
    <div className="studio-inspector-form">
      <SetupBlock id="component" title="Component" badge={errorBadge}>
      <div className="studio-inspector-title">
        <span className="studio-mono">{componentId}</span>
        {entry !== undefined ? <span className="studio-muted">{entry.module}</span> : null}
      </div>
      <div className="studio-field-row">
        <label className="studio-field-name" htmlFor="studio-comp-label">
          label
        </label>
        <div className="of-field">
          <input
            id="studio-comp-label"
            type="text"
            value={label}
            placeholder={componentId}
            onChange={(event) => onLabel(event.target.value)}
          />
        </div>
        <span className="studio-field-bounds">text</span>
        <span />
      </div>
      <p className="studio-ports">{portsSummary}</p>
      </SetupBlock>
      <SetupBlock id="parameters" title="Parameters" badge={errorBadge}>
      {entry === undefined ? (
        <p className="studio-muted">No catalog entry — parameters cannot be edited safely.</p>
      ) : (
        Object.entries(entry.parameters)
          .sort(([a], [b]) => a.localeCompare(b))
          .map(([name, prop]) => (
            <StudioNumberRow
              key={name}
              fieldId={`studio-param-${componentId}-${name}`}
              name={name}
              prop={prop}
              value={parameters[name]}
              onSet={(value) => onParameter(name, value)}
            />
          ))
      )}
      </SetupBlock>
    </div>
  );
}

interface ConnectionInspectorProps {
  connectionId: string;
  kind: string;
  fromText: string;
  toText: string;
  entry: CatalogConnectionEntry | undefined;
  specifications: Record<string, number | Record<string, number>>;
  guesses: Record<string, number>;
  errorCount: number;
  missingCount: number;
  fluidList: string[] | null;
  onSpecification(name: string, value: number | null): void;
  onGuess(name: string, value: number | null): void;
  onFluid(fluid: string, fraction: number | null): void;
}

function ConnectionInspector({
  connectionId,
  kind,
  fromText,
  toText,
  entry,
  specifications,
  guesses,
  errorCount,
  missingCount,
  fluidList,
  onSpecification,
  onGuess,
  onFluid,
}: ConnectionInspectorProps): React.JSX.Element {
  const stateCount = countSetStateProperties(
    { id: connectionId, from: { component: "", port: "" }, to: { component: "", port: "" }, specifications },
    entry?.state_properties,
  );
  const errorBadge =
    errorCount > 0 ? { tone: "error" as const, label: String(errorCount) } : null;
  const specBadge =
    errorBadge ??
    (missingCount > 0 ? { tone: "missing" as const, label: String(missingCount) } : null);
  const sortedProps = Object.entries(entry?.specifiable_properties ?? {}).sort(([a], [b]) =>
    a.localeCompare(b),
  );
  return (
    <div className="studio-inspector-form">
      <SetupBlock id="connection" title="Connection" badge={errorBadge}>
        <div className="studio-inspector-title">
          <span className="studio-mono">{connectionId}</span>
          <span className="of-pill">{kind}</span>
        </div>
        <p className="studio-ports">
          {fromText} → {toText}
        </p>
      </SetupBlock>
      {entry === undefined ? (
        <p className="studio-muted">No catalog entry for this connection kind.</p>
      ) : (
        <>
          <SetupBlock id="specifications" title="Specifications" badge={specBadge}>
            {sortedProps.map(([name, prop]) =>
              prop.value_kind === "composition" ? (
                <FluidEditor
                  key={name}
                  composition={fluidEntries({
                    id: connectionId,
                    from: { component: "", port: "" },
                    to: { component: "", port: "" },
                    specifications,
                  })}
                  fluidList={fluidList}
                  onSetFluid={onFluid}
                />
              ) : (
                <StudioNumberRow
                  key={name}
                  fieldId={`studio-spec-${connectionId}-${name}`}
                  name={name}
                  prop={prop}
                  value={
                    typeof specifications[name] === "number"
                      ? (specifications[name] as number)
                      : undefined
                  }
                  onSet={(value) => onSpecification(name, value)}
                />
              ),
            )}
            {stateCount >= 2 ? (
              <p className="studio-warn">
                {stateCount} state properties are set — a fluid state is fixed by two of them
                (plus composition); the solver will report over-specification.
              </p>
            ) : null}
          </SetupBlock>
          <SetupBlock id="initial-guesses" title="Initial guesses" defaultOpen={false}>
            <p className="studio-muted">
              Starting values for the solver only — they never count toward the degrees of freedom
              and cannot replace a missing specification.
            </p>
            {sortedProps
              .filter(([, prop]) => prop.value_kind !== "composition")
              .map(([name, prop]) => (
                <StudioNumberRow
                  key={name}
                  fieldId={`studio-guess-${connectionId}-${name}`}
                  name={name}
                  prop={prop}
                  value={guesses[name]}
                  onSet={(value) => onGuess(name, value)}
                />
              ))}
          </SetupBlock>
        </>
      )}
    </div>
  );
}

interface SuggestionGhostRowProps {
  suggestion: AnalysisSuggestion;
  onApply(suggestion: AnalysisSuggestion): void;
  onDismiss(): void;
}

/** Contrainte fantôme : appliquée seulement sur acceptation explicite. */
function SuggestionGhostRow({
  suggestion,
  onApply,
  onDismiss,
}: SuggestionGhostRowProps): React.JSX.Element {
  const [rawValue, setRawValue] = useState(String(suggestion.value));
  const parsed = parseNumberInput(rawValue);
  const canApply = typeof parsed === "number";
  return (
    <div className="studio-ghost">
      <span className="studio-ghost-text">
        Set <span className="studio-mono">{suggestion.connection_id}.{suggestion.property}</span>
        {suggestion.closes_fully
          ? " — closes the system"
          : ` — DOF → ${suggestion.dof_after}`}
      </span>
      <div className="of-field studio-ghost-value">
        <input
          aria-label={`suggested value for ${suggestion.connection_id}.${suggestion.property}`}
          type="number"
          step="any"
          value={rawValue}
          onChange={(event) => setRawValue(event.target.value)}
        />
      </div>
      <button
        type="button"
        className="of-btn-secondary studio-ghost-apply"
        disabled={!canApply}
        onClick={() => {
          if (canApply) onApply({ ...suggestion, value: parsed });
        }}
      >
        Apply
      </button>
      <button
        type="button"
        className="of-ghost-btn-xs"
        title="Dismiss suggestion"
        onClick={onDismiss}
      >
        ×
      </button>
    </div>
  );
}

interface ConstraintPanelProps {
  analysis: ModelAnalysisResponse | null;
  dismissed: Set<string>;
  onSelect(selection: ModelSelection): void;
  onApplySuggestion(suggestion: AnalysisSuggestion): void;
  onDismissSuggestion(key: string): void;
}

/** Panneau de contraintes (esquisse) : bleu sous-, vert bien posé, rouge sur-contraint. */
function ConstraintPanel({
  analysis,
  dismissed,
  onSelect,
  onApplySuggestion,
  onDismissSuggestion,
}: ConstraintPanelProps): React.JSX.Element {
  const selectObject = (id: string, objectKind: string): void => {
    onSelect(
      objectKind === "component"
        ? { kind: "component", id }
        : { kind: "connection", id },
    );
  };
  const visibleSuggestions = (analysis?.suggestions ?? []).filter(
    (suggestion) => !dismissed.has(`${suggestion.connection_id}.${suggestion.property}`),
  );
  return (
    <div className="studio-constraints">
      {analysis === null ? (
        <p className="studio-muted">Structural analysis unavailable.</p>
      ) : analysis.status === "well" ? (
        <p className="studio-constraint-status is-well">
          Fully constrained (structurally) — every variable is determined by the specifications.
        </p>
      ) : analysis.status === "under" ? (
        <p className="studio-constraint-status is-under">
          Under-constrained — {analysis.dof} degree(s) of freedom remain.
        </p>
      ) : analysis.status === "over" ? (
        <p className="studio-constraint-status is-over">
          Over-constrained — competing specifications must be removed.
        </p>
      ) : (
        <p className="studio-constraint-status is-over">
          Analysis {analysis.status}
          {analysis.errors[0] ? `: ${analysis.errors[0].message}` : ""}
        </p>
      )}
      {analysis !== null ? <p className="studio-muted">{analysis.note}</p> : null}
      {analysis !== null && analysis.free_variables.length > 0 ? (
        <>
          <h5 className="studio-sub-title">Free variables</h5>
          <ul className="studio-constraint-list">
            {analysis.free_variables.map((variable) => (
              <li key={`${variable.id}-${variable.property}-${variable.label}`}>
                <button
                  type="button"
                  className="studio-constraint-row is-under"
                  onClick={() => selectObject(variable.id, variable.object_kind)}
                >
                  <span className="studio-mono">{variable.id}.{variable.property}</span>
                  <span className="studio-muted">not determined</span>
                </button>
              </li>
            ))}
          </ul>
        </>
      ) : null}
      {analysis !== null && analysis.conflicts.length > 0 ? (
        <>
          <h5 className="studio-sub-title">Conflicting constraints</h5>
          <ul className="studio-constraint-list">
            {analysis.conflicts.map((part, partIndex) =>
              part.equations.map((equation) => (
                <li key={`${equation.id}-${equation.name}-${partIndex}`}>
                  <button
                    type="button"
                    className="studio-constraint-row is-over"
                    onClick={() => selectObject(equation.id, equation.object_kind)}
                  >
                    <span className="studio-mono">{equation.id}.{equation.name}</span>
                    <span className="studio-muted">in conflict ({partIndex + 1})</span>
                  </button>
                </li>
              )),
            )}
          </ul>
        </>
      ) : null}
      {visibleSuggestions.length > 0 ? (
        <>
          <h5 className="studio-sub-title">Suggested specifications</h5>
          {visibleSuggestions.map((suggestion) => (
            <SuggestionGhostRow
              key={`${suggestion.connection_id}.${suggestion.property}`}
              suggestion={suggestion}
              onApply={onApplySuggestion}
              onDismiss={() =>
                onDismissSuggestion(`${suggestion.connection_id}.${suggestion.property}`)
              }
            />
          ))}
        </>
      ) : null}
    </div>
  );
}

const COMPONENT_PARAM_KEYS = ["eta", "PR", "m", "w"] as const;

function ResultsPanel({ result }: { result: ModelSolveResponse }): React.JSX.Element {
  const fluidRows: StudioRow[] = Object.entries(result.connections)
    .filter(([, values]) => !("E" in values))
    .map(([id, values]) => ({
      id,
      label: id,
      values: {
        T: values["T"] ?? null,
        p: values["p"] ?? null,
        h: values["h"] ?? null,
        m: values["m"] ?? null,
        x: values["x"] ?? null,
      },
    }));
  const powerRows: StudioRow[] = Object.entries(result.connections)
    .filter(([, values]) => "E" in values)
    .map(([id, values]) => ({
      id,
      label: id,
      values: { E: values["E"] ?? null },
    }));
  const componentRows: StudioRow[] = Object.entries(result.components).map(([id, values]) => ({
    id,
    label: id,
    values: Object.fromEntries(
      COMPONENT_PARAM_KEYS.map((key) => [
        key,
        typeof values[key] === "number" ? values[key] : null,
      ]),
    ),
  }));
  return (
    <div className="studio-results">
      <h4 className="studio-section-title">Results (status ok)</h4>
      {fluidRows.length > 0 ? (
        <StudioTable
          caption="Connections"
          firstColumnHeader="connection"
          columns={[
            { key: "T", header: "T", unit: "K", numeric: true },
            { key: "p", header: "p", unit: "Pa", numeric: true },
            { key: "h", header: "h", unit: "J/kg", numeric: true },
            { key: "m", header: "ṁ", unit: "kg/s", numeric: true },
            { key: "x", header: "x", unit: "—", numeric: true },
          ]}
          rows={fluidRows}
        />
      ) : null}
      {powerRows.length > 0 ? (
        <StudioTable
          caption="Power connections"
          firstColumnHeader="power connection"
          columns={[{ key: "E", header: "E", unit: "W", numeric: true }]}
          rows={powerRows}
        />
      ) : null}
      {componentRows.length > 0 ? (
        <StudioTable
          caption="Components"
          firstColumnHeader="component"
          columns={[
            { key: "eta", header: "eta", unit: "—", numeric: true },
            { key: "PR", header: "PR", unit: "—", numeric: true },
            { key: "m", header: "m", unit: "kg", numeric: true },
            { key: "w", header: "w", unit: "—", numeric: true },
          ]}
          rows={componentRows}
        />
      ) : null}
    </div>
  );
}

export interface StudioPageProps {
  client: CycleClient;
}

export function StudioPage({ client }: StudioPageProps): React.JSX.Element {
  const [catalog, setCatalog] = useState<Awaited<ReturnType<CycleClient["getModelCatalog"]>> | null>(null);
  const [fluidList, setFluidList] = useState<string[] | null>(null);
  const [templateNames, setTemplateNames] = useState<string[]>([]);
  const [templateName, setTemplateName] = useState(DEFAULT_TEMPLATE);
  const [model, setModel] = useState<ModelJson | null>(null);
  const [selection, setSelection] = useState<ModelSelection | null>(null);
  const [errors, setErrors] = useState<ModelError[]>([]);
  const [solveResult, setSolveResult] = useState<ModelSolveResponse | null>(null);
  const [analysis, setAnalysis] = useState<ModelAnalysisResponse | null>(null);
  const [dismissedSuggestions, setDismissedSuggestions] = useState<Set<string>>(new Set());
  const [bottomTab, setBottomTab] = useState<"results" | "ph" | "ts">("results");
  const analysisTokenRef = useRef(0);
  const [busy, setBusy] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);
  const [fitSignal, setFitSignal] = useState(0);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const applyModel = (next: ModelJson): void => {
    setModel(next);
    setSelection(null);
    setErrors([]);
    setSolveResult(null);
    setBanner(null);
    setDismissedSuggestions(new Set());
    setFitSignal((signal) => signal + 1);
  };

  // Analyse structurelle (sans résolution) relancée à chaque édition du modèle.
  useEffect(() => {
    if (model === null) {
      setAnalysis(null);
      return;
    }
    const token = ++analysisTokenRef.current;
    const timer = window.setTimeout(() => {
      client
        .analyzeModel(model)
        .then((body) => {
          if (analysisTokenRef.current === token) setAnalysis(body);
        })
        .catch(() => {
          if (analysisTokenRef.current === token) setAnalysis(null);
        });
    }, 350);
    return () => window.clearTimeout(timer);
  }, [client, model]);

  const editModel = (next: ModelJson): void => {
    setModel(next);
    setSolveResult(null);
    setErrors([]);
  };

  const openTemplate = (name: string): void => {
    setBusy("open");
    client
      .getModelTemplate(name)
      .then((loaded) => applyModel(loaded))
      .catch((error: unknown) =>
        setBanner(error instanceof Error ? error.message : String(error)),
      )
      .finally(() => setBusy(null));
  };

  useEffect(() => {
    let cancelled = false;
    client
      .getModelCatalog()
      .then((data) => {
        if (!cancelled) setCatalog(data);
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setBanner(error instanceof Error ? error.message : String(error));
        }
      });
    client
      .getModelTemplates()
      .then((data) => {
        if (cancelled) return;
        setTemplateNames(data.templates);
        const initial = data.templates.includes(DEFAULT_TEMPLATE)
          ? DEFAULT_TEMPLATE
          : (data.templates[0] ?? null);
        if (initial !== null) {
          setTemplateName(initial);
          openTemplate(initial);
        }
      })
      .catch(() => undefined);
    client
      .getModelFluids()
      .then((data) => {
        if (!cancelled) setFluidList(data.fluids);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
    // Ouverture initiale uniquement.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client]);

  const runValidate = (): void => {
    if (model === null) return;
    setBusy("validate");
    setBanner(null);
    client
      .validateModel(model)
      .then((body) => setErrors(body.errors))
      .catch((error: unknown) =>
        setBanner(error instanceof Error ? error.message : String(error)),
      )
      .finally(() => setBusy(null));
  };

  const runSolve = (): void => {
    if (model === null) return;
    setBusy("solve");
    setBanner(null);
    client
      .solveModel(model)
      .then((body) => {
        setSolveResult(body);
        setErrors(body.errors ?? []);
      })
      .catch((error: unknown) =>
        setBanner(error instanceof Error ? error.message : String(error)),
      )
      .finally(() => setBusy(null));
  };

  const saveModel = (): void => {
    if (model === null) return;
    const blob = new Blob([JSON.stringify(model, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${model.name ?? "model"}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const loadModelFile = (file: File): void => {
    void file
      .text()
      .then((text) => {
        const parsed: unknown = JSON.parse(text);
        if (
          typeof parsed !== "object" ||
          parsed === null ||
          !Array.isArray((parsed as ModelJson).components) ||
          !Array.isArray((parsed as ModelJson).connections)
        ) {
          throw new Error("file is not a modeller JSON model (components/connections missing)");
        }
        applyModel(parsed as ModelJson);
      })
      .catch((error: unknown) =>
        setBanner(error instanceof Error ? error.message : String(error)),
      );
  };

  const { componentIds, connectionIds } = useMemo(
    () => errorIdSets(errors),
    [errors],
  );

  const constraintSets = useMemo(() => analysisIdSets(analysis), [analysis]);
  const errorCountFor = (componentId: string | null, connectionId: string | null): number =>
    errors.filter(
      (error) => error.component_id === componentId && error.connection_id === connectionId,
    ).length;
  const constraintBadge =
    analysis === null
      ? null
      : analysis.status === "over"
        ? { tone: "error" as const, label: String(analysis.conflicts.length) }
        : analysis.status === "under"
          ? { tone: "missing" as const, label: String(analysis.dof) }
          : analysis.status === "invalid" || analysis.status === "build_error"
            ? analysis.errors.length > 0
              ? { tone: "error" as const, label: String(analysis.errors.length) }
              : null
            : null;
  const wellPosed = analysis?.status === "well";
  const constraintPill =
    analysis === null ? null : analysis.status === "under" ? (
      <span className="of-pill studio-pill-under">
        Under-constrained · DOF {analysis.dof}
      </span>
    ) : analysis.status === "well" ? (
      <span className="of-pill tone-ok">Well-posed</span>
    ) : analysis.status === "over" ? (
      <span className="of-pill tone-error">Over-constrained</span>
    ) : (
      <span className="of-pill tone-error">Analysis: {analysis.status}</span>
    );

  const selectedComponent =
    selection?.kind === "component" && model !== null
      ? findComponent(model, selection.id)
      : undefined;
  const selectedConnection =
    selection?.kind === "connection" && model !== null
      ? findConnection(model, selection.id)
      : undefined;

  const modelFluid = model !== null ? modelFluidName(model) : "water";
  const okPoints: DiagramStatePoint[] | null =
    solveResult !== null && solveResult.status === "ok" && model !== null
      ? model.connections.flatMap((connection, index) => {
          const values = solveResult.connections[connection.id];
          const p = values?.["p"];
          const h = values?.["h"];
          const s = values?.["s"];
          const t = values?.["T"];
          if (
            typeof p !== "number" ||
            typeof h !== "number" ||
            typeof s !== "number" ||
            typeof t !== "number"
          ) {
            return [];
          }
          return [
            {
              id: connection.id,
              index: index + 1,
              p_pa: p,
              h_j_per_kg: h,
              s_j_per_kgk: s,
              t_k: t,
            },
          ];
        })
      : null;

  const statusPill =
    busy !== null ? (
      <span className="of-pill tone-accent">Working…</span>
    ) : solveResult !== null ? (
      solveResult.status === "ok" ? (
        <span className="of-pill tone-ok">Converged · ok</span>
      ) : (
        <span className="of-pill tone-error">{solveResult.status}</span>
      )
    ) : errors.length > 0 ? (
      <span className="of-pill tone-error">Invalid model</span>
    ) : (
      <span className="of-pill">Ready</span>
    );

  return (
    <div className="studio-shell">
      <div className="studio-toolbar">
        <label className="studio-toolbar-label" htmlFor="studio-template-select">
          Template
        </label>
        <select
          id="studio-template-select"
          className="of-chip-select"
          value={templateName}
          onChange={(event) => setTemplateName(event.target.value)}
        >
          {templateNames.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="of-btn-secondary"
          disabled={busy !== null}
          onClick={() => openTemplate(templateName)}
        >
          Open
        </button>
        <span className="studio-toolbar-sep" />
        <button
          type="button"
          className="of-btn-secondary"
          disabled={model === null}
          onClick={saveModel}
        >
          <Icon name="save" size={13} /> Save JSON
        </button>
        <button
          type="button"
          className="of-btn-secondary"
          onClick={() => fileInputRef.current?.click()}
        >
          <Icon name="load" size={13} /> Load JSON
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept="application/json,.json"
          hidden
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file !== undefined && file !== null) loadModelFile(file);
            event.target.value = "";
          }}
        />
        <span className="studio-toolbar-spacer" />
        {constraintPill}
        {statusPill}
        <button
          type="button"
          className="of-btn-secondary"
          disabled={model === null || busy !== null}
          onClick={runValidate}
        >
          Validate
        </button>
        <button
          type="button"
          className="of-btn-primary"
          disabled={model === null || busy !== null}
          onClick={runSolve}
        >
          <Icon name="play" size={12} /> Solve
        </button>
      </div>

      {banner !== null ? (
        <div className="of-banner-error" role="alert">
          {banner}
          <button type="button" className="of-ghost-btn-xs" onClick={() => setBanner(null)}>
            Dismiss
          </button>
        </div>
      ) : null}

      <div className="studio-body">
        <div className="studio-canvas">
          {model !== null ? (
            <ReactFlowProvider>
              <StudioCanvas
                model={model}
                selection={selection}
                errorComponents={componentIds}
                errorConnections={connectionIds}
                underComponents={constraintSets.underComponents}
                overComponents={constraintSets.overComponents}
                underConnections={constraintSets.underConnections}
                overConnections={constraintSets.overConnections}
                wellPosed={wellPosed}
                fitSignal={fitSignal}
                templateName={templateName}
                onSelect={setSelection}
              />
            </ReactFlowProvider>
          ) : (
            <div className="of-canvas-empty">
              <div className="of-floating-card">
                <strong>{catalog === null ? "Loading catalog…" : "No model open"}</strong>
                <p className="of-muted">Open a template to start editing.</p>
              </div>
            </div>
          )}
        </div>

        <aside className="studio-inspector">
          {selectedComponent !== undefined ? (
            <ComponentInspector
              componentId={selectedComponent.id}
              entry={catalog?.components[selectedComponent.type]}
              label={selectedComponent.label ?? ""}
              parameters={selectedComponent.parameters ?? {}}
              errorCount={errorCountFor(selectedComponent.id, null)}
              onLabel={(label) => {
                if (model !== null) editModel(setComponentLabel(model, selectedComponent.id, label));
              }}
              onParameter={(name, value) => {
                if (model !== null) {
                  editModel(setComponentParameter(model, selectedComponent.id, name, value));
                }
              }}
            />
          ) : selectedConnection !== undefined ? (
            <ConnectionInspector
              connectionId={selectedConnection.id}
              kind={selectedConnection.kind ?? "fluid"}
              fromText={`${selectedConnection.from.component}.${selectedConnection.from.port}`}
              toText={`${selectedConnection.to.component}.${selectedConnection.to.port}`}
              entry={
                catalog?.connections[
                  selectedConnection.kind === "power" ? "PowerConnection" : "Connection"
                ]
              }
              specifications={selectedConnection.specifications ?? {}}
              guesses={selectedConnection.initial_guesses ?? {}}
              errorCount={errorCountFor(null, selectedConnection.id)}
              missingCount={
                analysis === null
                  ? 0
                  : analysis.free_variables.filter(
                      (variable) =>
                        variable.id === selectedConnection.id &&
                        variable.object_kind === "connection",
                    ).length
              }
              fluidList={fluidList}
              onSpecification={(name, value) => {
                if (model !== null) {
                  editModel(setConnectionSpecification(model, selectedConnection.id, name, value));
                }
              }}
              onGuess={(name, value) => {
                if (model !== null) {
                  editModel(setConnectionGuess(model, selectedConnection.id, name, value));
                }
              }}
              onFluid={(fluid, fraction) => {
                if (model !== null) {
                  editModel(setFluidFraction(model, selectedConnection.id, fluid, fraction));
                }
              }}
            />
          ) : (
            <div className="studio-inspector-empty">
              <p>Click a component or a connection to edit its catalog-driven constraints.</p>
              <p className="studio-muted">
                Forms are generated from the introspected catalog — every parameter and every
                connection specification, with units and bounds.
              </p>
            </div>
          )}
          {model !== null ? (
            <SetupBlock id="constraints" title="Constraints" badge={constraintBadge}>
              <ConstraintPanel
                analysis={analysis}
                dismissed={dismissedSuggestions}
                onSelect={setSelection}
                onApplySuggestion={(suggestion) => {
                  if (model !== null) {
                    editModel(
                      setConnectionSpecification(
                        model,
                        suggestion.connection_id,
                        suggestion.property,
                        suggestion.value,
                      ),
                    );
                  }
                }}
                onDismissSuggestion={(key) =>
                  setDismissedSuggestions((previous) => new Set(previous).add(key))
                }
              />
            </SetupBlock>
          ) : null}
        </aside>
      </div>

      {model !== null ? (
        <div className="studio-bottom">
          <div className="studio-bottom-tabs" role="tablist" aria-label="Results and diagrams">
            {(
              [
                ["results", "Results"],
                ["ph", "p–h diagram"],
                ["ts", "T–s diagram"],
              ] as const
            ).map(([tab, label]) => (
              <button
                key={tab}
                type="button"
                role="tab"
                aria-selected={bottomTab === tab}
                className={bottomTab === tab ? "studio-bottom-tab is-active" : "studio-bottom-tab"}
                onClick={() => setBottomTab(tab)}
              >
                {label}
              </button>
            ))}
          </div>
          {bottomTab === "results" ? (
            <>
              {errors.length > 0 || (solveResult !== null && solveResult.status !== "ok") ? (
                <div role="alert">
                  <h4 className="studio-section-title">
                    {solveResult !== null && solveResult.status !== "ok"
                      ? `Solve ${solveResult.status}`
                      : "Errors"}
                  </h4>
                  {solveResult !== null && solveResult.status !== "ok" && solveResult.reason !== null ? (
                    <p className="studio-reason">{solveResult.reason}</p>
                  ) : null}
                  <ul className="studio-error-list">
                    {errors.map((error, index) => (
                      <li key={`${error.kind}-${index}`}>
                        <button
                          type="button"
                          className="studio-error-row"
                          onClick={() => {
                            if (error.component_id !== null) {
                              setSelection({ kind: "component", id: error.component_id });
                            } else if (error.connection_id !== null) {
                              setSelection({ kind: "connection", id: error.connection_id });
                            }
                          }}
                        >
                          <span className="of-pill tone-error">{error.kind}</span>
                          <span>{error.message}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {solveResult !== null && solveResult.status === "ok" ? (
                <ResultsPanel result={solveResult} />
              ) : errors.length === 0 && solveResult === null ? (
                <p className="studio-muted">Run Solve to see results.</p>
              ) : null}
            </>
          ) : (
            <StudioDiagram client={client} fluid={modelFluid} diagram={bottomTab} points={okPoints} />
          )}
        </div>
      ) : null}
    </div>
  );
}
