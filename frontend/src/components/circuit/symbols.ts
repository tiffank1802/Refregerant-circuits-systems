/**
 * Bibliothèque de symboles schématiques partagée par les deux canvas
 * (Studio et OpenFLUME). Un nœud EST son symbole : boîte locale unique
 * 72×56, traits normalisés (voir circuitSvg), ports définis en
 * coordonnées du symbole, sur le trait même du dessin. Les classes
 * d'axe indiquent la normale sortante au port (routage orthogonal).
 *
 * ``body`` est le marquage SVG local (origine en haut à gauche de la
 * boîte) ; ``bodyBox`` est l'emprise de l'encre hors tronçons de port
 * (obstacle du routeur). Le cœur dessine le tronçon port→encre pour
 * chaque port effectivement utilisé.
 */

export type FlowKind = "refrigerant" | "heat" | "work";
export type PortAxis = "left" | "right" | "top" | "bottom";

export interface PortDef {
  id: string;
  kind: FlowKind;
  dir: "in" | "out";
  x: number;
  y: number;
  axis: PortAxis;
}

export interface SymbolDef {
  key: string;
  bodyBox: { x0: number; y0: number; x1: number; y1: number };
  ports: PortDef[];
  body: string;
}

export const SYMBOL_W = 72;
export const SYMBOL_H = 56;

const P = (
  id: string,
  kind: FlowKind,
  dir: "in" | "out",
  x: number,
  y: number,
  axis: PortAxis,
): PortDef => ({ id, kind, dir, x, y, axis });

const COMPRESSOR_BODY = `<circle cx="36" cy="28" r="17"/><line x1="36" y1="11" x2="36" y2="19"/>`;
const PUMP_BODY =
  `<circle cx="36" cy="28" r="15"/>` +
  `<polygon class="fill" points="31,20 31,36 45,28"/>`;
const VALVE_BODY =
  `<polygon points="8,16 30,28 8,40"/><polygon points="64,16 42,28 64,40"/>` +
  `<line x1="30" y1="28" x2="42" y2="28"/><circle class="fill" cx="36" cy="28" r="2"/>`;
const HX_BODY =
  `<rect x="10" y="8" width="52" height="40"/>` +
  `<line x1="10" y1="18" x2="62" y2="18"/><line x1="10" y1="38" x2="62" y2="38"/>` +
  `<line x1="24" y1="22" x2="24" y2="34"/><line x1="36" y1="22" x2="36" y2="34"/>` +
  `<line x1="48" y1="22" x2="48" y2="34"/>`;
const EJECTOR_BODY =
  `<path d="M6,14 L30,22 L38,22 L58,12"/><path d="M6,42 L30,34 L38,34 L58,44"/>` +
  `<line x1="6" y1="14" x2="6" y2="23"/><line x1="6" y1="33" x2="6" y2="42"/>` +
  `<line x1="58" y1="12" x2="58" y2="23"/><line x1="58" y1="33" x2="58" y2="44"/>` +
  `<path d="M20,8 L28,8 L25,18 Z"/>`;
const SEPARATOR_BODY =
  `<path d="M20,10 H52 V34 A16,10 0 0 1 20,34 Z"/>` +
  `<path d="M21,32 q6,-4 12,0 t12,0 t6,0"/>`;
const JUNCTION_BODY = `<circle class="fill" cx="36" cy="28" r="4"/>`;
const FALLBACK_BODY =
  `<rect x="12" y="12" width="48" height="32"/><circle cx="36" cy="28" r="6"/>`;

export const SYMBOLS: Record<string, SymbolDef> = {
  compressor: {
    key: "compressor",
    bodyBox: { x0: 19, y0: 11, x1: 53, y1: 45 },
    ports: [
      P("in1", "refrigerant", "in", 19, 28, "left"),
      P("out1", "refrigerant", "out", 53, 28, "right"),
      P("power", "work", "in", 36, 0, "top"),
    ],
    body: COMPRESSOR_BODY,
  },
  pump: {
    key: "pump",
    bodyBox: { x0: 21, y0: 13, x1: 51, y1: 43 },
    ports: [
      P("in1", "refrigerant", "in", 21, 28, "left"),
      P("out1", "refrigerant", "out", 51, 28, "right"),
      P("power", "work", "in", 36, 0, "top"),
    ],
    body: PUMP_BODY,
  },
  expansion_valve: {
    key: "expansion_valve",
    bodyBox: { x0: 8, y0: 16, x1: 64, y1: 40 },
    ports: [
      P("in1", "refrigerant", "in", 0, 28, "left"),
      P("out1", "refrigerant", "out", 72, 28, "right"),
    ],
    body: VALVE_BODY,
  },
  heat_exchanger: {
    key: "heat_exchanger",
    bodyBox: { x0: 10, y0: 8, x1: 62, y1: 48 },
    ports: [
      P("in1", "refrigerant", "in", 0, 38, "left"),
      P("out1", "refrigerant", "out", 72, 38, "right"),
      P("sec_in", "heat", "in", 72, 18, "right"),
      P("sec_out", "heat", "out", 0, 18, "left"),
    ],
    body: HX_BODY,
  },
  ejector: {
    key: "ejector",
    bodyBox: { x0: 6, y0: 12, x1: 58, y1: 44 },
    ports: [
      P("in1", "refrigerant", "in", 24, 0, "top"),
      P("in2", "refrigerant", "in", 0, 28, "left"),
      P("out1", "refrigerant", "out", 72, 28, "right"),
    ],
    body: EJECTOR_BODY,
  },
  separator: {
    key: "separator",
    bodyBox: { x0: 20, y0: 10, x1: 52, y1: 44 },
    ports: [
      P("in1", "refrigerant", "in", 0, 16, "left"),
      P("out2", "refrigerant", "out", 36, 0, "top"),
      P("out1", "refrigerant", "out", 36, 56, "bottom"),
    ],
    body: SEPARATOR_BODY,
  },
  junction: {
    key: "junction",
    bodyBox: { x0: 32, y0: 24, x1: 40, y1: 32 },
    ports: [
      P("in1", "refrigerant", "in", 0, 28, "left"),
      P("in2", "refrigerant", "in", 36, 56, "bottom"),
      P("out1", "refrigerant", "out", 72, 28, "right"),
    ],
    body: JUNCTION_BODY,
  },
  fallback: {
    key: "fallback",
    bodyBox: { x0: 12, y0: 12, x1: 60, y1: 44 },
    ports: [
      P("in1", "refrigerant", "in", 0, 28, "left"),
      P("out1", "refrigerant", "out", 72, 28, "right"),
    ],
    body: FALLBACK_BODY,
  },
};

/** Composants auxiliaires repliés : aucun nœud propre dans le rendu. */
export const FOLD_SYMBOL_KEYS = new Set(["cyclecloser", "powersource"]);
export const FOLD_GRAPH_TYPES = new Set([
  "load",
  "heat_sink",
  "heat_source",
  "power_source",
]);

/** Type TESPy (JSON Studio) → clé de symbole ; null = replié. */
export function symbolKeyForTespyType(type: string): string | null {
  const t = type.toLowerCase();
  if (FOLD_SYMBOL_KEYS.has(t)) return null;
  if (t.includes("ejector")) return "ejector";
  if (t.includes("compressor")) return "compressor";
  if (t.includes("separator")) return "separator";
  if (t.includes("pump")) return "pump";
  if (t.includes("valve")) return "expansion_valve";
  if (t.includes("merge") || t.includes("splitter")) return "junction";
  if (t.includes("heatexchanger")) return "heat_exchanger";
  return "fallback";
}

/** Type de nœud du graphe backend → clé de symbole ; null = replié. */
export function symbolKeyForGraphType(type: string): string | null {
  if (FOLD_GRAPH_TYPES.has(type)) return null;
  switch (type) {
    case "evaporator":
    case "condenser":
    case "generator":
    case "intercooler":
      return "heat_exchanger";
    case "flash_tank":
      return "separator";
    case "mixer":
      return "junction";
    default:
      return type in SYMBOLS ? type : "fallback";
  }
}

/** Normale sortante unitaire d'un axe de port. */
export function axisNormal(axis: PortAxis): { dx: number; dy: number } {
  switch (axis) {
    case "left":
      return { dx: -1, dy: 0 };
    case "right":
      return { dx: 1, dy: 0 };
    case "top":
      return { dx: 0, dy: -1 };
    default:
      return { dx: 0, dy: 1 };
  }
}
