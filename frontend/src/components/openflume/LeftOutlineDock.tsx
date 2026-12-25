/**
 * Dock gauche OpenFLUME (Outline / Cycles, largeur 240 px, LAYER_01).
 */

import { useState } from "react";

import type { TopologySpec } from "../../api/client";
import { useAppStore } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { CyclesRegistryList } from "./CyclesRegistryList";
import { Icon } from "./Icons";
import { OutlineTree } from "./OutlineTree";

export interface LeftOutlineDockProps {
  spec: TopologySpec | null;
}

export function LeftOutlineDock({ spec }: LeftOutlineDockProps): React.JSX.Element {
  const [query, setQuery] = useState("");
  const topologiesCount = useAppStore((s) => s.topologies.length);
  const leftDockTab = useWorkspaceStore((s) => s.leftDockTab);
  const setLeftDockTab = useWorkspaceStore((s) => s.setLeftDockTab);
  const setLeftDockOpen = useWorkspaceStore((s) => s.setLeftDockOpen);

  return (
    <aside className="of-left-dock" aria-label="Project outline and cycles">
      <div className="of-dock-header">
        <div className="of-segmented" role="tablist" aria-label="Left dock view">
          <button
            type="button"
            role="tab"
            aria-selected={leftDockTab === "outline"}
            className={leftDockTab === "outline" ? "of-seg-btn active" : "of-seg-btn"}
            onClick={() => setLeftDockTab("outline")}
          >
            Outline
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={leftDockTab === "cycles"}
            className={leftDockTab === "cycles" ? "of-seg-btn active" : "of-seg-btn"}
            onClick={() => setLeftDockTab("cycles")}
          >
            Cycles ({topologiesCount})
          </button>
        </div>
        <button
          type="button"
          className="of-icon-btn-xs"
          onClick={() => setLeftDockOpen(false)}
          title="Hide left dock"
          aria-label="Hide left dock"
        >
          <Icon name="sidebar" size={14} />
        </button>
      </div>

      <div className="of-outline-search">
        <Icon name="search" size={13} />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={leftDockTab === "outline" ? "Filter the project outline..." : "Filter cycles..."}
          aria-label="Filter outline"
        />
        {query !== "" ? (
          <button type="button" className="of-clear-btn" onClick={() => setQuery("")} aria-label="Clear filter">
            <Icon name="close" size={12} />
          </button>
        ) : null}
      </div>

      <div className="of-dock-scroll">
        {leftDockTab === "outline" ? (
          <OutlineTree spec={spec} query={query} />
        ) : (
          <CyclesRegistryList query={query} />
        )}
      </div>
    </aside>
  );
}
