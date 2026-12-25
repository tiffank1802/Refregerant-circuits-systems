/**
 * Adaptation des deux sources de circuit vers la description normalisée
 * du renderer partagé : modèle Studio (JSON TESPy, ports explicites) et
 * graphe backend OpenFLUME (nœuds/arêtes typés, ports à dériver).
 *
 * Un composant physique = un nœud. Les auxiliaires (CycleCloser,
 * charge/puits/source de chaleur, source électrique) sont repliés :
 * le CycleCloser soude ses deux connexions en une seule arête, les
 * utilités deviennent des tronçons ("stubs") sur les ports du composant
 * réel — échangeur côté secondaire, machine côté travail.
 */

import type { GraphOut } from "../../api/client";
import type { ModelJson } from "../../state/modeler";
import {
  SYMBOLS,
  symbolKeyForGraphType,
  symbolKeyForTespyType,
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
}

export interface CircuitConnectionInput {
  id: string;
  from: PortRef;
  to: PortRef;
  kind: FlowKind;
  title: string;
}

export interface CircuitStubInput {
  id: string;
  at: PortRef;
  kind: FlowKind;
  dir: "in" | "out";
  title: string;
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

/** Premier port libre du symbole correspondant (genre, sens). */
function derivePort(symbolKey: string, kind: FlowKind, dir: "in" | "out", used: Set<string>): string {
  const def = SYMBOLS[symbolKey] ?? SYMBOLS["fallback"]!;
  const port =
    def.ports.find((p) => p.kind === kind && p.dir === dir && !used.has(p.id)) ??
    def.ports.find((p) => p.dir === dir && !used.has(p.id)) ??
    def.ports[0]!;
  used.add(port.id);
  return port.id;
}

/** Modèle Studio → circuit normalisé (le CycleCloser est soudé). */
export function circuitFromStudioModel(model: ModelJson): CircuitInput {
  const components: CircuitComponentInput[] = [];
  const folded = new Set<string>();
  model.components.forEach((component, index) => {
    const symbolKey = symbolKeyForTespyType(component.type);
    if (symbolKey === null) {
      folded.add(component.id);
      return;
    }
    components.push({
      id: component.id,
      symbolKey,
      label: component.label ?? component.id,
      kindLabel: component.type,
      cell: component.position ?? { x: index % 4, y: Math.floor(index / 4) },
    });
  });

  const byId = new Map(components.map((c) => [c.id, c]));
  const usedPorts = new Map<string, Set<string>>();
  const markUsed = (component: string, port: string): void => {
    const set = usedPorts.get(component) ?? new Set<string>();
    set.add(port);
    usedPorts.set(component, set);
  };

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
    const from = connection.from;
    const to = connection.to;
    if (folded.has(from.component) && folded.has(to.component)) continue;
    if (folded.has(to.component)) continue;
    const closerFeeder = closerIns.get(from.component);
    if (closerFeeder !== undefined) {
      connections.push({
        id: connection.id,
        from: closerFeeder.from,
        to,
        kind: flowKind(connection.kind),
        title: `${connection.id} — ${flowKind(connection.kind)} (via ${closerFeeder.id})`,
      });
      markUsed(closerFeeder.from.component, closerFeeder.from.port);
      markUsed(to.component, to.port);
      continue;
    }
    if (folded.has(from.component)) {
      // Source électrique repliée : tronçon de travail sur la machine.
      const target = byId.get(to.component);
      if (target !== undefined) {
        stubs.push({
          id: connection.id,
          at: { component: to.component, port: to.port },
          kind: "work",
          dir: "in",
          title: `${connection.id} — electric work`,
        });
        markUsed(to.component, to.port);
      }
      continue;
    }
    connections.push({
      id: connection.id,
      from,
      to,
      kind: flowKind(connection.kind),
      title: `${connection.id} — ${flowKind(connection.kind)}`,
    });
    markUsed(from.component, from.port);
    markUsed(to.component, to.port);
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
  for (const node of graph.nodes) {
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
    });
  }
  const byId = new Map(components.map((c) => [c.id, c]));
  const usedPorts = new Map<string, Set<string>>();
  const portOf = (componentId: string, kind: FlowKind, dir: "in" | "out"): string => {
    const set = usedPorts.get(componentId) ?? new Set<string>();
    usedPorts.set(componentId, set);
    return derivePort(byId.get(componentId)?.symbolKey ?? "fallback", kind, dir, set);
  };

  const connections: CircuitConnectionInput[] = [];
  const stubs: CircuitStubInput[] = [];
  for (const edge of graph.edges) {
    const kind = flowKind(edge.kind);
    const title = titles?.get(edge.id) ?? `${edge.label ?? edge.id} — ${kind}`;
    if (folded.has(edge.source) && folded.has(edge.target)) continue;
    if (folded.has(edge.source)) {
      stubs.push({
        id: edge.id,
        at: { component: edge.target, port: portOf(edge.target, kind, "in") },
        kind,
        dir: "in",
        title,
      });
      continue;
    }
    if (folded.has(edge.target)) {
      stubs.push({
        id: edge.id,
        at: { component: edge.source, port: portOf(edge.source, kind, "out") },
        kind,
        dir: "out",
        title,
      });
      continue;
    }
    connections.push({
      id: edge.id,
      from: { component: edge.source, port: portOf(edge.source, kind, "out") },
      to: { component: edge.target, port: portOf(edge.target, kind, "in") },
      kind,
      title,
    });
  }
  return { components, connections, stubs };
}
