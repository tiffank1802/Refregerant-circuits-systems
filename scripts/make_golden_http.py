#!/usr/bin/env python3
"""Write golden HTTP responses of the API v1 into backend/tests/golden_http/.

The requests are defined in ``CASES`` below and replayed by
``backend/tests/test_api_golden.py``, which compares the responses with an
explicit tolerance. ``openapi.json`` is the OpenAPI snapshot.

Run from the repository root::

    uv run --project backend python scripts/make_golden_http.py

All efficiencies and criteria inputs are illustrative fixtures (see
docs/contract.md); none is a literature value.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
GOLDEN_DIR = BACKEND_DIR / "tests" / "golden_http"

sys.path.insert(0, str(BACKEND_DIR))

CONDITIONS = {"T_evap_K": 278.15, "T_cond_K": 318.15, "Q_evap_W": 1000.0}
EJECTOR = {"eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9}  # fixtures
PRESET = {"preset_id": "illustrative_v1", "scenario": "boiler"}
# name -> (method, path, JSON body or None)
CASES: dict[str, tuple[str, str, dict[str, Any] | None]] = {
    "topologies": ("GET", "/api/v1/topologies", None),
    "presets": ("GET", "/api/v1/presets", None),
    "graph_flash_n3": ("POST", "/api/v1/graph", {
        "topology_id": "n_stage_flash_cascade", "params": {"eta_is": 0.7, "n_stages": 3},
    }),
    "simulate_simple_stage_preset": ("POST", "/api/v1/simulate", {
        "topology_id": "simple_stage", "conditions": CONDITIONS,
        "params": {"eta_is": 0.7}, "preset": PRESET,
    }),
    "simulate_ejector_boost_preset": ("POST", "/api/v1/simulate", {
        "topology_id": "ejector_boost", "conditions": CONDITIONS,
        "params": {**EJECTOR, "eta_is": 0.7, "eta_pump": 0.7, "T_gen_K": 393.15,
                   "P_mid_Pa": 2893.502584922537},
        "preset": PRESET,
    }),
    "simulate_infeasible": ("POST", "/api/v1/simulate", {
        "topology_id": "simple_stage",
        "conditions": {"T_evap_K": 318.15, "T_cond_K": 278.15, "Q_evap_W": 1000.0},
        "params": {"eta_is": 0.7},
    }),
    "compare_three": ("POST", "/api/v1/compare", {
        "conditions": CONDITIONS, "preset": PRESET,
        "items": [
            {"topology_id": "simple_stage", "params": {"eta_is": 0.7}},
            {"topology_id": "n_stage_flash_cascade", "params": {"eta_is": 0.7, "n_stages": 3}},
            {"topology_id": "steam_jet_single",
             "params": {**EJECTOR, "eta_pump": 0.7, "T_gen_K": 393.15}},
        ],
    }),
    "water_saturation": ("GET", "/api/v1/water/saturation?T_min_K=278.15&T_max_K=373.15&n=6", None),
    "error_out_of_bounds": ("POST", "/api/v1/simulate", {
        "topology_id": "simple_stage", "conditions": CONDITIONS, "params": {"eta_is": 1.5},
    }),
    "error_unknown_topology": ("GET", "/api/v1/topologies/nope", None),
}


def fetch(client: Any, name: str) -> dict[str, Any]:
    """Replay one case and return {"status", "body"}."""
    method, path, body = CASES[name]
    response = client.get(path) if method == "GET" else client.post(path, json=body)
    return {"status": response.status_code, "body": response.json()}


def main() -> None:
    from fastapi.testclient import TestClient

    from api.app import create_app
    from api.settings import Settings

    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    client = TestClient(create_app(Settings(maps_dir=GOLDEN_DIR / "no-maps")))
    outputs: dict[str, Any] = {name: fetch(client, name) for name in CASES}
    outputs["openapi"] = client.get("/api/v1/openapi.json").json()
    for name, payload in outputs.items():
        path = GOLDEN_DIR / f"{name}.json"
        path.write_text(
            json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
