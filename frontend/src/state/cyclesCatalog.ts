/**
 * Classification du registre de topologies servi par le backend et utilitaires
 * dédiés au composant éjecteur (Elbel 0D TESPy vs HEM 1D).
 *
 * Aucune topologie n'est dessinée en dur ici : le canvas affiche toujours
 * response.graph (règle 13).
 */

import type { SimulateResponse, TopologySpec } from "../api/client";
import { choiceLabelFor } from "./parameterFilter";

export interface TopologyGroup {
  id: "ejector_tespy" | "electric_closed" | "open_serenade";
  label: string;
  items: TopologySpec[];
}

const EJECTOR_IDS = new Set([
  "c1_return_pump_tespy",
  "ejector_expansion",
  "steam_jet_single",
  "ejector_boost",
  "open_ejector_evap",
  "open_ejector_evap_two_stage",
  "open_ejector_evap_cond",
  "open_ejector_expansion",
]);

const TESPY_EJECTOR_IDS = new Set(["c1_return_pump_tespy", "ejector_expansion"]);

export function hasTespyEjectorSelector(spec: TopologySpec | null | undefined): boolean {
  if (!spec) return false;
  return TESPY_EJECTOR_IDS.has(spec.id) || spec.parameters.some((p) => p.name === "ejector_model");
}

export function isTespyEjectorCycle(id: string): boolean {
  return TESPY_EJECTOR_IDS.has(id);
}

export function groupTopologies(topologies: readonly TopologySpec[]): TopologyGroup[] {
  const ejector: TopologySpec[] = [];
  const electric: TopologySpec[] = [];
  const open: TopologySpec[] = [];

  // Place les deux cycles à éjecteur TESPy en tête de leur groupe.
  const ordered = [...topologies].sort((a, b) => {
    if (a.id === "c1_return_pump_tespy") return -1;
    if (b.id === "c1_return_pump_tespy") return 1;
    if (a.id === "ejector_expansion") return -1;
    if (b.id === "ejector_expansion") return 1;
    return 0;
  });

  for (const spec of ordered) {
    if (EJECTOR_IDS.has(spec.id) || spec.id.includes("ejector") || spec.id.includes("steam_jet")) {
      ejector.push(spec);
    } else if (spec.id.startsWith("open_")) {
      open.push(spec);
    } else {
      electric.push(spec);
    }
  }

  const groups: TopologyGroup[] = [];
  if (ejector.length > 0) groups.push({ id: "ejector_tespy", label: "Ejector & TESPy cycles", items: ejector });
  if (electric.length > 0) groups.push({ id: "electric_closed", label: "Electric compression", items: electric });
  if (open.length > 0) groups.push({ id: "open_serenade", label: "Open cycles (SERENADE)", items: open });
  return groups;
}

export function ejectorParameterSpec(spec: TopologySpec | null | undefined) {
  if (!spec) return null;
  return spec.parameters.find((p) => p.name === "ejector_model") ?? null;
}

export function activeEjectorLabel(
  spec: TopologySpec | null | undefined,
  params: Readonly<Record<string, number>>,
  result?: SimulateResponse | null,
): string | null {
  const param = ejectorParameterSpec(spec);
  if (param === null) return null;
  const current = params["ejector_model"] ?? param.default ?? 0;
  const fromChoices = choiceLabelFor(param, current);
  if (fromChoices !== null) return fromChoices;
  const fromEcho = result?.graph.params_echo?.["ejector_model"];
  if (typeof fromEcho === "string") return fromEcho;
  return null;
}

export function shortEjectorBadge(label: string | null): string | null {
  if (label === null) return null;
  if (label.toLowerCase().includes("elbel")) return "Elbel 0D TESPy";
  if (label.toLowerCase().includes("hem")) return "HEM 1D";
  return label;
}

export function defaultStartupTopologyId(topologies: readonly TopologySpec[]): string | null {
  if (topologies.some((t) => t.id === "c1_return_pump_tespy")) return "c1_return_pump_tespy";
  if (topologies.some((t) => t.id === "simple_stage")) return "simple_stage";
  return topologies[0]?.id ?? null;
}
