/**
 * Actions d'édition du canevas Studio (opérations pures sur le modèle JSON).
 *
 * Le drag-and-drop du canevas et les tests d'acceptation appellent
 * exactement ces fonctions : ajout/suppression/déplacement de
 * composants, connexion port à port validée (refus explicites et
 * motivés — ports incompatibles ou occupés), reconnexion avec
 * conservation des spécifications, insertion explicite d'un
 * CycleCloser sur une boucle fermée qui n'en a pas. Positions et
 * connexions vivent uniquement dans le modèle JSON ; aucune autre
 * source de vérité n'est introduite.
 */

import {
  cloneModel,
  findComponent,
  findConnection,
  type CatalogComponentEntry,
  type ModelCatalog,
  type ModelComponentJson,
  type ModelJson,
} from "./modeler";

/** Arguments de construction TESPy (champ `constructor` hors du type modèle : voir modeler.ts). */
type CtorArgs = Record<string, number>;

function ctorOf(component: ModelComponentJson): CtorArgs | undefined {
  return (component as ModelComponentJson & { constructor?: CtorArgs }).constructor;
}

function setCtor(component: ModelComponentJson, ctor: CtorArgs): void {
  (component as ModelComponentJson & { constructor?: CtorArgs }).constructor = ctor;
}

export interface EditorCell {
  x: number;
  y: number;
}

export interface EditorPortRef {
  component: string;
  port: string;
}

export type ConnectResult =
  | { ok: true; model: ModelJson }
  | { ok: false; reason: string };

const DEFAULT_UNITS = {
  temperature: "K",
  pressure: "Pa",
  enthalpy: "J/kg",
  power: "W",
  heat: "W",
  mass_flow: "kg/s",
};

/** Modèle vide prêt à construire (unités SI par défaut du format). */
export function createEmptyModel(name = "untitled"): ModelJson {
  return { name, units: { ...DEFAULT_UNITS }, components: [], connections: [] };
}

function snakeType(type: string): string {
  return type
    .replace(/([a-z0-9])([A-Z])/g, "$1_$2")
    .replace(/([A-Z]+)([A-Z][a-z])/g, "$1_$2")
    .toLowerCase();
}

function uniqueId(taken: Set<string>, base: string): string {
  if (!taken.has(base)) return base;
  let n = 2;
  while (taken.has(`${base}_${n}`)) n += 1;
  return `${base}_${n}`;
}

/** Ports TESPy effectifs d'un composant (Merge/Splitter à nombre variable). */
export function componentPorts(
  entry: CatalogComponentEntry,
  component: ModelComponentJson,
): { fluidIn: string[]; fluidOut: string[]; powerIn: string[]; powerOut: string[] } {
  const ports = {
    fluidIn: [...entry.fluid_inlets],
    fluidOut: [...entry.fluid_outlets],
    powerIn: [...entry.power_inlets],
    powerOut: [...entry.power_outlets],
  };
  if (entry.name === "Merge") {
    const count = Math.max(1, Math.round(ctorOf(component)?.["num_in"] ?? ports.fluidIn.length));
    ports.fluidIn = Array.from({ length: count }, (_, i) => `in${i + 1}`);
  }
  if (entry.name === "Splitter") {
    const count = Math.max(1, Math.round(ctorOf(component)?.["num_out"] ?? ports.fluidOut.length));
    ports.fluidOut = Array.from({ length: count }, (_, i) => `out${i + 1}`);
  }
  if (entry.name === "PowerBus") {
    // Ports de puissance comptés (défauts catalogue = défauts TESPy 0/0).
    const defaults = entry.port_count_defaults ?? {};
    const numIn = Math.max(0, Math.round(ctorOf(component)?.["num_in"] ?? defaults["num_in"] ?? 0));
    const numOut = Math.max(0, Math.round(ctorOf(component)?.["num_out"] ?? defaults["num_out"] ?? 0));
    ports.powerIn = Array.from({ length: numIn }, (_, i) => `power_in${i + 1}`);
    ports.powerOut = Array.from({ length: numOut }, (_, i) => `power_out${i + 1}`);
  }
  return ports;
}

type PortInfo = { kind: "fluid" | "power"; dir: "in" | "out" };

function portInfo(
  entry: CatalogComponentEntry,
  component: ModelComponentJson,
  port: string,
): PortInfo | null {
  const ports = componentPorts(entry, component);
  if (ports.fluidIn.includes(port)) return { kind: "fluid", dir: "in" };
  if (ports.fluidOut.includes(port)) return { kind: "fluid", dir: "out" };
  if (ports.powerIn.includes(port)) return { kind: "power", dir: "in" };
  if (ports.powerOut.includes(port)) return { kind: "power", dir: "out" };
  return null;
}

/** Ajoute un composant du catalogue en cellule grille entière. */
export function addComponent(
  model: ModelJson,
  entry: CatalogComponentEntry,
  cell: EditorCell,
): ModelJson {
  const next = cloneModel(model);
  const taken = new Set(next.components.map((c) => c.id));
  const component: ModelComponentJson = {
    id: uniqueId(taken, snakeType(entry.name)),
    type: entry.name,
    position: { x: Math.round(cell.x), y: Math.round(cell.y) },
  };
  if (entry.name === "Merge") {
    setCtor(component, { num_in: Math.max(2, entry.fluid_inlets.length) });
  }
  if (entry.name === "Splitter") {
    setCtor(component, { num_out: Math.max(2, entry.fluid_outlets.length) });
  }
  if (entry.name === "PowerBus") {
    // TESPy défaut 0/0 (aucun port) : l'éditeur tamponne au moins 1/1
    // pour que le symbole placé soit immédiatement connectable.
    const defaults = entry.port_count_defaults ?? {};
    setCtor(component, {
      num_in: Math.max(1, Math.round(defaults["num_in"] ?? 0)),
      num_out: Math.max(1, Math.round(defaults["num_out"] ?? 0)),
    });
  }
  next.components.push(component);
  return next;
}

/** Arguments de construction actuels d'un composant (copie défensive). */
export function constructorArgsOf(component: ModelComponentJson): Record<string, number> {
  return { ...(ctorOf(component) ?? {}) };
}

/** Préfixe des ports comptés gouvernés par chaque argument, par type. */
const CONSTRUCTOR_PORT_PREFIX: Record<string, Partial<Record<"num_in" | "num_out", string>>> = {
  Merge: { num_in: "in" },
  Splitter: { num_out: "out" },
  PowerBus: { num_in: "power_in", num_out: "power_out" },
};

/**
 * Raison de refus d'un réglage num_in/num_out, ou null s'il est permis.
 * Refuse notamment de retirer un port encore connecté — et nomme la
 * connexion bloquante (id et extrémités) pour que l'utilisateur puisse
 * la déconnecter d'abord.
 */
export function constructorArgRefusal(
  model: ModelJson,
  componentId: string,
  name: "num_in" | "num_out",
  value: number,
): string | null {
  const target = findComponent(model, componentId);
  if (target === undefined) return `No component named "${componentId}".`;
  const prefix = CONSTRUCTOR_PORT_PREFIX[target.type]?.[name];
  if (prefix === undefined) {
    return `${target.type} ${componentId} has no constructor argument "${name}".`;
  }
  if (!Number.isInteger(value) || value < 0) {
    return `${name} must be a whole number ≥ 0 (got ${value}).`;
  }
  if (value === 0 && target.type !== "PowerBus") {
    return `${target.type} needs at least one port: ${name} ≥ 1.`;
  }
  const pattern = new RegExp(`^${prefix}(\\d+)$`);
  for (const connection of model.connections) {
    for (const end of [connection.from, connection.to]) {
      if (end.component !== componentId) continue;
      const match = pattern.exec(end.port);
      if (match !== null && Number(match[1]) > value) {
        return (
          `Cannot set ${name}=${value} on ${componentId}: connection "${connection.id}" ` +
          `(${connection.from.component}.${connection.from.port} → ${connection.to.component}.${connection.to.port}) ` +
          `uses port ${end.port} — disconnect it first.`
        );
      }
    }
  }
  return null;
}

/**
 * Règle un argument de construction compteur de ports (num_in/num_out)
 * d'un Merge/Splitter/PowerBus — c'est lui qui déclare les ports.
 * Refus motivé (voir constructorArgRefusal) : modèle inchangé (même référence).
 */
export function setConstructorArg(
  model: ModelJson,
  componentId: string,
  name: "num_in" | "num_out",
  value: number,
): ModelJson {
  if (constructorArgRefusal(model, componentId, name, value) !== null) return model;
  const next = cloneModel(model);
  const component = findComponent(next, componentId)!;
  setCtor(component, { ...(ctorOf(component) ?? {}), [name]: value });
  return next;
}

/** Supprime un composant et toutes les connexions qui le touchent. */
export function removeComponent(model: ModelJson, componentId: string): ModelJson {
  const next = cloneModel(model);
  next.components = next.components.filter((c) => c.id !== componentId);
  next.connections = next.connections.filter(
    (c) => c.from.component !== componentId && c.to.component !== componentId,
  );
  return next;
}

/** Déplace un composant (cellule entière — le snap est décidé par le canevas). */
export function moveComponent(model: ModelJson, componentId: string, cell: EditorCell): ModelJson {
  const next = cloneModel(model);
  const component = findComponent(next, componentId);
  if (component !== undefined) {
    component.position = { x: Math.round(cell.x), y: Math.round(cell.y) };
  }
  return next;
}

/** Clés `composant.port` occupées par une connexion existante. */
export function occupiedPortKeys(model: ModelJson): Set<string> {
  const keys = new Set<string>();
  for (const connection of model.connections) {
    keys.add(`${connection.from.component}.${connection.from.port}`);
    keys.add(`${connection.to.component}.${connection.to.port}`);
  }
  return keys;
}

function catalogEntry(catalog: ModelCatalog | null, component: ModelComponentJson) {
  return catalog?.components[component.type] ?? null;
}

/**
 * Connecte un port de sortie à un port d'entrée, avec refus motivés :
 * port inconnu, mauvais sens, genres incompatibles (fluide/puissance),
 * auto-connexion, port déjà occupé. Jamais de correction silencieuse.
 */
export function connect(
  model: ModelJson,
  catalog: ModelCatalog | null,
  from: EditorPortRef,
  to: EditorPortRef,
): ConnectResult {
  const fail = (reason: string): ConnectResult => ({ ok: false, reason });
  const fromComponent = findComponent(model, from.component);
  const toComponent = findComponent(model, to.component);
  if (fromComponent === undefined) return fail(`unknown source component ${from.component}`);
  if (toComponent === undefined) return fail(`unknown target component ${to.component}`);
  const fromEntry = catalogEntry(catalog, fromComponent);
  const toEntry = catalogEntry(catalog, toComponent);
  if (fromEntry === null || toEntry === null) {
    return fail("catalog unavailable: cannot validate ports");
  }
  const fromInfo = portInfo(fromEntry, fromComponent, from.port);
  if (fromInfo === null) {
    return fail(`${from.component}.${from.port} is not a port of ${fromComponent.type}`);
  }
  const toInfo = portInfo(toEntry, toComponent, to.port);
  if (toInfo === null) {
    return fail(`${to.component}.${to.port} is not a port of ${toComponent.type}`);
  }
  if (fromInfo.dir !== "out") {
    return fail(`${from.component}.${from.port} is an inlet — start the drag at an outlet port`);
  }
  if (toInfo.dir !== "in") {
    return fail(`${to.component}.${to.port} is an outlet — drop on an inlet port`);
  }
  if (fromInfo.kind !== toInfo.kind) {
    return fail(
      `incompatible ports: ${fromInfo.kind} outlet ${from.component}.${from.port} ` +
        `cannot connect to ${toInfo.kind} inlet ${to.component}.${to.port}`,
    );
  }
  if (from.component === to.component) {
    return fail(`cannot connect ${from.component} to itself`);
  }
  const occupied = occupiedPortKeys(model);
  if (occupied.has(`${from.component}.${from.port}`)) {
    const existing = model.connections.find(
      (c) => c.from.component === from.component && c.from.port === from.port,
    );
    return fail(
      `outlet ${from.component}.${from.port} is already connected` +
        (existing !== undefined ? ` (${existing.id} → ${existing.to.component}.${existing.to.port})` : ""),
    );
  }
  if (occupied.has(`${to.component}.${to.port}`)) {
    const existing = model.connections.find(
      (c) => c.to.component === to.component && c.to.port === to.port,
    );
    return fail(
      `inlet ${to.component}.${to.port} is already connected` +
        (existing !== undefined ? ` (${existing.id} ← ${existing.from.component}.${existing.from.port})` : ""),
    );
  }
  const next = cloneModel(model);
  const taken = new Set(next.connections.map((c) => c.id));
  const connection: ModelJson["connections"][number] = {
    id: uniqueId(taken, `${from.component}_${from.port}__${to.component}_${to.port}`),
    from: { component: from.component, port: from.port },
    to: { component: to.component, port: to.port },
  };
  if (fromInfo.kind === "power") connection.kind = "power";
  next.connections.push(connection);
  return { ok: true, model: next };
}

/** Supprime une connexion (ses spécifications partent avec elle). */
export function disconnect(model: ModelJson, connectionId: string): ModelJson {
  const next = cloneModel(model);
  next.connections = next.connections.filter((c) => c.id !== connectionId);
  return next;
}

/**
 * Reconnecte une extrémité d'une connexion existante sur un nouveau
 * port, en conservant id, spécifications et guesses initiaux.
 */
export function reconnect(
  model: ModelJson,
  catalog: ModelCatalog | null,
  connectionId: string,
  end: "from" | "to",
  port: EditorPortRef,
): ConnectResult {
  const original = findConnection(model, connectionId);
  if (original === undefined) return { ok: false, reason: `unknown connection ${connectionId}` };
  const from = end === "from" ? port : original.from;
  const to = end === "to" ? port : original.to;
  const probe = connect(disconnect(model, connectionId), catalog, from, to);
  if (!probe.ok) return probe;
  const created = probe.model.connections[probe.model.connections.length - 1]!;
  created.id = original.id;
  if (original.specifications !== undefined) created.specifications = original.specifications;
  if (original.initial_guesses !== undefined) created.initial_guesses = original.initial_guesses;
  if (original.kind !== undefined) created.kind = original.kind;
  else delete created.kind;
  if (original.label !== undefined) created.label = original.label;
  return { ok: true, model: probe.model };
}

/**
 * Insère un CycleCloser sur une connexion (jambe amont conserve id et
 * spécifications). Action explicite uniquement — jamais automatique.
 */
export function insertCloser(model: ModelJson, connectionId: string): ModelJson {
  const next = cloneModel(model);
  const connection = findConnection(next, connectionId);
  if (connection === undefined) return next;
  for (const ref of [connection.from, connection.to]) {
    const component = findComponent(next, ref.component);
    if (component?.type === "CycleCloser") return next;
  }
  const fromComponent = findComponent(next, connection.from.component);
  const toComponent = findComponent(next, connection.to.component);
  const taken = new Set(next.components.map((c) => c.id));
  const closerId = uniqueId(taken, "closer");
  const mid = {
    x: Math.round(((fromComponent?.position?.x ?? 0) + (toComponent?.position?.x ?? 0)) / 2),
    y: Math.round(((fromComponent?.position?.y ?? 0) + (toComponent?.position?.y ?? 0)) / 2),
  };
  next.components.push({ id: closerId, type: "CycleCloser", position: mid });
  const target = connection.to;
  connection.to = { component: closerId, port: "in1" };
  const takenConns = new Set(next.connections.map((c) => c.id));
  const secondLeg: ModelJson["connections"][number] = {
    id: uniqueId(takenConns, `${connectionId}_via_closer`),
    from: { component: closerId, port: "out1" },
    to: target,
  };
  if (connection.kind !== undefined) secondLeg.kind = connection.kind;
  next.connections.push(secondLeg);
  return next;
}

/**
 * Premier cycle fluide fermé sans CycleCloser (ids de connexions), ou
 * null. Le graphe est valué au niveau composant, ordre du modèle
 * (déterminisme) ; les cycles passant par un CycleCloser sont sains.
 */
export function findCloserlessCycle(model: ModelJson): string[] | null {
  const typeById = new Map(model.components.map((c) => [c.id, c.type]));
  const edges = model.connections.filter((c) => c.kind !== "power");
  const state = new Map<string, "visiting" | "done">();
  const stack: { component: string; via: string | null }[] = [];
  const visit = (component: string): string[] | null => {
    state.set(component, "visiting");
    stack.push({ component, via: null });
    for (const edge of edges) {
      if (edge.from.component !== component) continue;
      const target = edge.to.component;
      if (state.get(target) === "visiting") {
        const start = stack.findIndex((entry) => entry.component === target);
        const cycleEdges: string[] = [];
        let hasCloser = false;
        for (let i = start; i < stack.length; i += 1) {
          if (typeById.get(stack[i]!.component) === "CycleCloser") hasCloser = true;
          if (i > start) cycleEdges.push(stack[i]!.via!);
        }
        cycleEdges.push(edge.id);
        if (!hasCloser) return cycleEdges;
        continue;
      }
      if (state.get(target) !== "done") {
        stack[stack.length - 1]!.via = edge.id;
        const found = visit(target);
        if (found !== null) return found;
      }
    }
    stack.pop();
    state.set(component, "done");
    return null;
  };
  for (const component of model.components) {
    if (state.get(component.id) !== "done") {
      const found = visit(component.id);
      if (found !== null) return found;
    }
  }
  return null;
}

/** Ports de sortie compatibles et libres pour une entrée donnée (surbrillance). */
export function compatibleOutlets(
  model: ModelJson,
  catalog: ModelCatalog | null,
  to: EditorPortRef,
): EditorPortRef[] {
  if (catalog === null) return [];
  const toComponentDoc = findComponent(model, to.component);
  const toEntry = toComponentDoc !== undefined ? catalogEntry(catalog, toComponentDoc) : null;
  if (toComponentDoc === undefined || toEntry === null) return [];
  const info = portInfo(toEntry, toComponentDoc, to.port);
  if (info === null || info.dir !== "in") return [];
  const occupied = occupiedPortKeys(model);
  const sources: EditorPortRef[] = [];
  for (const component of model.components) {
    if (component.id === to.component) continue;
    const entry = catalogEntry(catalog, component);
    if (entry === null) continue;
    const ports = componentPorts(entry, component);
    const candidates = info.kind === "power" ? ports.powerOut : ports.fluidOut;
    for (const port of candidates) {
      if (!occupied.has(`${component.id}.${port}`)) {
        sources.push({ component: component.id, port });
      }
    }
  }
  return sources;
}

/** Ports d'entrée compatibles et libres pour une sortie donnée (surbrillance). */
export function compatibleInlets(
  model: ModelJson,
  catalog: ModelCatalog | null,
  from: EditorPortRef,
): EditorPortRef[] {
  if (catalog === null) return [];
  const fromComponentDoc = findComponent(model, from.component);
  const fromEntry = fromComponentDoc !== undefined ? catalogEntry(catalog, fromComponentDoc) : null;
  if (fromComponentDoc === undefined || fromEntry === null) return [];
  const info = portInfo(fromEntry, fromComponentDoc, from.port);
  if (info === null || info.dir !== "out") return [];
  const occupied = occupiedPortKeys(model);
  const targets: EditorPortRef[] = [];
  for (const component of model.components) {
    if (component.id === from.component) continue;
    const entry = catalogEntry(catalog, component);
    if (entry === null) continue;
    const ports = componentPorts(entry, component);
    const candidates = info.kind === "power" ? ports.powerIn : ports.fluidIn;
    for (const port of candidates) {
      if (!occupied.has(`${component.id}.${port}`)) {
        targets.push({ component: component.id, port });
      }
    }
  }
  return targets;
}
