/**
 * Hôte React du renderer de circuit partagé : injecte le SVG produit
 * par circuitToSvg (même code que l'export fichier), ajoute panoramique
 * (glisser) et zoom (molette), et délègue les clics — symboles via
 * data-component-id, arêtes/tronçons via data-edge-id/data-stub-id.
 * Aucun nom ni valeur n'est dessiné : <title> natifs au survol.
 */

import { useEffect, useMemo, useRef, useState } from "react";

import type { CircuitInput } from "./adapters";
import { layoutCircuit } from "./circuitCore";
import { circuitToSvg } from "./circuitSvg";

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
}

interface View {
  scale: number;
  x: number;
  y: number;
}

export function CircuitCanvas({
  input,
  selectedNodeId = null,
  selectedEdgeId = null,
  onSelect,
  className,
  ariaLabel = "Circuit diagram",
}: CircuitCanvasProps): React.JSX.Element {
  const geometry = useMemo(() => layoutCircuit(input), [input]);
  const svg = useMemo(
    () => circuitToSvg(geometry, { selectedNodeId, selectedEdgeId }),
    [geometry, selectedNodeId, selectedEdgeId],
  );
  const hostRef = useRef<HTMLDivElement | null>(null);
  const dragRef = useRef<{ px: number; py: number; moved: boolean } | null>(null);
  const [view, setView] = useState<View>({ scale: 1, x: 0, y: 0 });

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

  return (
    <div
      ref={hostRef}
      className={["circuit-host", className ?? ""].filter((n) => n !== "").join(" ")}
      role="application"
      aria-label={ariaLabel}
      onPointerDown={(event) => {
        dragRef.current = { px: event.clientX, py: event.clientY, moved: false };
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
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
      onPointerUp={() => {
        dragRef.current = null;
      }}
      onClick={(event) => {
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
        dangerouslySetInnerHTML={{ __html: svg }}
      />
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
          aria-label="Zoom in"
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
