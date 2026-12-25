"""Génère les fixtures de graphes de circuits pour le frontend.

Sérialise chaque topologie (cascades à N=3) via ``graph_to_json`` dans
``frontend/src/components/circuit/graphFixtures.json`` : le renderer
partagé (canvas et exports SVG) consomme exactement ces données, et les
tests de géométrie frontend tournent sur la sortie réelle du backend.

Usage : PYTHONPATH=backend python scripts/gen_circuit_fixtures.py
"""

from __future__ import annotations

import json
from pathlib import Path

from api.serialization import graph_to_json
from r718_cycles.graphs import GRAPH_BUILDERS, graph_for

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "frontend" / "src" / "components" / "circuit" / "graphFixtures.json"

_CASCADE_IDS = ("n_stage_flash_cascade", "n_stage_intercooler")


def main() -> None:
    fixtures: dict[str, dict] = {}
    for topology_id in sorted(GRAPH_BUILDERS):
        params = {"n_stages": 3.0} if topology_id in _CASCADE_IDS else {}
        graph = graph_for(topology_id, params)
        fixtures[topology_id] = graph_to_json(graph).model_dump()
    OUT.write_text(json.dumps(fixtures, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(fixtures)} topologies)")


if __name__ == "__main__":
    main()
