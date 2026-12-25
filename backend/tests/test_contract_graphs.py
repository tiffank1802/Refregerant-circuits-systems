"""Contract v1.0 tests: graph invariants for every topology."""

from __future__ import annotations

from collections import Counter, defaultdict
import pytest

from api.schemas import GraphOut
from api.serialization import graph_to_json, result_to_json
from api.topology import build_topology_spec
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.graphs import GRAPH_BUILDERS, INTERNAL_ROLES, graph_for
from r718_cycles.types import Conditions, Result

UTILITY_TYPES = {"load", "power_source", "heat_source", "heat_sink"}
# (topology, n_stages or None): every topology, and N = 1..5 for both cascades.
CASES: list[tuple[str, int | None]] = [
    (tid, None) for tid in sorted(TOPOLOGIES) if not tid.startswith("n_stage_")
] + [(tid, n) for tid in ("n_stage_flash_cascade", "n_stage_intercooler") for n in range(1, 6)]
EXPECTED_COUNTS = {  # (nodes, edges) at the fixture parameters (cascades: N = 3)
    "simple_stage": (7, 7),
    "two_stage_flash_tank": (10, 12),
    "two_stage_intercooler": (9, 11),
    "n_stage_flash_cascade": (13, 17),
    "n_stage_intercooler": (11, 15),
    "steam_jet_single": (10, 11),
    "ejector_expansion": (9, 10),
    "c1_return_pump_tespy": (13, 17),
    "ejector_boost": (11, 13),
    "open_base": (11, 15),
    "open_ejector_evap": (14, 19),
    "open_ejector_evap_cond": (15, 20),
    "open_ejector_evap_two_stage": (16, 23),
    "open_ejector_expansion": (12, 17),
}


def _evaluate(
    topology_id: str, n: int | None, conditions: Conditions, contract_params: dict
) -> tuple[dict[str, float], Result, GraphOut]:
    params = dict(contract_params[topology_id])
    if n is not None:
        params["n_stages"] = float(n)
    result = TOPOLOGIES[topology_id].run(conditions, params)
    assert result.status == "ok", result.reason
    return params, result, graph_to_json(graph_for(topology_id, params), result)


def test_every_topology_has_a_graph_builder() -> None:
    assert set(GRAPH_BUILDERS) == set(TOPOLOGIES)


@pytest.mark.parametrize(("topology_id", "n"), CASES)
def test_graph_invariants(
    topology_id: str, n: int | None, contract_conditions: Conditions, contract_params: dict
) -> None:
    params, result, graph = _evaluate(topology_id, n, contract_conditions, contract_params)
    flows = result_to_json(result, contract_conditions).model_dump(mode="json")["flows"]
    node_ids = [node.id for node in graph.nodes]
    assert len(node_ids) == len(set(node_ids))
    edge_ids = [edge.id for edge in graph.edges]
    assert len(edge_ids) == len(set(edge_ids))
    assert graph.params_echo == params

    roles = {sp.role for sp in result.state_points}
    edge_roles: set[str] = set()
    for edge in graph.edges:
        assert edge.source in node_ids and edge.target in node_ids, edge.id
        assert edge.source != edge.target, f"self-loop: {edge.id}"
        if edge.kind == "refrigerant":
            assert edge.state_role in roles, (edge.id, edge.state_role)
            assert edge.flow_key is None and edge.mass_flow_kg_per_s is not None
            edge_roles.add(edge.state_role)  # type: ignore[arg-type]
        else:
            assert edge.state_role is None and edge.mass_flow_kg_per_s is None
            assert edge.flow_key in flows and flows[edge.flow_key] is not None, edge.flow_key
    assert roles - edge_roles == INTERNAL_ROLES.get(topology_id, frozenset())

    types = Counter(node.type for node in graph.nodes)
    by_id = {node.id: node for node in graph.nodes}
    assert types["load"] == 1 and types["power_source"] == 1 and types["evaporator"] == 1
    load_edges = [e for e in graph.edges if e.source == "load"]
    assert [(by_id[e.target].type, e.kind, e.flow_key) for e in load_edges] == [
        ("evaporator", "heat", "Q_evap_W")
    ]
    # One work edge from the electric supply to every compressor and pump.
    powered = sorted(e.target for e in graph.edges if e.kind == "work")
    assert all(e.source == "power_source" for e in graph.edges if e.kind == "work")
    assert powered == sorted(
        node.id for node in graph.nodes if node.type in ("compressor", "pump")
    )
    for node in graph.nodes:  # editable parameters are real parameters of the topology
        spec = build_topology_spec(topology_id)
        allowed = {p.name for p in spec.parameters}
        assert all(p in allowed or p.startswith("P_int_") for p in node.editable_params)
    if n is not None:
        assert types["compressor"] == n
        assert types["flash_tank"] + types["intercooler"] == n - 1
        expected = "flash_tank" if topology_id == "n_stage_flash_cascade" else "intercooler"
        assert types[expected] == n - 1


@pytest.mark.parametrize(("topology_id", "n"), CASES)
def test_mass_conservation_at_refrigerant_nodes(
    topology_id: str, n: int | None, contract_conditions: Conditions, contract_params: dict
) -> None:
    _params, _result, graph = _evaluate(topology_id, n, contract_conditions, contract_params)
    incoming: dict[str, float] = defaultdict(float)
    outgoing: dict[str, float] = defaultdict(float)
    for edge in graph.edges:
        if edge.kind == "refrigerant":
            outgoing[edge.source] += edge.mass_flow_kg_per_s  # type: ignore[operator]
            incoming[edge.target] += edge.mass_flow_kg_per_s  # type: ignore[operator]
    refrigerant_nodes = set(incoming) | set(outgoing)
    by_id = {node.id: node for node in graph.nodes}
    assert refrigerant_nodes == {
        node.id for node in graph.nodes if node.type not in UTILITY_TYPES
    }
    for node_id in refrigerant_nodes:
        assert incoming[node_id] > 0.0, (node_id, by_id[node_id].type)
        assert incoming[node_id] == pytest.approx(outgoing[node_id], rel=1e-9), node_id


@pytest.mark.parametrize("topology_id", sorted(TOPOLOGIES))
def test_node_and_edge_counts(
    topology_id: str, contract_conditions: Conditions, contract_params: dict
) -> None:
    _p, _r, graph = _evaluate(topology_id, None, contract_conditions, contract_params)
    assert (len(graph.nodes), len(graph.edges)) == EXPECTED_COUNTS[topology_id]

