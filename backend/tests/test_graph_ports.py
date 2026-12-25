"""Ports sémantiques des graphes : registre, validation, déclarations té.

Chaque arête des 14 topologies (cascades N=1..3 incluses) nomme ses ports
(``source_port``/``target_port``) ; le builder les valide contre
``NODE_PORTS`` à la construction — ce test vérifie en outre que tout port
déclaré té est réellement réutilisé (aucune déclaration périmée) et que le
registre couvre chaque type de nœud émis.
"""

from __future__ import annotations

import pytest

from r718_cycles.graphs import (
    GLOBAL_TEE_PORTS,
    GRAPH_BUILDERS,
    NODE_PORTS,
    TEE_PORTS,
    graph_for,
)

_CASCADE_IDS = ("n_stage_flash_cascade", "n_stage_intercooler")


def _cases() -> list[tuple[str, dict[str, float]]]:
    cases: list[tuple[str, dict[str, float]]] = []
    for topology_id in sorted(GRAPH_BUILDERS):
        if topology_id in _CASCADE_IDS:
            cases += [(topology_id, {"n_stages": float(n)}) for n in (1, 2, 3)]
        else:
            cases.append((topology_id, {}))
    return cases


@pytest.mark.parametrize(
    ("topology_id", "params"),
    _cases(),
    ids=[f"{tid}-{'N' + str(int(p['n_stages'])) if p else 'fix'}" for tid, p in _cases()],
)
def test_graph_builds_with_named_ports(topology_id: str, params: dict[str, float]) -> None:
    graph = graph_for(topology_id, params)
    types = {node.id: node.type for node in graph.nodes}
    for node_type in set(types.values()):
        assert node_type in NODE_PORTS, f"{topology_id}: unregistered node type {node_type}"
    for edge in graph.edges:
        for node_id, port, direction in (
            (edge.source, edge.source_port, "out"),
            (edge.target, edge.target_port, "in"),
        ):
            ports = NODE_PORTS[types[node_id]]
            assert port in ports, (edge.id, node_id, port)
            kind, port_dir = ports[port]
            assert (kind, port_dir) == (edge.kind, direction), (edge.id, node_id, port)


def test_tee_declarations_are_used() -> None:
    for topology_id, tees in TEE_PORTS.items():
        params = {"n_stages": 3.0} if topology_id in _CASCADE_IDS else {}
        graph = graph_for(topology_id, params)
        types = {node.id: node.type for node in graph.nodes}
        usage: dict[tuple[str, str], int] = {}
        for edge in graph.edges:
            for node_id, port in ((edge.source, edge.source_port), (edge.target, edge.target_port)):
                usage[(node_id, port)] = usage.get((node_id, port), 0) + 1
        for matcher, port in tees:
            if matcher.startswith("type:"):
                node_type = matcher[5:]
                reused = any(
                    types[node_id] == node_type and count > 1
                    for (node_id, p), count in usage.items()
                    if p == port
                )
            else:
                reused = usage.get((matcher, port), 0) > 1
            assert reused, f"{topology_id}: stale tee declaration {(matcher, port)}"


def test_global_tee_ports_are_registered() -> None:
    for matcher, port in GLOBAL_TEE_PORTS:
        assert matcher.startswith("type:")
        assert port in NODE_PORTS[matcher[5:]]
