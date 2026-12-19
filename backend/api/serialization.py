"""Pure serialization helpers: physics Result/Criteria/graph -> contract v1.0.

No physics is recomputed here. Per-state-point mass flows are derived from
the Result's named mass flows and role ids (documented in
docs/contract.md); they are ``null`` at branch-point roles (a junction
state feeding several streams: ``cond_outlet`` in the steam-jet and boost
cycles). Edge mass flows are resolved from the core graph edge's
``mass_flow_key`` against the same flows (plus the derived ``"total"`` =
motive + suction where both exist). Non-finite numbers become ``null``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

from r718_cycles.criteria.core import CriteriaResult
from r718_cycles.criteria.stage_map import stage_specs_for
from r718_cycles.graphs import Graph
from r718_cycles.types import Conditions, Result, StatePoint

from api.schemas import (
    CriteriaResultOut,
    EdgeOut,
    FlowsOut,
    GraphOut,
    NodeOut,
    PositionOut,
    ResultOut,
    StatePointOut,
)
from api.topology import FAMILY_BY_TOPOLOGY, build_topology_spec

__all__ = [
    "FAMILY_BY_TOPOLOGY",
    "build_topology_spec",
    "criteria_to_json",
    "graph_to_json",
    "result_to_json",
    "topology_to_json",
]

# Roles whose stream flow is ambiguous at a junction (documented in contract.md).
BRANCH_ROLES: dict[str, frozenset[str]] = {
    "steam_jet_single": frozenset({"cond_outlet"}),
    "ejector_boost": frozenset({"cond_outlet"}),
}

_TWO_FLASH_FLOW = {
    "evap_outlet": "evaporator", "comp1_discharge": "evaporator",
    "tank1_liquid_out": "evaporator", "evap_inlet": "evaporator",
    "cond_outlet": "condenser", "tank1_inlet": "condenser",
    "tank1_vapor_out": "condenser", "comp2_discharge": "condenser",
}
_STEAM_FLOW = {
    "generator_outlet": "motive", "nozzle_exit": "motive", "pump_outlet": "motive",
    "evap_outlet": "suction", "evap_inlet": "suction",
    "mixing_section": "condenser", "ejector_outlet": "condenser",
}
_EJECTOR_EXP_FLOW = {
    "evap_outlet": "suction", "sep_liquid_out": "suction", "evap_inlet": "suction",
    "cond_outlet": "motive", "nozzle_exit": "motive",
    "sep_vapor_out": "motive", "comp_discharge": "motive",
}
_BOOST_FLOW = {
    "evap_outlet": "suction", "evap_inlet": "suction",
    "gen_outlet": "motive", "nozzle_exit": "motive", "pump_outlet": "motive",
    "mixing_section": "compressor", "ejector_outlet": "compressor",
    "comp_discharge": "compressor",
}
_TANK_INLET_RE = re.compile(r"^tank(\d+)_inlet$")
_TANK_LIQUID_RE = re.compile(r"^tank(\d+)_liquid_out$")
_TANK_VAPOR_RE = re.compile(r"^tank(\d+)_vapor_out$")
_COMP_RE = re.compile(r"^comp(\d+)_discharge$")


def _clean(value: float | None) -> float | None:
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _flow(result: Result, key: str) -> float | None:
    return _clean(result.mass_flows_kg_per_s.get(key))


def _state_mass_flow(result: Result, sp: StatePoint) -> float | None:
    """Mass flow of the stream at this state point (null at branch points)."""
    if sp.role in BRANCH_ROLES.get(result.topology_id, frozenset()):
        return None
    tid, role = result.topology_id, sp.role
    if tid in ("simple_stage", "two_stage_intercooler"):
        return _flow(result, "evaporator")
    if tid == "two_stage_flash_tank":
        key = _TWO_FLASH_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "steam_jet_single":
        key = _STEAM_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "ejector_expansion":
        if role in ("mixing_section", "ejector_outlet"):
            motive, suction = _flow(result, "motive"), _flow(result, "suction")
            return motive + suction if motive is not None and suction is not None else None
        key = _EJECTOR_EXP_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "ejector_boost":
        key = _BOOST_FLOW.get(role)
        return _flow(result, key) if key else None
    if tid == "n_stage_intercooler":
        return _flow(result, "m1") or _clean(result.mass_flow_kg_per_s)
    if tid == "n_stage_flash_cascade":
        n = max((int(k[1:]) for k in result.mass_flows_kg_per_s if k.startswith("m")), default=0)
        if role in ("evap_outlet", "evap_inlet"):
            return _flow(result, "m1")
        if role == "cond_outlet":
            return _flow(result, f"m{n}")  # condenser flow m_N (single stream to valve)
        if (m := _TANK_INLET_RE.match(role)) is not None:
            return _flow(result, f"m{int(m.group(1)) + 1}")
        if (m := _TANK_LIQUID_RE.match(role)) is not None:
            return _flow(result, f"m{m.group(1)}")
        if (m := _TANK_VAPOR_RE.match(role)) is not None:
            return _flow(result, f"m{int(m.group(1)) + 1}")
        if (m := _COMP_RE.match(role)) is not None:
            return _flow(result, f"m{m.group(1)}")
    return None


def _flows(result: Result, conditions: Conditions) -> FlowsOut:
    extras: dict[str, float] = {}
    if result.status != "ok":
        return FlowsOut(Q_evap_W=_clean(conditions.Q_evap_W))
    q_gen_raw = result.thermal_input_power_W
    q_gen = _clean(q_gen_raw) if q_gen_raw not in (None, 0.0) else None
    if result.topology_id == "steam_jet_single":
        w_comp, w_pump = None, _clean(result.electric_power_W)
    elif result.topology_id == "ejector_boost":
        w_comp = _clean(result.diagnostics.get("compressor_power_W"))
        w_pump = _clean(result.diagnostics.get("pump_power_W"))
    else:
        w_comp, w_pump = _clean(result.electric_power_W), None
    # Per-stage compressor powers from state points + stage flows.
    specs, _reason = stage_specs_for(result)
    if specs:
        by_role = {sp.role: sp for sp in result.state_points}
        for i, spec in enumerate(specs, start=1):
            inlet, discharge = by_role.get(spec.inlet_role), by_role.get(spec.discharge_role)
            flow = (result.mass_flow_kg_per_s if spec.flow_key is None
                    else result.mass_flows_kg_per_s.get(spec.flow_key))
            if inlet is not None and discharge is not None and flow is not None:
                extras[f"W_comp_{i}_W"] = float(flow) * (discharge.h_J_per_kg - inlet.h_J_per_kg)
    duties = list(result.stage_intercooler_duties_W)
    for i, duty in enumerate(duties, start=1):
        extras[f"Q_int_{i}_W"] = float(duty)
    return FlowsOut(
        Q_evap_W=_clean(conditions.Q_evap_W),
        Q_cond_W=_clean(result.condenser_duty_W),
        Q_gen_W=q_gen,
        W_comp_W=w_comp,
        W_pump_W=w_pump,
        Q_int_W=_clean(result.intercooler_duty_W),
        **extras,
    )


def result_to_json(result: Result, conditions: Conditions) -> ResultOut:
    """Serialize a cycle Result to contract v1.0 (pure; no recomputation)."""
    return ResultOut(
        topology_id=result.topology_id,
        status=result.status,
        reason=result.reason,
        warnings=list(result.warnings),
        cop_basis=result.cop_basis,
        COP=_clean(result.cop),
        electric_power_W=_clean(result.electric_power_W),
        thermal_input_W=_clean(result.thermal_input_power_W),
        mass_flows_kg_per_s={
            k: float(v) for k, v in result.mass_flows_kg_per_s.items() if math.isfinite(float(v))
        },
        state_points=[
            StatePointOut(
                index=sp.id, role=sp.role, label=sp.label,
                T_K=_clean(sp.T_K), P_Pa=_clean(sp.P_Pa), h_J_per_kg=_clean(sp.h_J_per_kg),
                s_J_per_kgK=_clean(sp.s_J_per_kgK), rho_kg_per_m3=_clean(sp.rho_kg_per_m3),
                x=_clean(sp.x), mass_flow_kg_per_s=_state_mass_flow(result, sp),
            )
            for sp in result.state_points
        ],
        stage_pressure_ratios=[float(v) for v in result.stage_pressure_ratios],
        stage_discharge_temperatures_K=[float(v) for v in result.stage_discharge_temperatures_K],
        stage_suction_volume_flows_m3_per_s=[float(v) for v in result.stage_suction_volume_flows_m3_per_s],
        stage_intercooler_duties_W=[float(v) for v in result.stage_intercooler_duties_W],
        intercooler_duty_W=_clean(result.intercooler_duty_W),
        suction_volume_flow_m3_per_s=_clean(result.suction_volume_flow_m3_per_s),
        pressure_ratio=_clean(result.pressure_ratio),
        discharge_temperature_K=_clean(result.discharge_temperature_K),
        diagnostics={k: _clean(v) for k, v in result.diagnostics.items()},
        parameters=dict(result.parameters_used),
        flows=_flows(result, conditions),
    )


def criteria_to_json(criteria: CriteriaResult) -> CriteriaResultOut:
    """Serialize a CriteriaResult (NaN/Inf values become null)."""
    values = {k: _clean(v) for k, v in criteria.values.items()}
    return CriteriaResultOut(
        values=values,
        reasons={k: r for k, r in criteria.reasons.items() if values.get(k) is None},
        warnings=list(criteria.warnings),
        cop_basis=criteria.cop_basis,
    )


def _edge_mass_flow(result: Result | None, mass_flow_key: str | None) -> float | None:
    if mass_flow_key is None or result is None:
        return None
    if mass_flow_key == "total":
        motive, suction = _flow(result, "motive"), _flow(result, "suction")
        return motive + suction if motive is not None and suction is not None else None
    return _flow(result, mass_flow_key)


def graph_to_json(graph: Graph, result: Result | None = None) -> GraphOut:
    """Serialize a core Graph, resolving edge mass flows from the Result.

    Without a result (graph requested before any simulation) the edge mass
    flows are null.
    """
    return GraphOut(
        topology_id=graph.topology_id,
        params_echo=dict(graph.params_echo),
        nodes=[
            NodeOut(
                id=n.id, type=n.type, label=n.label, stage=n.stage,
                editable_params=list(n.editable_params),
                position=PositionOut(x=n.position[0], y=n.position[1]),
            )
            for n in graph.nodes
        ],
        edges=[
            EdgeOut(
                id=e.id, source=e.source, target=e.target, kind=e.kind,  # type: ignore[arg-type]
                state_role=e.state_role, flow_key=e.flow_key,
                mass_flow_kg_per_s=_edge_mass_flow(result, e.mass_flow_key),
                label=e.label,
            )
            for e in graph.edges
        ],
    )


def topology_to_json(topology_id: str):
    """Serialize a TopologySpec (see api.topology.build_topology_spec)."""
    return build_topology_spec(topology_id)
