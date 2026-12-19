"""Ejector expansion refrigeration cycle (EERC) with a separator.

Condenser liquid expands through the ejector nozzle as the motive flow,
entrains evaporator vapour, and the diffuser raises the pressure to a
separator pressure P_d. Saturated vapour from the separator is compressed
to condensing pressure; saturated liquid is throttled to the evaporator.

State points (contiguous 1..9; role ids are part of the JSON contract):
1 evap_outlet (sat. vapour, suction), 2 comp_discharge,
3 cond_outlet (sat. liquid, motive inlet), 4 nozzle_exit,
5 mixing_section, 6 ejector_outlet (stagnation at P_d, two-phase),
7 sep_vapor_out, 8 sep_liquid_out, 9 evap_inlet (valve from 8).
Loop: 3->4->(mix 1)->5->6->separator->7->compressor->2->condenser->3,
and 8->9->evaporator->1.

Assumptions (Rule #6): ejector model of ``components/ejector.py`` (HEM,
constant-pressure mixing, u_s = 0, caller-supplied efficiencies; the
warning is the flashing variant below); complete separation (vapour
flow = compressor/motive flow m_m, liquid = suction flow m_s);
saturated evaporator/condenser outlets; isenthalpic valve; constant
``eta_is`` compressor; no pressure drops. ``T_source_K`` unused.

Closure: separator quality must equal x_sep = m_m/(m_m+m_s) = 1/(1+w).
For given w, ejector_point gives P_d and h0_mix, hence x_sep(w) from
hf/hg at P_d; residual r(w) = x_sep(w) - 1/(1+w) is solved over
w in (1e-3, 10] by a 40-point log scan plus bisection in log(w)
(relative tol ~1e-10, max 200 iterations per root). Scan points that are
not ok or have x_sep outside (0, 1) are excluded, never interpolated
through. Multiple roots are counted in diagnostics; the highest-COP
root is kept. No feasible root -> infeasible, reason includes the
valid-point and root counts. Closure implies
w = (hg(P_d) - h_3)/(h_1 - hf(P_d)).

Energy: ``Q_evap = m_s*(h_1-h_8)`` (h_9 = h_8), ``W = m_m*(h_2-h_7)``,
``Q_cond = m_m*(h_2-h_3)``, balance ``Q_cond = Q_evap + W``.
Electric COP ``Q_evap/W``. Diagnostics use the same key names/units as
``steam_jet_single`` (absolute areas at the given duty) plus separator
quantities; ``Result.suction_volume_flow`` is the compressor suction
flow at state 7. ``stage_pressure_ratios = (P_cond/P_d,)``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from r718_cycles.components.compressor import compress
from r718_cycles.components.ejector import EjectorPoint, ejector_point, ejector_sections
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "ejector_expansion"
FLASHING_WARNING = "HEM assumed; non-equilibrium flashing not modeled"

_W_MIN, _W_MAX, _N_SCAN = 1e-3, 10.0, 40  # w_max: documented cap (realistic w << 10)
_ROOT_REL_TOL, _ROOT_MAX_ITER = 1e-10, 200  # log(w) width ~ relative tol on w
_NO_ROOT = "no entrainment-ratio root in (1e-3, 10] satisfying separator closure"
_REQUIRED_ETAS = ("eta_is", "eta_nozzle", "eta_mix", "eta_diffuser")


@dataclass
class _Candidate:
    w: float
    point: EjectorPoint
    sep_vapor: FluidState
    sep_liquid: FluidState
    x_sep: float
    comp_discharge: FluidState
    cop: float


def _require(state: FluidState | None) -> FluidState:
    assert state is not None  # present by construction on ok ejector points
    return state


def run_ejector_expansion(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Run the ejector expansion cycle. See module docstring for assumptions.

    Required: ``eta_is``, ``eta_nozzle``, ``eta_mix``, ``eta_diffuser``
    (each in (0, 1], no defaults).
    """
    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    for name in _REQUIRED_ETAS:
        if name not in params or params[name] is None:
            return fail("infeasible", f"missing required parameter: {name}")
        eta = float(params[name])
        if not math.isfinite(eta) or not (0.0 < eta <= 1.0):
            return fail("infeasible", f"{name} must lie in (0, 1], got {eta!r}")
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)
    eta_is, eta_nozzle = float(params["eta_is"]), float(params["eta_nozzle"])
    eta_mix, eta_diffuser = float(params["eta_mix"]), float(params["eta_diffuser"])

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        evap_out = props.state("T", conditions.T_evap_K, "Q", 1.0)  # state 1
        cond_out = props.state("T", conditions.T_cond_K, "Q", 0.0)  # state 3
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    cache: dict[float, tuple[EjectorPoint, FluidState | None, FluidState | None, float | None]] = {}

    def evaluate(w: float) -> tuple[EjectorPoint, FluidState | None, FluidState | None, float | None]:
        """(point, sep_vapor, sep_liquid, x_sep); sep/x are None when invalid."""
        if w in cache:
            return cache[w]
        point = ejector_point(props, cond_out.h_J_per_kg, p_cond, evap_out.h_J_per_kg,
                              p_evap, w, eta_nozzle, eta_mix, eta_diffuser)
        sep_vapor = sep_liquid = None
        x_sep = None
        if point.status == "ok" and point.P_out_Pa is not None and point.h0_mix_J_per_kg is not None:
            try:
                liquid = props.state("P", point.P_out_Pa, "Q", 0.0)
                vapor = props.state("P", point.P_out_Pa, "Q", 1.0)
                denom = vapor.h_J_per_kg - liquid.h_J_per_kg
                if denom > 0.0:
                    x = (point.h0_mix_J_per_kg - liquid.h_J_per_kg) / denom
                    if 0.0 < x < 1.0:
                        sep_vapor, sep_liquid, x_sep = vapor, liquid, x
            except PropertyDomainError:
                pass
        cache[w] = (point, sep_vapor, sep_liquid, x_sep)
        return cache[w]

    def residual(w: float) -> float | None:
        x_sep = evaluate(w)[3]
        return None if x_sep is None else x_sep - 1.0 / (1.0 + w)

    scan_w = [math.exp(math.log(_W_MIN) + i * (math.log(_W_MAX) - math.log(_W_MIN)) / (_N_SCAN + 1))
              for i in range(1, _N_SCAN + 1)]
    scan_r = [residual(w) for w in scan_w]
    n_valid = sum(1 for r in scan_r if r is not None)

    roots_w: list[float] = [w for w, r in zip(scan_w, scan_r, strict=True) if r == 0.0]
    total_iterations = 0
    for i in range(_N_SCAN - 1):
        r_lo, r_hi = scan_r[i], scan_r[i + 1]
        if r_lo is None or r_hi is None or r_lo == 0.0 or r_hi == 0.0 or (r_lo < 0.0) == (r_hi < 0.0):
            continue
        lo, hi = math.log(scan_w[i]), math.log(scan_w[i + 1])
        for _ in range(_ROOT_MAX_ITER):
            total_iterations += 1
            mid = 0.5 * (lo + hi)
            r_mid = residual(math.exp(mid))
            if r_mid is not None and (r_mid < 0.0) == (r_lo < 0.0):
                lo = mid
            else:  # sign change, exact zero, or excluded invalid point
                hi = mid
            if hi - lo <= _ROOT_REL_TOL:
                break
        roots_w.append(math.exp(0.5 * (lo + hi)))

    roots_w.sort()
    unique_roots: list[float] = []
    for w in roots_w:
        if not unique_roots or abs(math.log(w / unique_roots[-1])) > 1e-7:
            unique_roots.append(w)
    n_roots = len(unique_roots)
    if n_roots == 0:
        return fail("infeasible", f"{_NO_ROOT} (valid scan points: {n_valid}/{_N_SCAN}, roots found: 0)")

    candidates: list[_Candidate] = []
    for w in unique_roots:
        point, sep_vapor, sep_liquid, x_sep = evaluate(w)
        if point.status != "ok" or sep_vapor is None or sep_liquid is None or x_sep is None:
            continue
        try:
            comp_out = compress(props, sep_vapor, p_cond, eta_is)
        except PropertyDomainError:
            continue
        denom = comp_out.h_J_per_kg - sep_vapor.h_J_per_kg
        if denom > 0.0:
            cop = w * (evap_out.h_J_per_kg - sep_liquid.h_J_per_kg) / denom
            candidates.append(_Candidate(w, point, sep_vapor, sep_liquid, x_sep, comp_out, cop))
    if not candidates:
        return fail("infeasible", f"{_NO_ROOT} (valid scan points: {n_valid}/{_N_SCAN}, "
                                  f"roots found: {n_roots}, but no root gave a feasible compressor state)")
    best = max(candidates, key=lambda c: c.cop)
    point, sep_vapor, sep_liquid = best.point, best.sep_vapor, best.sep_liquid
    p_d = point.P_out_Pa
    assert p_d is not None

    refrigerating_effect = evap_out.h_J_per_kg - sep_liquid.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail("infeasible", f"non-positive refrigerating effect h1-h8 = {refrigerating_effect!r} J/kg")
    m_suction = conditions.Q_evap_W / refrigerating_effect
    m_motive = m_suction / best.w
    electric_power = m_motive * (best.comp_discharge.h_J_per_kg - sep_vapor.h_J_per_kg)
    if electric_power <= 0.0:
        return fail("infeasible", f"non-positive compressor power W = {electric_power!r} W")
    condenser_duty = m_motive * (best.comp_discharge.h_J_per_kg - cond_out.h_J_per_kg)

    sections = ejector_sections(props, point, m_motive)
    if sections.status != "ok":
        return fail(sections.status, f"ejector sizing failed: {sections.reason}")
    try:
        evap_inlet = props.state("P", p_evap, "H", sep_liquid.h_J_per_kg)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    compressor_suction_volume = m_motive / sep_vapor.rho_kg_per_m3
    diagnostics: dict[str, float] = {
        "w_entrainment_ratio": best.w,
        "nozzle_exit_velocity_m_per_s": point.u_motive_m_per_s or 0.0,
        "mixing_velocity_m_per_s": point.u_mix_m_per_s or 0.0,
        "ejector_discharge_pressure_Pa": p_d,
        "throat_area_m2": sections.throat_area_m2 or 0.0,
        "nozzle_exit_area_m2": sections.nozzle_exit_area_m2 or 0.0,
        "mixing_area_m2": sections.mixing_area_m2 or 0.0,
        "nozzle_exit_to_throat_area_ratio": sections.nozzle_exit_to_throat_ratio or 0.0,
        "mixing_to_throat_area_ratio": sections.mixing_to_throat_ratio or 0.0,
        "w_solver_iterations": float(total_iterations),
        "separator_quality": best.x_sep,
        "discharge_to_evap_pressure_ratio": p_d / p_evap,
        "pressure_lift_Pa": p_d - p_evap,
        "n_roots": float(n_roots),
        "ejector_suction_volume_flow_m3_per_s": m_suction / evap_out.rho_kg_per_m3,
    }
    if point.x_nozzle_exit is not None:
        diagnostics["nozzle_exit_quality"] = point.x_nozzle_exit

    return Result(
        topology_id=TOPOLOGY_ID, status="ok", reason=None,
        cop=conditions.Q_evap_W / electric_power, cop_basis="electric",
        electric_power_W=electric_power, thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m_suction, condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=compressor_suction_volume,
        pressure_ratio=p_cond / p_evap, discharge_temperature_K=best.comp_discharge.T_K,
        state_points=(
            to_state_point(1, "evaporator outlet / ejector suction", evap_out, "evap_outlet"),
            to_state_point(2, "compressor discharge / condenser inlet", best.comp_discharge, "comp_discharge"),
            to_state_point(3, "condenser outlet / ejector motive inlet", cond_out, "cond_outlet"),
            to_state_point(4, "motive nozzle exit", _require(point.nozzle_exit_state), "nozzle_exit"),
            to_state_point(5, "mixing section (constant-pressure mixing)", _require(point.mixed_state), "mixing_section"),
            to_state_point(6, "ejector outlet (separator inlet)", _require(point.outlet_state), "ejector_outlet"),
            to_state_point(7, "separator vapor outlet / compressor suction", sep_vapor, "sep_vapor_out"),
            to_state_point(8, "separator liquid outlet", sep_liquid, "sep_liquid_out"),
            to_state_point(9, "expansion outlet / evaporator inlet", evap_inlet, "evap_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=(FLASHING_WARNING,),
        stage_pressure_ratios=(p_cond / p_d,),
        stage_discharge_temperatures_K=(best.comp_discharge.T_K,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"motive": m_motive, "suction": m_suction, "condenser": m_motive},
        stage_suction_volume_flows_m3_per_s=(compressor_suction_volume,),
        stage_intercooler_duties_W=(),
        diagnostics=diagnostics,
    )


ejector_expansion = run_ejector_expansion
