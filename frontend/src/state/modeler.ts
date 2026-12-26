/**
 * Types et helpers purs du modèle JSON du Studio (modélisateur TESPy générique).
 *
 * Le modèle manipulé ici est exactement le format de référence versionné
 * servi par ``/api/v1/model/*`` : composants (type du catalogue, paramètres,
 * position), connexions fluide/puissance avec spécifications, unités SI.
 * Aucune logique par composant : les formulaires sont générés depuis le
 * catalogue introspectif (paramètres bornés, propriétés de connexion,
 * propriétés d'état), et les mutations sont des copies immuables du modèle.
 */

export interface CatalogPropertyEntry {
  quantity: string | null;
  si_unit: string | null;
  unit: string | null;
  min: number | null;
  max: number | null;
  value_kind?: string;
}

export interface CatalogConstructorArgument extends CatalogPropertyEntry {
  name: string;
}

export interface CatalogComponentEntry {
  name: string;
  module: string;
  fluid_inlets: string[];
  fluid_outlets: string[];
  power_inlets: string[];
  power_outlets: string[];
  parameters: Record<string, CatalogPropertyEntry>;
  constructor_arguments: CatalogConstructorArgument[];
  instantiation_error: string | null;
  /** Défauts TESPy des compteurs de ports (Merge/Splitter/PowerBus), si émis. */
  port_count_defaults?: Record<string, number>;
}

export interface CatalogConnectionEntry {
  kind: string;
  specifiable_properties: Record<string, CatalogPropertyEntry>;
  state_properties?: string[];
}

export interface ModelCatalog {
  tespy_version: string | null;
  component_count: number;
  components: Record<string, CatalogComponentEntry>;
  connections: Record<string, CatalogConnectionEntry>;
}

// Le champ JSON `constructor` (arguments de construction) n'est pas déclaré
// ici : il heurterait le `constructor` hérité de Object côté TS, et le Studio
// le laisse passer tel quel (édition des arguments = jalon ultérieur).
export interface ModelComponentJson {
  id: string;
  type: string;
  label?: string;
  parameters?: Record<string, number>;
  position?: { x: number; y: number };
}

export type SpecificationValue = number | Record<string, number>;

export interface ModelConnectionJson {
  id: string;
  kind?: string;
  label?: string;
  from: { component: string; port: string };
  to: { component: string; port: string };
  specifications?: Record<string, SpecificationValue>;
  /** Valeurs initiales du solveur (val0 TESPy) : jamais des contraintes. */
  initial_guesses?: Record<string, number>;
}

/** Terme d'un indicateur de performance : paramètre résolu d'un composant. */
export interface PerformanceTerm {
  component: string;
  quantity: string;
  /** +1 par défaut ; -1 pour une grandeur au signe inversé (ex. Q rejeté). */
  sign?: 1 | -1;
}

/**
 * Indicateur-ratio du modèle (ex. COP = chaleur utile / puissances
 * absorbées) : termes structurés uniquement, jamais d'expression.
 */
export interface PerformanceIndicator {
  id: string;
  numerator: PerformanceTerm;
  denominator: PerformanceTerm[];
}

export interface ModelJson {
  name?: string;
  units?: Record<string, string>;
  components: ModelComponentJson[];
  connections: ModelConnectionJson[];
  performance?: PerformanceIndicator[];
  equations?: unknown;
}


/** Spécification écrite par l'adaptateur de conditions du backend. */
export interface OwnedSpec {
  connection: string;
  property: string;
}

/** Conditions opératoires en unités SI, clés = champs déclarés du template. */
export type ModelConditions = Record<string, number>;

export interface ApplyConditionsResponse {
  model: ModelJson;
  owned: OwnedSpec[];
}

/** Champ de condition déclaré par le backend (SI = affichage * factor + offset). */
export interface ConditionFieldDecl {
  key: string;
  label: string;
  unit: string;
  factor: number;
  offset: number;
  default_si: number;
  kind: string;
}

/** Déclaration de conditions d'un template (champs, specs owned, paramètres). */
export interface TemplateConditionsDecl {
  fields: ConditionFieldDecl[];
  owned: OwnedSpec[];
  parameters: { name: string; default: number }[];
}

/** Corps de ``GET /model/conditions`` : déclarations par nom de template. */
export interface ConditionsResponse {
  templates: Record<string, TemplateConditionsDecl>;
}

export interface ModelError {
  kind: string;
  message: string;
  component_id: string | null;
  connection_id: string | null;
  field: string | null;
}

export interface ModelValidateResponse {
  valid: boolean;
  errors: ModelError[];
  limits: Record<string, number>;
}

export interface ModelSolveResponse {
  status: string;
  reason: string | null;
  converged: boolean;
  components: Record<string, Record<string, number | null>>;
  /**
   * Valeurs par connexion : nombres SI (T, p, h, … et propriétés
   * CoolProp dérivées rho/u/cp/cv/mu/k/a/Pr), chaîne pour ``phase``,
   * ``null`` quand indéfini (rendu « — »).
   */
  connections: Record<string, Record<string, number | string | null>>;
  /** Valeurs des indicateurs du modèle (``null`` si terme absent/nul). */
  performance: Record<string, number | null>;
  positions: Record<string, { x: number; y: number }>;
  diagnostics: unknown;
  errors: ModelError[];
}

/** Variable du solveur rapportée par l'analyse structurelle (objet JSON). */
export interface AnalysisVariable {
  id: string;
  object_kind: string;
  property: string;
  label: string;
}

/** Équation rapportée par l'analyse structurelle (objet JSON). */
export interface AnalysisEquation {
  id: string;
  object_kind: string;
  name: string;
  sub_index: number | null;
}

/** Partie défectueuse (sous- ou sur-déterminée) de l'analyse structurelle. */
export interface AnalysisPart {
  equations: AnalysisEquation[];
  variables: AnalysisVariable[];
}

/** Spécification fantôme vérifiée : la poser réduit les degrés de liberté. */
export interface AnalysisSuggestion {
  connection_id: string;
  property: string;
  value: number;
  dof_after: number;
  closes_fully: boolean;
}

/** Réponse de ``POST /model/analysis`` : structure, jamais une convergence. */
export interface ModelAnalysisResponse {
  status: string;
  dof: number;
  free_variables: AnalysisVariable[];
  underdetermined: AnalysisPart[];
  conflicts: AnalysisPart[];
  suggestions: AnalysisSuggestion[];
  errors: ModelError[];
  note: string;
}

/** Ligne de diagramme thermodynamique en segments contigus (unités SI). */
export interface DiagramLine {
  key: string;
  label: string;
  segments: [number, number][][];
}

/** Famille de courbes d'un diagramme (dôme, isobares…). */
export interface DiagramFamilyData {
  label: string;
  lines: DiagramLine[];
}

/** Réponse de ``POST /model/diagram``. */
export interface DiagramResponse {
  status: string;
  reason: string | null;
  fluid: string;
  diagram: string;
  families: Record<string, DiagramFamilyData>;
  critical_t_k?: number;
  ranges?: { t_lo_k: number; t_hi_k: number; p_lo_pa: number; p_hi_pa: number };
}

/** Requête de diagramme : fluide pur, kind, familles et domaine (zoom) optionnels. */
export interface DiagramRequest {
  fluid: string;
  diagram: "ph" | "ts";
  families?: string[];
  n_points?: number;
  domain?: { t_lo_k?: number; t_hi_k?: number; p_lo_pa?: number; p_hi_pa?: number };
}

/** Fluide du modèle : première composition rencontrée, ``water`` par défaut. */
export function modelFluidName(model: ModelJson): string {
  for (const connection of model.connections) {
    const fluid = connection.specifications?.["fluid"];
    if (isRecord(fluid)) {
      const names = Object.keys(fluid);
      if (names.length > 0) return names[0] as string;
    }
  }
  return "water";
}

/** Nom de fluide canonique d'une liste CoolProp : correspondance exacte
 * puis insensible à la casse (saisie libre « r134a »), sinon null. */
export function canonicalFluidName(fluids: readonly string[], name: string): string | null {
  const trimmed = name.trim();
  if (trimmed === "") return null;
  if (fluids.includes(trimmed)) return trimmed;
  const lower = trimmed.toLowerCase();
  return fluids.find((fluid) => fluid.toLowerCase() === lower) ?? null;
}

export type ModelSelection =
  | { kind: "component"; id: string }
  | { kind: "connection"; id: string };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** Copie profonde JSON du modèle (les modèles sont de la donnée JSON pure). */
export function cloneModel(model: ModelJson): ModelJson {
  return JSON.parse(JSON.stringify(model)) as ModelJson;
}

export function findComponent(
  model: ModelJson,
  componentId: string,
): ModelComponentJson | undefined {
  return model.components.find((c) => c.id === componentId);
}

export function findConnection(
  model: ModelJson,
  connectionId: string,
): ModelConnectionJson | undefined {
  return model.connections.find((c) => c.id === connectionId);
}

function withNumber(
  record: Record<string, number> | undefined,
  key: string,
  value: number | null,
): Record<string, number> | undefined {
  const next: Record<string, number> = { ...(record ?? {}) };
  if (value === null) {
    delete next[key];
  } else {
    next[key] = value;
  }
  return Object.keys(next).length > 0 ? next : undefined;
}

/** Pose (ou retire si ``null``) un paramètre imposé d'un composant. */
export function setComponentParameter(
  model: ModelJson,
  componentId: string,
  name: string,
  value: number | null,
): ModelJson {
  const next = cloneModel(model);
  const component = findComponent(next, componentId);
  if (component === undefined) return next;
  const parameters = withNumber(component.parameters, name, value);
  if (parameters === undefined) {
    delete component.parameters;
  } else {
    component.parameters = parameters;
  }
  return next;
}

/** Pose le libellé d'un composant ; vide retire la clé (repli sur l'id). */
export function setComponentLabel(
  model: ModelJson,
  componentId: string,
  label: string,
): ModelJson {
  const next = cloneModel(model);
  const component = findComponent(next, componentId);
  if (component === undefined) return next;
  if (label === "") {
    delete component.label;
  } else {
    component.label = label;
  }
  return next;
}

/** Pose (ou retire si ``null``) une spécification scalaire de connexion. */
export function setConnectionSpecification(
  model: ModelJson,
  connectionId: string,
  name: string,
  value: number | null,
): ModelJson {
  const next = cloneModel(model);
  const connection = findConnection(next, connectionId);
  if (connection === undefined) return next;
  const specs: Record<string, SpecificationValue> = { ...(connection.specifications ?? {}) };
  if (value === null) {
    delete specs[name];
  } else {
    specs[name] = value;
  }
  if (Object.keys(specs).length > 0) {
    connection.specifications = specs;
  } else {
    delete connection.specifications;
  }
  return next;
}

/** Pose (ou retire si ``null``) une valeur initiale du solveur sur une connexion. */
export function setConnectionGuess(
  model: ModelJson,
  connectionId: string,
  name: string,
  value: number | null,
): ModelJson {
  const next = cloneModel(model);
  const connection = findConnection(next, connectionId);
  if (connection === undefined) return next;
  const guesses: Record<string, number> = { ...(connection.initial_guesses ?? {}) };
  if (value === null) {
    delete guesses[name];
  } else {
    guesses[name] = value;
  }
  if (Object.keys(guesses).length > 0) {
    connection.initial_guesses = guesses;
  } else {
    delete connection.initial_guesses;
  }
  return next;
}

/** Ensembles d'identifiants sous/sur-contraints déduits d'une analyse structurelle. */
export function analysisIdSets(analysis: ModelAnalysisResponse | null): {
  underComponents: Set<string>;
  overComponents: Set<string>;
  underConnections: Set<string>;
  overConnections: Set<string>;
} {
  const sets = {
    underComponents: new Set<string>(),
    overComponents: new Set<string>(),
    underConnections: new Set<string>(),
    overConnections: new Set<string>(),
  };
  if (analysis === null) return sets;
  const add = (target: "under" | "over", id: string, kind: string): void => {
    if (kind === "component") sets[`${target}Components`].add(id);
    else if (kind === "connection") sets[`${target}Connections`].add(id);
  };
  for (const part of analysis.underdetermined) {
    for (const variable of part.variables) add("under", variable.id, variable.object_kind);
    for (const equation of part.equations) add("under", equation.id, equation.object_kind);
  }
  for (const part of analysis.conflicts) {
    for (const variable of part.variables) add("over", variable.id, variable.object_kind);
    for (const equation of part.equations) add("over", equation.id, equation.object_kind);
  }
  return sets;
}

/** Entrées ``[fluide, fraction]`` de la composition d'une connexion, triées. */
export function fluidEntries(
  connection: ModelConnectionJson,
): [string, number][] {
  const fluid = connection.specifications?.["fluid"];
  if (!isRecord(fluid)) return [];
  const entries: [string, number][] = [];
  for (const [name, fraction] of Object.entries(fluid)) {
    if (typeof fraction === "number") entries.push([name, fraction]);
  }
  return entries.sort(([a], [b]) => a.localeCompare(b));
}

/** Pose (ou retire si ``null``) la fraction d'un fluide dans une composition. */
export function setFluidFraction(
  model: ModelJson,
  connectionId: string,
  fluid: string,
  fraction: number | null,
): ModelJson {
  const next = cloneModel(model);
  const connection = findConnection(next, connectionId);
  if (connection === undefined) return next;
  const current = fluidEntries(connection);
  const composition: Record<string, number> = Object.fromEntries(current);
  if (fraction === null) {
    delete composition[fluid];
  } else {
    composition[fluid] = fraction;
  }
  const specs: Record<string, SpecificationValue> = { ...(connection.specifications ?? {}) };
  if (Object.keys(composition).length > 0) {
    specs["fluid"] = composition;
  } else {
    delete specs["fluid"];
  }
  if (Object.keys(specs).length > 0) {
    connection.specifications = specs;
  } else {
    delete connection.specifications;
  }
  return next;
}

/**
 * Fluide pur du modèle entier : pose ``{fluid: 1}`` comme composition
 * de chaque connexion fluide (les connexions de puissance ne sont
 * pas touchées ; les autres spécifications sont conservées). C'est
 * le geste du sélecteur de fluide de la barre supérieure — les
 * mélanges restent possibles connexion par connexion dans
 * l'inspecteur.
 */
export function setModelFluid(model: ModelJson, fluid: string): ModelJson {
  const next = cloneModel(model);
  for (const connection of next.connections) {
    if (connection.kind === "power") continue;
    const specs: Record<string, SpecificationValue> = {
      ...(connection.specifications ?? {}),
      fluid: { [fluid]: 1 },
    };
    connection.specifications = specs;
  }
  return next;
}

/** Nombre de propriétés d'état déjà fixées sur une connexion (catalogue). */
export function countSetStateProperties(
  connection: ModelConnectionJson,
  stateProperties: string[] | undefined,
): number {
  if (stateProperties === undefined) return 0;
  const specs = connection.specifications ?? {};
  return stateProperties.filter((name) => typeof specs[name] === "number").length;
}

/** Identifiants fautifs déduits d'une liste d'erreurs structurées. */
export function errorIdSets(errors: ModelError[]): {
  componentIds: Set<string>;
  connectionIds: Set<string>;
} {
  const componentIds = new Set<string>();
  const connectionIds = new Set<string>();
  for (const error of errors) {
    if (error.component_id !== null) componentIds.add(error.component_id);
    if (error.connection_id !== null) connectionIds.add(error.connection_id);
  }
  return { componentIds, connectionIds };
}

/** Unité affichée d'une propriété du catalogue (SI d'abord). */
export function unitLabel(prop: CatalogPropertyEntry): string {
  return prop.si_unit ?? prop.unit ?? "";
}

/** Borne affichée compacte (``—`` quand le catalogue n'en déclare pas). */
export function formatBound(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  if (value === 0) return "0";
  const magnitude = Math.abs(value);
  if (magnitude >= 1e6 || magnitude < 1e-3) return value.toExponential(2);
  return String(Number(value.toPrecision(4)));
}

/**
 * Clé de glyphe canvas pour un type du catalogue (aperçu générique par
 * défaut) : correspondance volontairement grossière par inclusion de nom,
 * le glyphe exact n'est qu'un habillage — aucune forme n'en dépend.
 */

/** Pose (ou retire si la liste est vide) les indicateurs de performance. */
export function setPerformanceIndicators(
  model: ModelJson,
  indicators: readonly PerformanceIndicator[],
): ModelJson {
  const next = cloneModel(model);
  if (indicators.length > 0) {
    next.performance = indicators.map((indicator) => ({
      id: indicator.id,
      numerator: { ...indicator.numerator },
      denominator: indicator.denominator.map((term) => ({ ...term })),
    }));
  } else {
    delete next.performance;
  }
  return next;
}
