/**
 * Barre d'outils supérieure OpenFLUME (hauteur 32 px, niveau LAYER_01) :
 * marque OpenFLUME, nom du modèle actif, actions rapides fantômes et bouton
 * primaire « ▶ Run » aligné à droite.
 */

import { useRef } from "react";

import type { TopologySpec } from "../../api/client";
import { useAppStore } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { Icon } from "./Icons";

export interface ToolbarProps {
  spec: TopologySpec | null;
  onSaveConfig(): void;
  onLoadConfig(file: File): void;
}

export function Toolbar({ spec, onSaveConfig, onLoadConfig }: ToolbarProps): React.JSX.Element {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const phase = useAppStore((s) => s.phase);
  const simulateNow = useAppStore((s) => s.simulateNow);
  const resetParams = useAppStore((s) => s.resetParams);
  const selectTopology = useAppStore((s) => s.selectTopology);

  const leftDockOpen = useWorkspaceStore((s) => s.leftDockOpen);
  const setLeftDockOpen = useWorkspaceStore((s) => s.setLeftDockOpen);
  const inspectorOpen = useWorkspaceStore((s) => s.inspectorOpen);
  const setInspectorOpen = useWorkspaceStore((s) => s.setInspectorOpen);
  const setCommandPaletteOpen = useWorkspaceStore((s) => s.setCommandPaletteOpen);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);

  const modelName = spec?.id ?? "r718-cycle";

  const handleReset = (): void => {
    if (spec !== null) {
      resetParams();
      void simulateNow();
    }
  };

  const handleReloadTopology = (): void => {
    if (spec !== null) {
      selectTopology(spec.id);
      void simulateNow();
    }
  };

  return (
    <header className="of-toolbar" role="banner">
      <div className="of-toolbar-left">
        <span className="of-brand" title="OpenFLUME · R718 Refrigeration Cycles">
          OpenFLUME
        </span>
        <span className="of-model-pill" title={spec?.description ?? modelName}>
          {modelName}
        </span>

        <div className="of-toolbar-group" role="toolbar" aria-label="Model actions">
          <button
            type="button"
            className={leftDockOpen ? "of-icon-btn active" : "of-icon-btn"}
            onClick={() => setLeftDockOpen(!leftDockOpen)}
            title={leftDockOpen ? "Hide Outline dock" : "Show Outline dock"}
            aria-label="Toggle Outline dock"
          >
            <Icon name="sidebar" />
          </button>
          <button
            type="button"
            className="of-icon-btn"
            onClick={onSaveConfig}
            disabled={spec === null}
            title="Save model configuration (.json)"
            aria-label="Save configuration"
          >
            <Icon name="save" />
          </button>
          <button
            type="button"
            className="of-icon-btn"
            onClick={() => fileInputRef.current?.click()}
            title="Load model configuration (.json)"
            aria-label="Load configuration"
          >
            <Icon name="load" />
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept="application/json"
            className="sr-only"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file !== undefined) onLoadConfig(file);
              event.target.value = "";
            }}
          />
          <button
            type="button"
            className="of-icon-btn"
            onClick={handleReloadTopology}
            disabled={spec === null}
            title="Restore default parameters for this topology"
            aria-label="Restore defaults"
          >
            <Icon name="reset" />
          </button>
          <button
            type="button"
            className="of-icon-btn"
            onClick={handleReset}
            disabled={spec === null}
            title="Reset operating conditions to 5 °C / 45 °C / 1 kW"
            aria-label="Reset conditions"
          >
            <Icon name="refresh" />
          </button>
          <button
            type="button"
            className="of-ghost-btn"
            onClick={() => setCommandPaletteOpen(true)}
            title="Command palette (Ctrl+K / Cmd+K)"
          >
            <Icon name="command" size={14} />
            <span>Examples &amp; Commands</span>
          </button>
        </div>
      </div>

      <div className="of-toolbar-right">
        <button
          type="button"
          className="of-btn-primary"
          onClick={() => void simulateNow()}
          disabled={spec === null || phase === "loading"}
          title="Run simulation (Ctrl+Enter / Cmd+Enter)"
        >
          <Icon name="play" size={13} />
          <span>{phase === "loading" ? "Running…" : "Run"}</span>
        </button>
        <button
          type="button"
          className="of-icon-btn"
          onClick={() => setCommandPaletteOpen(true)}
          title="Command palette (⌘K)"
          aria-label="Open command palette"
        >
          <Icon name="command" />
        </button>
        <button
          type="button"
          className="of-icon-btn"
          onClick={() => setActiveTab("setup")}
          title="Open Setup"
          aria-label="Open Setup"
        >
          <Icon name="info" />
        </button>
        <button
          type="button"
          className={inspectorOpen ? "of-icon-btn active" : "of-icon-btn"}
          onClick={() => setInspectorOpen(!inspectorOpen)}
          title={inspectorOpen ? "Hide Inspector" : "Show Inspector"}
          aria-label="Toggle Inspector"
        >
          <Icon name="inspector" />
        </button>
      </div>
    </header>
  );
}
