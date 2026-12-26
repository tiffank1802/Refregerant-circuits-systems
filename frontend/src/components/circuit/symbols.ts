/**
 * Bibliothèque de symboles schématique partagée par les deux canvas
 * (Studio et OpenFLUME). Un nœud EST son symbole : boîte locale propre
 * à chaque symbole (200×72 pour l'échangeur…), traits 4 px, ports nommés
 * sémantiquement définis en coordonnées du symbole, sur le trait même.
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
  /**
   * Contour d'encre convexe (mutation du corps) quand il diffère
   * sensiblement de la boîte englobante : les tests d'intérieur du
   * routeur visent ce polygone plutôt que la boîte (trapézoïde du
   * compresseur, dont le port de puissance repose sur un bord
   * oblique à l'intérieur de la boîte).
   */
  bodyPolygon?: { x: number; y: number }[];
  ports: PortDef[];
  body: string;
  /**
   * Hauteur de boîte si elle dépasse SYMBOL_H (symboles à nombre de
   * ports variable : Merge/Splitter/PowerBus grandissent avec leurs
   * ports déclarés). Absent = SYMBOL_H.
   */
  boxH?: number;
  /** Largeur de boîte propre (échangeur 200, vanne 56…). Absent = SYMBOL_W. */
  boxW?: number;
}

/** Boîte nominale d'un symbole dans sa cellule (les définitions portent leur propre boxW/boxH). */
export const SYMBOL_W = 144;
export const SYMBOL_H = 112;

const P = (
  id: string,
  kind: FlowKind,
  dir: "in" | "out",
  x: number,
  y: number,
  axis: PortAxis,
): PortDef => ({ id, kind, dir, x, y, axis });

const RI: FlowKind = "refrigerant";

/**
 * Symboles du renderer : échangeur 200×72 au zigzag épais,
 * compresseur trapézoïde standard (entrée petite base à gauche,
 * sortie grande base à droite), pompe circulaire à triangle plein,
 * vanne en papillon 56×80 ; jonctions merge/splitter en étoile
 * depuis un nœud central. Chaque port repose exactement sur l'encre
 * du corps — aucun point flottant.
 */
const HX_BODY =
  `<rect x="8" y="6" width="184" height="60"/>` +
  `<polyline stroke-width="7" points="24,52 43,20 62,52 81,20 100,52 119,20 138,52 157,20 176,52"/>`;
const COMPRESSOR_BODY = `<polygon points="16,26 84,8 84,88 16,70"/>`;
const PUMP_BODY =
  `<circle cx="48" cy="48" r="48"/>` +
  `<polygon class="fill" points="32,26 32,70 68,48"/>`;
const VALVE_BODY =
  `<polygon points="4,6 4,74 28,40"/><polygon points="52,6 52,74 28,40"/>` +
  `<circle class="fill" cx="28" cy="40" r="4"/>`;
const EJECTOR_BODY =
  `<path d="M0,30 L62,44 L78,44 L144,30"/><path d="M0,66 L62,52 L78,52 L144,66"/>` +
  `<line x1="0" y1="30" x2="0" y2="66"/><line x1="144" y1="30" x2="144" y2="66"/>` +
  `<path d="M40,16 L58,16 L49,38 Z"/>`;
const SEPARATOR_BODY =
  `<path d="M14,78 V36 A28,20 0 0 1 70,36 V78 Z"/>` +
  `<path d="M17,62 q8,-6 16,0 t16,0 t16,0"/>`;
const JUNCTION_BODY =
  `<line x1="72" y1="56" x2="0" y2="56"/><line x1="72" y1="56" x2="72" y2="112"/>` +
  `<line x1="72" y1="56" x2="144" y2="56"/>` +
  `<circle class="fill" cx="72" cy="56" r="9"/>`;
const POWERBUS_BODY =
  `<rect x="0" y="20" width="144" height="72"/>` +
  `<polygon class="fill" points="78,40 64,62 71,62 66,80 88,54 80,54"/>`;
const FALLBACK_BODY =
  `<rect x="8" y="20" width="128" height="56"/><circle cx="72" cy="48" r="11"/>`;

export const SYMBOLS: Record<string, SymbolDef> = {
  compressor: {
    key: "compressor",
    boxW: 96,
    boxH: 96,
    bodyBox: { x0: 16, y0: 8, x1: 84, y1: 88 },
    bodyPolygon: [
      { x: 16, y: 26 },
      { x: 84, y: 8 },
      { x: 84, y: 88 },
      { x: 16, y: 70 },
    ],
    ports: [
      P("suction", RI, "in", 16, 48, "left"),
      P("discharge", RI, "out", 84, 48, "right"),
      P("power", "work", "in", 50, 17, "top"),
    ],
    body: COMPRESSOR_BODY,
  },
  pump: {
    key: "pump",
    boxW: 96,
    boxH: 96,
    bodyBox: { x0: 0, y0: 0, x1: 96, y1: 96 },
    ports: [
      P("suction", RI, "in", 0, 48, "left"),
      P("discharge", RI, "out", 96, 48, "right"),
      P("power", "work", "in", 48, 0, "top"),
    ],
    body: PUMP_BODY,
  },
  expansion_valve: {
    key: "expansion_valve",
    boxW: 56,
    boxH: 80,
    bodyBox: { x0: 4, y0: 6, x1: 52, y1: 74 },
    ports: [P("in", RI, "in", 4, 40, "left"), P("out", RI, "out", 52, 40, "right")],
    body: VALVE_BODY,
  },
  heat_exchanger: {
    key: "heat_exchanger",
    boxW: 200,
    boxH: 72,
    bodyBox: { x0: 8, y0: 6, x1: 192, y1: 66 },
    ports: [
      P("refrigerant_in", RI, "in", 8, 48, "left"),
      P("refrigerant_out", RI, "out", 192, 48, "right"),
      P("secondary_in", "heat", "in", 192, 22, "right"),
      P("secondary_out", "heat", "out", 8, 22, "left"),
    ],
    body: HX_BODY,
  },
  ejector: {
    key: "ejector",
    boxW: 144,
    boxH: 96,
    bodyBox: { x0: 0, y0: 16, x1: 144, y1: 66 },
    ports: [
      P("motive", RI, "in", 49, 16, "top"),
      P("suction", RI, "in", 0, 48, "left"),
      P("outlet", RI, "out", 144, 48, "right"),
    ],
    body: EJECTOR_BODY,
  },
  separator: {
    key: "separator",
    boxW: 84,
    boxH: 96,
    bodyBox: { x0: 14, y0: 16, x1: 70, y1: 78 },
    ports: [
      P("inlet", RI, "in", 14, 48, "left"),
      P("inlet_2", RI, "in", 14, 68, "left"),
      P("vapour_out", RI, "out", 42, 16, "top"),
      P("liquid_out", RI, "out", 42, 78, "bottom"),
    ],
    body: SEPARATOR_BODY,
  },
  mixer: {
    key: "mixer",
    boxW: 144,
    boxH: 112,
    bodyBox: { x0: 0, y0: 0, x1: 144, y1: 112 },
    ports: [
      P("in_1", RI, "in", 0, 56, "left"),
      P("in_2", RI, "in", 72, 112, "bottom"),
      P("out", RI, "out", 144, 56, "right"),
    ],
    body: JUNCTION_BODY,
  },
  splitter: {
    key: "splitter",
    boxW: 144,
    boxH: 112,
    bodyBox: { x0: 0, y0: 0, x1: 144, y1: 112 },
    ports: [
      P("in", RI, "in", 0, 56, "left"),
      P("out_1", RI, "out", 72, 112, "bottom"),
      P("out_2", RI, "out", 144, 56, "right"),
    ],
    body: JUNCTION_BODY,
  },
  powerbus: {
    key: "powerbus",
    boxW: 144,
    boxH: 112,
    bodyBox: { x0: 0, y0: 20, x1: 144, y1: 92 },
    ports: [
      P("in_1", "work", "in", 0, 56, "left"),
      P("out_1", "work", "out", 144, 56, "right"),
    ],
    body: POWERBUS_BODY,
  },
  fallback: {
    key: "fallback",
    boxW: 144,
    boxH: 96,
    bodyBox: { x0: 8, y0: 20, x1: 136, y1: 76 },
    ports: [
      P("in", RI, "in", 8, 48, "left"),
      P("out", RI, "out", 136, 48, "right"),
      P("power", "work", "out", 72, 20, "top"),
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

/** Métriques d'un symbole variable. */
export interface VariableMetrics {
  width: number;
  baseH: number;
  spacing: number;
  maxH: number;
}

export const VARIABLE_METRICS: VariableMetrics = {
  width: SYMBOL_W,
  baseH: SYMBOL_H,
  spacing: 48,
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
 * grandit avec le plus grand groupe de ports (plafond 300, au-delà
 * l'espacement se resserre). Retourne null si la clé n'est pas variable
 * ou si les comptes égalent le dessin statique (rendu inchangé).
 */
export function variableSymbolDef(
  symbolKey: string,
  declared: DeclaredPorts,
): SymbolDef | null {
  const metrics = VARIABLE_METRICS;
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
    return {
      key: symbolKey,
      boxH,
      boxW: metrics.width,
      bodyBox: { x0: 0, y0: 8, x1: metrics.width, y1: boxH - 8 },
      ports,
      body:
        `<rect x="0" y="8" width="${metrics.width}" height="${boxH - 16}"/>` +
        `<polygon class="fill" points="${metrics.width / 2 + 3},${cy - 12} ${metrics.width / 2 - 4},${cy + 3} ${metrics.width / 2 + 1},${cy + 3} ${metrics.width / 2 - 2},${cy + 12} ${metrics.width / 2 + 9},${cy - 3} ${metrics.width / 2 + 3},${cy - 3}"/>`,
    };
  }
  // Vraies jonctions : un rayon d'encre du nœud central vers chaque port.
  const cx = metrics.width / 2;
  const cy = Math.round(boxH / 2);
  const spokes = ports
    .map(
      (port) =>
        `<line x1="${cx}" y1="${cy}" x2="${num2(port.x)}" y2="${num2(port.y)}"/>`,
    )
    .join("");
  return {
    key: symbolKey,
    boxH,
    boxW: metrics.width,
    bodyBox: { x0: 0, y0: 0, x1: metrics.width, y1: boxH },
    ports,
    body: spokes + `<circle class="fill" cx="${cx}" cy="${cy}" r="9"/>`,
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

function num2(value: number): string {
  return String(Math.round(value * 10) / 10);
}

/** Rotation (horaire écran, degrés) d'un point autour d'un centre. */
export function rotatePoint(
  x: number,
  y: number,
  cx: number,
  cy: number,
  degCW: number,
): readonly [number, number] {
  const dx = x - cx;
  const dy = y - cy;
  switch (((Math.round(degCW) % 360) + 360) % 360) {
    case 90:
      return [cx - dy, cy + dx];
    case 180:
      return [cx - dx, cy - dy];
    case 270:
      return [cx + dy, cy - dx];
    default:
      return [x, y];
  }
}

/** Axe de port après rotation horaire. */
export function rotateAxis(axis: PortAxis, degCW: number): PortAxis {
  const vectors: Record<PortAxis, readonly [number, number]> = {
    left: [-1, 0],
    right: [1, 0],
    top: [0, -1],
    bottom: [0, 1],
  };
  const [vx, vy] = vectors[axis];
  const [rx, ry] = rotatePoint(vx, vy, 0, 0, degCW);
  if (rx === -1) return "left";
  if (rx === 1) return "right";
  return ry === -1 ? "top" : "bottom";
}

/**
 * Définition tournée (rotation horaire écran, degrés multiples de 90) :
 * ports, boîte d'encre et dimensions tournent ensemble ; le corps
 * canonique est enveloppé dans un groupe transformé, si bien que les
 * coordonnées locales aval (ports, boîte) sont celles de la boîte
 * tournée et le rendu inchangé partout ailleurs.
 */
export function rotateSymbolDef(def: SymbolDef, degCW: number): SymbolDef {
  const deg = ((Math.round(degCW) % 360) + 360) % 360;
  if (deg === 0) return def;
  const oldW = def.boxW ?? SYMBOL_W;
  const oldH = def.boxH ?? SYMBOL_H;
  const swapped = deg === 90 || deg === 270;
  const newW = swapped ? oldH : oldW;
  const newH = swapped ? oldW : oldH;
  const cx = oldW / 2;
  const cy = oldH / 2;
  const dx = (newW - oldW) / 2;
  const dy = (newH - oldH) / 2;
  const map = (x: number, y: number): readonly [number, number] => {
    const [rx, ry] = rotatePoint(x, y, cx, cy, deg);
    return [rx + dx, ry + dy];
  };
  const ports = def.ports.map((port) => {
    const [x, y] = map(port.x, port.y);
    return { ...port, x, y, axis: rotateAxis(port.axis, deg) };
  });
  const corners = [
    map(def.bodyBox.x0, def.bodyBox.y0),
    map(def.bodyBox.x1, def.bodyBox.y0),
    map(def.bodyBox.x1, def.bodyBox.y1),
    map(def.bodyBox.x0, def.bodyBox.y1),
  ];
  const bodyBox = {
    x0: Math.min(...corners.map((c) => c[0])),
    y0: Math.min(...corners.map((c) => c[1])),
    x1: Math.max(...corners.map((c) => c[0])),
    y1: Math.max(...corners.map((c) => c[1])),
  };
  const transform =
    (dx !== 0 || dy !== 0 ? `translate(${num2(dx)} ${num2(dy)}) ` : "") +
    `rotate(${deg} ${num2(cx)} ${num2(cy)})`;
  return {
    key: def.key,
    boxW: newW,
    boxH: newH,
    bodyBox,
    ...(def.bodyPolygon !== undefined
      ? {
          bodyPolygon: def.bodyPolygon.map((point) => {
            const [x, y] = map(point.x, point.y);
            return { x, y };
          }),
        }
      : {}),
    ports,
    body: `<g transform="${transform}">${def.body}</g>`,
  };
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
