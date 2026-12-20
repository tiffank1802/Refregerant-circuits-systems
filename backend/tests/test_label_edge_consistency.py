"""Cohérence des libellés de points d'état avec les arêtes du graphe.

Deux contrôles :

- explicite : pour les deux cascades, le libellé de ``comp{k}_discharge``
  nomme le ballon/échangeur k pour k < N et le condenseur pour k = N, et
  l'arête du graphe mène bien à ce nœud (N = 2..5) ;
- général : dans tout libellé de point d'état porté par une arête
  réfrigérante, la partie destination (après le dernier « / ») ne peut
  mentionner un composant numéroté (compressor-k, intercooler-k,
  flash-tank k, tank k) que si ce numéro apparaît dans l'identifiant du nœud
  cible. Une mention ``flash-tank 1`` sur une arête
  ``compressor_2 -> flash_tank_2`` est donc rejetée. Les libellés sans « / »
  (sorties d'un seul composant) ne nomment pas de destination et sont hors
  du contrôle général ; les cascades sont couvertes par le contrôle explicite.

Le débit et les valeurs des points d'état sont hors sujet ici : seuls les
libellés et la structure du graphe sont comparés.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(BACKEND_DIR))

from r718_cycles.cycles import TOPOLOGIES  # noqa: E402
from r718_cycles.graphs import Graph, graph_for  # noqa: E402
from r718_cycles.props import CoolPropBackend  # noqa: E402


def _docs_generator():
    path = REPO_ROOT / "scripts" / "gen_cycle_pages.py"
    spec = importlib.util.spec_from_file_location("gen_cycle_pages", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gen = _docs_generator()
CASCADES = {
    "n_stage_flash_cascade": "flash-tank",
    "n_stage_intercooler": "intercooler",
}


def _params(topology_id: str, n: int) -> dict[str, float]:
    params = gen.example_params(topology_id)
    params["n_stages"] = n
    if topology_id == "n_stage_intercooler":
        p_evap = CoolPropBackend().saturation_pressure(gen.CONDITIONS.T_evap_K)
        p_cond = CoolPropBackend().saturation_pressure(gen.CONDITIONS.T_cond_K)
        p_last_int = p_evap * (p_cond / p_evap) ** ((n - 1) / n)
        params["T_int_out_K"] = CoolPropBackend().saturation_temperature(p_last_int) + 0.5
    return params


@pytest.mark.parametrize("topology_id", sorted(CASCADES))
@pytest.mark.parametrize("n", [2, 3, 4, 5])
def test_cascade_discharge_labels_name_tank_k_or_condenser(topology_id: str, n: int) -> None:
    family = CASCADES[topology_id]
    params = _params(topology_id, n)
    result = TOPOLOGIES[topology_id].run(gen.CONDITIONS, params)
    assert result.status == "ok", result.reason
    graph = graph_for(topology_id, params)
    targets: dict[str, set[str]] = {}
    for edge in graph.edges:
        if edge.kind == "refrigerant" and edge.state_role:
            targets.setdefault(edge.state_role, set()).add(edge.target)
    for point in result.state_points:
        match = re.fullmatch(r"comp(\d+)_discharge", point.role)
        if not match:
            continue
        k = int(match.group(1))
        expected_node = "condenser" if k == n else f"{'flash_tank' if family == 'flash-tank' else 'intercooler'}_{k}"
        assert targets[point.role] == {expected_node}, (topology_id, n, point.role, targets[point.role])
        if k == n:
            assert "condenser" in point.label, (topology_id, n, point.label)
        else:
            assert f"{family} {k}" if family == "flash-tank" else f"intercooler-{k}" in point.label, (
                topology_id, n, point.label,
            )


_MENTION = re.compile(r"(compressor|intercooler|flash-tank|tank)\s*-?\s*(\d+)", re.IGNORECASE)
_FAMILY = {
    "compressor": "compressor",
    "intercooler": "intercooler",
    "flash-tank": "flash_tank",
    "tank": "flash_tank",
}


def _numbers(node_id: str) -> set[int]:
    return {int(group) for group in re.findall(r"\d+", node_id)}


def _check_labels(topology_id: str, params: dict[str, float]) -> list[str]:
    result = TOPOLOGIES[topology_id].run(gen.CONDITIONS, params)
    assert result.status == "ok", (topology_id, result.reason)
    graph: Graph = graph_for(topology_id, params)
    targets: dict[str, set[str]] = {}
    for edge in graph.edges:
        if edge.kind == "refrigerant" and edge.state_role:
            targets.setdefault(edge.state_role, set()).add(edge.target)
    problems: list[str] = []
    for point in result.state_points:
        nodes = targets.get(point.role)
        if not nodes or " / " not in point.label:
            continue
        destination = point.label.rsplit(" / ", 1)[1]
        allowed = set().union(*(_numbers(node) for node in nodes))
        for family, number in _MENTION.findall(destination):
            if int(number) not in allowed:
                problems.append(
                    f"{topology_id}:{point.role} label {point.label!r} sends to "
                    f"{family} {number}, edge target is {sorted(nodes)}"
                )
    return problems


@pytest.mark.parametrize("topology_id", sorted(TOPOLOGIES))
def test_state_labels_match_graph_edges(topology_id: str) -> None:
    problems = _check_labels(topology_id, gen.example_params(topology_id))
    assert problems == [], problems


@pytest.mark.parametrize("topology_id", sorted(CASCADES))
@pytest.mark.parametrize("n", [2, 3, 4, 5])
def test_cascade_state_labels_match_graph_edges(topology_id: str, n: int) -> None:
    problems = _check_labels(topology_id, _params(topology_id, n))
    assert problems == [], problems
