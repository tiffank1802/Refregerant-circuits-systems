/**
 * Coloration du canvas par grandeur (log-P par défaut, Viridis / Cool-Warm /
 * Magma) et dérivation des relevés sous les nœuds et arêtes.
 *
 * Règle 13 : travaille exclusivement sur response.graph servi par le backend.
 * Règle 14 : ne produit aucune valeur numérique si result.status !== "ok".
 * Règle 15 : toute conversion d'unité passe par src/units.ts.
 */

import type {
  EdgeOut,
  GraphOut,
  NodeOut,
  SimulateResponse,
  StatePointOut,
} from "../api/client";
import {
  fmtMassFlowKgPerS,
  fmtPressureKPa,
  fmtTempC,
  formatSig,
  kelvinToCelsius,
  pascalToKilopascal,
} from "../units";
import {
  TOKENS,
  colorMapForQuantity,
  sampleColormap,
  type QuantityKey,
} from "./tokens";

export interface QuantityDomain {
  quantity: QuantityKey;
  logScale: boolean;
  rawMin: number | null;
  rawMax: number | null;
  displayMin: string;
  displayMax: string;
  unit: string;
  hasData: boolean;
}

export interface NodeVisualData {
  fillColor: string;
  strokeColor: string;
  readout: string;
  statePoint: StatePointOut | null;
}

export interface EdgeVisualData {
  strokeColor: string;
  readout: string;
}

export const QUANTITY_LABELS: Record<QuantityKey, string> = {
  none: "Off",
  P: "Pressure",
  T: "Temperature",
  m: "Mass flow",
  x: "Vapor quality",
};

export function defaultLogScaleFor(quantity: QuantityKey): boolean {
  return quantity === "P";
}

function rawValueOf(sp: StatePointOut, quantity: QuantityKey): number | null {
  if (quantity === "P") return sp.P_Pa ?? null;
  if (quantity === "T") return sp.T_K ?? null;
  if (quantity === "m") return sp.mass_flow_kg_per_s ?? null;
  if (quantity === "x") return sp.x ?? null;
  return null;
}

function toDisplayValue(raw: number, quantity: QuantityKey): number {
  if (quantity === "P") return pascalToKilopascal(raw);
  if (quantity === "T") return kelvinToCelsius(raw);
  return raw;
}

function formatDisplayValue(displayVal: number, quantity: QuantityKey): string {
  if (quantity === "x") return displayVal.toFixed(2);
  if (quantity === "P" || quantity === "T" || quantity === "m") {
    return formatSig(displayVal, 3);
  }
  return "–";
}

function unitForQuantity(quantity: QuantityKey): string {
  if (quantity === "P") return "kPa";
  if (quantity === "T") return "°C";
  if (quantity === "m") return "kg/s";
  if (quantity === "x") return "";
  return "";
}

/** Calcule l'intervalle d'affichage sur les points d'état valides (règle 14). */
export function computeQuantityDomain(
  response: SimulateResponse | null,
  quantity: QuantityKey,
  logScale: boolean,
): QuantityDomain {
  const unit = unitForQuantity(quantity);
  const empty: QuantityDomain = {
    quantity,
    logScale,
    rawMin: null,
    rawMax: null,
    displayMin: "–",
    displayMax: "–",
    unit,
    hasData: false,
  };
  if (response === null || response.result.status !== "ok" || quantity === "none") {
    return empty;
  }
  const vals: number[] = [];
  for (const sp of response.result.state_points) {
    const v = rawValueOf(sp, quantity);
    if (v === null || !Number.isFinite(v)) continue;
    if (logScale && quantity !== "T" && quantity !== "x" && v <= 0) continue;
    vals.push(v);
  }
  if (vals.length === 0) return empty;
  if (quantity === "x") {
    return {
      quantity,
      logScale: false,
      rawMin: 0,
      rawMax: 1,
      displayMin: "0.00",
      displayMax: "1.00",
      unit: "",
      hasData: true,
    };
  }
  const rawMin = Math.min(...vals);
  const rawMax = Math.max(...vals);
  return {
    quantity,
    logScale,
    rawMin,
    rawMax,
    displayMin: formatDisplayValue(toDisplayValue(rawMin, quantity), quantity),
    displayMax: formatDisplayValue(toDisplayValue(rawMax, quantity), quantity),
    unit,
    hasData: true,
  };
}

export function normalizeValue(
  raw: number,
  domain: QuantityDomain,
): number {
  const { rawMin, rawMax, quantity, logScale } = domain;
  if (rawMin === null || rawMax === null) return 0.5;
  if (quantity === "x") return Math.max(0, Math.min(1, raw));
  if (rawMax <= rawMin) return 0.5;
  const useLog = logScale && (quantity === "P" || quantity === "m") && rawMin > 0 && raw > 0;
  if (useLog) {
    const lMin = Math.log10(rawMin);
    const lMax = Math.log10(rawMax);
    return lMax > lMin ? (Math.log10(raw) - lMin) / (lMax - lMin) : 0.5;
  }
  return Math.max(0, Math.min(1, (raw - rawMin) / (rawMax - rawMin)));
}

/** Point d'état représentatif attaché à un nœud du graphe backend (règle 13). */
export function representativeStateForNode(
  node: NodeOut,
  graph: GraphOut,
  stateByRole: ReadonlyMap<string, StatePointOut>,
): StatePointOut | null {
  if (stateByRole.size === 0) return null;
  const inEdge = graph.edges.find(
    (e) => e.kind === "refrigerant" && e.target === node.id && e.state_role !== null,
  );
  const outEdge = graph.edges.find(
    (e) => e.kind === "refrigerant" && e.source === node.id && e.state_role !== null,
  );
  if (node.type === "compressor" && outEdge?.state_role) {
    return stateByRole.get(outEdge.state_role) ?? null;
  }
  if (node.type === "condenser" && inEdge?.state_role) {
    return stateByRole.get(inEdge.state_role) ?? null;
  }
  if (node.type === "evaporator" && outEdge?.state_role) {
    return stateByRole.get(outEdge.state_role) ?? null;
  }
  if (node.type === "ejector" && outEdge?.state_role) {
    return stateByRole.get(outEdge.state_role) ?? null;
  }
  if (inEdge?.state_role) {
    const sp = stateByRole.get(inEdge.state_role);
    if (sp !== undefined) return sp;
  }
  if (outEdge?.state_role) {
    const sp = stateByRole.get(outEdge.state_role);
    if (sp !== undefined) return sp;
  }
  return null;
}

function fallbackNodeColor(nodeType: NodeOut["type"]): string {
  if (nodeType === "load" || nodeType === "heat_sink" || nodeType === "heat_source") {
    return "#6e5c58";
  }
  if (nodeType === "power_source") return "#48484a";
  if (nodeType === "ejector") return "#8a3ffc";
  if (nodeType === "evaporator") return "#009d9a";
  if (nodeType === "condenser" || nodeType === "generator") return "#eb6200";
  return "#197cb4";
}

export function computeNodeVisual(
  node: NodeOut,
  graph: GraphOut,
  stateByRole: ReadonlyMap<string, StatePointOut>,
  quantity: QuantityKey,
  domain: QuantityDomain,
  showNumbers: boolean,
): NodeVisualData {
  const sp = showNumbers ? representativeStateForNode(node, graph, stateByRole) : null;
  const raw = sp !== null && quantity !== "none" ? rawValueOf(sp, quantity) : null;
  let fillColor = fallbackNodeColor(node.type);
  if (domain.hasData && raw !== null && Number.isFinite(raw)) {
    const t = normalizeValue(raw, domain);
    fillColor = sampleColormap(colorMapForQuantity(quantity), t);
  }

  let readout = "";
  if (showNumbers && sp !== null) {
    const parts: string[] = [];
    if (sp.T_K !== null && Number.isFinite(sp.T_K)) parts.push(fmtTempC(sp.T_K, 1));
    if (sp.P_Pa !== null && Number.isFinite(sp.P_Pa)) parts.push(fmtPressureKPa(sp.P_Pa, 2));
    readout = parts.join(" · ");
  }
  return {
    fillColor,
    strokeColor: "#000000",
    readout,
    statePoint: sp,
  };
}

export function computeEdgeVisual(
  edge: EdgeOut,
  stateByRole: ReadonlyMap<string, StatePointOut>,
  quantity: QuantityKey,
  domain: QuantityDomain,
  showNumbers: boolean,
): EdgeVisualData {
  if (edge.kind === "heat") {
    return { strokeColor: TOKENS.diagramSolid, readout: edge.label ?? "" };
  }
  if (edge.kind === "work") {
    return { strokeColor: TOKENS.diagramBranch, readout: edge.label ?? "" };
  }
  const sp =
    showNumbers && edge.state_role != null ? stateByRole.get(edge.state_role) ?? null : null;
  const raw = sp !== null && quantity !== "none" ? rawValueOf(sp, quantity) : null;
  let strokeColor = "#8e8e93";
  if (domain.hasData && raw !== null && Number.isFinite(raw)) {
    const t = normalizeValue(raw, domain);
    strokeColor = sampleColormap(colorMapForQuantity(quantity), t);
  }

  let readout = edge.label ?? "";
  if (showNumbers && sp !== null) {
    if (quantity === "P" && sp.P_Pa != null) readout = fmtPressureKPa(sp.P_Pa, 2);
    else if (quantity === "T" && sp.T_K != null) readout = fmtTempC(sp.T_K, 1);
    else if (quantity === "m" && sp.mass_flow_kg_per_s != null) {
      readout = fmtMassFlowKgPerS(sp.mass_flow_kg_per_s, 3);
    } else if (quantity === "x" && sp.x != null) readout = `x=${sp.x.toFixed(2)}`;
  }
  return { strokeColor, readout };
}
