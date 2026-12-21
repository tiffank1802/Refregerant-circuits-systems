import type { TopologySpec } from "../api/client";
import { useAppStore } from "../state/store";

interface CategoryDef {
  key: string;
  label: string;
  match: (topology: TopologySpec) => boolean;
}

const CATEGORIES: CategoryDef[] = [
  {
    key: "open_serenade",
    label: "Cycle ouvert — Contact direct (SERENADE)",
    match: (t) => t.id.startsWith("open_"),
  },
  {
    key: "closed_electric",
    label: "Cycle fermé — Compression électrique",
    match: (t) => t.family === "electric" && !t.id.startsWith("open_"),
  },
  {
    key: "thermal_hybrid",
    label: "Thermique & Hybride",
    match: (t) => t.family === "thermal" || t.family === "hybrid",
  },
];

function badgeLabel(topology: TopologySpec): string {
  if (topology.id.startsWith("open_")) return "open · SERENADE";
  if (topology.family === "electric") return "closed · electric";
  return topology.family;
}

export function TopologySelector(): React.JSX.Element {
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const simulate = useAppStore((s) => s.simulate);

  const active = topologies.find((t) => t.id === selectedTopologyId);

  return (
    <section className="panel panel-compact">
      <div className="topology-bar">
        <label htmlFor="topology-select" className="compact-heading">
          Topology
        </label>
        {active !== undefined ? (
          <span className={`family-tag ${active.family}`}>{badgeLabel(active)}</span>
        ) : null}
      </div>
      <select
        id="topology-select"
        aria-label="Topology"
        value={selectedTopologyId ?? ""}
        onChange={(event) => {
          selectTopology(event.target.value);
          void simulate();
        }}
      >
        {topologies.length === 0 ? <option value="">Loading…</option> : null}
        {CATEGORIES.map((category) => {
          const items = topologies.filter(category.match);
          if (items.length === 0) return null;
          return (
            <optgroup key={category.key} label={category.label}>
              {items.map((topology) => (
                <option key={topology.id} value={topology.id}>
                  {topology.label}
                </option>
              ))}
            </optgroup>
          );
        })}
      </select>
    </section>
  );
}
