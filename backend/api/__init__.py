"""Couche API du contrat v1.0 : schémas, sérialisation et presets illustratifs."""

from api.presets import ILLUSTRATIVE_V1, PRESETS
from api.serialization import (
    criteria_to_json,
    graph_to_json,
    result_to_json,
    topology_to_json,
)
from api.topology import build_topology_spec

__all__ = [
    "ILLUSTRATIVE_V1",
    "PRESETS",
    "build_topology_spec",
    "criteria_to_json",
    "graph_to_json",
    "result_to_json",
    "topology_to_json",
]
