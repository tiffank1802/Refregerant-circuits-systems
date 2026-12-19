"""Shared value types: the Conditions/Result contract for every cycle.

Units are SI throughout (Rule #4): temperatures [K], pressures [Pa],
enthalpies [J/kg], entropies [J/(kg*K)], mass flows [kg/s], powers [W].
Field names carry their unit suffixes so the Step-5 JSON contract cannot be
misread.

Validation policy (agreed for Step 1):
- ``Conditions`` raises ``TypeError``/``ValueError`` only for programmer
  errors: wrong types (including ``bool``) and non-finite values.
- Physically infeasible but well-typed inputs (``T_cond <= T_evap``,
  ``Q_evap <= 0``) are *not* rejected here; cycles report them as
  ``Result(status="infeasible", ...)`` so parameter sweeps never crash.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass, field
from typing import Literal

Status = Literal["ok", "not_converged", "infeasible", "out_of_domain"]

CELSIUS_OFFSET_K = 273.15


def _check_number(name: str, value: object) -> float:
    """Return ``value`` as float, raising for programmer errors only."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite, got {result!r}")
    return result


@dataclass(frozen=True)
class Conditions:
    """Operating conditions shared by all cycles.

    Attributes:
        T_evap_K: Evaporating (suction saturation) temperature [K].
        T_cond_K: Condensing (discharge saturation) temperature [K].
        Q_evap_W: Required evaporator cooling duty [W].
        T_source_K: Optional driving-source temperature [K] (e.g. steam or
            heat-source temperature for thermal cycles). Unused by purely
            electric cycles in Step 1; echoed in ``Result.parameters_used``.
    """

    T_evap_K: float
    T_cond_K: float
    Q_evap_W: float
    T_source_K: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "T_evap_K", _check_number("T_evap_K", self.T_evap_K))
        object.__setattr__(self, "T_cond_K", _check_number("T_cond_K", self.T_cond_K))
        object.__setattr__(self, "Q_evap_W", _check_number("Q_evap_W", self.Q_evap_W))
        if self.T_source_K is not None:
            object.__setattr__(
                self, "T_source_K", _check_number("T_source_K", self.T_source_K)
            )

    @classmethod
    def from_celsius(
        cls,
        t_evap_c: float,
        t_cond_c: float,
        q_evap_w: float,
        t_source_c: float | None = None,
    ) -> Conditions:
        """Convenience constructor taking Celsius inputs (display/test use)."""
        _check_number("t_evap_c", t_evap_c)
        _check_number("t_cond_c", t_cond_c)
        _check_number("q_evap_w", q_evap_w)
        t_source_k = None
        if t_source_c is not None:
            t_source_k = _check_number("t_source_c", t_source_c) + CELSIUS_OFFSET_K
        return cls(
            T_evap_K=float(t_evap_c) + CELSIUS_OFFSET_K,
            T_cond_K=float(t_cond_c) + CELSIUS_OFFSET_K,
            Q_evap_W=float(q_evap_w),
            T_source_K=t_source_k,
        )


@dataclass(frozen=True)
class StatePoint:
    """One numbered state in a cycle (all SI)."""

    id: int
    label: str
    T_K: float
    P_Pa: float
    h_J_per_kg: float
    s_J_per_kgK: float
    rho_kg_per_m3: float
    x: float | None  # vapour quality; None for single-phase states
    role: str = ""  # stable machine-readable id, e.g. "comp1_discharge" (JSON contract)


@dataclass(frozen=True)
class Result:
    """Uniform result structure returned by every cycle (Rule #7).

    On any non-``ok`` status all numeric result fields are ``None`` and
    ``state_points`` is empty — a failed computation is never hidden behind
    a default number (Rule #5). ``reason`` explains the status.

    ``mass_flow_kg_per_s`` is the evaporator (primary) mass flow;
    ``mass_flows_kg_per_s`` carries every distinct stream flow by name.
    ``warnings`` holds non-fatal advisories on an otherwise ``ok`` result.
    ``StatePoint.role`` values are unique within a result and deterministic
    for a given topology (see each cycle module's naming scheme).
    """

    topology_id: str
    status: Status
    reason: str | None
    cop: float | None
    electric_power_W: float | None
    thermal_input_power_W: float | None
    mass_flow_kg_per_s: float | None
    condenser_duty_W: float | None
    suction_volume_flow_m3_per_s: float | None
    pressure_ratio: float | None
    discharge_temperature_K: float | None
    state_points: tuple[StatePoint, ...] = ()
    parameters_used: dict[str, float | None] = field(default_factory=dict)
    # --- Step 2 extensions (backward compatible; defaults keep Step 1 valid)
    warnings: tuple[str, ...] = ()
    stage_pressure_ratios: tuple[float, ...] = ()
    stage_discharge_temperatures_K: tuple[float, ...] = ()
    intercooler_duty_W: float | None = None
    mass_flows_kg_per_s: dict[str, float] = field(default_factory=dict)
    stage_suction_volume_flows_m3_per_s: tuple[float, ...] = ()
    stage_intercooler_duties_W: tuple[float, ...] = ()
    cop_basis: Literal["electric", "thermal", "hybrid"] = "electric"
    diagnostics: dict[str, float] = field(default_factory=dict)

    @property
    def COP(self) -> float | None:
        """Alias matching the conventional capitalisation."""
        return self.cop


@dataclass(frozen=True)
class ParameterSpec:
    """Metadata describing one user-editable cycle parameter (for Step 5 API)."""

    name: str
    unit: str
    minimum: float | None
    maximum: float | None
    description: str
    default: float | None = None  # None means: required, no invented default
