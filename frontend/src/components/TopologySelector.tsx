import { useAppStore } from "../state/store";

export function TopologySelector(): React.JSX.Element {
  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const simulate = useAppStore((s) => s.simulate);

  return (
    <section className="panel">
      <h2>Topology</h2>
      <select
        aria-label="Topology"
        value={selectedTopologyId ?? ""}
        onChange={(event) => {
          selectTopology(event.target.value);
          void simulate();
        }}
      >
        {topologies.length === 0 ? <option value="">Loading…</option> : null}
        {topologies.map((topology) => (
          <option key={topology.id} value={topology.id}>
            {topology.label} [{topology.family}]
          </option>
        ))}
      </select>
      {selectedTopologyId !== null ? (
        <p className="muted">
          {topologies.find((t) => t.id === selectedTopologyId)?.description ?? ""}
        </p>
      ) : null}
    </section>
  );
}
