/**
 * Étude paramétrique du modèle Studio : types d'API et helpers purs.
 *
 * Une seule entrée existante du modèle est variée (paramètre de
 * composant imposé ou spécification scalaire de connexion) ; les
 * sorties choisies sont des indicateurs de performance du modèle, des
 * grandeurs de connexion (descripteurs ``CONNECTION_QUANTITIES``) ou
 * des paramètres résolus de composants. Toutes les conversions
 * d'unités passent par ``units.ts`` ou par la table de paires
 * SI/affichage ci-dessous (repli identité étiqueté SI : jamais de
 * conversion silencieuse). Aucune expression : des références
 * structurées par identifiants, comme côté backend.
 */

import {
  CONNECTION_QUANTITIES,
  celsiusToKelvin,
  formatSig,
  jPerKgKToKjPerKgK,
  jPerKgToKjPerKg,
  kelvinToCelsius,
  kilopascalToPascal,
  kjPerKgKToJPerKgK,
  kjPerKgToJPerKg,
  kilowattsToWatts,
  pascalToKilopascal,
  wattsToKilowatts,
} from "../units";

import type {
  ModelCatalog,
  ModelConditions,
  ModelJson,
  TemplateConditionsDecl,
} from "./modeler";

/** Entrée variée (une seule, bornée côté backend) ; une condition est adaptée par point. */
export type SweepVary =
  | { kind: "component_parameter"; component: string; parameter: string }
  | { kind: "connection_specification"; connection: string; property: string }
  | { kind: "condition"; name: string };

/** Corps de ``POST /model/sweep`` (valeurs en unités SI de l'entrée). */
export interface SweepStartRequest {
  model: ModelJson;
  vary: SweepVary;
  values: number[];
  /** Conditions de base (SI) requises quand ``vary`` est une condition. */
  conditions?: ModelConditions | undefined;
  time_budget_s?: number;
}

/** Un point du balayage : valeurs uniquement si ``status === "ok"``. */
export interface SweepPointResult {
  index: number;
  /** Valeur SI de l'entrée variée en ce point. */
  value: number;
  status: string;
  reason: string | null;
  connections: Record<string, Record<string, number | string | null>>;
  components: Record<string, Record<string, number | null>>;
  performance: Record<string, number | null>;
}

/** Instantané d'une tâche de balayage (POST/GET/cancel). */
export interface SweepSnapshot {
  sweep_id: string;
  status: string;
  n_points: number;
  points: SweepPointResult[];
  error: string | null;
}

/** Sortie choisie pour le tableau/la courbe du balayage. */
export type SweepOutput =
  | { kind: "performance"; id: string }
  | { kind: "connection"; connectionId: string; quantity: string }
  | { kind: "component"; componentId: string; quantity: string };

const identity = (v: number): number => v;

export interface DisplayPair {
  label: string;
  toDisplay: (siValue: number) => number;
  fromDisplay: (displayValue: number) => number;
}

const UNIT_PAIRS = new Map<string, DisplayPair>([
  ["K=>°C", { label: "°C", toDisplay: kelvinToCelsius, fromDisplay: celsiusToKelvin }],
  ["K=>degC", { label: "°C", toDisplay: kelvinToCelsius, fromDisplay: celsiusToKelvin }],
  ["Pa=>kPa", { label: "kPa", toDisplay: pascalToKilopascal, fromDisplay: kilopascalToPascal }],
  ["Pa=>bar", { label: "bar", toDisplay: (v) => v / 1e5, fromDisplay: (v) => v * 1e5 }],
  ["Pa=>MPa", { label: "MPa", toDisplay: (v) => v / 1e6, fromDisplay: (v) => v * 1e6 }],
  ["W=>kW", { label: "kW", toDisplay: wattsToKilowatts, fromDisplay: kilowattsToWatts }],
  ["W=>MW", { label: "MW", toDisplay: (v) => v / 1e6, fromDisplay: (v) => v * 1e6 }],
  ["J/kg=>kJ/kg", { label: "kJ/kg", toDisplay: jPerKgToKjPerKg, fromDisplay: kjPerKgToJPerKg }],
  [
    "J/kg/K=>kJ/(kg·K)",
    { label: "kJ/(kg·K)", toDisplay: jPerKgKToKjPerKgK, fromDisplay: kjPerKgKToJPerKgK },
  ],
  [
    "J/kg/K=>kJ/kg/K",
    { label: "kJ/(kg·K)", toDisplay: jPerKgKToKjPerKgK, fromDisplay: kjPerKgKToJPerKgK },
  ],
]);

/**
 * Paire de conversion SI <-> affichage pour un couple d'unités du
 * catalogue ; repli identité étiqueté en SI quand la paire est inconnue.
 */
export function displayPairFor(
  siUnit: string | null | undefined,
  displayUnit: string | null | undefined,
): DisplayPair {
  if (siUnit && displayUnit && siUnit !== displayUnit) {
    const pair = UNIT_PAIRS.get(`${siUnit}=>${displayUnit}`);
    if (pair !== undefined) return pair;
  }
  const label = siUnit !== undefined && siUnit !== null && siUnit !== "1" ? siUnit : (displayUnit ?? "—");
  return { label: label === "1" ? "—" : label, toDisplay: identity, fromDisplay: identity };
}

export function sweepVariableKey(vary: SweepVary): string {
  if (vary.kind === "component_parameter") {
    return `component:${vary.component}:${vary.parameter}`;
  }
  if (vary.kind === "condition") {
    return `condition:${vary.name}`;
  }
  return `connection:${vary.connection}:${vary.property}`;
}

export function sweepOutputKey(output: SweepOutput): string {
  switch (output.kind) {
    case "performance":
      return `performance:${output.id}`;
    case "connection":
      return `connection:${output.connectionId}:${output.quantity}`;
    case "component":
      return `component:${output.componentId}:${output.quantity}`;
  }
}

/** Entrée variable proposée au balayage (déjà présente dans le modèle). */
export interface SweepVariableOption {
  key: string;
  vary: SweepVary;
  label: string;
  detail: string;
  unit: string;
  /** Valeur SI actuellement imposée dans le modèle. */
  siValue: number;
  toDisplay: (siValue: number) => number;
  fromDisplay: (displayValue: number) => number;
  /** Texte d'une valeur SI dans l'unité d'affichage. */
  formatSi: (siValue: number) => string;
  /** Message de redirection si la spec est owned par les conditions (balayage direct bloqué). */
  blockedByCondition: string | null;
}

const isFiniteNumber = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);

/**
 * Entrées variées possibles : paramètres de composants imposés et
 * spécifications scalaires de connexions présentes dans le modèle
 * (le ``fluid`` imbriqué est exclu, comme côté backend).
 */
export function listSweepVariables(
  model: ModelJson,
  catalog: ModelCatalog | null,
  declaration?: TemplateConditionsDecl | null,
  baseConditionsSi?: ModelConditions | null,
): SweepVariableOption[] {
  const options: SweepVariableOption[] = [];
  const decl = declaration ?? null;
  if (decl !== null) {
    for (const field of decl.fields) {
      const vary: SweepVary = { kind: "condition", name: field.key };
      const toDisplay = (si: number): number => (si - field.offset) / field.factor;
      const fromDisplay = (display: number): number => display * field.factor + field.offset;
      options.push({
        key: sweepVariableKey(vary),
        vary,
        label: `${field.label} (condition)`,
        detail: "operating condition",
        unit: field.unit,
        siValue: baseConditionsSi?.[field.key] ?? field.default_si,
        toDisplay,
        fromDisplay,
        formatSi: (si) => formatSig(toDisplay(si), 6),
        blockedByCondition: null,
      });
    }
  }
  const ownedKeys = new Set((decl?.owned ?? []).map((o) => `${o.connection}.${o.property}`));
  const ownedMessage =
    decl === null
      ? null
      : "Owned by the conditions adapter — sweep a condition instead (" +
        decl.fields.map((f) => f.key).join(", ") +
        ").";
  for (const component of model.components) {
    const entry = catalog?.components[component.type] ?? null;
    for (const [parameter, siValue] of Object.entries(component.parameters ?? {})) {
      if (!isFiniteNumber(siValue)) continue;
      const vary: SweepVary = { kind: "component_parameter", component: component.id, parameter };
      const prop = entry?.parameters[parameter] ?? null;
      const pair = displayPairFor(prop?.si_unit, prop?.unit);
      options.push({
        key: sweepVariableKey(vary),
        vary,
        label: `${component.id}.${parameter}`,
        detail: "component parameter",
        unit: pair.label,
        siValue,
        toDisplay: pair.toDisplay,
        fromDisplay: pair.fromDisplay,
        formatSi: (si) => formatSig(pair.toDisplay(si), 6),
        blockedByCondition: null,
      });
    }
  }
  for (const connection of model.connections) {
    const kind = connection.kind ?? "fluid";
    const entry = catalog?.connections[kind === "power" ? "PowerConnection" : "Connection"] ?? null;
    for (const [property, siValue] of Object.entries(connection.specifications ?? {})) {
      if (!isFiniteNumber(siValue)) continue;
      const vary: SweepVary = { kind: "connection_specification", connection: connection.id, property };
      const descriptor = CONNECTION_QUANTITIES.find((q) => q.key === property);
      const prop = entry?.specifiable_properties[property] ?? null;
      const pair = displayPairFor(prop?.si_unit, prop?.unit);
      options.push({
        key: sweepVariableKey(vary),
        vary,
        label: `${connection.id}.${property}`,
        detail: "connection constraint",
        unit: descriptor?.unit ?? pair.label,
        siValue,
        toDisplay: descriptor?.toDisplay ?? pair.toDisplay,
        fromDisplay: descriptor?.fromDisplay ?? pair.fromDisplay,
        formatSi: descriptor !== undefined ? descriptor.format : (si) => formatSig(pair.toDisplay(si), 6),
        blockedByCondition: ownedKeys.has(`${connection.id}.${property}`) ? ownedMessage : null,
      });
    }
  }
  return options;
}

/** Sortie proposable au balayage, avec son unité d'affichage. */
export interface SweepOutputOption {
  key: string;
  output: SweepOutput;
  label: string;
  unit: string;
  toDisplay: (siValue: number) => number;
  formatSi: (siValue: number | null | undefined) => string;
}

/** Toutes les sorties sélectionnables pour un modèle et un catalogue donnés. */
export function listSweepOutputs(
  model: ModelJson,
  catalog: ModelCatalog | null,
): SweepOutputOption[] {
  const options: SweepOutputOption[] = [];
  for (const indicator of model.performance ?? []) {
    const output: SweepOutput = { kind: "performance", id: indicator.id };
    options.push({
      key: sweepOutputKey(output),
      output,
      label: indicator.id,
      unit: "—",
      toDisplay: identity,
      formatSi: (si) => formatSig(si, 6),
    });
  }
  for (const connection of model.connections) {
    const power = (connection.kind ?? "fluid") === "power";
    for (const descriptor of CONNECTION_QUANTITIES) {
      if (power !== (descriptor.key === "E")) continue;
      const output: SweepOutput = {
        kind: "connection",
        connectionId: connection.id,
        quantity: descriptor.key,
      };
      options.push({
        key: sweepOutputKey(output),
        output,
        label: `${connection.id}.${descriptor.key}`,
        unit: descriptor.unit,
        toDisplay: descriptor.toDisplay,
        formatSi: descriptor.format,
      });
    }
  }
  for (const component of model.components) {
    const entry = catalog?.components[component.type] ?? null;
    const quantities = Object.keys(entry?.parameters ?? {}).sort();
    for (const quantity of quantities) {
      const prop = entry?.parameters[quantity] ?? null;
      const pair = displayPairFor(prop?.si_unit, prop?.unit);
      const output: SweepOutput = { kind: "component", componentId: component.id, quantity };
      options.push({
        key: sweepOutputKey(output),
        output,
        label: `${component.id}.${quantity}`,
        unit: pair.label,
        toDisplay: pair.toDisplay,
        formatSi: (si) => formatSig(si === null || si === undefined ? null : pair.toDisplay(si), 6),
      });
    }
  }
  return options;
}

/**
 * Valeur SI d'une sortie en un point ; ``null`` hors statut ``ok``
 * (les points en échec ne rapportent jamais de valeur).
 */
export function sweepOutputSiValue(point: SweepPointResult, output: SweepOutput): number | null {
  if (point.status !== "ok") return null;
  const value =
    output.kind === "performance"
      ? point.performance[output.id]
      : output.kind === "connection"
        ? point.connections[output.connectionId]?.[output.quantity]
        : point.components[output.componentId]?.[output.quantity];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** Grille linéaire de ``n`` valeurs SI entre ``min`` et ``max`` inclus. */
export function sweepValues(min: number, max: number, n: number): number[] {
  if (n <= 1) return [min];
  return Array.from({ length: n }, (_, i) => min + ((max - min) * i) / (n - 1));
}
