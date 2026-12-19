#!/usr/bin/env python3
"""Write golden reference outputs for a fixed set of conditions.

Each case runs one registered cycle and serialises its ``Result`` to JSON in
``backend/tests/golden/``. Tests compare fresh runs against these files with
explicit tolerances (see ``backend/tests/test_golden.py``), so any physics or
backend change that moves a number is caught deliberately, never silently.

Run from ``backend/`` with::

    uv run python ../scripts/make_golden.py

All numbers are SI (AGENTS.md Rule #4). ``eta_is = 0.7`` below is a test
fixture, not a literature value (Rule #3).
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
GOLDEN_DIR = BACKEND_DIR / "tests" / "golden"

# Make ``r718_cycles`` importable regardless of the caller's working directory.
sys.path.insert(0, str(BACKEND_DIR))

from r718_cycles.cycles import TOPOLOGIES  # noqa: E402
from r718_cycles.types import Conditions  # noqa: E402

# Fixed reference cases: (filename stem, topology id, conditions kwargs, params).
CASES: list[tuple[str, str, dict[str, float], dict[str, float]]] = [
    (
        "simple_stage_5C_45C_1kW_eta0p7",
        "simple_stage",
        {"t_evap_c": 5.0, "t_cond_c": 45.0, "q_evap_w": 1000.0},
        {"eta_is": 0.7},  # test fixture — TODO: verify source if adopted as default
    ),
    (
        "ejector_expansion_5C_45C_1kW_eta0p7",
        "ejector_expansion",
        {"t_evap_c": 5.0, "t_cond_c": 45.0, "q_evap_w": 1000.0},
        {
            "eta_is": 0.7,  # test fixture — TODO: verify source
            "eta_nozzle": 0.9,  # fixture — TODO: verify source
            "eta_mix": 0.95,  # fixture — TODO: verify source
            "eta_diffuser": 0.9,  # fixture — TODO: verify source
        },
    ),
    (
        "ejector_boost_5C_45C_1kW_eta0p7",
        "ejector_boost",
        {"t_evap_c": 5.0, "t_cond_c": 45.0, "q_evap_w": 1000.0},
        {
            "eta_is": 0.7,  # test fixture — TODO: verify source
            "eta_nozzle": 0.9,  # fixture — TODO: verify source
            "eta_mix": 0.95,  # fixture — TODO: verify source
            "eta_diffuser": 0.9,  # fixture — TODO: verify source
            "eta_pump": 0.7,  # fixture — TODO: verify source
            "T_gen_K": 393.15,
            "P_mid_Pa": 2893.502584922537,  # sqrt(P_evap*P_cond) at 5/45 C
        },
    ),
]


def build_case_payload(
    topology_id: str, condition_kwargs: dict[str, float], params: dict[str, float]
) -> dict[str, Any]:
    """Run one case and return the JSON-serialisable golden payload."""
    conditions = Conditions.from_celsius(**condition_kwargs)  # type: ignore[arg-type]
    result = TOPOLOGIES[topology_id].run(conditions, params)
    if result.status != "ok":
        raise SystemExit(
            f"golden case {topology_id} did not converge: status={result.status} "
            f"reason={result.reason}"
        )
    return {
        "topology_id": topology_id,
        "conditions": {
            "T_evap_C": condition_kwargs["t_evap_c"],
            "T_cond_C": condition_kwargs["t_cond_c"],
            "Q_evap_W": condition_kwargs["q_evap_w"],
            "T_evap_K": conditions.T_evap_K,
            "T_cond_K": conditions.T_cond_K,
            "T_source_K": conditions.T_source_K,
        },
        "parameters": params,
        "result": asdict(result),
    }


def main() -> None:
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    for stem, topology_id, condition_kwargs, params in CASES:
        payload = build_case_payload(topology_id, condition_kwargs, params)
        path = GOLDEN_DIR / f"{stem}.json"
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
