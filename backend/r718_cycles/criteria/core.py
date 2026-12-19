"""Cross-cycle criteria (Step 4a): exergy, primary energy, Carnot ratio,
compressor/ejector sizing. Pure functions over a cycle ``Result`` — no
pandas, no SciPy, properties only via ``PropertyBackend``. Uncomputable
values are ``None`` with a reason; physics never raises (invalid
``CriteriaParams`` are programmer errors and do raise).

Heat-exergy limitation: heat is assumed supplied isothermally at
``T_heat``. That overestimates the exergy input a little because the
liquid is preheated from pump-outlet temperature up to ``T_gen`` (part
of the duty is delivered below ``T_gen`` by any real source). Documented
limitation only; the formula is unchanged.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass, field

from r718_cycles.criteria.stage_map import stage_specs_for
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result


def _num(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite, got {result!r}")
    return result


@dataclass(frozen=True)
class CriteriaParams:
    """Required comparison inputs (no defaults except the heat source).

    These are not literature values: callers must supply them explicitly
    (fixtures in tests/examples are marked `# TODO: verify source`).
    """

    T0_K: float
    primary_energy_per_electric: float
    primary_energy_per_heat: float
    tip_speed_m_per_s: float
    work_coefficient: float
    heat_source_temperature_K: float | None = None

    def __post_init__(self) -> None:
        for name in (
            "T0_K", "primary_energy_per_electric", "primary_energy_per_heat",
            "tip_speed_m_per_s", "work_coefficient",
        ):
            object.__setattr__(self, name, _num(name, getattr(self, name)))
        if self.heat_source_temperature_K is not None:
            object.__setattr__(
                self, "heat_source_temperature_K",
                _num("heat_source_temperature_K", self.heat_source_temperature_K),
            )
            if self.heat_source_temperature_K <= 0.0:
                raise ValueError("heat_source_temperature_K must be positive")
        if self.T0_K <= 0.0:
            raise ValueError("T0_K must be positive")
        if self.primary_energy_per_electric <= 0.0:
            raise ValueError("primary_energy_per_electric must be > 0")
        if self.primary_energy_per_heat < 0.0:
            raise ValueError("primary_energy_per_heat must be >= 0")
        if self.tip_speed_m_per_s <= 0.0:
            raise ValueError("tip_speed_m_per_s must be > 0")
        if not (0.0 < self.work_coefficient <= 1.0):
            raise ValueError("work_coefficient must lie in (0, 1]")


@dataclass(frozen=True)
class CriteriaResult:
    """Criteria values by key; every ``None`` value has a reason."""

    values: dict[str, float | None]
    reasons: dict[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    cop_basis: str = "electric"


_VALUE_KEYS = (
    "cold_exergy_W", "electric_exergy_W", "heat_exergy_W", "exergy_efficiency",
    "primary_energy_W", "primary_cop", "carnot_ratio",
    "evaporator_vapor_volume_flow_m3_per_s_per_kW",
    "compressor_suction_volume_flow_m3_per_s_per_kW",
    "compressor_specific_work_total_J_per_kg", "n_wheels", "n_wheels_continuous",
    "tip_mach_first_wheel",
    "ejector_throat_area_m2_per_kW", "ejector_nozzle_exit_area_m2_per_kW",
    "ejector_mixing_area_m2_per_kW", "ejector_nozzle_exit_to_throat_ratio",
    "ejector_mixing_to_throat_ratio",
    "discharge_temperature_K", "pressure_ratio",
)
_COMPRESSOR_KEYS = (
    "compressor_suction_volume_flow_m3_per_s_per_kW",
    "compressor_specific_work_total_J_per_kg", "n_wheels", "n_wheels_continuous",
    "tip_mach_first_wheel",
)
_EJECTOR_KEYS = (
    "ejector_throat_area_m2_per_kW", "ejector_nozzle_exit_area_m2_per_kW",
    "ejector_mixing_area_m2_per_kW", "ejector_nozzle_exit_to_throat_ratio",
    "ejector_mixing_to_throat_ratio",
)
_PE_HEAT_ZERO_WARNING = "primary energy factor for heat is zero (free waste heat): primary COP reflects electric power only and must not be used alone"
_HEAT_CLAMP_WARNING = "heat source temperature at or below reference temperature; heat exergy clamped to zero"
_T0_ABOVE_COND_WARNING = "reference temperature T0 is above the condensing temperature; refrigeration exergy is evaluated relative to a sink hotter than the condenser"


def evaluate_criteria(
    result: Result,
    conditions: Conditions,
    params: CriteriaParams,
    backend: PropertyBackend | None = None,
) -> CriteriaResult:
    """Evaluate all Step 4a criteria for one cycle result.

    Formulas (per kW cooling; Q_evap = conditions duty): cold exergy
    ``Q_evap*(T0/T_evap-1)``; electric exergy = electric power; heat
    exergy ``Q_gen*(1-T0/T_heat)`` clamped at 0 (isothermal-supply
    limitation: see module docstring); exergy efficiency =
    cold/(electric+heat); primary energy ``P_el*pe_el+Q_gen*pe_heat``
    and its COP; Carnot ratio (electric COPs only); compressor sizing
    from per-stage works via ``criteria.stage_map`` (wheels
    ``ceil(w_k/(psi*u_tip^2))`` summed; first-wheel tip Mach from the
    backend sound speed — saturated vapour via PQ, superheated via PT,
    two-phase → None); ejector areas per kW from diagnostics.
    """
    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    values: dict[str, float | None] = {}
    reasons: dict[str, str] = {}
    warnings: list[str] = []

    def put(key: str, value: float | None, reason: str | None = None) -> None:
        values[key] = value
        if value is None:
            reasons[key] = reason or "not available for this cycle/parameters"
    if params.T0_K > conditions.T_cond_K:
        warnings.append(_T0_ABOVE_COND_WARNING)

    if result.status != "ok":
        for key in _VALUE_KEYS:
            put(key, None, f"cycle status is {result.status!r}: {result.reason}")
        return CriteriaResult(values, reasons, tuple(warnings), result.cop_basis)

    q_evap = conditions.Q_evap_W
    q_kw = q_evap / 1000.0
    t0, t_evap, t_cond = params.T0_K, conditions.T_evap_K, conditions.T_cond_K
    # --- exergy ----------------------------------------------------------
    cold_exergy = None
    if t0 <= t_evap:
        put("cold_exergy_W", None, f"T0_K ({t0!r}) <= T_evap_K ({t_evap!r}): no refrigeration exergy")
    else:
        cold_exergy = q_evap * (t0 / t_evap - 1.0)
        put("cold_exergy_W", cold_exergy)

    electric_exergy = result.electric_power_W
    put("electric_exergy_W", electric_exergy,
        None if electric_exergy is not None else "result has no electric power")

    q_gen = result.thermal_input_power_W
    heat_exergy: float | None = None
    if q_gen is None:
        put("heat_exergy_W", None, "result has no thermal input power")
    elif q_gen == 0.0:
        heat_exergy = 0.0
        put("heat_exergy_W", 0.0)
    else:
        t_heat = params.heat_source_temperature_K
        if t_heat is None:
            raw = result.parameters_used.get("T_gen_K")
            t_heat = float(raw) if isinstance(raw, numbers.Real) else None
        if t_heat is None:
            put("heat_exergy_W", None, "no heat-source temperature available (set heat_source_temperature_K or T_gen_K)")
        elif t_heat <= t0:
            heat_exergy = 0.0
            put("heat_exergy_W", 0.0)
            warnings.append(_HEAT_CLAMP_WARNING)
        else:
            heat_exergy = q_gen * (1.0 - t0 / t_heat)
            put("heat_exergy_W", heat_exergy)

    if cold_exergy is None:
        put("exergy_efficiency", None, "cold exergy not available")
    elif electric_exergy is None or heat_exergy is None:
        put("exergy_efficiency", None, "electric or heat exergy not available")
    else:
        denom = electric_exergy + heat_exergy
        put("exergy_efficiency", cold_exergy / denom if denom > 0.0 else None,
            None if denom > 0.0 else "exergy input is zero")
    # --- primary energy ----------------------------------------------------
    if params.primary_energy_per_heat == 0.0:
        warnings.append(_PE_HEAT_ZERO_WARNING)
    primary_energy: float | None = None
    if electric_exergy is None or q_gen is None:
        put("primary_energy_W", None, "electric/thermal power not available")
    else:
        primary_energy = electric_exergy * params.primary_energy_per_electric \
            + q_gen * params.primary_energy_per_heat
        put("primary_energy_W", primary_energy)
    if primary_energy is None:
        put("primary_cop", None, "primary energy not available")
    elif primary_energy == 0.0:
        put("primary_cop", None, "primary energy denominator is zero")
    else:
        put("primary_cop", q_evap / primary_energy)
    # --- Carnot ratio (electric COPs only) ---------------------------------
    if result.cop_basis != "electric":
        put("carnot_ratio", None,
            f"carnot_ratio is defined only for cop_basis='electric' (got {result.cop_basis!r})")
    elif result.cop is None:
        put("carnot_ratio", None, "result has no COP")
    elif t_cond <= t_evap:
        put("carnot_ratio", None, "T_cond_K <= T_evap_K: Carnot COP undefined")
    else:
        put("carnot_ratio", result.cop / (t_evap / (t_cond - t_evap)))
    # --- evaporator vapour volume (all cycles) -----------------------------
    by_role = {sp.role: sp for sp in result.state_points}
    evap_state = by_role.get("evap_outlet")
    if evap_state is None or result.mass_flow_kg_per_s is None or q_kw <= 0.0:
        put("evaporator_vapor_volume_flow_m3_per_s_per_kW", None,
            "no evap_outlet state or evaporator mass flow in result")
    else:
        put("evaporator_vapor_volume_flow_m3_per_s_per_kW",
            result.mass_flow_kg_per_s / evap_state.rho_kg_per_m3 / q_kw)
    # --- compressor size -----------------------------------------------------
    specs, map_reason = stage_specs_for(result)
    if specs is None:
        for key in _COMPRESSOR_KEYS:
            put(key, None, map_reason)
    else:
        stage_data: list[tuple] = []
        derivation_reason: str | None = None
        for spec in specs:
            inlet = by_role.get(spec.inlet_role)
            discharge = by_role.get(spec.discharge_role)
            flow = (result.mass_flow_kg_per_s if spec.flow_key is None
                    else result.mass_flows_kg_per_s.get(spec.flow_key))
            if inlet is None or discharge is None or flow is None:
                derivation_reason = (
                    f"missing state/flow for compressor stage "
                    f"({spec.inlet_role} -> {spec.discharge_role}, flow key {spec.flow_key!r})")
                break
            work = discharge.h_J_per_kg - inlet.h_J_per_kg
            if work <= 0.0:
                derivation_reason = f"non-positive specific work in stage {spec.discharge_role}"
                break
            stage_data.append((inlet, discharge, float(flow), work))
        if derivation_reason is not None:
            for key in _COMPRESSOR_KEYS:
                put(key, None, derivation_reason)
        else:
            denom_wheel = params.work_coefficient * params.tip_speed_m_per_s ** 2
            put("compressor_suction_volume_flow_m3_per_s_per_kW",
                stage_data[0][2] / stage_data[0][0].rho_kg_per_m3 / q_kw)
            put("compressor_specific_work_total_J_per_kg",
                sum(item[3] for item in stage_data))
            put("n_wheels", float(sum(math.ceil(item[3] / denom_wheel) for item in stage_data)))
            put("n_wheels_continuous", sum(item[3] / denom_wheel for item in stage_data))
            first_inlet = stage_data[0][0]
            if first_inlet.x is not None and first_inlet.x < 1.0:
                put("tip_mach_first_wheel", None,
                    f"first compressor inlet is two-phase (x={first_inlet.x!r}); no sound speed")
            else:
                try:
                    if first_inlet.x == 1.0:
                        a_sound = props.sound_speed("P", first_inlet.P_Pa, "Q", 1.0)
                    else:
                        a_sound = props.sound_speed("P", first_inlet.P_Pa, "T", first_inlet.T_K)
                    put("tip_mach_first_wheel", params.tip_speed_m_per_s / a_sound)
                except PropertyDomainError as exc:
                    put("tip_mach_first_wheel", None, f"sound speed unavailable: {exc}")
    # --- ejector size --------------------------------------------------------
    diag = result.diagnostics
    area_map = {
        "ejector_throat_area_m2_per_kW": "throat_area_m2",
        "ejector_nozzle_exit_area_m2_per_kW": "nozzle_exit_area_m2",
        "ejector_mixing_area_m2_per_kW": "mixing_area_m2",
        "ejector_nozzle_exit_to_throat_ratio": "nozzle_exit_to_throat_area_ratio",
        "ejector_mixing_to_throat_ratio": "mixing_to_throat_area_ratio",
    }
    for key, diag_key in area_map.items():
        if diag_key not in diag:
            put(key, None, "cycle has no ejector (no ejector diagnostics)")
        elif key.endswith("_per_kW"):
            put(key, diag[diag_key] / q_kw if q_kw > 0.0 else None,
                None if q_kw > 0.0 else "non-positive cooling duty")
        else:
            put(key, diag[diag_key])
    # --- pass-through ----------------------------------------------------------
    put("discharge_temperature_K", result.discharge_temperature_K,
        None if result.discharge_temperature_K is not None else "result has no discharge temperature")
    put("pressure_ratio", result.pressure_ratio,
        None if result.pressure_ratio is not None else "result has no pressure ratio")
    return CriteriaResult(values, reasons, tuple(warnings), result.cop_basis)


__all__ = ["CriteriaParams", "CriteriaResult", "evaluate_criteria"]
