/**
 * Glyphes de composants sur canvas noir OpenFLUME (#000000) :
 * silhouette géométrique nette teintée par la grandeur active (Viridis /
 * Cool-Warm / Magma), halo de sélection #59b1ed, ports physiques (fluide /
 * chaleur / travail) et relevé vivant sous le nom (masqué si status !== "ok").
 */

import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";

import { TOKENS } from "../../state/tokens";
import type { PortKind, PortMap, PortSide } from "./CanvasLayout";

export interface OpenFlumeNodeData extends Record<string, unknown> {
  label: string;
  nodeType: string;
  stage: number | null;
  fillColor: string;
  readout: string;
  selected: boolean;
  showLabels: boolean;
  ports: PortMap;
  /** Couleurs de grandeur par port (``in-top``…) quand une grandeur est tracée. */
  portColors?: Partial<Record<string, string>> | undefined;
  /** État structurel du Studio (``under``/``well``/``over``) : anneau coloré. */
  constraintTone?: string | undefined;
}

export type OpenFlumeNode = Node<OpenFlumeNodeData, "openflume">;

const HIDDEN_HANDLE: React.CSSProperties = {
  width: 6,
  height: 6,
  opacity: 0,
  border: "none",
  background: "transparent",
};

function portStyle(
  kind: PortKind | undefined,
  direction: "in" | "out",
  side: PortSide,
  colorOverride?: string | undefined,
): React.CSSProperties {
  if (kind === undefined) return HIDDEN_HANDLE;
  const kindColor =
    kind === "refrigerant"
      ? TOKENS.diagramFluid
      : kind === "heat"
        ? TOKENS.diagramSolid
        : TOKENS.diagramBranch;
  const color = colorOverride ?? kindColor;
  const isCircle = kind === "refrigerant";
  const offset: React.CSSProperties =
    side === "left" || side === "right"
      ? { top: 26 }
      : side === "bottom"
        ? { bottom: 42 }
        : { top: 4 };
  return {
    width: 8,
    height: 8,
    borderRadius: isCircle ? "999px" : "2px",
    background: direction === "in" ? color : "#000000",
    border: `2px solid ${color}`,
    ...offset,
  };
}

function GlyphSvg({
  nodeType,
  fill,
  selected,
}: {
  nodeType: string;
  fill: string;
  selected: boolean;
}): React.JSX.Element {
  const w = 82;
  const h = 68;
  const halo = selected ? TOKENS.accent40 : "transparent";
  const stroke = "#e5e5ea";

  const renderShape = (): React.JSX.Element => {
    switch (nodeType) {
      case "ejector":
        return (
          <g>
            <path
              d="M8 12 L24 19 L32 19 L48 12 L48 34 L32 27 L24 27 L8 34 Z"
              fill={fill}
              fillOpacity={0.88}
              stroke={stroke}
              strokeWidth={1.3}
              strokeLinejoin="round"
            />
            <polygon
              points="8,19 22,22 22,24 8,27"
              fill="#ffffff"
              fillOpacity={0.45}
            />
            <line x1="28" y1="19" x2="28" y2="9" stroke={TOKENS.diagramFluid} strokeWidth={1.6} />
          </g>
        );
      case "compressor":
        return (
          <g>
            <circle cx="28" cy="23" r="15" fill={fill} fillOpacity={0.88} stroke={stroke} strokeWidth={1.3} />
            <path d="M17 15 L41 19 M17 31 L41 27" stroke="#ffffff" strokeOpacity={0.85} strokeWidth={1.6} strokeLinecap="round" />
          </g>
        );
      case "pump":
        return (
          <g>
            <circle cx="28" cy="23" r="14" fill={fill} fillOpacity={0.88} stroke={stroke} strokeWidth={1.3} />
            <polygon points="23,15 39,23 23,31" fill="#ffffff" fillOpacity={0.75} />
          </g>
        );
      case "expansion_valve":
        return (
          <g>
            <polygon points="10,14 28,23 10,32" fill={fill} fillOpacity={0.9} stroke={stroke} strokeWidth={1.2} />
            <polygon points="46,14 28,23 46,32" fill={fill} fillOpacity={0.9} stroke={stroke} strokeWidth={1.2} />
            <circle cx="28" cy="13" r="3" fill={stroke} />
            <line x1="28" y1="15" x2="28" y2="22" stroke={stroke} strokeWidth={1.4} />
          </g>
        );
      case "separator":
      case "flash_tank":
        return (
          <g>
            <rect x="15" y="6" width="26" height="34" rx="10" fill={fill} fillOpacity={0.82} stroke={stroke} strokeWidth={1.3} />
            <path d="M16.5 26 Q22 23 28 26 T39.5 26 L39.5 32 A9 9 0 0 1 30 39 L26 39 A9 9 0 0 1 16.5 32 Z" fill="#33b1ff" fillOpacity={0.45} />
            <path d="M16.5 26 Q22 23 28 26 T39.5 26" fill="none" stroke="#ffffff" strokeOpacity={0.8} strokeWidth={1.2} />
          </g>
        );
      case "evaporator":
        return (
          <g>
            <rect x="9" y="8" width="38" height="30" rx="7" fill={fill} fillOpacity={0.84} stroke={stroke} strokeWidth={1.3} />
            <path d="M11 25 Q18 22 26 25 T45 25 L45 32 A5 5 0 0 1 40 37 L16 37 A5 5 0 0 1 11 32 Z" fill="#3ddbd9" fillOpacity={0.4} />
            <path d="M18 19 Q20 16 18 13 M28 19 Q30 16 28 13 M38 19 Q40 16 38 13" fill="none" stroke="#ffffff" strokeOpacity={0.8} strokeWidth={1.3} strokeLinecap="round" />
          </g>
        );
      case "condenser":
      case "intercooler":
      case "generator":
        return (
          <g>
            <rect x="9" y="8" width="38" height="30" rx="7" fill={fill} fillOpacity={0.84} stroke={stroke} strokeWidth={1.3} />
            <path d="M11 26 Q18 23 26 26 T45 26 L45 32 A5 5 0 0 1 40 37 L16 37 A5 5 0 0 1 11 32 Z" fill="#33b1ff" fillOpacity={0.35} />
            <path d="M18 14v5M28 13v6M38 14v5" fill="none" stroke="#ffffff" strokeOpacity={0.8} strokeWidth={1.3} strokeDasharray="2 1.5" strokeLinecap="round" />
          </g>
        );
      case "mixer":
        return (
          <g>
            <circle cx="28" cy="23" r="11" fill={fill} fillOpacity={0.86} stroke={stroke} strokeWidth={1.3} />
            <path d="M22 23h12M28 17v12" stroke="#ffffff" strokeOpacity={0.7} strokeWidth={1.3} strokeLinecap="round" />
          </g>
        );
      case "power_source":
        return (
          <g>
            <rect x="13" y="9" width="30" height="28" rx="5" fill={fill} fillOpacity={0.75} stroke={TOKENS.diagramBranch} strokeWidth={1.3} strokeDasharray="3 2" />
            <polygon points="30,13 21,24 27,24 25,33 35,21 29,21" fill="#ffffff" fillOpacity={0.85} />
          </g>
        );
      case "load":
      case "heat_sink":
      case "heat_source":
        return (
          <g>
            <rect x="13" y="9" width="30" height="28" rx="5" fill={fill} fillOpacity={0.7} stroke={TOKENS.diagramConductor} strokeWidth={1.3} strokeDasharray="3 2" />
            <path d="M21 30 Q24 26 21 22 T21 16 M28 30 Q31 26 28 22 T28 16 M35 30 Q38 26 35 22 T35 16" fill="none" stroke="#ffffff" strokeOpacity={0.85} strokeWidth={1.3} strokeLinecap="round" />
          </g>
        );
      default:
        return (
          <g>
            <rect x="11" y="9" width="34" height="28" rx="6" fill={fill} fillOpacity={0.85} stroke={stroke} strokeWidth={1.3} />
            <circle cx="28" cy="23" r="7" fill="#ffffff" fillOpacity={0.35} />
          </g>
        );
    }
  };

  return (
    <svg viewBox={`0 0 ${w} ${h}`} width={w} height={h} className="of-node-svg" aria-hidden="true">
      {selected ? (
        <rect x="2" y="3" width={w - 4} height={h - 6} rx="12" fill="none" stroke={halo} strokeWidth="2" />
      ) : null}
      {renderShape()}
    </svg>
  );
}

export interface StageFrameData extends Record<string, unknown> {
  stage: number;
}

export type StageFrameNode = Node<StageFrameData, "stageframe">;

/**
 * Cadre d'étage : parent ReactFlow générique créé par le canvas pour
 * chaque valeur ``stage`` non nulle du graphe backend — rectangle
 * pointillé et libellé « Stage k », jamais interactif. Aucune topologie
 * n'est codée en dur : le regroupement est entièrement dérivé du champ
 * ``stage`` servi par les builders.
 */
export function StageFrameView({ data }: NodeProps<StageFrameNode>): React.JSX.Element {
  return (
    <div className="of-stage-frame">
      <span className="of-stage-frame-label">Stage {data.stage}</span>
    </div>
  );
}

export function OpenFlumeNodeView({ data }: NodeProps<OpenFlumeNode>): React.JSX.Element {
  const { ports, portColors } = data;
  const title = data.stage === null ? data.label : `${data.label}_${data.stage}`;

  return (
    <div
      className={[
        "of-cnode",
        data.selected ? "selected" : "",
        data.constraintTone ? `of-cnode--${data.constraintTone}` : "",
      ]
        .filter((name) => name !== "")
        .join(" ")}
    >
      <Handle id="top-in" type="target" position={Position.Top} style={portStyle(ports.inPorts.top, "in", "top", portColors?.["in-top"])} />
      <Handle id="top-out" type="source" position={Position.Top} style={portStyle(ports.outPorts.top, "out", "top", portColors?.["out-top"])} />
      <Handle id="right-in" type="target" position={Position.Right} style={portStyle(ports.inPorts.right, "in", "right", portColors?.["in-right"])} />
      <Handle id="right-out" type="source" position={Position.Right} style={portStyle(ports.outPorts.right, "out", "right", portColors?.["out-right"])} />
      <Handle id="bottom-in" type="target" position={Position.Bottom} style={portStyle(ports.inPorts.bottom, "in", "bottom", portColors?.["in-bottom"])} />
      <Handle id="bottom-out" type="source" position={Position.Bottom} style={portStyle(ports.outPorts.bottom, "out", "bottom", portColors?.["out-bottom"])} />
      <Handle id="left-in" type="target" position={Position.Left} style={portStyle(ports.inPorts.left, "in", "left", portColors?.["in-left"])} />
      <Handle id="left-out" type="source" position={Position.Left} style={portStyle(ports.outPorts.left, "out", "left", portColors?.["out-left"])} />

      <GlyphSvg nodeType={data.nodeType} fill={data.fillColor} selected={data.selected} />

      {data.showLabels ? (
        <div className="of-cnode-caption">
          <span className={data.selected ? "of-cnode-name selected" : "of-cnode-name"}>{title}</span>
          <span className="of-cnode-type">{data.nodeType.replaceAll("_", " ")}</span>
          {data.readout !== "" ? <span className="of-cnode-readout">{data.readout}</span> : null}
        </div>
      ) : null}
    </div>
  );
}
