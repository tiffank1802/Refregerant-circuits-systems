/**
 * Save/load configuration JSON: topology id, display conditions and
 * display-unit parameter values. No unit conversion happens here;
 * values are already in display units.
 */

export interface SavedConfig {
  topology_id: string;
  conditions: { T_evap_C: number; T_cond_C: number; Q_evap_kW: number };
  params: Record<string, number>;
}

export function toConfigJson(config: SavedConfig): string {
  return JSON.stringify(config, null, 2);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function requireFiniteNumber(
  container: Record<string, unknown>,
  key: string,
  field: string,
): number {
  const value = container[key];
  if (!isFiniteNumber(value)) {
    throw new Error(`${field} must be a finite number`);
  }
  return value;
}

function readParams(container: Record<string, unknown>): Record<string, number> {
  const params: Record<string, number> = {};
  for (const [key, value] of Object.entries(container)) {
    if (!isFiniteNumber(value)) {
      throw new Error(`params.${key} must be a finite number`);
    }
    params[key] = value;
  }
  return params;
}

export function fromConfigJson(text: string): SavedConfig {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error("config: input is not valid JSON");
  }
  if (!isPlainObject(data)) {
    throw new Error("config: top-level value must be a JSON object");
  }
  if (typeof data.topology_id !== "string" || data.topology_id === "") {
    throw new Error("topology_id must be a non-empty string");
  }
  if (!isPlainObject(data.conditions)) {
    throw new Error("conditions must be a JSON object");
  }
  if (!isPlainObject(data.params)) {
    throw new Error("params must be a JSON object");
  }
  return {
    topology_id: data.topology_id,
    conditions: {
      T_evap_C: requireFiniteNumber(data.conditions, "T_evap_C", "conditions.T_evap_C"),
      T_cond_C: requireFiniteNumber(data.conditions, "T_cond_C", "conditions.T_cond_C"),
      Q_evap_kW: requireFiniteNumber(data.conditions, "Q_evap_kW", "conditions.Q_evap_kW"),
    },
    params: readParams(data.params),
  };
}
