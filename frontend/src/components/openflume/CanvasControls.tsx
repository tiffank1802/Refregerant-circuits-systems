/**
 * Contrôle flottant bas-gauche du canvas OpenFLUME (niveau LAYER_02, 32 px) :
 * zoom arrière, ajuster vue, zoom avant, bascule libellés et bascule grille.
 */

import { useReactFlow } from "@xyflow/react";

import { useWorkspaceStore } from "../../state/workspaceStore";
import { Icon } from "./Icons";

export function CanvasControls(): React.JSX.Element {
  const { zoomIn, zoomOut, fitView } = useReactFlow();
  const showCanvasLabels = useWorkspaceStore((s) => s.showCanvasLabels);
  const setShowCanvasLabels = useWorkspaceStore((s) => s.setShowCanvasLabels);
  const showGrid = useWorkspaceStore((s) => s.showGrid);
  const setShowGrid = useWorkspaceStore((s) => s.setShowGrid);

  return (
    <div className="of-floating-controls" role="toolbar" aria-label="Canvas controls">
      <button type="button" className="of-icon-btn-xs" onClick={() => void zoomOut()} title="Zoom out">
        <Icon name="zoomOut" size={14} />
      </button>
      <button
        type="button"
        className="of-icon-btn-xs"
        onClick={() => void fitView({ padding: 0.22, duration: 180 })}
        title="Fit view"
      >
        <Icon name="fit" size={14} />
      </button>
      <button type="button" className="of-icon-btn-xs" onClick={() => void zoomIn()} title="Zoom in">
        <Icon name="zoomIn" size={14} />
      </button>
      <span className="of-float-sep" />
      <button
        type="button"
        className={showCanvasLabels ? "of-icon-btn-xs active" : "of-icon-btn-xs"}
        onClick={() => setShowCanvasLabels(!showCanvasLabels)}
        title="Toggle labels and readouts"
      >
        <Icon name="label" size={14} />
      </button>
      <button
        type="button"
        className={showGrid ? "of-icon-btn-xs active" : "of-icon-btn-xs"}
        onClick={() => setShowGrid(!showGrid)}
        title="Toggle grid"
      >
        <Icon name="grid" size={14} />
      </button>
    </div>
  );
}
