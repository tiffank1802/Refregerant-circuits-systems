/**
 * Dérivation pure des segments du circuit thermodynamique (p-h / T-s)
 * directement depuis le graphe servi par le backend (règle 13 : aucun
 * circuit codé en dur par topologie).
 */

import type { GraphOut, NodeOut, StatePointOut } from "../api/client";

export interface DiagramSegment {
  fromRole: string;
  toRole: string;
  nodeType: NodeOut["type"];
  dashed: boolean;
}

const SEGMENT_COLORS: Partial<Record<NodeOut["type"], string>> = {
  compressor: "#2563eb",
  condenser: "#dc2626",
  intercooler: "#ea580c",
  evaporator: "#0891b2",
  generator: "#d97706",
  expansion_valve: "#6b7280",
  pump: "#4f46e5",
  ejector: "#7c3aed",
  flash_tank: "#9333ea",
  separator: "#9333ea",
};

export function segmentColor(nodeType: NodeOut["type"]): string {
  return SEGMENT_COLORS[nodeType] ?? "#4b5563";
}

/**
 * Détermine un libellé de phase lisible pour un point d'état (vapeur saturée,
 * vapeur surchauffée, liquide saturé, liquide sous-refroidi ou diphasique).
 */
export function phaseLabel(sp: StatePointOut): string {
  const x = sp.x ?? null;
  if (x !== null && Number.isFinite(x)) {
    if (x <= 1e-6) return "liq. sat.";
    if (x >= 1 - 1e-6) return "vap. sat.";
    return `diph. x=${x.toFixed(2)}`;
  }
  const rho = sp.rho_kg_per_m3 ?? null;
  if (rho !== null && Number.isFinite(rho)) {
    return rho > 100 ? "liq. sous-ref." : "vap. surch.";
  }
  return "phase n/d";
}

/**
 * Construit la liste des segments orientés (fromRole -> toRole) à tracer
 * entre les points d'état sur les diagrammes p-h et T-s.
 */
export function buildDiagramSegments(
  graph: GraphOut,
  statePoints: readonly StatePointOut[],
): DiagramSegment[] {
  const existingRoles = new Set(statePoints.map((sp) => sp.role));
  const incomingByNode = new Map<string, string[]>();
  const outgoingByNode = new Map<string, string[]>();

  for (const edge of graph.edges) {
    if (edge.kind !== "refrigerant") continue;
    const role = edge.state_role ?? null;
    if (role === null || !existingRoles.has(role)) continue;
    const inc = incomingByNode.get(edge.target) ?? [];
    inc.push(role);
    incomingByNode.set(edge.target, inc);
    const out = outgoingByNode.get(edge.source) ?? [];
    out.push(role);
    outgoingByNode.set(edge.source, out);
  }

  const segments: DiagramSegment[] = [];
  const seen = new Set<string>();
  const add = (fromRole: string, toRole: string, nodeType: NodeOut["type"], dashed: boolean): void => {
    if (fromRole === toRole) return;
    if (!existingRoles.has(fromRole) || !existingRoles.has(toRole)) return;
    const key = `${fromRole}->${toRole}:${nodeType}`;
    if (seen.has(key)) return;
    seen.add(key);
    segments.push({ fromRole, toRole, nodeType, dashed });
  };

  for (const node of graph.nodes) {
    const incoming = incomingByNode.get(node.id) ?? [];
    const outgoing = outgoingByNode.get(node.id) ?? [];
    if (incoming.length === 0 || outgoing.length === 0) continue;

    if (
      node.type === "ejector" &&
      existingRoles.has("nozzle_exit") &&
      existingRoles.has("mixing_section")
    ) {
      for (const inRole of incoming) {
        if (inRole === "evap_outlet") {
          add(inRole, "mixing_section", "ejector", true);
        } else {
          add(inRole, "nozzle_exit", "ejector", false);
        }
      }
      add("nozzle_exit", "mixing_section", "ejector", true);
      for (const outRole of outgoing) {
        add("mixing_section", outRole, "ejector", false);
      }
      continue;
    }

    const dashed =
      node.type === "expansion_valve" ||
      node.type === "flash_tank" ||
      node.type === "separator";
    for (const fromRole of incoming) {
      for (const toRole of outgoing) {
        add(fromRole, toRole, node.type, dashed);
      }
    }
  }

  return segments;
}
