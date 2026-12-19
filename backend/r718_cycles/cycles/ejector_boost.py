"""Compressor + ejector-boost hybrid cycle.

Generator motive vapour drives the ejector, which raises evaporator
vapour from P_evap to an intermediate compressor-suction pressure
P_mid; a compressor then takes the mixed stream to P_cond. Heat (Q_gen)
and work (compressor + pump) both contribute, so the headline COP is
electric-only (see warnings) and is not comparable with purely thermal
or purely electric COPs without a common criterion.

State points (contiguous 1..9; role ids are part of the JSON contract):

    1  evap_outlet      saturated vapour at P_evap (ejector suction)
    2  gen_outlet       motive stagnation state at P_gen
    3  nozzle_exit      motive jet after expansion to P_evap
    4  mixing_section   constant-pressure mixed static state at P_evap
    5  ejector_outlet   stagnation state at P_mid (compressor inlet)
    6  comp_discharge   compressor discharge at P_cond
    7  cond_outlet      saturated liquid at P_cond (splits here)
    8  pump_outlet      pumped condensate at P_gen (generator inlet)
    9  evap_inlet       isenthalpic valve from 7 to P_evap

Loop order: 1 + (2 -> 3) -> mixing -> 4 -> diffuser -> 5 -> compressor
-> 6 -> condenser -> 7; then 7 -> pump -> 8 -> generator -> 2 (motive
flow) and 7 -> valve -> 9 -> evaporator -> 1.

Assumptions (Rule #6): ejector model of ``components/ejector.py`` (HEM,
constant-pressure mixing with u_s = 0, caller-supplied efficiencies,
no choking constraint on w); saturated evaporator outlet and condenser
liquid outlet; isenthalpic valve; incompressible pump as in
``steam_jet``; state 5 enters the compressor as a stagnation state and
must be vapour (superheated or saturated) — a two-phase (or liquid)
state 5 is infeasible ("wet compression not modeled"), checked against
hg(P_mid) with the existing 1e-6 saturation tolerance as a numerical
guard. No pressure drops elsewhere. ``T_source_K`` unused (echoed).

w is solved so P_out(w) = P_mid with the shared log-w scan/bisection
helper (``cycles/_roots``; P_out decreases with w). Multiple roots are
counted in diagnostics and the highest electric COP is kept; wet roots
are excluded before selection. No root -> infeasible with counts.

Energy: ``Q_evap = m_s*(h_1-h_7)``, ``Q_gen = m_m*(h_2-h_8)``,
``W_comp = (1+w)*m_m*(h_6-h_5)``, ``W_pump = m_m*v_f*(P_gen-P_cond)/
eta_pump``, ``Q_cond = (1+w)*m_m*(h_6-h_7)``; balance
``Q_cond = Q_evap + Q_gen + W_comp + W_pump``. COP (electric only) is
``Q_evap/(W_comp+W_pump)`` with ``cop_basis="hybrid"``; thermal COP and
heat per kW cold are in diagnostics. Compressor suction volume flow
(state 5) is the Result field; ejector suction flow (state 1) is in
diagnostics. Areas are absolute at the given duty (3a/3b key names).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from r718_cycles.components.compressor import compress
from r718_cycles.components.ejector import HEM_WARNING, EjectorPoint, ejector_point, ejector_sections
from r718_cycles.cycles._roots import find_log_roots
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.cycles.two_stage_intercooler import SATURATION_TOL_K
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "ejector_boost"
WET_REASON = "wet compression not modeled"
HYBRID_COP_WARNING = (
    "COP counts electric power only; the heat input is not included: "
    "compare with a common criterion (exergy or primary energy)"
)
_REQUIRED = (
    "eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump",
    "T_gen_K", "P_mid_Pa",
)


@dataclass
class _Candidate:
    w: float
    point_outlet: FluidState
    comp_discharge: FluidState
    cop_electric: float


def run_ejector_boost(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Run the ejector-boost hybrid cycle. See module docstring.

    Required: ``eta_is``, ``eta_nozzle``, ``eta_mix``, ``eta_diffuser``,
    ``eta_pump``, ``T_gen_K``, ``P_mid_Pa``. Optional:
    ``motive_superheat_K`` (default 0.0).
    """
    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    for name in _REQUIRED:
        if name not in params or params[name] is None:
            return fail("infeasible", f"missing required parameter: {name}")
    for name in ("eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump"):
        eta = float(params[name])
        if not math.isfinite(eta) or not (0.0 < eta <= 1.0):
            return fail("infeasible", f"{name} must lie in (0, 1], got {eta!r}")
    superheat_raw = params.get("motive_superheat_K", 0.0)
    superheat = float(superheat_raw) if superheat_raw is not None else 0.0
    if not math.isfinite(superheat) or superheat < 0.0:
        return fail("infeasible", f"motive_superheat_K must be finite and >= 0, got {superheat!r}")
    t_gen = float(params["T_gen_K"])
    p_mid = float(params["P_mid_Pa"])
    if not math.isfinite(t_gen) or not math.isfinite(p_mid):
        return fail("infeasible", f"T_gen_K and P_mid_Pa must be finite (got {t_gen!r}, {p_mid!r})")
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    if conditions.T_evap_K < 273.16 or t_gen < 273.16:
        bad, value = ("T_evap_K", conditions.T_evap_K) if conditions.T_evap_K < 273.16 else ("T_gen_K", t_gen)
        return fail("out_of_domain", f"{bad}={value!r} is below the water triple point (273.16 K)")
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    eta_is, eta_nozzle = float(params["eta_is"]), float(params["eta_nozzle"])
    eta_mix, eta_diffuser = float(params["eta_mix"]), float(params["eta_diffuser"])
    eta_pump = float(params["eta_pump"])

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        p_gen = props.saturation_pressure(t_gen)
        if not (p_evap < p_mid < p_cond):
            return fail("infeasible", "P_mid_Pa must lie strictly between P_evap and P_cond "
                                     f"(got P_mid_Pa={p_mid!r}, P_evap={p_evap!r}, P_cond={p_cond!r})")
        if p_gen <= p_mid:
            return fail("infeasible", "generator pressure must exceed P_mid "
                                     f"(got P_gen={p_gen!r} <= P_mid_Pa={p_mid!r}); raise T_gen or lower P_mid")
        motive = (props.state("T", t_gen, "Q", 1.0) if superheat == 0.0
                  else props.state("P", p_gen, "T", t_gen + superheat))
        evap_out = props.state("T", conditions.T_evap_K, "Q", 1.0)
        cond_out = props.state("T", conditions.T_cond_K, "Q", 0.0)
        hg_mid = props.state("P", p_mid, "Q", 1.0).h_J_per_kg
        t_sat_mid = props.saturation_temperature(p_mid)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    cache: dict[float, EjectorPoint] = {}

    def evaluate(w: float) -> EjectorPoint:
        if w not in cache:
            cache[w] = ejector_point(props, motive.h_J_per_kg, p_gen, evap_out.h_J_per_kg,
                                     p_evap, w, eta_nozzle, eta_mix, eta_diffuser)
        return cache[w]

    def residual(w: float) -> float | None:
        point = evaluate(w)  # EjectorPoint; wet outlets still define P_out(w)
        return None if point.status != "ok" or point.P_out_Pa is None else point.P_out_Pa - p_mid

    scan = find_log_roots(residual)
    n_roots = len(scan.roots)
    if n_roots == 0:
        return fail("infeasible", "no entrainment-ratio root in (1e-3, 10] satisfying "
                                  f"P_out(w) = P_mid (valid scan points: {scan.n_valid}/{scan.n_scan}, roots found: 0)")

    v_f = 1.0 / cond_out.rho_kg_per_m3
    pump_specific = v_f * (p_gen - p_cond) / eta_pump
    candidates: list[_Candidate] = []
    n_wet = 0
    for w in scan.roots:
        point = evaluate(w)
        if point.status != "ok" or point.outlet_state is None:
            continue
        outlet = point.outlet_state
        if outlet.h_J_per_kg < hg_mid - SATURATION_TOL_K:
            n_wet += 1
            continue
        try:
            comp_out = compress(props, outlet, p_cond, eta_is)
        except PropertyDomainError:
            continue
        denom = (1.0 + w) * (comp_out.h_J_per_kg - outlet.h_J_per_kg) + pump_specific
        if denom <= 0.0:
            continue
        # COP per unit suction flow: Q_evap/m_s divided by (W_comp+W_pump)/m_s.
        cop_el = w * (evap_out.h_J_per_kg - cond_out.h_J_per_kg) / denom
        candidates.append(_Candidate(w, outlet, comp_out, cop_el))
    if not candidates:
        if n_wet == n_roots:
            return fail("infeasible", WET_REASON)
        return fail("infeasible", "no entrainment-ratio root in (1e-3, 10] satisfying "
                                  f"P_out(w) = P_mid (valid scan points: {scan.n_valid}/{scan.n_scan}, "
                                  f"roots found: {n_roots}, but no root gave a feasible dry compressor inlet)")
    best = max(candidates, key=lambda c: c.cop_electric)
    point = evaluate(best.w)
    outlet5 = best.point_outlet

    refrigerating_effect = evap_out.h_J_per_kg - cond_out.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail("infeasible", f"non-positive refrigerating effect = {refrigerating_effect!r} J/kg")
    m_suction = conditions.Q_evap_W / refrigerating_effect
    m_motive = m_suction / best.w
    m_compressor = m_motive + m_suction
    w_comp = m_compressor * (best.comp_discharge.h_J_per_kg - outlet5.h_J_per_kg)
    w_pump = m_motive * pump_specific
    electric_power = w_comp + w_pump
    if electric_power <= 0.0:
        return fail("infeasible", f"non-positive electric power = {electric_power!r} W")

    try:
        pump_out = props.state("P", p_gen, "H", cond_out.h_J_per_kg + pump_specific)
        evap_inlet = props.state("P", p_evap, "H", cond_out.h_J_per_kg)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))
    q_gen = m_motive * (motive.h_J_per_kg - pump_out.h_J_per_kg)
    if q_gen <= 0.0:
        return fail("infeasible", f"non-positive generator duty Q_gen = {q_gen!r} W")
    q_cond = m_compressor * (best.comp_discharge.h_J_per_kg - cond_out.h_J_per_kg)

    sections = ejector_sections(props, point, m_motive)
    if sections.status != "ok":
        return fail(sections.status, f"ejector sizing failed: {sections.reason}")

    compressor_suction_volume = m_compressor / outlet5.rho_kg_per_m3
    diagnostics: dict[str, float] = {
        "w_entrainment_ratio": best.w,
        "nozzle_exit_velocity_m_per_s": point.u_motive_m_per_s or 0.0,
        "mixing_velocity_m_per_s": point.u_mix_m_per_s or 0.0,
        "ejector_discharge_pressure_Pa": p_mid,
        "throat_area_m2": sections.throat_area_m2 or 0.0,
        "nozzle_exit_area_m2": sections.nozzle_exit_area_m2 or 0.0,
        "mixing_area_m2": sections.mixing_area_m2 or 0.0,
        "nozzle_exit_to_throat_area_ratio": sections.nozzle_exit_to_throat_ratio or 0.0,
        "mixing_to_throat_area_ratio": sections.mixing_to_throat_ratio or 0.0,
        "w_solver_iterations": float(scan.total_iterations),
        "discharge_to_evap_pressure_ratio": p_mid / p_evap,
        "pressure_lift_Pa": p_mid - p_evap,
        "n_roots": float(n_roots),
        "ejector_suction_volume_flow_m3_per_s": m_suction / evap_out.rho_kg_per_m3,
        "cop_thermal": conditions.Q_evap_W / q_gen,
        "heat_per_kW_cold": q_gen / conditions.Q_evap_W,
        "compressor_inlet_temperature_K": outlet5.T_K,
        "compressor_inlet_superheat_K": outlet5.T_K - t_sat_mid,
        "compressor_power_W": w_comp,
        "pump_power_W": w_pump,
        "compressor_specific_work_J_per_kg": best.comp_discharge.h_J_per_kg - outlet5.h_J_per_kg,
    }
    if point.x_nozzle_exit is not None:
        diagnostics["nozzle_exit_quality"] = point.x_nozzle_exit

    return Result(
        topology_id=TOPOLOGY_ID, status="ok", reason=None,
        cop=conditions.Q_evap_W / electric_power, cop_basis="hybrid",
        electric_power_W=electric_power, thermal_input_power_W=q_gen,
        mass_flow_kg_per_s=m_suction, condenser_duty_W=q_cond,
        suction_volume_flow_m3_per_s=compressor_suction_volume,
        pressure_ratio=p_cond / p_evap, discharge_temperature_K=best.comp_discharge.T_K,
        state_points=(
            to_state_point(1, "evaporator outlet / ejector suction", evap_out, "evap_outlet"),
            to_state_point(2, "generator outlet / motive nozzle inlet", motive, "gen_outlet"),
            to_state_point(3, "motive nozzle exit", _require(point.nozzle_exit_state), "nozzle_exit"),
            to_state_point(4, "mixing section (constant-pressure mixing)", _require(point.mixed_state), "mixing_section"),
            to_state_point(5, "ejector outlet / compressor inlet", outlet5, "ejector_outlet"),
            to_state_point(6, "compressor discharge / condenser inlet", best.comp_discharge, "comp_discharge"),
            to_state_point(7, "condenser outlet (splits to pump and valve)", cond_out, "cond_outlet"),
            to_state_point(8, "pump outlet / generator inlet", pump_out, "pump_outlet"),
            to_state_point(9, "expansion outlet / evaporator inlet", evap_inlet, "evap_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=(HEM_WARNING, HYBRID_COP_WARNING),
        stage_pressure_ratios=(p_cond / p_mid,),
        stage_discharge_temperatures_K=(best.comp_discharge.T_K,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"motive": m_motive, "suction": m_suction,
                              "compressor": m_compressor, "condenser": m_compressor},
        stage_suction_volume_flows_m3_per_s=(compressor_suction_volume,),
        stage_intercooler_duties_W=(),
        diagnostics=diagnostics,
    )


def _require(state: FluidState | None) -> FluidState:
    assert state is not None  # present by construction on ok ejector points
    return state


ejector_boost = run_ejector_boost
