/**
 * Studio (M2a) : ouverture d'un modèle de référence sur canvas, formulaires
 * générés depuis le catalogue (paramètres de composants et spécifications
 * de connexions avec unités et bornes, rien d'écrit par composant),
 * validation/résolution via /api/v1/model/*, sauvegarde/chargement JSON.
 *
 * Édition par glisser-déposer (mode Edit) : palette catalogue, déplacement
 * à la grille, connexions port à port validées avec refus motivés,
 * annulation/rétablissement — tout vit dans le JSON du modèle, routage
 * recalculé au dépôt ; une boucle fermée sans CycleCloser est signalée
 * avec offre d'insertion explicite.
 * Valeurs affichées uniquement si le statut de résolution vaut ``ok`` ;
 * les erreurs structurées du backend colorent les éléments fautifs.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { CycleClient } from "../api/client";
import {
  analysisIdSets,
  countSetStateProperties,
  errorIdSets,
  findComponent,
  findConnection,
  fluidEntries,
  formatBound,
  modelFluidName,
  canonicalFluidName,
  setComponentLabel,
  setComponentParameter,
  setConnectionGuess,
  setConnectionSpecification,
  setFluidFraction,
  setModelFluid,
  unitLabel,
  type AnalysisSuggestion,
  type CatalogComponentEntry,
  type CatalogConnectionEntry,
  type CatalogPropertyEntry,
  type ModelAnalysisResponse,
  type ModelError,
  type ModelConditions,
  type TemplateConditionsDecl,
  type ModelJson,
  type ModelSelection,
  type OwnedSpec,
  type ModelSolveResponse,
} from "../state/modeler";
import {
  addComponent,
  compatibleInlets,
  compatibleOutlets,
  componentPorts,
  connect,
  createEmptyModel,
  disconnect,
  findCloserlessCycle,
  insertCloser,
  moveComponent,
  removeComponent,
  constructorArgRefusal,
  constructorArgsOf,
  setConstructorArg,
  type EditorCell,
  type EditorPortRef,
} from "../state/editorActions";
import { circuitFromStudioModel } from "./circuit/adapters";
import { CircuitCanvas } from "./circuit/CircuitCanvas";
import { layoutCircuit } from "./circuit/circuitCore";
import { SYMBOLS, symbolKeyForTespyType, tespyPortForCanonical, type FlowKind } from "./circuit/symbols";
import { SetupBlock } from "./SetupBlock";
import { setPerformanceIndicators } from "../state/modeler";
import { StudioPerformanceEditor } from "./StudioPerformanceEditor";
import {
  ConstructorArgsEditor,
  constructorArgSpecs,
  type ConstructorArgName,
  type ConstructorArgSpec,
} from "./StudioConstructorArgs";
import { StudioSweep } from "./StudioSweep";
import { StudioDiagram, type DiagramStatePoint } from "./StudioDiagram";
import { StudioProfiles } from "./StudioProfiles";
import { computeBranches } from "../state/branches";
import { StudioTable, type StudioRow } from "./StudioTable";
import { Icon } from "./openflume/Icons";

const STUDIO_ERROR_COLOR = "#e5534b";
const STUDIO_UNDER_COLOR = "#3b82f6";
const STUDIO_WELL_COLOR = "#2ea043";
const DEFAULT_TEMPLATE = "simple_stage";

const PALETTE_GROUPS: ReadonlyArray<readonly [string, (name: string) => boolean]> = [
  ["Heat exchangers", (n) => /heatexchanger/i.test(n)],
  ["Machines", (n) => /compressor|turbine|pump/i.test(n)],
  ["Valves", (n) => /valve/i.test(n)],
  ["Vessels & mixing", (n) => /merge|splitter|separator|closer|source|sink/i.test(n)],
  ["Other", () => true],
];

/** Première cellule libre (balayage ligne par ligne) pour un dépôt au clic. */
function firstFreeCell(model: ModelJson): EditorCell {
  const taken = new Set(model.components.map((c) => `${c.position?.x ?? 0},${c.position?.y ?? 0}`));
  for (let y = 0; y < 16; y += 1) {
    for (let x = 0; x < 16; x += 1) {
      if (!taken.has(`${x},${y}`)) return { x, y };
    }
  }
  const maxX = Math.max(-1, ...model.components.map((c) => c.position?.x ?? 0));
  return { x: maxX + 1, y: 0 };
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
  /** Marqueur explicite (« conditions ») quand l'adaptateur backend possède la spec. */
  badge?: string | undefined;
}

function StudioNumberRow({
  fieldId,
  name,
  prop,
  value,
  onSet,
  badge,
}: StudioNumberRowProps): React.JSX.Element {
  return (
    <div className="studio-field-row">
      <label className="studio-field-name" htmlFor={fieldId}>
        {name}
        {badge !== undefined ? (
          <span
            className="studio-owned-badge"
            title="Written by the Conditions block — the next Apply overwrites manual edits"
          >
            {badge}
          </span>
        ) : null}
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
  badge?: string | undefined;
}

function FluidEditor({
  composition,
  fluidList,
  onSetFluid,
  badge,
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
        <span className="studio-field-name">
          fluid
          {badge !== undefined ? (
            <span
              className="studio-owned-badge"
              title="Written by the Conditions block — the next Apply overwrites manual edits"
            >
              {badge}
            </span>
          ) : null}
        </span>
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
  /** Contrôles compteur de ports (Merge/Splitter/PowerBus), si le catalogue en déclare. */
  ctorArgs?: ConstructorArgSpec[] | undefined;
  onConstructorArg?: ((name: ConstructorArgName, value: number) => string | null) | undefined;
}

function ComponentInspector({
  componentId,
  entry,
  label,
  parameters,
  errorCount,
  onLabel,
  onParameter,
  ctorArgs,
  onConstructorArg,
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
      {ctorArgs !== undefined && ctorArgs.length > 0 && onConstructorArg !== undefined ? (
        <SetupBlock id="construction" title="Construction (ports)">
          <ConstructorArgsEditor
            componentId={componentId}
            args={ctorArgs}
            onCommit={onConstructorArg}
          />
        </SetupBlock>
      ) : null}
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
  owned: OwnedSpec[];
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
  owned,
  onSpecification,
  onGuess,
  onFluid,
}: ConnectionInspectorProps): React.JSX.Element {
  const isOwned = (property: string): boolean =>
    owned.some((entry) => entry.connection === connectionId && entry.property === property);
  const anyOwnedHere = owned.some((entry) => entry.connection === connectionId);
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
                  badge={isOwned(name) ? "conditions" : undefined}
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
                  badge={isOwned(name) ? "conditions" : undefined}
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
            {anyOwnedHere ? (
              <p className="studio-muted">
                Specs badged <span className="studio-owned-badge">conditions</span> were written by
                the Conditions block. Editing them is allowed — the next Apply overwrites them.
              </p>
            ) : null}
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


interface ConditionsPanelProps {
  decl: TemplateConditionsDecl;
  values: Record<string, string>;
  busy: boolean;
  onChange(key: string, raw: string): void;
  onApply(conditions: ModelConditions): void;
}

/** Bloc Conditions générique : champs déclarés par le backend, aucun branchement par template. */
function ConditionsPanel({
  decl,
  values,
  busy,
  onChange,
  onApply,
}: ConditionsPanelProps): React.JSX.Element {
  const siValues: ModelConditions = {};
  let valid = true;
  for (const field of decl.fields) {
    const raw = values[field.key] ?? "";
    const parsed = parseNumberInput(raw);
    if (typeof parsed !== "number") {
      valid = false;
    } else {
      siValues[field.key] = parsed * field.factor + field.offset;
    }
  }
  return (
    <SetupBlock id="conditions" title="Conditions">
      <p className="studio-muted">
        Operating conditions mapped by the backend onto the model. Specs badged{" "}
        <span className="studio-owned-badge">conditions</span> in the inspector belong to this
        block — Apply overwrites manual edits there.
      </p>
      {decl.fields.map((field) => (
        <div className="studio-field-row" key={field.key}>
          <label className="studio-field-name" htmlFor={`studio-cond-${field.key}`}>
            {field.label}
          </label>
          <div className="of-field">
            <input
              id={`studio-cond-${field.key}`}
              type="number"
              step="any"
              value={values[field.key] ?? ""}
              onChange={(event) => onChange(field.key, event.target.value)}
            />
            <span className="of-field-unit">{field.unit}</span>
          </div>
        </div>
      ))}
      <button
        type="button"
        className="of-btn-primary studio-conditions-apply"
        disabled={!valid || busy}
        onClick={() => {
          if (valid) onApply(siValues);
        }}
      >
        Apply conditions
      </button>
    </SetupBlock>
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
        s: values["s"] ?? null,
        m: values["m"] ?? null,
        x: values["x"] ?? null,
      },
    }));
  const derivedRows: StudioRow[] = Object.entries(result.connections)
    .filter(([, values]) => !("E" in values))
    .map(([id, values]) => ({
      id,
      label: id,
      values: {
        rho: values["rho"] ?? null,
        u: values["u"] ?? null,
        cp: values["cp"] ?? null,
        cv: values["cv"] ?? null,
        mu: values["mu"] ?? null,
        k: values["k"] ?? null,
        a: values["a"] ?? null,
        Pr: values["Pr"] ?? null,
        phase: values["phase"] ?? null,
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
        <SetupBlock id="results-connections" title="Connections" defaultOpen>
        <StudioTable
          caption="Connections"
          firstColumnHeader="connection"
          columns={[
            { key: "T", header: "T", unit: "K", numeric: true },
            { key: "p", header: "p", unit: "Pa", numeric: true },
            { key: "h", header: "h", unit: "J/kg", numeric: true },
            { key: "s", header: "s", unit: "J/(kg·K)", numeric: true },
            { key: "m", header: "ṁ", unit: "kg/s", numeric: true },
            { key: "x", header: "x", unit: "—", numeric: true },
          ]}
          rows={fluidRows}
        />
        </SetupBlock>
      ) : null}
      {derivedRows.length > 0 ? (
        <SetupBlock id="results-derived" title="Derived properties">
        <StudioTable
          caption="Derived connection properties"
          firstColumnHeader="connection"
          columns={[
            { key: "rho", header: "ρ", unit: "kg/m³", numeric: true },
            { key: "u", header: "u", unit: "J/kg", numeric: true },
            { key: "cp", header: "cp", unit: "J/(kg·K)", numeric: true },
            { key: "cv", header: "cv", unit: "J/(kg·K)", numeric: true },
            { key: "mu", header: "μ", unit: "Pa·s", numeric: true },
            { key: "k", header: "λ", unit: "W/(m·K)", numeric: true },
            { key: "a", header: "a", unit: "m/s", numeric: true },
            { key: "Pr", header: "Pr", unit: "—", numeric: true },
            { key: "phase", header: "phase", unit: "—", numeric: false },
          ]}
          rows={derivedRows}
        />
        </SetupBlock>
      ) : null}
      {powerRows.length > 0 ? (
        <SetupBlock id="results-power" title="Power connections">
        <StudioTable
          caption="Power connections"
          firstColumnHeader="power connection"
          columns={[{ key: "E", header: "E", unit: "W", numeric: true }]}
          rows={powerRows}
        />
        </SetupBlock>
      ) : null}
      {componentRows.length > 0 ? (
        <SetupBlock id="results-components" title="Components">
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
        </SetupBlock>
      ) : null}
      {Object.keys(result.performance).length > 0 ? (
        <SetupBlock id="results-performance" title="Performance">
        <StudioTable
          caption="Performance"
          firstColumnHeader="indicator"
          columns={[{ key: "value", header: "value", unit: "—", numeric: true }]}
          rows={Object.entries(result.performance).map(([id, value]) => ({
            id,
            label: id,
            values: { value },
          }))}
        />
        </SetupBlock>
      ) : null}
    </div>
  );
}

export interface StudioPageProps {
  client: CycleClient;
  /** Entrée « Legacy… » (coque historique) ; absent = déjà en legacy. */
  onOpenLegacy?: (() => void) | undefined;
  /** Entrée « OpenFLUME WASM » (reproduction tesrust/WASM). */
  onOpenWasm?: (() => void) | undefined;
}

export function StudioPage({ client, onOpenLegacy, onOpenWasm }: StudioPageProps): React.JSX.Element {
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
  const [conditionsOwned, setConditionsOwned] = useState<OwnedSpec[]>([]);
  const [conditionDecls, setConditionDecls] = useState<Record<string, TemplateConditionsDecl>>({});
  const [conditionValues, setConditionValues] = useState<Record<string, string>>({});
  const conditionValuesFor = useRef<string | null>(null);
  const [bottomTab, setBottomTab] = useState<"results" | "profiles" | "sweep" | "ph" | "ts">("results");
  const [fluidDraft, setFluidDraft] = useState<string | null>(null);
  const analysisTokenRef = useRef(0);
  const [busy, setBusy] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState("");
  const [past, setPast] = useState<ModelJson[]>([]);
  const [future, setFuture] = useState<ModelJson[]>([]);
  const [linkHighlights, setLinkHighlights] = useState<ReadonlySet<string>>(new Set());
  const [closerDismissed, setCloserDismissed] = useState<string | null>(null);
  const linkFromRef = useRef<EditorPortRef | null>(null);

  const applyModel = (next: ModelJson): void => {
    setPast([]);
    setFuture([]);
    setModel(next);
    setSelection(null);
    setErrors([]);
    setSolveResult(null);
    setBanner(null);
    setDismissedSuggestions(new Set());
    setConditionsOwned([]);
  };

  const modelDecl: TemplateConditionsDecl | null =
    model?.name !== undefined ? (conditionDecls[model.name] ?? null) : null;
  useEffect(() => {
    if (modelDecl === null || model === null || conditionValuesFor.current === model.name) return;
    conditionValuesFor.current = model.name ?? null;
    const defaults: Record<string, string> = {};
    for (const field of modelDecl.fields) {
      defaults[field.key] = String(
        Math.round(((field.default_si - field.offset) / field.factor) * 1e6) / 1e6,
      );
    }
    setConditionValues(defaults);
  }, [modelDecl, model]);
  const baseConditionsSi: ModelConditions | null = ((): ModelConditions | null => {
    if (modelDecl === null) return null;
    const si: ModelConditions = {};
    for (const field of modelDecl.fields) {
      const parsed = parseNumberInput(conditionValues[field.key] ?? "");
      if (typeof parsed !== "number") return null;
      si[field.key] = parsed * field.factor + field.offset;
    }
    return si;
  })();

  const runApplyConditions = (conditions: ModelConditions): void => {
    if (model === null) return;
    setBusy("conditions");
    setBanner(null);
    client
      .applyConditions(model, conditions)
      .then((applied) => {
        editModel(applied.model);
        setConditionsOwned(applied.owned);
      })
      .catch((error: unknown) =>
        setBanner(error instanceof Error ? error.message : String(error)),
      )
      .finally(() => setBusy(null));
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
    if (model !== null && next !== model) {
      setPast((previous) => [...previous.slice(-49), model]);
      setFuture([]);
    }
    setModel(next);
    setSolveResult(null);
    setErrors([]);
  };

  const undoEditor = (): void => {
    const previous = past[past.length - 1];
    if (previous === undefined || model === null) return;
    setPast(past.slice(0, -1));
    setFuture((rest) => [...rest, model]);
    setModel(previous);
    setSelection(null);
    setSolveResult(null);
    setErrors([]);
    setBanner(null);
  };

  const redoEditor = (): void => {
    const next = future[future.length - 1];
    if (next === undefined || model === null) return;
    setFuture(future.slice(0, -1));
    setPast((rest) => [...rest, model]);
    setModel(next);
    setSelection(null);
    setSolveResult(null);
    setErrors([]);
    setBanner(null);
  };

  const deleteSelection = (): void => {
    if (model === null || selection === null) return;
    editModel(
      selection.kind === "component"
        ? removeComponent(model, selection.id)
        : disconnect(model, selection.id),
    );
    setSelection(null);
  };

  useEffect(() => {
    if (!editMode) return;
    const onKey = (event: KeyboardEvent): void => {
      const target = event.target;
      if (
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target instanceof HTMLSelectElement ||
        (target instanceof HTMLElement && target.isContentEditable)
      ) {
        return;
      }
      const label = event.key.toLowerCase();
      if ((event.ctrlKey || event.metaKey) && label === "z") {
        event.preventDefault();
        if (event.shiftKey) redoEditor();
        else undoEditor();
        return;
      }
      if ((event.ctrlKey || event.metaKey) && label === "y") {
        event.preventDefault();
        redoEditor();
        return;
      }
      if ((event.key === "Delete" || event.key === "Backspace") && selection !== null && model !== null) {
        event.preventDefault();
        deleteSelection();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editMode, model, selection, past, future]);

  /** Nom de port modèle pour un port de symbole (alias, sinon ordre du groupe). */
  const portNameOf = useCallback(
    (
      componentId: string,
      symbolPortId: string,
      kind: FlowKind,
      dir: "in" | "out",
    ): string | null => {
      if (model === null || catalog === null) return null;
      const component = findComponent(model, componentId);
      if (component === undefined) return null;
      const entry = catalog.components[component.type];
      if (entry === undefined) return null;
      const ports = componentPorts(entry, component);
      const byGroup =
        kind === "work"
          ? dir === "in"
            ? ports.powerIn
            : ports.powerOut
          : dir === "in"
            ? ports.fluidIn
            : ports.fluidOut;
      const symbolKey = symbolKeyForTespyType(component.type) ?? "fallback";
      const viaAlias = tespyPortForCanonical(symbolKey, symbolPortId);
      if (byGroup.includes(viaAlias)) return viaAlias;
      const defPorts = (SYMBOLS[symbolKey]?.ports ?? []).filter(
        (port) => (port.kind === "work") === (kind === "work") && port.dir === dir,
      );
      const index = defPorts.findIndex((port) => port.id === symbolPortId);
      return index >= 0 && index < byGroup.length ? byGroup[index]! : null;
    },
    [model, catalog],
  );

  const portIsOutlet = (ref: EditorPortRef): boolean | null => {
    if (model === null || catalog === null) return null;
    const component = findComponent(model, ref.component);
    if (component === undefined) return null;
    const entry = catalog.components[component.type];
    if (entry === undefined) return null;
    const ports = componentPorts(entry, component);
    if (ports.fluidOut.includes(ref.port) || ports.powerOut.includes(ref.port)) return true;
    if (ports.fluidIn.includes(ref.port) || ports.powerIn.includes(ref.port)) return false;
    return null;
  };

  const handlePortDown = (ref: EditorPortRef): void => {
    linkFromRef.current = ref;
    if (model === null || catalog === null) {
      setLinkHighlights(new Set());
      return;
    }
    const outlet = portIsOutlet(ref);
    const targets =
      outlet === true
        ? compatibleInlets(model, catalog, ref)
        : outlet === false
          ? compatibleOutlets(model, catalog, ref)
          : [];
    setLinkHighlights(new Set(targets.map((t) => `${t.component}.${t.port}`)));
  };

  const handlePortUp = (ref: EditorPortRef | null): void => {
    setLinkHighlights(new Set());
    const from = linkFromRef.current;
    linkFromRef.current = null;
    if (ref === null || from === null || model === null || catalog === null) return;
    if (ref.component === from.component && ref.port === from.port) return;
    const fromOutlet = portIsOutlet(from);
    const toOutlet = portIsOutlet(ref);
    if (fromOutlet === null || toOutlet === null) return;
    if (fromOutlet === toOutlet) {
      setBanner(
        `Cannot connect ${from.component}.${from.port} to ${ref.component}.${ref.port}: both are ` +
          `${fromOutlet ? "outlets" : "inlets"} — a connection needs an outlet and an inlet.`,
      );
      return;
    }
    const result = connect(model, catalog, fromOutlet ? from : ref, fromOutlet ? ref : from);
    if (!result.ok) {
      setBanner(result.reason);
      return;
    }
    editModel(result.model);
    setBanner(null);
    const created = result.model.connections[result.model.connections.length - 1];
    if (created !== undefined) setSelection({ kind: "connection", id: created.id });
  };

  const handleMoveComponent = (componentId: string, cell: EditorCell): void => {
    if (model !== null) editModel(moveComponent(model, componentId, cell));
  };

  const placeFromPalette = (tespyType: string, cell: EditorCell): void => {
    if (model === null || catalog === null) return;
    const entry = catalog.components[tespyType];
    if (entry === undefined) return;
    const next = addComponent(model, entry, cell);
    editModel(next);
    const added = next.components[next.components.length - 1];
    if (added !== undefined) setSelection({ kind: "component", id: added.id });
  };

  /** Réglage num_in/num_out via l'inspecteur : refus motivé en bannière + inline, sinon édition annulable. */
  const handleConstructorArg = (
    componentId: string,
    name: ConstructorArgName,
    value: number,
  ): string | null => {
    if (model === null) return "No model open.";
    const reason = constructorArgRefusal(model, componentId, name, value);
    if (reason !== null) {
      setBanner(reason);
      return reason;
    }
    editModel(setConstructorArg(model, componentId, name, value));
    return null;
  };

  const paletteGroups = useMemo(() => {
    if (catalog === null) return [];
    const query = paletteQuery.trim().toLowerCase();
    const names = Object.values(catalog.components)
      .filter((entry) => entry.instantiation_error == null)
      .map((entry) => entry.name)
      .filter((name) => query === "" || name.toLowerCase().includes(query))
      .sort((a, b) => a.localeCompare(b));
    return PALETTE_GROUPS.map(([title, test], groupIndex) => ({
      title,
      names: names.filter(
        (name) =>
          PALETTE_GROUPS.findIndex(([, matches]) => matches(name)) === groupIndex && test(name),
      ),
    })).filter((group) => group.names.length > 0);
  }, [catalog, paletteQuery]);

  const setModelFluidOnAll = (fluid: string): void => {
    setModel((current) => (current === null ? current : setModelFluid(current, fluid)));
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
      .getModelConditions()
      .then((data) => {
        if (!cancelled) setConditionDecls(data.templates);
      })
      .catch(() => undefined);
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

  // Renderer partagé : coloration structurelle tamponnée sur l'entrée
  // (erreurs, survoles/déficits d'analyse, puits complet) — mêmes
  // précédences que l'ancien canvas.
  const studioCircuitInput = useMemo(() => {
    if (model === null) return null;
    const input = circuitFromStudioModel(model, { unfoldAuxiliaries: editMode });
    for (const component of input.components) {
      const tone: string | undefined =
        componentIds.has(component.id) || constraintSets.overComponents.has(component.id)
          ? STUDIO_ERROR_COLOR
          : constraintSets.underComponents.has(component.id)
            ? STUDIO_UNDER_COLOR
            : wellPosed
              ? STUDIO_WELL_COLOR
              : undefined;
      if (tone !== undefined) component.tone = tone;
    }
    for (const connection of input.connections) {
      const ids = [connection.id, ...(connection.mergedFrom !== undefined ? [connection.mergedFrom] : [])];
      const stroke: string | undefined =
        ids.some((id) => connectionIds.has(id)) || ids.some((id) => constraintSets.overConnections.has(id))
          ? STUDIO_ERROR_COLOR
          : ids.some((id) => constraintSets.underConnections.has(id))
            ? STUDIO_UNDER_COLOR
            : wellPosed
              ? STUDIO_WELL_COLOR
              : undefined;
      if (stroke !== undefined) connection.stroke = stroke;
    }
    for (const stub of input.stubs) {
      if (connectionIds.has(stub.id)) stub.stroke = STUDIO_ERROR_COLOR;
    }
    return input;
  }, [model, componentIds, connectionIds, constraintSets, wellPosed, editMode]);

  // Longueurs dessinées du routage (abscisse curviligne des profils).
  const drawnLengths = useMemo(() => {
    if (studioCircuitInput === null) return null;
    const layout = layoutCircuit(studioCircuitInput);
    const lengths: Record<string, { total: number; mid: number }> = {};
    for (const edge of layout.edges) {
      let total = 0;
      for (let i = 1; i < edge.points.length; i += 1) {
        const a = edge.points[i - 1]!;
        const b = edge.points[i]!;
        total += Math.hypot(b.x - a.x, b.y - a.y);
      }
      lengths[edge.id] = { total, mid: total / 2 };
    }
    return lengths;
  }, [studioCircuitInput]);

  // Branches du circuit (ordre graphe, départ déterministe : aspiration
  // compresseur/pompe des boucles libres) pour les profils de grandeurs.
  const modelBranches = useMemo(
    () =>
      model === null
        ? []
        : computeBranches(
            model.connections.map((c) => ({
              id: c.id,
              fromComponent: c.from.component,
              toComponent: c.to.component,
            })),
            model.components,
          ),
    [model],
  );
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

  const closerCycle = model !== null ? findCloserlessCycle(model) : null;

  const selectedComponent =
    selection?.kind === "component" && model !== null
      ? findComponent(model, selection.id)
      : undefined;
  const selectedCtorArgs =
    selectedComponent !== undefined &&
    catalog !== null &&
    catalog.components[selectedComponent.type] !== undefined
      ? constructorArgSpecs(
          catalog.components[selectedComponent.type]!,
          constructorArgsOf(selectedComponent),
        )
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
        <button
          type="button"
          className="of-btn-secondary"
          disabled={busy !== null}
          onClick={() => applyModel(createEmptyModel())}
        >
          New
        </button>
        <label className="studio-fluid-select">
          Fluid
          <input
            aria-label="Model fluid"
            list="studio-fluid-list-global"
            disabled={model === null}
            value={fluidDraft ?? modelFluid}
            onChange={(e) => {
              const next = e.target.value;
              setFluidDraft(next);
              const canonical =
                fluidList !== null ? canonicalFluidName(fluidList, next) : null;
              if (canonical !== null && model !== null) {
                setModelFluidOnAll(canonical);
                setFluidDraft(null);
              }
            }}
            onBlur={() => setFluidDraft(null)}
          />
          {fluidList !== null ? (
            <datalist id="studio-fluid-list-global">
              {fluidList.map((name) => (
                <option key={name} value={name} />
              ))}
            </datalist>
          ) : null}
        </label>
        <span className="studio-toolbar-spacer" />
        {statusPill}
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

      {closerCycle !== null && closerDismissed !== closerCycle[0] ? (
        <div className="of-banner-warn" role="status">
          <span>
            Closed fluid loop without a CycleCloser — TESPy cannot anchor the loop.
            Insert one on a loop connection?
          </span>
          <span className="of-banner-actions">
            <button
              type="button"
              className="of-btn-secondary"
              disabled={model === null}
              onClick={() => {
                if (model !== null && closerCycle[0] !== undefined) {
                  editModel(insertCloser(model, closerCycle[0]));
                }
              }}
            >
              Insert CycleCloser
            </button>
            <button
              type="button"
              className="of-ghost-btn-xs"
              onClick={() => closerCycle[0] !== undefined && setCloserDismissed(closerCycle[0])}
            >
              Dismiss
            </button>
          </span>
        </div>
      ) : null}

      <div className="studio-body">
        <div className="studio-canvas">
          <div className="studio-canvas-actions">
            <button
              type="button"
              className={editMode ? "of-btn-primary" : "of-btn-secondary"}
              aria-pressed={editMode}
              onClick={() => setEditMode((value) => !value)}
            >
              Edit
            </button>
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
            {constraintPill}
            {onOpenLegacy !== undefined ? (
              <button
                type="button"
                className="of-btn-secondary"
                title="Legacy interface: Compare page and cycles without a Studio template"
                onClick={onOpenLegacy}
              >
                Legacy…
              </button>
            ) : null}
            {onOpenWasm !== undefined ? (
              <button
                type="button"
                className="of-btn-secondary"
                title="OpenFLUME reproduit en WASM (solveur tesrust, backend IF97)"
                onClick={onOpenWasm}
              >
                OpenFLUME WASM
              </button>
            ) : null}
            {editMode ? (
              <>
                <span className="studio-toolbar-sep" />
                <button
                  type="button"
                  className="of-btn-secondary"
                  disabled={past.length === 0}
                  onClick={undoEditor}
                >
                  Undo
                </button>
                <button
                  type="button"
                  className="of-btn-secondary"
                  disabled={future.length === 0}
                  onClick={redoEditor}
                >
                  Redo
                </button>
                <button
                  type="button"
                  className="of-btn-secondary"
                  disabled={selection === null || model === null}
                  onClick={deleteSelection}
                >
                  Delete
                </button>
                <span className="studio-editbar-hint">
                  Drag palette items onto the canvas · drag ports to connect · drag bodies to move ·
                  Del removes the selection
                </span>
              </>
            ) : null}
          </div>
          {model !== null && studioCircuitInput !== null ? (
            <CircuitCanvas
              className="fill"
              input={studioCircuitInput}
              selectedNodeId={selection?.kind === "component" ? selection.id : null}
              selectedEdgeId={selection?.kind === "connection" ? selection.id : null}
              onSelect={(picked) =>
                setSelection(
                  picked === null
                    ? null
                    : picked.kind === "node"
                      ? { kind: "component", id: picked.id }
                      : { kind: "connection", id: picked.id },
                )
              }
              ariaLabel="Studio circuit"
              editMode={editMode}
              portNameOf={portNameOf}
              highlightPorts={linkHighlights}
              onPortDown={handlePortDown}
              onPortUp={handlePortUp}
              onMoveComponent={handleMoveComponent}
              onDropComponent={placeFromPalette}
            />
          ) : (
            <div className="of-canvas-empty">
              <div className="of-floating-card">
                <strong>{catalog === null ? "Loading catalog…" : "No model open"}</strong>
                <p className="of-muted">Open a template to start editing.</p>
              </div>
            </div>
          )}
        </div>

        {editMode && catalog !== null ? (
          <aside className="studio-palette" aria-label="Component palette">
            <input
              className="studio-palette-search"
              type="search"
              placeholder="Search components…"
              aria-label="Search components"
              value={paletteQuery}
              onChange={(event) => setPaletteQuery(event.target.value)}
            />
            {paletteGroups.map((group) => (
              <div key={group.title}>
                <div className="studio-palette-group">{group.title}</div>
                {group.names.map((name) => (
                  <div
                    key={name}
                    className="studio-palette-item"
                    draggable
                    title={`${name} — drag onto the canvas, or click to place`}
                    onDragStart={(event) => {
                      event.dataTransfer.setData("text/plain", name);
                      event.dataTransfer.effectAllowed = "copy";
                    }}
                    onClick={() => {
                      if (model !== null) placeFromPalette(name, firstFreeCell(model));
                    }}
                  >
                    {name}
                  </div>
                ))}
              </div>
            ))}
          </aside>
        ) : null}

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
              ctorArgs={selectedCtorArgs}
              onConstructorArg={(name, value) =>
                handleConstructorArg(selectedComponent.id, name, value)
              }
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
              owned={conditionsOwned}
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
            <>
            {modelDecl !== null ? (
              <ConditionsPanel
                decl={modelDecl}
                values={conditionValues}
                busy={busy === "conditions"}
                onChange={(key, raw) =>
                  setConditionValues((previous) => ({ ...previous, [key]: raw }))
                }
                onApply={runApplyConditions}
              />
            ) : null}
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
            </>
          ) : null}
          {model !== null ? (
            <SetupBlock id="performance" title="Performance">
              <StudioPerformanceEditor
                model={model}
                catalog={catalog}
                onChange={(indicators) => {
                  editModel(setPerformanceIndicators(model, indicators));
                }}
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
                ["profiles", "Profiles"],
                ["sweep", "Sweep"],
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
                  <SetupBlock
                    id="results-errors"
                    title={
                      solveResult !== null && solveResult.status !== "ok"
                        ? `Solve ${solveResult.status}`
                        : "Errors"
                    }
                    defaultOpen
                  >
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
                  </SetupBlock>
                </div>
              ) : null}
              {solveResult !== null && solveResult.status === "ok" ? (
                <ResultsPanel result={solveResult} />
              ) : errors.length === 0 && solveResult === null ? (
                <p className="studio-muted">Run Solve to see results.</p>
              ) : null}
            </>
          ) : bottomTab === "profiles" ? (
            <StudioProfiles
              branches={modelBranches}
              lengths={
                drawnLengths !== null &&
                modelBranches.every((b) => b.connectionIds.every((id) => id in drawnLengths))
                  ? drawnLengths
                  : undefined
              }
              values={
                solveResult !== null && solveResult.status === "ok" ? solveResult.connections : {}
              }
              selectedConnectionId={selection?.kind === "connection" ? selection.id : null}
              onSelectConnection={(id) =>
                setSelection(id === null ? null : { kind: "connection", id })
              }
            />
          ) : bottomTab === "sweep" ? (
            <StudioSweep
              client={client}
              model={model}
              catalog={catalog}
              conditionDecl={modelDecl}
              baseConditionsSi={baseConditionsSi}
            />
          ) : (
            <StudioDiagram client={client} fluid={modelFluid} diagram={bottomTab} points={okPoints} />
          )}
        </div>
      ) : null}
    </div>
  );
}
