/**
 * Bibliothèque de symboles schématique partagée par les deux canvas
 * (Studio et OpenFLUME). Un nœud EST son symbole : boîte locale unique
 * 72×56, traits normalisés, ports nommés sémantiquement définis en
 * coordonnées du symbole, sur le trait même du dessin.
 *
 * Les identifiants de ports canoniques sont la langue commune des deux
 * sources : le backend émet des rôles (``hot_in``, ``cold_out``…), TESPy
 * des noms de ports (``in1``, ``out1``…) — les tables d'alias ci-dessous
 * traduisent vers le canonique, jamais l'inverse, et aucun port n'est
 * deviné d'après l'ordre des arêtes.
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
  /**
   * Hauteur de boîte si elle dépasse SYMBOL_H (symboles à nombre de
   * ports variable : Merge/Splitter/PowerBus grandissent avec leurs
   * ports déclarés). Absent = SYMBOL_H.
   */
  boxH?: number;
  /** Largeur de boîte propre (style « bold » : échangeur 200, vanne 56…). Absent = SYMBOL_W. */
  boxW?: number;
}

/**
 * Style de dessin du renderer : « classic » (existant, partout) ou
 * « bold » (symboles ~2×, traits 4 px, tuyaux 6 px — planche de
 * validation d'abord, bascule globale après approbation).
 */
export type RenderStyle = "classic" | "bold";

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

const RI: FlowKind = "refrigerant";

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
const POWERBUS_BODY =
  `<rect x="10" y="8" width="52" height="40"/>` +
  `<polygon class="fill" points="39,16 32,31 37,31 34,42 45,25 39,25"/>`;

const MACHINE_PORTS = (key: string, body: string): SymbolDef => ({
  key,
  bodyBox: { x0: 19, y0: 11, x1: 53, y1: 45 },
  ports: [
    P("suction", RI, "in", 19, 28, "left"),
    P("discharge", RI, "out", 53, 28, "right"),
    P("power", "work", "in", 36, 0, "top"),
  ],
  body,
});

export const SYMBOLS: Record<string, SymbolDef> = {
  compressor: MACHINE_PORTS("compressor", COMPRESSOR_BODY),
  pump: {
    ...MACHINE_PORTS("pump", PUMP_BODY),
    bodyBox: { x0: 21, y0: 13, x1: 51, y1: 43 },
    ports: [
      P("suction", RI, "in", 21, 28, "left"),
      P("discharge", RI, "out", 51, 28, "right"),
      P("power", "work", "in", 36, 0, "top"),
    ],
  },
  expansion_valve: {
    key: "expansion_valve",
    bodyBox: { x0: 8, y0: 16, x1: 64, y1: 40 },
    ports: [P("in", RI, "in", 0, 28, "left"), P("out", RI, "out", 72, 28, "right")],
    body: VALVE_BODY,
  },
  heat_exchanger: {
    key: "heat_exchanger",
    bodyBox: { x0: 10, y0: 8, x1: 62, y1: 48 },
    ports: [
      P("refrigerant_in", RI, "in", 0, 38, "left"),
      P("refrigerant_out", RI, "out", 72, 38, "right"),
      P("secondary_in", "heat", "in", 72, 18, "right"),
      P("secondary_out", "heat", "out", 0, 18, "left"),
    ],
    body: HX_BODY,
  },
  ejector: {
    key: "ejector",
    bodyBox: { x0: 6, y0: 12, x1: 58, y1: 44 },
    ports: [
      P("motive", RI, "in", 24, 0, "top"),
      P("suction", RI, "in", 0, 28, "left"),
      P("outlet", RI, "out", 72, 28, "right"),
    ],
    body: EJECTOR_BODY,
  },
  separator: {
    key: "separator",
    bodyBox: { x0: 20, y0: 10, x1: 52, y1: 44 },
    ports: [
      P("inlet", RI, "in", 0, 16, "left"),
      P("inlet_2", RI, "in", 0, 40, "left"),
      P("vapour_out", RI, "out", 36, 0, "top"),
      P("liquid_out", RI, "out", 36, 56, "bottom"),
    ],
    body: SEPARATOR_BODY,
  },
  mixer: {
    key: "mixer",
    bodyBox: { x0: 32, y0: 24, x1: 40, y1: 32 },
    ports: [
      P("in_1", RI, "in", 0, 28, "left"),
      P("in_2", RI, "in", 36, 56, "bottom"),
      P("out", RI, "out", 72, 28, "right"),
    ],
    body: JUNCTION_BODY,
  },
  splitter: {
    key: "splitter",
    bodyBox: { x0: 32, y0: 24, x1: 40, y1: 32 },
    ports: [
      P("in", RI, "in", 0, 28, "left"),
      P("out_1", RI, "out", 36, 56, "bottom"),
      P("out_2", RI, "out", 72, 28, "right"),
    ],
    body: JUNCTION_BODY,
  },
  powerbus: {
    key: "powerbus",
    bodyBox: { x0: 10, y0: 8, x1: 62, y1: 48 },
    ports: [
      P("in_1", "work", "in", 0, 28, "left"),
      P("out_1", "work", "out", 72, 28, "right"),
    ],
    body: POWERBUS_BODY,
  },
  fallback: {
    key: "fallback",
    bodyBox: { x0: 12, y0: 12, x1: 60, y1: 44 },
    ports: [
      P("in", RI, "in", 0, 28, "left"),
      P("out", RI, "out", 72, 28, "right"),
      P("power", "work", "out", 36, 0, "top"),
    ],
    body: FALLBACK_BODY,
  },
};

/**
 * Symboles du style « bold » : mêmes rôles et ports que la table
 * classique, dessin ~2× — échangeur 200×72 au zigzag épais, cercle
 * compresseur r=48 aux deux lignes convergentes, vanne en papillon
 * 56×80 ; traits à 4 px (voir circuitSvg). Coordonnées locales propres
 * à chaque symbole (boxW/boxH portent sa taille).
 */
const BOLD_HX_BODY =
  `<rect x="8" y="6" width="184" height="60"/>` +
  `<polyline stroke-width="7" points="24,52 43,20 62,52 81,20 100,52 119,20 138,52 157,20 176,52"/>`;
const BOLD_COMPRESSOR_BODY =
  `<circle cx="48" cy="48" r="48"/>` +
  `<path d="M14,20 L48,48 L14,76"/>`;
const BOLD_PUMP_BODY =
  `<circle cx="48" cy="48" r="48"/>` +
  `<polygon class="fill" points="32,26 32,70 68,48"/>`;
const BOLD_VALVE_BODY =
  `<polygon points="4,6 52,6 28,40"/><polygon points="4,74 52,74 28,40"/>` +
  `<circle class="fill" cx="28" cy="40" r="4"/>`;
const BOLD_EJECTOR_BODY =
  `<path d="M12,28 L60,44 L76,44 L116,24"/><path d="M12,68 L60,52 L76,52 L116,72"/>` +
  `<line x1="12" y1="28" x2="12" y2="68"/><line x1="116" y1="24" x2="116" y2="72"/>` +
  `<path d="M40,14 L58,14 L49,36 Z"/>`;
const BOLD_SEPARATOR_BODY =
  `<path d="M14,20 H70 V62 A28,16 0 0 1 14,62 Z"/>` +
  `<path d="M17,58 q8,-6 16,0 t16,0 t16,0"/>`;
const BOLD_JUNCTION_BODY = `<circle class="fill" cx="72" cy="56" r="9"/>`;
const BOLD_POWERBUS_BODY =
  `<rect x="16" y="20" width="112" height="72"/>` +
  `<polygon class="fill" points="78,36 64,60 71,60 66,80 88,52 80,52"/>`;
const BOLD_FALLBACK_BODY =
  `<rect x="28" y="24" width="88" height="48"/><circle cx="72" cy="48" r="11"/>`;

const BOLD_MACHINE_PORTS = (key: string, body: string): SymbolDef => ({
  key,
  boxW: 96,
  boxH: 96,
  bodyBox: { x0: 0, y0: 0, x1: 96, y1: 96 },
  ports: [
    P("suction", RI, "in", 0, 48, "left"),
    P("discharge", RI, "out", 96, 48, "right"),
    P("power", "work", "in", 48, 0, "top"),
  ],
  body,
});

export const BOLD_SYMBOLS: Record<string, SymbolDef> = {
  compressor: BOLD_MACHINE_PORTS("compressor", BOLD_COMPRESSOR_BODY),
  pump: BOLD_MACHINE_PORTS("pump", BOLD_PUMP_BODY),
  expansion_valve: {
    key: "expansion_valve",
    boxW: 56,
    boxH: 80,
    bodyBox: { x0: 0, y0: 0, x1: 56, y1: 80 },
    ports: [P("in", RI, "in", 0, 40, "left"), P("out", RI, "out", 56, 40, "right")],
    body: BOLD_VALVE_BODY,
  },
  heat_exchanger: {
    key: "heat_exchanger",
    boxW: 200,
    boxH: 72,
    bodyBox: { x0: 8, y0: 6, x1: 192, y1: 66 },
    ports: [
      P("refrigerant_in", RI, "in", 0, 46, "left"),
      P("refrigerant_out", RI, "out", 200, 46, "right"),
      P("secondary_in", "heat", "in", 200, 22, "right"),
      P("secondary_out", "heat", "out", 0, 22, "left"),
    ],
    body: BOLD_HX_BODY,
  },
  ejector: {
    key: "ejector",
    boxW: 144,
    boxH: 96,
    bodyBox: { x0: 10, y0: 20, x1: 118, y1: 76 },
    ports: [
      P("motive", RI, "in", 48, 0, "top"),
      P("suction", RI, "in", 0, 48, "left"),
      P("outlet", RI, "out", 144, 48, "right"),
    ],
    body: BOLD_EJECTOR_BODY,
  },
  separator: {
    key: "separator",
    boxW: 84,
    boxH: 96,
    bodyBox: { x0: 12, y0: 16, x1: 72, y1: 80 },
    ports: [
      P("inlet", RI, "in", 0, 32, "left"),
      P("inlet_2", RI, "in", 0, 70, "left"),
      P("vapour_out", RI, "out", 42, 0, "top"),
      P("liquid_out", RI, "out", 42, 96, "bottom"),
    ],
    body: BOLD_SEPARATOR_BODY,
  },
  mixer: {
    key: "mixer",
    boxW: 144,
    boxH: 112,
    bodyBox: { x0: 63, y0: 47, x1: 81, y1: 65 },
    ports: [
      P("in_1", RI, "in", 0, 56, "left"),
      P("in_2", RI, "in", 72, 112, "bottom"),
      P("out", RI, "out", 144, 56, "right"),
    ],
    body: BOLD_JUNCTION_BODY,
  },
  splitter: {
    key: "splitter",
    boxW: 144,
    boxH: 112,
    bodyBox: { x0: 63, y0: 47, x1: 81, y1: 65 },
    ports: [
      P("in", RI, "in", 0, 56, "left"),
      P("out_1", RI, "out", 72, 112, "bottom"),
      P("out_2", RI, "out", 144, 56, "right"),
    ],
    body: BOLD_JUNCTION_BODY,
  },
  powerbus: {
    key: "powerbus",
    boxW: 144,
    boxH: 112,
    bodyBox: { x0: 16, y0: 20, x1: 128, y1: 92 },
    ports: [
      P("in_1", "work", "in", 0, 56, "left"),
      P("out_1", "work", "out", 144, 56, "right"),
    ],
    body: BOLD_POWERBUS_BODY,
  },
  fallback: {
    key: "fallback",
    boxW: 144,
    boxH: 96,
    bodyBox: { x0: 28, y0: 24, x1: 116, y1: 72 },
    ports: [
      P("in", RI, "in", 0, 48, "left"),
      P("out", RI, "out", 144, 48, "right"),
      P("power", "work", "out", 72, 0, "top"),
    ],
    body: BOLD_FALLBACK_BODY,
  },
};

/** Définition de symbole pour une clé et un style (repli : fallback du style). */
export function symbolDefFor(symbolKey: string, style: RenderStyle): SymbolDef {
  if (style === "bold") return BOLD_SYMBOLS[symbolKey] ?? BOLD_SYMBOLS["fallback"]!;
  return SYMBOLS[symbolKey] ?? SYMBOLS["fallback"]!;
}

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
  if (t === "powerbus") return "powerbus";
  if (t.includes("merge")) return "mixer";
  if (t.includes("splitter")) return "splitter";
  if (t.includes("pump")) return "pump";
  if (t.includes("valve")) return "expansion_valve";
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
    default:
      return type in SYMBOLS ? type : "fallback";
  }
}

/**
 * Ports TESPy → canonique, par clé de symbole. Les noms TESPy (in1/out1…)
 * ne disent pas le rôle du flux : la table oui, une fois pour toutes.
 */
const TESPY_PORT_ALIASES: Record<string, Record<string, string>> = {
  compressor: { in1: "suction", out1: "discharge", power: "power" },
  pump: { in1: "suction", out1: "discharge", power: "power" },
  expansion_valve: { in1: "in", out1: "out" },
  heat_exchanger: {
    in1: "refrigerant_in",
    out1: "refrigerant_out",
    in2: "secondary_in",
    out2: "secondary_out",
  },
  ejector: { in1: "motive", in2: "suction", out1: "outlet" },
  separator: { in1: "inlet", out2: "vapour_out", out1: "liquid_out" },
  mixer: { in1: "in_1", in2: "in_2", out1: "out" },
  splitter: { in1: "in", out1: "out_1", out2: "out_2" },
  fallback: { in1: "in", out1: "out" },
};

/**
 * Ports à nombre variable (Merge/Splitter/PowerBus) : les tables ne
 * peuvent pas énumérer in3, power_out7… — motifs réguliers aller-retour
 * entre noms TESPy (in3, power_in2) et canoniques (in_3, in_2).
 */
function variableCanonicalPort(symbolKey: string, tespyPort: string): string | null {
  let m: RegExpExecArray | null;
  if (symbolKey === "mixer" && (m = /^in(\d+)$/.exec(tespyPort)) !== null) return `in_${m[1]}`;
  if (symbolKey === "splitter" && (m = /^out(\d+)$/.exec(tespyPort)) !== null) return `out_${m[1]}`;
  if (symbolKey === "powerbus") {
    if ((m = /^power_in(\d+)$/.exec(tespyPort)) !== null) return `in_${m[1]}`;
    if ((m = /^power_out(\d+)$/.exec(tespyPort)) !== null) return `out_${m[1]}`;
  }
  return null;
}

function variableTespyPort(symbolKey: string, canonicalPort: string): string | null {
  let m: RegExpExecArray | null;
  if ((symbolKey === "mixer" || symbolKey === "powerbus") && (m = /^in_(\d+)$/.exec(canonicalPort)) !== null) {
    return symbolKey === "powerbus" ? `power_in${m[1]}` : `in${m[1]}`;
  }
  if ((symbolKey === "splitter" || symbolKey === "powerbus") && (m = /^out_(\d+)$/.exec(canonicalPort)) !== null) {
    return symbolKey === "powerbus" ? `power_out${m[1]}` : `out${m[1]}`;
  }
  return null;
}

/** Traduit un nom de port TESPy vers l'identifiant canonique du symbole. */
export function canonicalTespyPort(symbolKey: string, tespyPort: string): string {
  return (
    TESPY_PORT_ALIASES[symbolKey]?.[tespyPort] ??
    variableCanonicalPort(symbolKey, tespyPort) ??
    tespyPort
  );
}

/** Inverse de ``canonicalTespyPort`` (édition : le canevas parle canonique, le modèle TESPy). */
export function tespyPortForCanonical(symbolKey: string, canonicalPort: string): string {
  const aliases = TESPY_PORT_ALIASES[symbolKey] ?? {};
  for (const [tespyPort, canonical] of Object.entries(aliases)) {
    if (canonical === canonicalPort) return tespyPort;
  }
  return variableTespyPort(symbolKey, canonicalPort) ?? canonicalPort;
}

/**
 * Ports déclarés d'un composant (ids canoniques, par groupe). Fournis
 * par les adaptateurs depuis le modèle (Merge/Splitter/PowerBus :
 * compteurs de construction) et complétés par le layout avec les ports
 * effectivement référencés par les arêtes.
 */
export interface DeclaredPorts {
  fluidIn: string[];
  fluidOut: string[];
  powerIn: string[];
  powerOut: string[];
}

export const emptyDeclaredPorts = (): DeclaredPorts => ({
  fluidIn: [],
  fluidOut: [],
  powerIn: [],
  powerOut: [],
});

const VARIABLE_SYMBOL_KEYS = new Set(["mixer", "splitter", "powerbus"]);

/** Métriques d'un symbole variable (le classique par défaut ; « bold » ≈ 2×). */
export interface VariableMetrics {
  width: number;
  baseH: number;
  spacing: number;
  maxH: number;
}

export const CLASSIC_VARIABLE_METRICS: VariableMetrics = {
  width: SYMBOL_W,
  baseH: SYMBOL_H,
  spacing: 24,
  maxH: 168,
};

export const BOLD_VARIABLE_METRICS: VariableMetrics = {
  width: 144,
  baseH: 112,
  spacing: 42,
  maxH: 300,
};

/** Positions centrées d'une pile de ports dans une boîte de hauteur boxH. */
function portSpread(count: number, boxH: number, spacingCap: number): number[] {
  if (count <= 0) return [];
  if (count === 1) return [boxH / 2];
  const spacing = Math.min(spacingCap, (boxH - 20) / (count - 1));
  const start = (boxH - spacing * (count - 1)) / 2;
  return Array.from({ length: count }, (_, i) => start + i * spacing);
}

/**
 * Définition dynamique d'un symbole à ports variables : la boîte
 * grandit avec le plus grand groupe de ports (plafond 168, au-delà
 * l'espacement se resserre). Retourne null si la clé n'est pas variable
 * ou si les comptes égalent le dessin statique (rendu inchangé).
 */
export function variableSymbolDef(
  symbolKey: string,
  declared: DeclaredPorts,
  metrics: VariableMetrics = CLASSIC_VARIABLE_METRICS,
  style: RenderStyle = "classic",
): SymbolDef | null {
  if (!VARIABLE_SYMBOL_KEYS.has(symbolKey)) return null;
  const base = symbolDefFor(symbolKey, style);
  const isPower = symbolKey === "powerbus";
  const ins = isPower ? declared.powerIn : declared.fluidIn;
  const outs = isPower ? declared.powerOut : declared.fluidOut;
  const kind: FlowKind = isPower ? "work" : RI;
  const baseIns = base.ports.filter((p) => p.kind === kind && p.dir === "in").length;
  const baseOuts = base.ports.filter((p) => p.kind === kind && p.dir === "out").length;
  if (ins.length === baseIns && outs.length === baseOuts) return null;
  const maxGroup = Math.max(ins.length, outs.length, 1);
  const boxH = Math.min(
    metrics.maxH,
    Math.max(metrics.baseH, 24 + (maxGroup - 1) * metrics.spacing),
  );
  const inY = portSpread(ins.length, boxH, metrics.spacing);
  const outY = portSpread(outs.length, boxH, metrics.spacing);
  const ports: PortDef[] = [
    ...ins.map((id, i) => P(id, kind, "in", 0, inY[i]!, "left")),
    ...outs.map((id, i) => P(id, kind, "out", metrics.width, outY[i]!, "right")),
  ];
  if (isPower) {
    const cy = Math.round(boxH / 2);
    const rectW = metrics.width - 20;
    return {
      key: symbolKey,
      boxH,
      boxW: metrics.width,
      bodyBox: { x0: 10, y0: 8, x1: metrics.width - 10, y1: boxH - 8 },
      ports,
      body:
        `<rect x="10" y="8" width="${rectW}" height="${boxH - 16}"/>` +
        `<polygon class="fill" points="${metrics.width / 2 + 3},${cy - 12} ${metrics.width / 2 - 4},${cy + 3} ${metrics.width / 2 + 1},${cy + 3} ${metrics.width / 2 - 2},${cy + 12} ${metrics.width / 2 + 9},${cy - 3} ${metrics.width / 2 + 3},${cy - 3}"/>`,
    };
  }
  const cx = metrics.width / 2;
  const spineYs =
    symbolKey === "mixer"
      ? ins.length > 0
        ? [inY[0]!, inY[inY.length - 1]!]
        : [boxH / 2, boxH / 2]
      : outs.length > 0
        ? [outY[0]!, outY[outY.length - 1]!]
        : [boxH / 2, boxH / 2];
  const dotR = metrics.width >= 144 ? 9 : 4;
  return {
    key: symbolKey,
    boxH,
    boxW: metrics.width,
    bodyBox: { x0: cx - 4, y0: 0, x1: cx + 4, y1: boxH },
    ports,
    body:
      `<line x1="${cx}" y1="${Math.round(spineYs[0]!)}" x2="${cx}" y2="${Math.round(spineYs[1]!)}"/>` +
      `<circle class="fill" cx="${cx}" cy="${Math.round(boxH / 2)}" r="${dotR}"/>`,
  };
}

/**
 * Ports backend par rôle d'échangeur → canonique : le flux secondaire
 * entrant est chaud (évaporateur, générateur) ou froid (condenseur,
 * refroidisseur), sortant à l'inverse — les positions sont les mêmes.
 */
const GRAPH_HX_ALIASES: Record<string, Record<string, string>> = {
  evaporator: { hot_in: "secondary_in", cold_out: "secondary_out" },
  generator: { hot_in: "secondary_in", cold_out: "secondary_out" },
  condenser: { cold_in: "secondary_in", hot_out: "secondary_out" },
  intercooler: { cold_in: "secondary_in", hot_out: "secondary_out" },
};

/** Traduit un nom de port backend vers l'identifiant canonique. */
export function canonicalGraphPort(nodeType: string, port: string): string {
  return GRAPH_HX_ALIASES[nodeType]?.[port] ?? port;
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
