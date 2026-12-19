"""Shared helpers for cycle modules: validation and Result construction.

Validation policy (identical for every cycle, Step 1 decision):
- Wrong-typed parameters are programmer errors -> ``TypeError``.
- Physically infeasible numeric inputs -> ``Result(status="infeasible")``.
- Property-domain failures -> ``Result(status="out_of_domain")``.
Cycles therefore never raise for physics reasons, so sweeps cannot crash.
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping

from r718_cycles.props import FluidState
from r718_cycles.types import Conditions, Result, StatePoint, Status

# Water triple-point temperature [K]; liquid-vapour water does not exist below it.
TRIPLE_POINT_K = 273.16


def check_param_types(params: Mapping[str, object], allow_none: frozenset[str] = frozenset()) -> None:
    """Raise ``TypeError`` for non-numeric parameter values (programmer error)."""
    for key, value in params.items():
        if value is None and key in allow_none:
            continue
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(f"parameter {key!r} must be a real number, got {type(value).__name__}")


def eta_problem(params: Mapping[str, float]) -> str | None:
    """Return the infeasibility reason for ``eta_is``, or ``None`` if usable."""
    if "eta_is" not in params or params["eta_is"] is None:
        return "missing required parameter: eta_is"
    eta_is = float(params["eta_is"])
    if not math.isfinite(eta_is) or not (0.0 < eta_is <= 1.0):
        return f"eta_is must lie in (0, 1], got {eta_is!r}"
    return None


def conditions_problem(conditions: Conditions) -> str | None:
    """Return the infeasibility reason for ``conditions``, or ``None`` if usable."""
    if conditions.Q_evap_W <= 0.0:
        return f"Q_evap_W must be positive, got {conditions.Q_evap_W!r}"
    if conditions.T_cond_K <= conditions.T_evap_K:
        return (
            "T_cond_K must exceed T_evap_K "
            f"(got T_cond_K={conditions.T_cond_K!r}, T_evap_K={conditions.T_evap_K!r})"
        )
    return None


def triple_point_problem(conditions: Conditions) -> str | None:
    """Return the out-of-domain reason if below the water triple point.

    CoolProp silently extrapolates saturation properties below the triple
    point instead of raising (verified at 250 K), so cycles guard explicitly.
    """
    if conditions.T_evap_K < TRIPLE_POINT_K:
        return (
            f"T_evap_K={conditions.T_evap_K!r} is below the water triple point "
            f"({TRIPLE_POINT_K} K); liquid-vapour properties are undefined there"
        )
    return None


def parameters_used_dict(
    conditions: Conditions, params: Mapping[str, object]
) -> dict[str, float | None]:
    """Conditions echoed into a Result, plus numeric parameters actually used."""
    used: dict[str, float | None] = {
        "T_evap_K": conditions.T_evap_K,
        "T_cond_K": conditions.T_cond_K,
        "Q_evap_W": conditions.Q_evap_W,
        "T_source_K": conditions.T_source_K,
    }
    for key, value in params.items():
        if value is None:
            used[key] = None
        elif isinstance(value, numbers.Real) and not isinstance(value, bool):
            used[key] = float(value)
    return used


def failure_result(
    topology_id: str,
    conditions: Conditions,
    params: Mapping[str, object],
    status: Status,
    reason: str,
) -> Result:
    """Non-ok Result: all numeric fields None, no state points (Rule #5)."""
    return Result(
        topology_id=topology_id,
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
        parameters_used=parameters_used_dict(conditions, params),
    )


def to_state_point(point_id: int, label: str, state: FluidState) -> StatePoint:
    return StatePoint(
        id=point_id,
        label=label,
        T_K=state.T_K,
        P_Pa=state.P_Pa,
        h_J_per_kg=state.h_J_per_kg,
        s_J_per_kgK=state.s_J_per_kgK,
        rho_kg_per_m3=state.rho_kg_per_m3,
        x=state.x,
    )
