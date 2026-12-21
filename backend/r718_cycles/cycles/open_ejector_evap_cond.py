"""Cycle ouvert R718 avec éjecteurs côté évaporateur et côté condenseur (SERENADE, fig. 11).

L'éjecteur côté évaporateur (alimenté par la pompe froide) pré-comprime la
vapeur de ``sep2`` (P_evap) vers ``sep1`` (P_d). Le compresseur mono-étage
comprime la vapeur de ``sep1`` jusqu'à ``P_comp_out < P_cond``. L'éjecteur côté
condenseur (alimenté par la pompe de boucle chaude à ``P_hot_loop``) aspire le
refoulement du compresseur à ``P_comp_out`` et le comprime jusqu'à ``P_cond``.

Points d'état (contigus 1..18 ; rôles = identifiants stables du contrat) :
1 `evap_outlet`, 2 `comp1_discharge`, 3 `evap_liquid_out`, 4 `cold_pump_outlet`,
5 `cold_load_outlet`, 6 `nozzle_exit`, 7 `mixing_section`, 8 `ejector_outlet`,
9 `sep1_vapor_out`, 10 `sep1_liquid_out`, 11 `sep1_return_inlet`,
12 `cond_outlet`, 13 `hot_pump_outlet`, 14 `hot_sink_outlet`, 15 `cond_inlet`,
16 `makeup_inlet`, 17 `cond_ejector_outlet`, 18 `cond_pump_outlet`.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.components.ejector import EjectorPoint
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

TOPOLOGY_ID = "open_ejector_evap_cond"
FLASHING_WARNING = "HEM assumed; non-equilibrium flashing not modeled"

_REQUIRED_PARAMS = (
    "T_cold_return_K",
    "T_hot_return_K",
    "P_cold_loop_Pa",
    "P_hot_loop_Pa",
    "eta_pump_cold",
    "eta_pump_hot",
)
_W_MIN, _W_MAX, _N_SCAN = 1e-4, 2.0, 48
_ROOT_REL_TOL, _ROOT_MAX_ITER = 1e-10, 200


def _require(state: FluidState | None) -> FluidState:
    assert state is not None
    return state


def run_open_ejector_evap_cond(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle ouvert avec éjecteurs côté évaporateur et condenseur (SERENADE, fig. 11).

    Rôle :
        À utiliser pour évaluer la configuration à deux éjecteurs (côté
        évaporateur et côté condenseur) en cycle ouvert à contact direct.

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : compresseur, éjecteur, et
        paramètres de boucles ouvertes (``T_cold_return_K``, ``T_hot_return_K``,
        ``P_cold_loop_Pa``, ``P_hot_loop_Pa``, ``eta_pump_cold``, ``eta_pump_hot``).

    Sorties (unités) :
        ``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
        ``COP cycle`` et puissances séparées dans ``diagnostics``, 18 points d'état.

    Équations :
        Éjecteur évaporateur (fermeture ``sep1``/``sep2``), éjecteur condenseur
        résolu par bissection sur ``P_comp_out`` tel que ``P_out = P_cond``,
        bilan global ``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot``.

    Hypothèses :
        Sorties saturées dans ``sep1``, ``sep2`` et le condenseur ; éjecteurs HEM ;
        pertes de charge internes nulles.

    Limites :
        Modèle stationnaire HEM non validé expérimentalement.

    Statuts :
        ``infeasible``, ``out_of_domain``, ``ok``.

    Références :
        Rapport ADEME/APRED SERENADE (2019), figure 11 (p. 19).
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

        state12 = props.state("T", conditions.T_cond_K, "Q", 0.0)
        w_p_hot_spec = (1.0 / state12.rho_kg_per_m3) * (p_hot_loop - p_cond) / eta_pump_hot
        state13 = props.state("P", p_hot_loop, "H", state12.h_J_per_kg + w_p_hot_spec)
        state14 = props.state("P", p_hot_loop, "T", t_hot_ret)
        state15 = props.state("P", p_cond, "H", state14.h_J_per_kg)
        state16 = props.state("P", p_evap, "H", state12.h_J_per_kg)
        state18 = state13
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    dh_cold_load = state5.h_J_per_kg - state4.h_J_per_kg
    if dh_cold_load <= 0.0:
        return fail("infeasible", f"non-positive cold-loop enthalpy rise h5-h4 = {dh_cold_load!r} J/kg")
    m_cold = conditions.Q_evap_W / dh_cold_load
    w_pump_cold = m_cold * w_p_cold_spec
    q_evap_net = conditions.Q_evap_W + w_pump_cold

    cache: dict[float, tuple[EjectorPoint, FluidState | None, FluidState | None, float | None, float | None]] = {}

    def evaluate_evap_ej(w: float):
        if w in cache:
            return cache[w]
        point = ej_spec.model.evaluate_point(
            props, state5.h_J_per_kg, p_cold_loop, state1.h_J_per_kg, p_evap, w, params
        )
        sep_v = sep_l = None
        x_sep = res = None
        if point.status == "ok" and point.P_out_Pa is not None and point.h0_mix_J_per_kg is not None and p_evap < point.P_out_Pa < p_cond:
            try:
                liq = props.state("P", point.P_out_Pa, "Q", 0.0)
                vap = props.state("P", point.P_out_Pa, "Q", 1.0)
                denom = vap.h_J_per_kg - liq.h_J_per_kg
                span = vap.h_J_per_kg - state12.h_J_per_kg
                if denom > 0.0 and span > 0.0:
                    x = (point.h0_mix_J_per_kg - liq.h_J_per_kg) / denom
                    if 0.0 < x < 1.0:
                        res = x * m_cold * (1.0 + w) - q_evap_net / span
                        sep_v, sep_l, x_sep = vap, liq, x
            except PropertyDomainError:
                pass
        cache[w] = (point, sep_v, sep_l, x_sep, res)
        return cache[w]

    scan = find_log_roots(
        lambda w: evaluate_evap_ej(w)[4],
        w_min=_W_MIN, w_max=_W_MAX, n_scan=_N_SCAN,
        rel_tol=_ROOT_REL_TOL, max_iter=_ROOT_MAX_ITER,
    )
    if not scan.roots:
        return fail("infeasible", "no entrainment-ratio root for evaporator ejector")

    w_ev = scan.roots[0]
    ev_point, state9, state10, x_sep1, _ = evaluate_evap_ej(w_ev)
    assert state9 is not None and state10 is not None and x_sep1 is not None
    p_d = ev_point.P_out_Pa
    assert p_d is not None
    m_vapor = x_sep1 * m_cold * (1.0 + w_ev)

    sections_ev = ej_spec.model.size_sections(props, ev_point, m_cold, params)
    if sections_ev.status != "ok":
        return fail(sections_ev.status, f"evaporator ejector sizing failed: {sections_ev.reason}")

    # Éjecteur condenseur : débit moteur m_cond_ej = m_hot (boucle chaude) ou débit suffisant.
    # On estime m_hot depuis le bilan global approximatif, puis on ajuste P_comp_out par bissection.
    dh_hot_vessel = state12.h_J_per_kg - state15.h_J_per_kg
    if dh_hot_vessel <= 0.0:
        return fail("infeasible", f"non-positive hot-loop enthalpy drop h12-h15 = {dh_hot_vessel!r} J/kg")
    m_hot_est = (conditions.Q_evap_W + w_pump_cold) / dh_hot_vessel
    w_cond_ej = m_vapor / m_hot_est

    def cond_ej_residual(p_comp: float) -> tuple[float | None, FluidState | None, EjectorPoint | None]:
        try:
            comp_out = comp_spec.model.compress(props, state9, p_comp, params)
            pt = ej_spec.model.evaluate_point(
                props, state18.h_J_per_kg, p_hot_loop, comp_out.h_J_per_kg, p_comp, w_cond_ej, params
            )
            if pt.status != "ok" or pt.P_out_Pa is None:
                return None, None, None
            return pt.P_out_Pa - p_cond, comp_out, pt
        except PropertyDomainError:
            return None, None, None

    lo, hi = p_d * 1.001, p_cond * 0.999
    r_lo = cond_ej_residual(lo)[0]
    r_hi = cond_ej_residual(hi)[0]
    if r_lo is None or r_hi is None or r_lo * r_hi > 0.0:
        # Repli : compression directe à P_cond si l'éjecteur condenseur ne peut pas atteindre P_cond
        p_comp_out = p_cond
        state2 = comp_spec.model.compress(props, state9, p_cond, params)
        cond_ej_pt = ej_spec.model.evaluate_point(
            props, state18.h_J_per_kg, p_hot_loop, state2.h_J_per_kg, p_cond, w_cond_ej, params
        )
        state17 = _require(cond_ej_pt.outlet_state) if cond_ej_pt.status == "ok" else state2
    else:
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            r_mid, _, _ = cond_ej_residual(mid)
            if r_mid is None:
                break
            if r_mid * r_lo <= 0.0:
                hi = mid
            else:
                lo = mid
                r_lo = r_mid
        p_comp_out = 0.5 * (lo + hi)
        _, state2_opt, cond_ej_pt_opt = cond_ej_residual(p_comp_out)
        assert state2_opt is not None and cond_ej_pt_opt is not None
        state2 = state2_opt
        state17 = _require(cond_ej_pt_opt.outlet_state)

    try:
        state11 = props.state("P", p_evap, "H", state10.h_J_per_kg)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    w_comp = m_vapor * (state2.h_J_per_kg - state9.h_J_per_kg)
    m_hot = (conditions.Q_evap_W + w_comp + w_pump_cold) / (state13.h_J_per_kg - state14.h_J_per_kg - w_p_hot_spec)
    w_pump_hot = m_hot * w_p_hot_spec
    w_pump_total = w_pump_cold + w_pump_hot
    electric_power = w_comp + w_pump_total
    q_cond = conditions.Q_evap_W + electric_power

    comp_suction_vol = m_vapor / state9.rho_kg_per_m3
    cop_cycle = conditions.Q_evap_W / w_comp
    cop_machine = conditions.Q_evap_W / electric_power

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=cop_machine,
        cop_basis="electric",
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m_vapor,
        condenser_duty_W=q_cond,
        suction_volume_flow_m3_per_s=comp_suction_vol,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=state2.T_K,
        state_points=(
            to_state_point(1, "sep2 vapor outlet / evap ejector suction", state1, "evap_outlet"),
            to_state_point(2, "compressor discharge / cond ejector suction", state2, "comp1_discharge"),
            to_state_point(3, "sep2 liquid outlet / cold pump suction", state3, "evap_liquid_out"),
            to_state_point(4, "cold pump outlet / cooling load inlet", state4, "cold_pump_outlet"),
            to_state_point(5, "cooling load outlet / evap ejector motive", state5, "cold_load_outlet"),
            to_state_point(6, "evap ejector nozzle exit", _require(ev_point.nozzle_exit_state), "nozzle_exit"),
            to_state_point(7, "evap ejector mixing section", _require(ev_point.mixed_state), "mixing_section"),
            to_state_point(8, "evap ejector outlet / sep1 inlet", _require(ev_point.outlet_state), "ejector_outlet"),
            to_state_point(9, "sep1 vapor outlet / compressor suction", state9, "sep1_vapor_out"),
            to_state_point(10, "sep1 liquid outlet / eV2 inlet", state10, "sep1_liquid_out"),
            to_state_point(11, "eV2 outlet / sep2 liquid return", state11, "sep1_return_inlet"),
            to_state_point(12, "condenser liquid outlet", state12, "cond_outlet"),
            to_state_point(13, "hot pump outlet / heat sink inlet", state13, "hot_pump_outlet"),
            to_state_point(14, "heat sink outlet / hot valve inlet", state14, "hot_sink_outlet"),
            to_state_point(15, "hot valve outlet / condenser spray inlet", state15, "cond_inlet"),
            to_state_point(16, "eV1 condensate makeup outlet / sep2 inlet", state16, "makeup_inlet"),
            to_state_point(17, "cond ejector outlet / condenser inlet", state17, "cond_ejector_outlet"),
            to_state_point(18, "cond pump outlet / cond ejector motive", state18, "cond_pump_outlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=(FLASHING_WARNING, *model_inactive_warnings(params, has_compressor=True, has_ejector=True)),
        stage_pressure_ratios=(p_comp_out / p_d,),
        stage_discharge_temperatures_K=(state2.T_K,),
        stage_suction_volume_flows_m3_per_s=(comp_suction_vol,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={
            "vapor": m_vapor,
            "cold_loop": m_cold,
            "suction": w_ev * m_cold,
            "ejector_total": m_cold * (1.0 + w_ev),
            "sep1_liquid": (1.0 - x_sep1) * m_cold * (1.0 + w_ev),
            "hot_loop": m_hot,
            "makeup": m_vapor,
        },
        diagnostics={
            "cop_cycle": cop_cycle,
            "cop_machine": cop_machine,
            "compressor_power_W": w_comp,
            "pump_power_W": w_pump_total,
            "cold_pump_power_W": w_pump_cold,
            "hot_pump_power_W": w_pump_hot,
            "w_entrainment_ratio": w_ev,
            "ejector_discharge_pressure_Pa": p_d,
            "pressure_lift_Pa": p_d - p_evap,
            "comp_discharge_pressure_Pa": p_comp_out,
        },
    )


open_ejector_evap_cond = run_open_ejector_evap_cond
