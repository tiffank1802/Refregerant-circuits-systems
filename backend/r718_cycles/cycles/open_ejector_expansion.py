"""Cycle ouvert R718 avec éjecteur en lieu et place du détendeur (SERENADE, fig. 13).

Le condensat saturé du condenseur (P_cond) alimente la tuyère motrice de
l'éjecteur à la place du détendeur, entraîne la vapeur de l'évaporateur
(P_evap), et décharge dans le séparateur ``sep`` à P_d > P_evap. La vapeur de
``sep`` est comprimée jusqu'au condenseur ; le liquide de ``sep`` retourne à
l'évaporateur via ``eV``. Les boucles froide et chaude sont à contact direct
avec leurs pompes de circulation.

Points d'état (contigus 1..15) :
1 `evap_outlet`, 2 `comp1_discharge`, 3 `evap_liquid_out`, 4 `cold_pump_outlet`,
5 `cold_load_outlet`, 6 `evap_inlet`, 7 `cond_outlet`, 8 `hot_pump_outlet`,
9 `hot_sink_outlet`, 10 `cond_inlet`, 11 `nozzle_exit`, 12 `mixing_section`,
13 `ejector_outlet`, 14 `sep_vapor_out`, 15 `sep_liquid_out`.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.components.ejector_models import resolve_ejector_model
from r718_cycles.cycles._roots import find_log_roots
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    model_inactive_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "open_ejector_expansion"
FLASHING_WARNING = "HEM assumed; non-equilibrium flashing not modeled"

_REQUIRED_PARAMS = (
    "T_cold_return_K",
    "T_hot_return_K",
    "P_cold_loop_Pa",
    "P_hot_loop_Pa",
    "eta_pump_cold",
    "eta_pump_hot",
)


def _require(state: FluidState | None) -> FluidState:
    assert state is not None
    return state


def run_open_ejector_expansion(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle ouvert avec éjecteur en lieu et place du détendeur (SERENADE, fig. 13).

    Rôle :
        À utiliser pour évaluer le remplacement du détendeur de retour condensat
        par un éjecteur diphasique en cycle ouvert à contact direct.

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : compresseur, éjecteur, boucles
        ouvertes (``T_cold_return_K``, ``T_hot_return_K``, ``P_cold_loop_Pa``,
        ``P_hot_loop_Pa``, ``eta_pump_cold``, ``eta_pump_hot``).

    Sorties (unités) :
        ``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
        ``COP cycle`` et puissances séparées dans ``diagnostics``, 15 points d'état.

    Équations :
        Fermeture séparateur ``x_sep(w) = 1 / (1 + w)`` ; bilan global
        ``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot``.

    Hypothèses :
        Sorties saturées ; éjecteur HEM (avertissement flashing) ; pertes de charge nulles.

    Limites :
        Modèle stationnaire HEM non validé expérimentalement.

    Statuts :
        ``infeasible``, ``out_of_domain``, ``ok``.

    Références :
        Rapport ADEME/APRED SERENADE (2019), figure 13 (p. 19).
    """
    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    comp_spec, comp_reason = resolve_compressor_model(params)
    if comp_reason is not None or comp_spec is None:
        return fail("infeasible", comp_reason or "invalid compressor_model")
    ej_spec, ej_reason = resolve_ejector_model(params)
    if ej_reason is not None or ej_spec is None:
        return fail("infeasible", ej_reason or "invalid ejector_model")
    if (reason := comp_spec.model.validate_params(params) or ej_spec.model.validate_params(params)) is not None:
        return fail("infeasible", reason)
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    for name in _REQUIRED_PARAMS:
        if name not in params or params[name] is None:
            return fail("infeasible", f"missing required parameter: {name}")
        if not math.isfinite(float(params[name])):
            return fail("infeasible", f"{name} must be finite, got {params[name]!r}")
    for name in ("eta_pump_cold", "eta_pump_hot"):
        eta_p = float(params[name])
        if not (0.0 < eta_p <= 1.0):
            return fail("infeasible", f"{name} must lie in (0, 1], got {eta_p!r}")

    t_cold_ret = float(params["T_cold_return_K"])
    t_hot_ret = float(params["T_hot_return_K"])
    p_cold_loop = float(params["P_cold_loop_Pa"])
    p_hot_loop = float(params["P_hot_loop_Pa"])
    eta_pump_cold = float(params["eta_pump_cold"])
    eta_pump_hot = float(params["eta_pump_hot"])

    if t_cold_ret <= conditions.T_evap_K:
        return fail("infeasible", f"T_cold_return_K ({t_cold_ret!r}) must exceed T_evap_K ({conditions.T_evap_K!r})")
    if t_hot_ret >= conditions.T_cond_K:
        return fail("infeasible", f"T_hot_return_K ({t_hot_ret!r}) must be below T_cond_K ({conditions.T_cond_K!r})")
    if (domain_reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", domain_reason)
    if t_hot_ret < 273.16:
        return fail("out_of_domain", f"T_hot_return_K={t_hot_ret!r} is below the water triple point (273.16 K)")

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        if p_cold_loop <= p_evap:
            return fail("infeasible", f"P_cold_loop_Pa ({p_cold_loop!r}) must exceed P_evap ({p_evap!r})")
        if p_hot_loop <= p_cond:
            return fail("infeasible", f"P_hot_loop_Pa ({p_hot_loop!r}) must exceed P_cond ({p_cond!r})")

        state1 = props.state("T", conditions.T_evap_K, "Q", 1.0)
        state3 = props.state("T", conditions.T_evap_K, "Q", 0.0)
        w_p_cold_spec = (1.0 / state3.rho_kg_per_m3) * (p_cold_loop - p_evap) / eta_pump_cold
        state4 = props.state("P", p_cold_loop, "H", state3.h_J_per_kg + w_p_cold_spec)
        state5 = props.state("P", p_cold_loop, "T", t_cold_ret)
        state6 = props.state("P", p_evap, "H", state5.h_J_per_kg)

        state7 = props.state("T", conditions.T_cond_K, "Q", 0.0)
        w_p_hot_spec = (1.0 / state7.rho_kg_per_m3) * (p_hot_loop - p_cond) / eta_pump_hot
        state8 = props.state("P", p_hot_loop, "H", state7.h_J_per_kg + w_p_hot_spec)
        state9 = props.state("P", p_hot_loop, "T", t_hot_ret)
        state10 = props.state("P", p_cond, "H", state9.h_J_per_kg)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    dh_cold_load = state5.h_J_per_kg - state4.h_J_per_kg
    if dh_cold_load <= 0.0:
        return fail("infeasible", f"non-positive cold-loop enthalpy rise h5-h4 = {dh_cold_load!r} J/kg")
    m_cold = conditions.Q_evap_W / dh_cold_load
    w_pump_cold = m_cold * w_p_cold_spec

    cache = {}
    def eval_ej(w: float):
        if w in cache:
            return cache[w]
        pt = ej_spec.model.evaluate_point(props, state7.h_J_per_kg, p_cond, state1.h_J_per_kg, p_evap, w, params)
        sv = sl = x_sep = None
        if pt.status == "ok" and pt.P_out_Pa is not None and pt.h0_mix_J_per_kg is not None:
            try:
                liq = props.state("P", pt.P_out_Pa, "Q", 0.0)
                vap = props.state("P", pt.P_out_Pa, "Q", 1.0)
                denom = vap.h_J_per_kg - liq.h_J_per_kg
                if denom > 0.0:
                    x = (pt.h0_mix_J_per_kg - liq.h_J_per_kg) / denom
                    if 0.0 < x < 1.0:
                        sv, sl, x_sep = vap, liq, x
            except PropertyDomainError:
                pass
        cache[w] = (pt, sv, sl, x_sep)
        return cache[w]

    scan = find_log_roots(
        lambda w: None if eval_ej(w)[3] is None else eval_ej(w)[3] - 1.0 / (1.0 + w),
        w_min=1e-3, w_max=10.0, n_scan=40, rel_tol=1e-10, max_iter=200,
    )
    if not scan.roots:
        return fail("infeasible", "no entrainment-ratio root satisfying separator closure")

    w = scan.roots[0]
    pt, state14, state15, _ = eval_ej(w)
    assert state14 is not None and state15 is not None
    p_d = pt.P_out_Pa
    assert p_d is not None

    state2 = comp_spec.model.compress(props, state14, p_cond, params)
    m_suction = (conditions.Q_evap_W + w_pump_cold) / (state1.h_J_per_kg - state15.h_J_per_kg)
    m_motive = m_suction / w
    w_comp = m_motive * (state2.h_J_per_kg - state14.h_J_per_kg)

    dh_hot_vessel = state7.h_J_per_kg - state10.h_J_per_kg
    if dh_hot_vessel <= 0.0:
        return fail("infeasible", f"non-positive hot-loop enthalpy drop h7-h10 = {dh_hot_vessel!r} J/kg")
    m_hot = m_motive * (state2.h_J_per_kg - state7.h_J_per_kg) / dh_hot_vessel
    w_pump_hot = m_hot * w_p_hot_spec
    w_pump_total = w_pump_cold + w_pump_hot
    electric_power = w_comp + w_pump_total
    q_cond = m_hot * (state8.h_J_per_kg - state9.h_J_per_kg)

    comp_suction_vol = m_motive / state14.rho_kg_per_m3
    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        cop_basis="electric",
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m_suction,
        condenser_duty_W=q_cond,
        suction_volume_flow_m3_per_s=comp_suction_vol,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=state2.T_K,
        state_points=(
            to_state_point(1, "evaporator vapor outlet / ejector suction", state1, "evap_outlet"),
            to_state_point(2, "compressor discharge / condenser inlet", state2, "comp1_discharge"),
            to_state_point(3, "evaporator liquid outlet / cold pump suction", state3, "evap_liquid_out"),
            to_state_point(4, "cold pump outlet / cooling load inlet", state4, "cold_pump_outlet"),
            to_state_point(5, "cooling load outlet / cold valve inlet", state5, "cold_load_outlet"),
            to_state_point(6, "cold valve outlet / evaporator spray inlet", state6, "evap_inlet"),
            to_state_point(7, "condenser liquid outlet (hot pump & ejector motive)", state7, "cond_outlet"),
            to_state_point(8, "hot pump outlet / heat sink inlet", state8, "hot_pump_outlet"),
            to_state_point(9, "heat sink outlet / hot valve inlet", state9, "hot_sink_outlet"),
            to_state_point(10, "hot valve outlet / condenser spray inlet", state10, "cond_inlet"),
            to_state_point(11, "motive nozzle exit", _require(pt.nozzle_exit_state), "nozzle_exit"),
            to_state_point(12, "mixing section", _require(pt.mixed_state), "mixing_section"),
            to_state_point(13, "ejector outlet / sep inlet", _require(pt.outlet_state), "ejector_outlet"),
            to_state_point(14, "sep vapor outlet / compressor suction", state14, "sep_vapor_out"),
            to_state_point(15, "sep liquid outlet / evaporator return", state15, "sep_liquid_out"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=(FLASHING_WARNING, *model_inactive_warnings(params, has_compressor=True, has_ejector=True)),
        stage_pressure_ratios=(p_cond / p_d,),
        stage_discharge_temperatures_K=(state2.T_K,),
        stage_suction_volume_flows_m3_per_s=(comp_suction_vol,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={
            "vapor": m_suction,
            "suction": m_suction,
            "motive": m_motive,
            "cold_loop": m_cold,
            "hot_loop": m_hot,
        },
        diagnostics={
            "cop_cycle": conditions.Q_evap_W / w_comp,
            "cop_machine": conditions.Q_evap_W / electric_power,
            "compressor_power_W": w_comp,
            "pump_power_W": w_pump_total,
            "cold_pump_power_W": w_pump_cold,
            "hot_pump_power_W": w_pump_hot,
            "w_entrainment_ratio": w,
            "ejector_discharge_pressure_Pa": p_d,
            "pressure_lift_Pa": p_d - p_evap,
        },
    )


open_ejector_expansion = run_open_ejector_expansion
