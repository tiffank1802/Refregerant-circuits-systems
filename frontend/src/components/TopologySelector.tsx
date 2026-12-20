import type { TopologySpec } from "../api/client";
import { useAppStore } from "../state/store";

const FAMILIES: { key: TopologySpec["family"]; label: string }[] = [
  { key: "electric", label: "Electric" },
  { key: "thermal", label: "Thermal" },
  { key: "hybrid", label: "Hybrid" },
];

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
          <span className={`family-tag ${active.family}`}>{active.family}</span>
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
        {FAMILIES.map((family) => {
          const items = topologies.filter((t) => t.family === family.key);
          if (items.length === 0) return null;
          return (
            <optgroup key={family.key} label={family.label}>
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
