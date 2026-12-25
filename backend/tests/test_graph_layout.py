"""Disposition des graphes : aucune boîte de nœud ne chevauche une autre.

Les builders de ``graphs.py`` (et modules compagnons des cycles ouverts
et du C1 TESPy) sont l'unique source de mise en page : le frontend rend
les positions telles quelles, sans réorganisation. Ce test vérifie,
pour les 14 topologies (cascades N = 1..5 incluses), que les cellules
de grille sont deux à deux distinctes et que les boîtes de nœuds
rendues — case frontend ``GRID_X`` × ``GRID_Y`` (voir
``CanvasLayout.ts``) ancrée au coin supérieur gauche de chaque cellule,
boîte maximale glyphe + légende ci-dessous — ne se recouvrent pas.
Il vérifie aussi la convention de lecture : condenseur au-dessus de
l'évaporateur partout où les deux types existent.
"""

from __future__ import annotations

import pytest

from r718_cycles.graphs import GRAPH_BUILDERS, graph_for

# Miroirs de la grille frontend (frontend/src/components/openflume/CanvasLayout.ts).
GRID_X_PX = 165
GRID_Y_PX = 128
# Boîte maximale d'un nœud rendu : glyphe 82×68 px dominant, rembourrage
# et ombre portée ; le nom/type n'apparaît qu'au survol (overlay absolu,
# hors boîte). Largeur et hauteur strictement sous la grille : des
# cellules distinctes donnent donc des boîtes disjointes.
NODE_BOX_W_PX = 120
NODE_BOX_H_PX = 92

_CASCADE_IDS = ("n_stage_flash_cascade", "n_stage_intercooler")


def _cases() -> list[tuple[str, dict[str, float]]]:
    cases: list[tuple[str, dict[str, float]]] = []
    for topology_id in sorted(GRAPH_BUILDERS):
        if topology_id in _CASCADE_IDS:
            for n_stages in range(1, 6):
                cases.append((topology_id, {"n_stages": float(n_stages)}))
        else:
            cases.append((topology_id, {}))
    return cases


def _boxes_overlap(a: tuple[int, int], b: tuple[int, int]) -> bool:
    """Vrai si les boîtes ancrées aux cellules a et b se recouvrent."""
    ax, ay = a[0] * GRID_X_PX, a[1] * GRID_Y_PX
    bx, by = b[0] * GRID_X_PX, b[1] * GRID_Y_PX
    return (
        ax < bx + NODE_BOX_W_PX
        and bx < ax + NODE_BOX_W_PX
        and ay < by + NODE_BOX_H_PX
        and by < ay + NODE_BOX_H_PX
    )


@pytest.mark.parametrize(
    ("topology_id", "params"),
    _cases(),
    ids=[f"{tid}-{'N' + str(int(p['n_stages'])) if p else 'fix'}" for tid, p in _cases()],
)
def test_no_overlapping_nodes(
    topology_id: str, params: dict[str, float]
) -> None:
    graph = graph_for(topology_id, params)
    positions = [node.position for node in graph.nodes]
    # Cellules deux à deux distinctes.
    assert len(set(positions)) == len(positions), (
        f"{topology_id} {params}: duplicate grid cells"
    )
    # Boîtes rendues deux à deux disjointes.
    for i, node_a in enumerate(graph.nodes):
        for node_b in graph.nodes[i + 1 :]:
            assert not _boxes_overlap(node_a.position, node_b.position), (
                f"{topology_id} {params}: nodes {node_a.id!r} "
                f"({node_a.position}) and {node_b.id!r} ({node_b.position}) overlap"
            )


@pytest.mark.parametrize(
    ("topology_id", "params"),
    _cases(),
    ids=[f"{tid}-{'N' + str(int(p['n_stages'])) if p else 'fix'}" for tid, p in _cases()],
)
def test_condenser_above_evaporator(
    topology_id: str, params: dict[str, float]
) -> None:
    """Convention de lecture : condenseur en haut, évaporateur en bas."""
    graph = graph_for(topology_id, params)
    condensers = [n for n in graph.nodes if n.type == "condenser"]
    evaporators = [n for n in graph.nodes if n.type == "evaporator"]
    if not condensers or not evaporators:
        pytest.skip(f"{topology_id} has no condenser/evaporator pair")
    assert condensers[0].position[1] < evaporators[0].position[1]
