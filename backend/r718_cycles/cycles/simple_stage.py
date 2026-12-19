"""Single-stage vapour-compression cycle with water (R718).

Assumptions (documented per Rule #6):
- Evaporator outlet (state 1): saturated vapour at ``T_evap_K`` (x = 1).
- Condenser outlet (state 3): saturated liquid at ``T_cond_K`` (x = 0).
- Expansion valve: isenthalpic (``h4 = h3``), adiabatic, no work.
- Compressor: steady, adiabatic, constant isentropic efficiency ``eta_is``
  supplied by the caller (see ``components/compressor.py``); the compressor
  component's value is asserted by this module in no way (Rule #3).
- No pressure drops in heat exchangers or piping: each component sees the
  saturation pressure of its temperature level.
- Negligible kinetic/potential energy everywhere; steady state.
- ``T_source_K`` plays no role in this electric cycle (it is echoed in
  ``parameters_used`` for a uniform ``Conditions`` contract).
- Evaporating temperature below the water triple point is ``out_of_domain``:
  liquid-vapour water properties are undefined there, and CoolProp silently
  extrapolates saturation properties below the triple point instead of
  raising (verified at 250 K), so the guard is explicit here.
- ``thermal_input_power_W`` is ``0.0`` for this electric cycle.

State-point numbering: 1 = compressor suction / evaporator outlet,
2 = compressor discharge / condenser inlet, 3 = condenser outlet /
expansion inlet, 4 = expansion outlet / evaporator inlet.

Derived quantities: ``mdot = Q_evap / (h1 - h4)``; electric power
``W = mdot * (h2 - h1)``; ``COP = Q_evap / W``; suction volume flow
``mdot / rho1``; pressure ratio ``P_cond / P_evap`` (saturation pressures).

Failure handling: physically infeasible inputs return
``Result(status="infeasible", ...)`` and property-domain failures return
``Result(status="out_of_domain", ...)`` — this function does not raise for
either, so parameter sweeps over it never crash. Wrong-typed parameters are
programmer errors and raise ``TypeError``.
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping

from r718_cycles.components.compressor import compress, specific_work_J_per_kg
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, StatePoint, Status

TOPOLOGY_ID = "simple_stage"

# Water triple-point temperature [K]; below it liquid water does not exist.
TRIPLE_POINT_K = 273.16


def _parameters_used(conditions: Conditions, params: Mapping[str, float]) -> dict[str, float | None]:
    used: dict[str, float | None] = {
        "T_evap_K": conditions.T_evap_K,
        "T_cond_K": conditions.T_cond_K,
        "Q_evap_W": conditions.Q_evap_W,
        "T_source_K": conditions.T_source_K,
    }
    for key, value in params.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            continue  # wrong types are rejected by the caller check below
        used[key] = float(value)
    return used


def _failure(
    conditions: Conditions,
    params: Mapping[str, float],
    status: Status,
    reason: str,
) -> Result:
    return Result(
        topology_id=TOPOLOGY_ID,
        status=status,
        reason=reason,
        cop=None,
        electric_power_W=None,
        thermal_input_power_W=None,
        mass_flow_kg_per_s=None,
        condenser_duty_W=None,
        suction_volume_flow_m3_per_s=None,
        pressure_ratio=None,
        discharge_temperature_K=None,
        state_points=(),
        parameters_used=_parameters_used(conditions, params),
    )


def _to_state_point(point_id: int, label: str, state: FluidState, role: str = "") -> StatePoint:
    return StatePoint(
        id=point_id,
        label=label,
        role=role,
        T_K=state.T_K,
        P_Pa=state.P_Pa,
        h_J_per_kg=state.h_J_per_kg,
        s_J_per_kgK=state.s_J_per_kgK,
        rho_kg_per_m3=state.rho_kg_per_m3,
        x=state.x,
    )


def run_simple_stage(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Run the single-stage cycle. See the module docstring for assumptions.

    Required parameter: ``eta_is`` — compressor isentropic efficiency in
    ``(0, 1]`` (no default is invented; Rule #3).
    """
    # --- programmer-error check: parameter types ---------------------------
    for key, value in params.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(f"parameter {key!r} must be a real number, got {type(value).__name__}")

    # --- physically infeasible inputs: reported, never raised --------------
    if "eta_is" not in params:
        return _failure(conditions, params, "infeasible", "missing required parameter: eta_is")
    eta_is = float(params["eta_is"])
    if not math.isfinite(eta_is) or not (0.0 < eta_is <= 1.0):
        return _failure(
            conditions, params, "infeasible", f"eta_is must lie in (0, 1], got {eta_is!r}"
        )
    if conditions.Q_evap_W <= 0.0:
        return _failure(
            conditions,
            params,
            "infeasible",
            f"Q_evap_W must be positive, got {conditions.Q_evap_W!r}",
        )
    if conditions.T_cond_K <= conditions.T_evap_K:
        return _failure(
            conditions,
            params,
            "infeasible",
            "T_cond_K must exceed T_evap_K "
            f"(got T_cond_K={conditions.T_cond_K!r}, T_evap_K={conditions.T_evap_K!r})",
        )

    if conditions.T_evap_K < TRIPLE_POINT_K:
        return _failure(
            conditions,
            params,
            "out_of_domain",
            f"T_evap_K={conditions.T_evap_K!r} is below the water triple point "
            f"({TRIPLE_POINT_K} K); liquid-vapour properties are undefined there",
        )

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)

        state1 = props.state("T", conditions.T_evap_K, "Q", 1.0)  # saturated vapour
        state3 = props.state("T", conditions.T_cond_K, "Q", 0.0)  # saturated liquid
        state2 = compress(props, state1, p_cond, eta_is)
        state4 = props.state("P", p_evap, "H", state3.h_J_per_kg)  # isenthalpic flash
    except PropertyDomainError as exc:
        return _failure(conditions, params, "out_of_domain", str(exc))

    refrigerating_effect = state1.h_J_per_kg - state4.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return _failure(
            conditions,
            params,
            "infeasible",
            f"non-positive refrigerating effect h1-h4 = {refrigerating_effect!r} J/kg",
        )
    specific_work = specific_work_J_per_kg(state1, state2)
    if specific_work <= 0.0:
        return _failure(
            conditions,
            params,
            "infeasible",
            f"non-positive compressor specific work h2-h1 = {specific_work!r} J/kg",
        )

    mdot = conditions.Q_evap_W / refrigerating_effect
    electric_power = mdot * specific_work
    condenser_duty = mdot * (state2.h_J_per_kg - state3.h_J_per_kg)
    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=mdot,
        condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=mdot / state1.rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=state2.T_K,
        state_points=(
            _to_state_point(1, "compressor suction / evaporator outlet", state1, "evap_outlet"),
            _to_state_point(2, "compressor discharge / condenser inlet", state2, "comp1_discharge"),
            _to_state_point(3, "condenser outlet / expansion inlet", state3, "cond_outlet"),
            _to_state_point(4, "expansion outlet / evaporator inlet", state4, "evap_inlet"),
        ),
        parameters_used=_parameters_used(conditions, params),
        warnings=(),
        stage_pressure_ratios=(p_cond / p_evap,),
        stage_discharge_temperatures_K=(state2.T_K,),
        stage_suction_volume_flows_m3_per_s=(mdot / state1.rho_kg_per_m3,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"evaporator": mdot, "condenser": mdot},
    )


# Name matching the module/topology id, for import convenience.
simple_stage = run_simple_stage
