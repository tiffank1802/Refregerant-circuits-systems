"""Per-topology compressor stage map (role ids + mass-flow keys).

Criteria derive per-stage specific work from the cycle ``Result`` itself:
stage work = h(discharge state) − h(inlet state) for the states identified
by their stable role ids, and the stage mass flow from
``Result.mass_flows_kg_per_s`` (or ``mass_flow_kg_per_s`` when the flow key
is ``None``). Every registered topology must have an entry here — either
its compressor stages or an explicit no-compressor marker — enforced by a
test iterating over ``TOPOLOGIES``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from r718_cycles.types import Result


@dataclass(frozen=True)
class StageSpec:
    """One compressor stage: inlet/discharge role ids and mass-flow key."""

    inlet_role: str
    discharge_role: str
    flow_key: str | None  # None -> Result.mass_flow_kg_per_s


@dataclass(frozen=True)
class TopologyStages:
    """Compressor layout of one topology (stages, generated, or none)."""

    kind: Literal["fixed", "n_flash", "n_intercooler", "none"]
    stages: tuple[StageSpec, ...] = ()
    reason: str | None = None  # for kind == "none"


TOPOLOGY_STAGE_MAP: dict[str, TopologyStages] = {
    "simple_stage": TopologyStages(
        "fixed", (StageSpec("evap_outlet", "comp1_discharge", "evaporator"),)
    ),
    "two_stage_flash_tank": TopologyStages(
        "fixed",
        (
            StageSpec("evap_outlet", "comp1_discharge", "evaporator"),
            StageSpec("tank1_vapor_out", "comp2_discharge", "condenser"),
        ),
    ),
    "two_stage_intercooler": TopologyStages(
        "fixed",
        (
            StageSpec("evap_outlet", "comp1_discharge", None),
            StageSpec("intercooler1_outlet", "comp2_discharge", None),
        ),
    ),
    "n_stage_flash_cascade": TopologyStages("n_flash"),
    "n_stage_intercooler": TopologyStages("n_intercooler"),
    "ejector_expansion": TopologyStages(
        "fixed", (StageSpec("sep_vapor_out", "comp_discharge", "motive"),)
    ),
    "ejector_boost": TopologyStages(
        "fixed", (StageSpec("ejector_outlet", "comp_discharge", "compressor"),)
    ),
    "steam_jet_single": TopologyStages(
        "none",
        reason="cycle has no compressor (steam-jet ejector; pump work is not compression)",
    ),
}

_COMP_STAGE_RE = re.compile(r"^comp(\d+)_discharge$")


def stage_specs_for(result: Result) -> tuple[tuple[StageSpec, ...] | None, str | None]:
    """Compressor stage specs for ``result``, or ``(None, reason)``.

    For the N-stage cascades the stage count is read from the numbered
    ``comp{k}_discharge`` roles actually present in the result.
    """
    entry = TOPOLOGY_STAGE_MAP.get(result.topology_id)
    if entry is None:
        return None, f"no compressor stage map for topology {result.topology_id!r}"
    if entry.kind == "none":
        return None, entry.reason or "cycle has no compressor"
    if entry.kind == "fixed":
        return entry.stages, None

    stage_numbers = sorted(
        int(match.group(1))
        for sp in result.state_points
        if (match := _COMP_STAGE_RE.match(sp.role)) is not None
    )
    if not stage_numbers:
        return None, f"no numbered compressor discharge roles in result for {result.topology_id!r}"
    specs: list[StageSpec] = []
    for k in stage_numbers:
        if entry.kind == "n_flash":
            inlet = "evap_outlet" if k == 1 else f"tank{k - 1}_vapor_out"
        else:  # n_intercooler
            inlet = "evap_outlet" if k == 1 else f"intercooler{k - 1}_outlet"
        specs.append(StageSpec(inlet, f"comp{k}_discharge", f"m{k}"))
    return tuple(specs), None


__all__ = ["TOPOLOGY_STAGE_MAP", "StageSpec", "TopologyStages", "stage_specs_for"]
