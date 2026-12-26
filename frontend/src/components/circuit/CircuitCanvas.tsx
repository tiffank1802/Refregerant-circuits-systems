/**
 * Hôte React du renderer de circuit partagé : injecte le SVG produit
 * par circuitToSvg (même code que l'export fichier), ajoute panoramique
 * (glisser) et zoom (molette), et délègue les clics — symboles via
 * data-component-id, arêtes/tronçons via data-edge-id/data-stub-id.
 * Aucun nom ni valeur n'est dessiné : <title> natifs au survol.
 *
 * Mode édition (optionnel) : glisser-déposer de composants (snap
 * grille, engagé au relâchement), connexion par glissement port à
 * port (aperçu pendant le geste, routage au dépôt), dépôt de palette.
 * Le canevas parle en ports de symbole ; ``portNameOf`` traduit vers
 * les noms de ports du modèle (TESPy). Aucune géométrie d'édition
 * n'est stockée ici : tout repart dans le JSON du modèle.
 */

import { useEffect, useMemo, useRef, useState } from "react";

import type { EditorCell, EditorPortRef } from "../../state/editorActions";
import type { CircuitInput } from "./adapters";
import { PITCH_X, PITCH_Y, cellAtPoint, cellOrigin, layoutCircuit, type Pt } from "./circuitCore";
import { circuitToSvg } from "./circuitSvg";
import { SYMBOL_H, SYMBOL_W, type FlowKind } from "./symbols";

export type CircuitSelection =
  | { kind: "node"; id: string }
  | { kind: "edge"; id: string };

export interface CircuitCanvasProps {
  input: CircuitInput;
  selectedNodeId?: string | null;
  selectedEdgeId?: string | null;
  onSelect(selection: CircuitSelection | null): void;
  className?: string;
  ariaLabel?: string;
  /** Active les gestes d'édition (déplacer, connecter, déposer). */
  editMode?: boolean;
  /** Traduit un port de symbole vers le nom de port du modèle (null = non connectable). */
  portNameOf?: (
    componentId: string,
    symbolPortId: string,
    kind: FlowKind,
    dir: "in" | "out",
  ) => string | null;
  /** Ports du modèle (« composant.port ») à surligner comme cibles compatibles. */
  highlightPorts?: ReadonlySet<string>;
  onPortDown?: (ref: EditorPortRef) => void;
  onPortUp?: (ref: EditorPortRef | null) => void;
  onMoveComponent?: (componentId: string, cell: EditorCell) => void;
  onDropComponent?: (tespyType: string, cell: EditorCell) => void;
}

interface View {
  scale: number;
  x: number;
  y: number;
}

interface PortHit {
  componentId: string;
  symbolPortId: string;
  kind: FlowKind;
  dir: "in" | "out";
  x: number;
  y: number;
}

interface PortDrag {
  from: Pt;
  at: Pt;
}

interface MoveDrag {
  id: string;
  startX: number;
  startY: number;
  cell: EditorCell | null;
}

export function CircuitCanvas({
  input,
  selectedNodeId = null,
  selectedEdgeId = null,
  onSelect,
  className,
  ariaLabel = "Circuit diagram",
  editMode = false,
  portNameOf,
  highlightPorts,
  onPortDown,
  onPortUp,
  onMoveComponent,
  onDropComponent,
}: CircuitCanvasProps): React.JSX.Element {
  const geometry = useMemo(() => layoutCircuit(input), [input]);
  const svg = useMemo(
    () => circuitToSvg(geometry, { selectedNodeId, selectedEdgeId }),
    [geometry, selectedNodeId, selectedEdgeId],
  );
  const hostRef = useRef<HTMLDivElement | null>(null);
  const dragRef = useRef<{ px: number; py: number; moved: boolean } | null>(null);
  const suppressClickRef = useRef(false);
  const [view, setView] = useState<View>({ scale: 1, x: 0, y: 0 });
  const [portDrag, setPortDrag] = useState<PortDrag | null>(null);
  const [moveDrag, setMoveDrag] = useState<MoveDrag | null>(null);
  const callbacksRef = useRef({ onPortUp });
  callbacksRef.current = { onPortUp };

  const fit = (): void => {
    const host = hostRef.current;
    if (host === null) return;
    const rect = host.getBoundingClientRect();
    const scale = Math.min(rect.width / geometry.width, rect.height / geometry.height, 1.5);
    setView({
      scale,
      x: (rect.width - geometry.width * scale) / 2,
      y: (rect.height - geometry.height * scale) / 2,
    });
  };

  useEffect(() => {
    fit();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [geometry]);

  // Molette non-passive : zoom centré pointeur.
  useEffect(() => {
    const host = hostRef.current;
    if (host === null) return;
    const onWheel = (event: WheelEvent): void => {
      event.preventDefault();
      const rect = host.getBoundingClientRect();
      const px = event.clientX - rect.left;
      const py = event.clientY - rect.top;
      setView((previous) => {
        const factor = event.deltaY < 0 ? 1.12 : 1 / 1.12;
        const scale = Math.min(3, Math.max(0.2, previous.scale * factor));
        const ratio = scale / previous.scale;
        return {
          scale,
          x: px - (px - previous.x) * ratio,
          y: py - (py - previous.y) * ratio,
        };
      });
    };
    host.addEventListener("wheel", onWheel, { passive: false });
    return () => host.removeEventListener("wheel", onWheel);
  }, []);

  // Échap pendant un glissement de connexion : annulation explicite.
  useEffect(() => {
    if (portDrag === null) return;
    const onKey = (event: KeyboardEvent): void => {
      if (event.key !== "Escape") return;
      setPortDrag(null);
      suppressClickRef.current = true;
      callbacksRef.current.onPortUp?.(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [portDrag !== null]);

  const svgPoint = (clientX: number, clientY: number): Pt => {
    const host = hostRef.current;
    const rect = host?.getBoundingClientRect() ?? { left: 0, top: 0 };
    return {
      x: (clientX - rect.left - view.x) / view.scale,
      y: (clientY - rect.top - view.y) / view.scale,
    };
  };

  const portHit = (point: Pt): PortHit | null => {
    let best: PortHit | null = null;
    let bestDist = 12;
    for (const symbol of geometry.symbols) {
      for (const port of symbol.def.ports) {
        const x = symbol.x + port.x;
        const y = symbol.y + port.y;
        const dist = Math.hypot(point.x - x, point.y - y);
        if (dist < bestDist) {
          bestDist = dist;
          best = { componentId: symbol.id, symbolPortId: port.id, kind: port.kind, dir: port.dir, x, y };
        }
      }
    }
    return best;
  };

  const modelRefFor = (hit: PortHit): EditorPortRef | null => {
    const name = portNameOf?.(hit.componentId, hit.symbolPortId, hit.kind, hit.dir) ?? null;
    return name === null ? null : { component: hit.componentId, port: name };
  };

  const highlightPoints = useMemo(() => {
    const points: Pt[] = [];
    if (!editMode || highlightPorts === undefined || portNameOf === undefined) return points;
    for (const symbol of geometry.symbols) {
      for (const port of symbol.def.ports) {
        const name = portNameOf(symbol.id, port.id, port.kind, port.dir);
        if (name !== null && highlightPorts.has(`${symbol.id}.${name}`)) {
          points.push({ x: symbol.x + port.x, y: symbol.y + port.y });
        }
      }
    }
    return points;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editMode, geometry, highlightPorts, portNameOf]);

  const pick = (target: EventTarget | null): void => {
    if (!(target instanceof Element)) return;
    const node = target.closest("[data-component-id]");
    if (node !== null) {
      const id = node.getAttribute("data-component-id");
      onSelect(id === null ? null : { kind: "node", id });
      return;
    }
    const edge = target.closest("[data-edge-id]") ?? target.closest("[data-stub-id]");
    if (edge !== null) {
      const id = edge.getAttribute("data-edge-id") ?? edge.getAttribute("data-stub-id");
      onSelect(id === null ? null : { kind: "edge", id });
      return;
    }
    onSelect(null);
  };

  const ghostSymbol =
    moveDrag !== null ? geometry.symbols.find((s) => s.id === moveDrag.id) : undefined;
  const ghostBoxW = ghostSymbol?.def.boxW ?? SYMBOL_W;
  const ghostBoxH = ghostSymbol?.def.boxH ?? SYMBOL_H;
  const ghostOrigin =
    moveDrag?.cell != null ? cellOrigin(moveDrag.cell, ghostBoxW, ghostBoxH) : null;
  const dragging = portDrag !== null || moveDrag !== null;
  const showOverlay =
    dragging || ghostOrigin !== null || highlightPoints.length > 0;

  return (
    <div
      ref={hostRef}
      className={["circuit-host", className ?? ""].filter((n) => n !== "").join(" ")}
      role="application"
      aria-label={ariaLabel}
      onDragOver={
        onDropComponent !== undefined
          ? (event) => {
              event.preventDefault();
              event.dataTransfer.dropEffect = "copy";
            }
          : undefined
      }
      onDrop={
        onDropComponent !== undefined
          ? (event) => {
              const name = event.dataTransfer.getData("text/plain");
              if (name === "") return;
              event.preventDefault();
              onDropComponent(name, cellAtPoint(svgPoint(event.clientX, event.clientY)));
            }
          : undefined
      }
      onPointerDown={(event) => {
        suppressClickRef.current = false;
        if (editMode && event.button === 0 && onPortDown !== undefined) {
          const point = svgPoint(event.clientX, event.clientY);
          const hit = portHit(point);
          if (hit !== null) {
            const ref = modelRefFor(hit);
            setPortDrag({ from: { x: hit.x, y: hit.y }, at: point });
            event.currentTarget.setPointerCapture(event.pointerId);
            if (ref !== null) onPortDown(ref);
            return;
          }
        }
        if (editMode && event.button === 0 && onMoveComponent !== undefined) {
          const target = event.target;
          const node =
            target instanceof Element ? target.closest("[data-component-id]") : null;
          const id = node?.getAttribute("data-component-id") ?? null;
          if (id !== null) {
            setMoveDrag({ id, startX: event.clientX, startY: event.clientY, cell: null });
            event.currentTarget.setPointerCapture(event.pointerId);
            return;
          }
        }
        dragRef.current = { px: event.clientX, py: event.clientY, moved: false };
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        if (portDrag !== null) {
          setPortDrag({ from: portDrag.from, at: svgPoint(event.clientX, event.clientY) });
          return;
        }
        if (moveDrag !== null) {
          const dx = event.clientX - moveDrag.startX;
          const dy = event.clientY - moveDrag.startY;
          if (moveDrag.cell === null && Math.abs(dx) + Math.abs(dy) <= 4) return;
          setMoveDrag({
            ...moveDrag,
            cell: cellAtPoint(svgPoint(event.clientX, event.clientY)),
          });
          return;
        }
        const drag = dragRef.current;
        if (drag === null) return;
        const dx = event.clientX - drag.px;
        const dy = event.clientY - drag.py;
        if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
        if (drag.moved) {
          drag.px = event.clientX;
          drag.py = event.clientY;
          setView((previous) => ({ ...previous, x: previous.x + dx, y: previous.y + dy }));
        }
      }}
      onPointerUp={(event) => {
        if (portDrag !== null) {
          const hit = portHit(svgPoint(event.clientX, event.clientY));
          setPortDrag(null);
          suppressClickRef.current = true;
          dragRef.current = null;
          onPortUp?.(hit === null ? null : modelRefFor(hit));
          return;
        }
        if (moveDrag !== null) {
          if (moveDrag.cell !== null) {
            suppressClickRef.current = true;
            onMoveComponent?.(moveDrag.id, moveDrag.cell);
          }
          setMoveDrag(null);
          dragRef.current = null;
          return;
        }
        dragRef.current = null;
      }}
      onClick={(event) => {
        if (suppressClickRef.current) {
          suppressClickRef.current = false;
          return;
        }
        if (dragRef.current?.moved === true) return;
        pick(event.target);
      }}
      onKeyDown={(event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        const node =
          event.target instanceof Element ? event.target.closest("[data-component-id]") : null;
        const id = node?.getAttribute("data-component-id") ?? null;
        if (node !== null && id !== null) {
          event.preventDefault();
          onSelect({ kind: "node", id });
        }
      }}
      onDoubleClick={fit}
    >
      <div
        className="circuit-transform"
        style={{
          width: geometry.width,
          height: geometry.height,
          transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale})`,
        }}
      >
        <div dangerouslySetInnerHTML={{ __html: svg }} />
        {showOverlay ? (
          <svg
            className="circuit-overlay"
            viewBox={`0 0 ${geometry.width} ${geometry.height}`}
            width={geometry.width}
            height={geometry.height}
            aria-hidden="true"
          >
            {dragging ? (
              <>
                <defs>
                  <pattern
                    id="circuit-drag-grid"
                    width={PITCH_X}
                    height={PITCH_Y}
                    patternUnits="userSpaceOnUse"
                  >
                    <path
                      d={`M${PITCH_X} 0H0V${PITCH_Y}`}
                      fill="none"
                      stroke="rgba(130,145,165,0.16)"
                      strokeWidth="1"
                    />
                  </pattern>
                </defs>
                <rect
                  x={0}
                  y={0}
                  width={geometry.width}
                  height={geometry.height}
                  fill="url(#circuit-drag-grid)"
                />
              </>
            ) : null}
            {highlightPoints.map((point, index) => (
              <circle
                key={index}
                className="port-highlight"
                cx={point.x}
                cy={point.y}
                r={8}
              />
            ))}
            {portDrag !== null ? (
              <line
                className="link-preview"
                x1={portDrag.from.x}
                y1={portDrag.from.y}
                x2={portDrag.at.x}
                y2={portDrag.at.y}
              />
            ) : null}
            {ghostOrigin !== null ? (
              <rect
                className="component-ghost"
                x={ghostOrigin.x}
                y={ghostOrigin.y}
                width={ghostBoxW}
                height={ghostBoxH}
              />
            ) : null}
          </svg>
        ) : null}
      </div>
      <div className="circuit-toolbar">
        <button
          type="button"
          className="of-btn-secondary"
          aria-label="Zoom out"
          onClick={() => setView((v) => ({ ...v, scale: Math.max(0.2, v.scale / 1.25) }))}
        >
          −
        </button>
        <button
          type="button"
          className="of-btn-secondary"
          onClick={() => setView((v) => ({ ...v, scale: Math.min(3, v.scale * 1.25) }))}
        >
          +
        </button>
        <button type="button" className="of-btn-secondary" onClick={fit}>
          Fit
        </button>
      </div>
    </div>
  );
}
