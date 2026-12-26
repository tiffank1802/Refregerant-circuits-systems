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

/** Positions centrées d'une pile de ports dans une boîte de hauteur boxH. */
function portSpread(count: number, boxH: number): number[] {
  if (count <= 0) return [];
  if (count === 1) return [boxH / 2];
  const spacing = Math.min(24, (boxH - 20) / (count - 1));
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
): SymbolDef | null {
  if (!VARIABLE_SYMBOL_KEYS.has(symbolKey)) return null;
  const base = SYMBOLS[symbolKey]!;
  const isPower = symbolKey === "powerbus";
  const ins = isPower ? declared.powerIn : declared.fluidIn;
  const outs = isPower ? declared.powerOut : declared.fluidOut;
  const kind: FlowKind = isPower ? "work" : RI;
  const baseIns = base.ports.filter((p) => p.kind === kind && p.dir === "in").length;
  const baseOuts = base.ports.filter((p) => p.kind === kind && p.dir === "out").length;
  if (ins.length === baseIns && outs.length === baseOuts) return null;
  const maxGroup = Math.max(ins.length, outs.length, 1);
  const boxH = Math.min(168, Math.max(SYMBOL_H, 24 + (maxGroup - 1) * 24));
  const inY = portSpread(ins.length, boxH);
  const outY = portSpread(outs.length, boxH);
  const ports: PortDef[] = [
    ...ins.map((id, i) => P(id, kind, "in", 0, inY[i]!, "left")),
    ...outs.map((id, i) => P(id, kind, "out", SYMBOL_W, outY[i]!, "right")),
  ];
  if (isPower) {
    const cy = Math.round(boxH / 2);
    return {
      key: symbolKey,
      boxH,
      bodyBox: { x0: 10, y0: 8, x1: 62, y1: boxH - 8 },
      ports,
      body:
        `<rect x="10" y="8" width="52" height="${boxH - 16}"/>` +
        `<polygon class="fill" points="39,${cy - 12} 32,${cy + 3} 37,${cy + 3} 34,${cy + 12} 45,${cy - 3} 39,${cy - 3}"/>`,
    };
  }
  const spineYs =
    symbolKey === "mixer"
      ? ins.length > 0
        ? [inY[0]!, inY[inY.length - 1]!]
        : [boxH / 2, boxH / 2]
      : outs.length > 0
        ? [outY[0]!, outY[outY.length - 1]!]
        : [boxH / 2, boxH / 2];
  return {
    key: symbolKey,
    boxH,
    bodyBox: { x0: 32, y0: 0, x1: 40, y1: boxH },
    ports,
    body:
      `<line x1="36" y1="${Math.round(spineYs[0]!)}" x2="36" y2="${Math.round(spineYs[1]!)}"/>` +
      `<circle class="fill" cx="36" cy="${Math.round(boxH / 2)}" r="4"/>`,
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
