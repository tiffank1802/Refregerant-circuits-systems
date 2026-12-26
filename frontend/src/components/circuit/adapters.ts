/**
 * Adaptation des deux sources de circuit vers la description normalisée
 * du renderer partagé : modèle Studio (JSON TESPy, ports traduits par
 * table) et graphe backend OpenFLUME (ports sémantiques nommés dans les
 * données, traduits par rôle). Aucun port n'est déduit de l'ordre des
 * arêtes : chaque connexion arrive avec ses deux extrémités nommées.
 *
 * Un composant physique = un nœud. Les auxiliaires (CycleCloser,
 * charge/puits/source de chaleur, source électrique) sont repliés :
 * le CycleCloser soude ses deux connexions en une seule arête, les
 * utilités deviennent des tronçons ("stubs") sur les ports du composant
 * réel — échangeur côté secondaire, machine côté travail.
 *
 * Les hôtes (canvas) peuvent tamponner ``stroke``/``fill``/``tone``/
 * ``portColors`` sur leur copie pour la coloration (grandeur tracée,
 * état structurel, erreurs) sans toucher aux données.
 */

import type { GraphOut } from "../../api/client";
import type { ModelComponentJson, ModelJson } from "../../state/modeler";
import {
  canonicalGraphPort,
  canonicalTespyPort,
  emptyDeclaredPorts,
  symbolKeyForGraphType,
  symbolKeyForTespyType,
  type DeclaredPorts,
  type FlowKind,
} from "./symbols";

export interface PortRef {
  component: string;
  port: string;
}

export interface CircuitComponentInput {
  id: string;
  symbolKey: string;
  label: string;
  kindLabel: string;
  cell: { x: number; y: number };
  stage?: number | null;
  fill?: string;
  tone?: string;
  portColors?: Record<string, string>;
  /**
   * Ports déclarés (ids canoniques) pour les symboles à nombre variable
   * (Merge/Splitter/PowerBus) : tous sont dessinés, connectés ou non.
   */
  declaredPorts?: DeclaredPorts;
}

/** Compteurs de construction d'un composant du modèle (absents = défauts TESPy). */
function constructorOf(component: ModelComponentJson): Record<string, number> | null {
  const raw = (component as ModelComponentJson & { constructor?: unknown }).constructor;
  return typeof raw === "object" && raw !== null ? (raw as Record<string, number>) : null;
}

/**
 * Ports déclarés canoniques d'un composant Studio à nombre variable,
 * depuis ses arguments de construction (défauts TESPy vérifiés :
 * Merge num_in=2, Splitter num_out=2, PowerBus 0/0). Undefined pour
 * les autres types (le dessin statique suffit).
 */
function declaredPortsOf(component: ModelComponentJson, symbolKey: string): DeclaredPorts | undefined {
  const ctor = constructorOf(component);
  const count = (name: string, fallback: number): number => {
    const value = ctor?.[name];
    return typeof value === "number" && Number.isFinite(value)
      ? Math.max(0, Math.round(value))
      : fallback;
  };
  const counted = (prefix: string, n: number): string[] =>
    Array.from({ length: n }, (_, i) => canonicalTespyPort(symbolKey, `${prefix}${i + 1}`));
  const declared = emptyDeclaredPorts();
  switch (component.type) {
    case "Merge":
      declared.fluidIn = counted("in", count("num_in", 2));
      declared.fluidOut = [canonicalTespyPort(symbolKey, "out1")];
      return declared;
    case "Splitter":
      declared.fluidIn = [canonicalTespyPort(symbolKey, "in1")];
      declared.fluidOut = counted("out", count("num_out", 2));
      return declared;
    case "PowerBus":
      declared.powerIn = counted("power_in", count("num_in", 0));
      declared.powerOut = counted("power_out", count("num_out", 0));
      return declared;
    default:
      return undefined;
  }
}

export interface CircuitConnectionInput {
  id: string;
  from: PortRef;
  to: PortRef;
  kind: FlowKind;
  title: string;
  stroke?: string;
  /** Connexion soudée via le CycleCloser replié (sélection Studio). */
  mergedFrom?: string;
}

export interface CircuitStubInput {
  id: string;
  at: PortRef;
  kind: FlowKind;
  dir: "in" | "out";
  title: string;
  stroke?: string;
}

export interface CircuitInput {
  components: CircuitComponentInput[];
  connections: CircuitConnectionInput[];
  stubs: CircuitStubInput[];
}

function flowKind(raw: string | undefined): FlowKind {
  if (raw === "heat") return "heat";
  if (raw === "power" || raw === "work") return "work";
  return "refrigerant";
}

/** Modèle Studio → circuit normalisé (le CycleCloser est soudé, sauf en édition dépliée). */
export function circuitFromStudioModel(
  model: ModelJson,
  options?: { unfoldAuxiliaries?: boolean },
): CircuitInput {
  const unfold = options?.unfoldAuxiliaries === true;
  const components: CircuitComponentInput[] = [];
  const folded = new Set<string>();
  const symbolById = new Map<string, string>();
  model.components.forEach((component, index) => {
    const symbolKey = symbolKeyForTespyType(component.type);
    symbolById.set(component.id, symbolKey ?? "fallback");
    if (symbolKey === null) {
      if (!unfold) {
        folded.add(component.id);
        return;
      }
      components.push({
        id: component.id,
        symbolKey: "fallback",
        label: component.label ?? component.id,
        kindLabel: component.type,
        cell: component.position ?? { x: index % 4, y: Math.floor(index / 4) },
        stage: null,
      });
      return;
    }
    const declared = declaredPortsOf(component, symbolKey);
    components.push({
      id: component.id,
      symbolKey,
      label: component.label ?? component.id,
      kindLabel: component.type,
      cell: component.position ?? { x: index % 4, y: Math.floor(index / 4) },
      stage: null,
      ...(declared !== undefined ? { declaredPorts: declared } : {}),
    });
  });

  const canon = (ref: { component: string; port: string }): PortRef => ({
    component: ref.component,
    port: canonicalTespyPort(symbolById.get(ref.component) ?? "fallback", ref.port),
  });

  const connections: CircuitConnectionInput[] = [];
  const stubs: CircuitStubInput[] = [];
  // Passe 1 : les entrées du point de bouclage replié (leur ordre dans le
  // fichier suit le modèle TESPy, pas le parcours électrique).
  const closerIns = new Map<string, ModelJson["connections"][number]>();
  for (const connection of model.connections) {
    if (folded.has(connection.to.component) && !folded.has(connection.from.component)) {
      closerIns.set(connection.to.component, connection);
    }
  }

  for (const connection of model.connections) {
    const { from, to } = connection;
    if (folded.has(from.component) && folded.has(to.component)) continue;
    if (folded.has(to.component)) continue;
    const closerFeeder = closerIns.get(from.component);
    if (closerFeeder !== undefined) {
      connections.push({
        id: connection.id,
        from: canon(closerFeeder.from),
        to: canon(to),
        kind: flowKind(connection.kind),
        title: `${connection.id} — ${flowKind(connection.kind)} (via ${closerFeeder.id})`,
        mergedFrom: closerFeeder.id,
      });
      continue;
    }
    if (folded.has(from.component)) {
      // Source électrique repliée : tronçon de travail sur la machine.
      stubs.push({
        id: connection.id,
        at: canon(to),
        kind: "work",
        dir: "in",
        title: `${connection.id} — electric work`,
      });
      continue;
    }
    connections.push({
      id: connection.id,
      from: canon(from),
      to: canon(to),
      kind: flowKind(connection.kind),
      title: `${connection.id} — ${flowKind(connection.kind)}`,
    });
  }
  return { components, connections, stubs };
}

/** Graphe backend → circuit normalisé (utilités repliées en tronçons). */
export function circuitFromGraph(
  graph: GraphOut,
  titles?: ReadonlyMap<string, string>,
): CircuitInput {
  const components: CircuitComponentInput[] = [];
  const folded = new Set<string>();
  const typeById = new Map<string, string>();
  for (const node of graph.nodes) {
    typeById.set(node.id, node.type);
    const symbolKey = symbolKeyForGraphType(node.type);
    if (symbolKey === null) {
      folded.add(node.id);
      continue;
    }
    components.push({
      id: node.id,
      symbolKey,
      label: node.label,
      kindLabel: node.type,
      cell: { x: node.position.x, y: node.position.y },
      stage: node.stage ?? null,
    });
  }
  const canon = (nodeId: string, port: string): string =>
    canonicalGraphPort(typeById.get(nodeId) ?? "", port);

  const connections: CircuitConnectionInput[] = [];
  const stubs: CircuitStubInput[] = [];
  for (const edge of graph.edges) {
    const kind = flowKind(edge.kind);
    const title = titles?.get(edge.id) ?? `${edge.label ?? edge.id} — ${kind}`;
    if (folded.has(edge.source) && folded.has(edge.target)) continue;
    if (folded.has(edge.source)) {
      stubs.push({
        id: edge.id,
        at: { component: edge.target, port: canon(edge.target, edge.target_port) },
        kind,
        dir: "in",
        title,
      });
      continue;
    }
    if (folded.has(edge.target)) {
      stubs.push({
        id: edge.id,
        at: { component: edge.source, port: canon(edge.source, edge.source_port) },
        kind,
        dir: "out",
        title,
      });
      continue;
    }
    connections.push({
      id: edge.id,
      from: { component: edge.source, port: canon(edge.source, edge.source_port) },
      to: { component: edge.target, port: canon(edge.target, edge.target_port) },
      kind,
      title,
    });
  }
  return { components, connections, stubs };
}
