#!/usr/bin/env python3
"""Write golden API bundles (contract v1.0) into backend/tests/golden_api/.

One file per registered topology: ``{contract_version, topology, graph,
result}`` at the shared contract fixture parameters (5/45 C, 1 kW). The
test ``backend/tests/test_contract_graphs.py`` rebuilds each bundle from the
conditions and parameters echoed in ``result.parameters`` and compares it
with an explicit tolerance.

Run from the repository root::

    uv run --project backend python scripts/make_golden_api.py

All efficiencies are fixtures, not literature values (see docs/contract.md).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
GOLDEN_DIR = BACKEND_DIR / "tests" / "golden_api"

sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "tests"))

from api.serialization import graph_to_json, result_to_json  # noqa: E402
from api.topology import build_topology_spec  # noqa: E402
from conftest import contract_fixture_params  # noqa: E402
from r718_cycles.cycles import TOPOLOGIES  # noqa: E402
from r718_cycles.graphs import graph_for  # noqa: E402
from r718_cycles.types import Conditions  # noqa: E402


def main() -> None:
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    for topology_id, params in contract_fixture_params().items():
        result = TOPOLOGIES[topology_id].run(conditions, params)
        if result.status != "ok":
            raise SystemExit(f"{topology_id}: status={result.status} reason={result.reason}")
        bundle = {
            "contract_version": "1.0",
            "topology": build_topology_spec(topology_id).model_dump(mode="json"),
            "graph": graph_to_json(graph_for(topology_id, params), result).model_dump(mode="json"),
            "result": result_to_json(result, conditions).model_dump(mode="json", by_alias=True),
        }
        path = GOLDEN_DIR / f"{topology_id}.json"
        path.write_text(
            json.dumps(bundle, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
