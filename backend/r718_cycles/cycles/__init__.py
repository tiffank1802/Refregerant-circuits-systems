"""Cycle topologies and the TOPOLOGIES registry (Rule #7).

Every cycle is a function with the canonical signature
``run(conditions, params) -> Result``; adding a cycle means adding one
``CycleSpec`` entry here — the API (Step 5) and frontend never change.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from r718_cycles.cycles.simple_stage import TOPOLOGY_ID as _SIMPLE_STAGE_ID
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.types import Conditions, ParameterSpec, Result

CycleFn = Callable[[Conditions, Mapping[str, float]], Result]


@dataclass(frozen=True)
class CycleSpec:
    """One registered topology: identity, callable, and parameter metadata."""

    topology_id: str
    label: str
    description: str
    run: CycleFn
    parameters: tuple[ParameterSpec, ...]


TOPOLOGIES: dict[str, CycleSpec] = {
    _SIMPLE_STAGE_ID: CycleSpec(
        topology_id=_SIMPLE_STAGE_ID,
        label="Single-stage vapour compression",
        description=(
            "Single-stage compression, saturated vapour evaporator outlet, "
            "saturated liquid condenser outlet, isenthalpic expansion."
        ),
        run=run_simple_stage,
        parameters=(
            ParameterSpec(
                name="eta_is",
                unit="dimensionless",
                minimum=0.0,
                maximum=1.0,
                description=(
                    "Compressor constant isentropic efficiency. Required — "
                    "no default is assumed (see AGENTS.md Rule #3)."
                    # TODO: verify source (replace with a cited value if one is adopted)
                ),
                default=None,
            ),
        ),
    ),
}

__all__ = ["TOPOLOGIES", "CycleFn", "CycleSpec", "run_simple_stage"]
