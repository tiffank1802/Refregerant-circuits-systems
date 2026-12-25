/**
 * Liste groupée des 14 topologies R718 dans le dock gauche OpenFLUME,
 * avec badge « TESPy » sur c1_return_pump_tespy et ejector_expansion.
 */

import { useMemo } from "react";

import { groupTopologies, isTespyEjectorCycle } from "../../state/cyclesCatalog";
import { useAppStore } from "../../state/store";
import { useWorkspaceStore } from "../../state/workspaceStore";
import { Icon } from "./Icons";

export interface CyclesRegistryListProps {
  query: string;
}

export function CyclesRegistryList({ query }: CyclesRegistryListProps): React.JSX.Element {
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const simulateNow = useAppStore((s) => s.simulateNow);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);
  const clearSelection = useWorkspaceStore((s) => s.clearSelection);

  const groups = useMemo(() => groupTopologies(topologies), [topologies]);
  const lower = query.trim().toLowerCase();

  return (
    <div className="of-tree">
      {groups.map((group) => {
        const items =
          lower === ""
            ? group.items
            : group.items.filter(
                (t) =>
                  t.label.toLowerCase().includes(lower) ||
                  t.id.toLowerCase().includes(lower) ||
                  t.description.toLowerCase().includes(lower),
              );
        if (items.length === 0) return null;
        return (
          <div className="of-tree-section" key={group.id}>
            <div className="of-tree-head static">
              <Icon name="chevronDown" size={12} />
              <span>{group.label}</span>
              <span className="of-tree-count">{items.length}</span>
            </div>
            <div className="of-tree-children">
              {items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={item.id === selectedTopologyId ? "of-tree-row selected" : "of-tree-row"}
                  onClick={() => {
                    clearSelection();
                    selectTopology(item.id);
                    setActiveTab("model");
                    void simulateNow();
                  }}
                  title={item.description}
                >
                  <span className="of-tree-label">{item.id}</span>
                  {isTespyEjectorCycle(item.id) ? <span className="of-mini-tag">TESPy</span> : null}
                </button>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}
