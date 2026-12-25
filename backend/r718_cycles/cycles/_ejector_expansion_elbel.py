"""Branche Elbel 0D TESPy (``Elbel0DEjector``) pour le cycle ``ejector_expansion``.

Résout le cycle de détente à éjecteur (EERC) avec séparateur lorsque le
composant éjecteur sélectionné est ``Elbel0DEjector`` (``ejector_model = 1``,
identifiant ``elbel_0d`` dans ``TESPY_EJECTOR_COMPONENTS``). Le modèle 0D
d'Elbel en forme produit détermine la pression de sortie ``p_d`` pour chaque
taux d'entraînement ``w`` ; la fermeture du séparateur ``(E19)`` fixe ``w``,
et la garde de seconde loi vérifie l'entropie du flux mélangé.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from scipy.optimize import brentq

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.components.ejector_tespy import (
    ELBEL_0D_MODEL_ID,
    EjectorModelDomainError,
    get_tespy_ejector_component,
)
from r718_cycles.cycles._roots import find_log_roots
from r718_cycles.cycles.common import (
    conditions_problem,
    failure_result,
    inactive_param_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "ejector_expansion"
ELBEL_0D_WARNING = (
    "Elbel 0D TESPy ejector (Elbel0DEjector) assumed; non-equilibrium flashing "
    "not modeled; 1D ejector section areas not computed"
)
_SECOND_LAW_REL_TOL = 1e-9
_W_MIN, _W_MAX, _N_SCAN = 1e-3, 10.0, 24
_ROOT_REL_TOL, _ROOT_MAX_ITER = 1e-9, 60
_NO_ROOT = "no entrainment-ratio root in (1e-3, 10] satisfying separator closure"


def _elbel_ejector_instance(eta_elbel: float):
    """Instancie et paramètre ``Elbel0DEjector`` depuis le registre TESPy."""
    cls = get_tespy_ejector_component(ELBEL_0D_MODEL_ID)
    ej = cls("ejector_expansion_elbel0d")
    ej.set_attr(eta=eta_elbel)
    return ej


def run_ejector_expansion_elbel(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle ``ejector_expansion`` avec le composant ``Elbel0DEjector``.

    Rôle :
    À utiliser lorsque ``ejector_model = 1`` sur ``ejector_expansion`` pour
    résoudre le cycle de détente à éjecteur avec la corrélation 0D d'Elbel
    en forme produit, la fermeture du séparateur et la garde de seconde loi,
    en renvoyant un ``Result`` conforme au contrat JSON.

    Entrées (unités) :
    ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis),
    ``eta_elbel`` (1 dans [0, 1], requis), ``ejector_model`` (= 1) ;
    ``backend`` optionnel (``PropertyBackend``).

    Sorties (unités) :
    ``Result`` (SI) : COP électrique (1), puissance compresseur (W),
    ``Q_cond`` (W), débits (kg/s), 9 points d'état contigus 1..9 et
    diagnostics (w, p_d, lift, x_sep, n_roots, compressor_power_W) ;
    hors ``ok``, tous les champs numériques sont ``None`` (règle n°5).

    Équations :
    Forme produit d'Elbel 0D ``eta*(h_m - h(p_d, s_m)) - w*(h(p_d, s_s) - h_s) = 0``
    (cohérente avec ``Elbel0DEjector.model_pressure_func``) ; garde de seconde
    loi ``(1+w)*s_out >= s_m + w*s_s`` ; fermeture séparateur ``x_sep(w) = 1/(1+w)`` ;
    bilans ``Q_evap = m_s*(h_1 - h_8)``, ``W = m_m*(h_2 - h_7)``,
    ``Q_cond = m_m*(h_2 - h_3)``.

    Hypothèses :
    Composant ``Elbel0DEjector`` du registre ``TESPY_EJECTOR_COMPONENTS`` ;
    liquide moteur saturé à ``T_cond`` ; vapeur aspirée saturée à ``T_evap`` ;
    séparation complète ; détente isenthalpique ; compresseur à ``eta_is``
    constant ; pas d'aires de sections 1D pour Elbel 0D.

    Limites :
    Pas de géométrie 1D de tuyère (sections non calculées, rapportées nulles
    dans les critères avec raison explicite) ; flashing hors équilibre non
    modélisé.

    Statuts :
    ``ok``, ``infeasible`` (paramètre manquant/invalide, violation de seconde
    loi ou absence de racine faisable), ``out_of_domain`` (sous le point
    triple ou erreur ``PropertyBackend``) ; ``TypeError`` pour mauvais type.

    Références :
    ``components/ejector_tespy/elbel_0d.py`` ; Elbel & Hrnjak (2008),
    ``# TODO: verify source`` ; ``docs/ejector_model.md`` (E19).
    """
    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    comp_spec, comp_reason = resolve_compressor_model(params)
    if comp_reason is not None or comp_spec is None:
        return fail("infeasible", comp_reason or "invalid compressor_model")
    if (reason := comp_spec.model.validate_params(params)) is not None:
        return fail("infeasible", reason)
    if "eta_elbel" not in params or params["eta_elbel"] is None:
        return fail("infeasible", "missing required parameter: eta_elbel")
    eta_elbel = float(params["eta_elbel"])
    if not math.isfinite(eta_elbel) or not (0.0 <= eta_elbel <= 1.0):
        return fail("infeasible", f"eta_elbel must lie in [0, 1], got {eta_elbel!r}")
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    try:
        _elbel_ejector_instance(eta_elbel)
    except (KeyError, ValueError, EjectorModelDomainError) as exc:
        return fail("infeasible", f"Elbel0DEjector setup failed: {exc}")

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        evap_out = props.state("T", conditions.T_evap_K, "Q", 1.0)
        cond_out = props.state("T", conditions.T_cond_K, "Q", 0.0)
        s_m, h_m = cond_out.s_J_per_kgK, cond_out.h_J_per_kg
        s_s, h_s = evap_out.s_J_per_kgK, evap_out.h_J_per_kg
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    log_p_evap, log_p_cond = math.log(p_evap), math.log(p_cond)

    def solve_pd(w: float) -> float | None:
        """Résout la pression de sortie p_d dans (p_evap, p_cond) par Elbel 0D."""
        def residual_p(log_p: float) -> float:
            pd_val = math.exp(log_p)
            hm_is = props.h("P", pd_val, "S", s_m)
            hs_is = props.h("P", pd_val, "S", s_s)
            return eta_elbel * (h_m - hm_is) - w * (hs_is - h_s)

        try:
            flo, fhi = residual_p(log_p_evap), residual_p(log_p_cond)
        except PropertyDomainError:
            return None
        if flo <= 0.0 or fhi >= 0.0:
            return None
        try:
            return math.exp(brentq(residual_p, log_p_evap, log_p_cond, xtol=1e-7, rtol=1e-7))
        except ValueError:
            return None

    cache: dict[float, tuple[float, float, float, float, float] | None] = {}

    def evaluate(w: float) -> tuple[float, float, float, float, float] | None:
        """Retourne (p_d, x_sep, h0_mix, s_out, h_mot_is) si 2e loi respectée."""
        if w in cache:
            return cache[w]
        p_d = solve_pd(w)
        if p_d is None:
            cache[w] = None
            return None
        try:
            h0_mix = (h_m + w * h_s) / (1.0 + w)
            s_out = props.s("P", p_d, "H", h0_mix)
            h_mot_is = props.h("P", p_d, "S", s_m)
            liq = props.state("P", p_d, "Q", 0.0)
            vap = props.state("P", p_d, "Q", 1.0)
        except PropertyDomainError:
            cache[w] = None
            return None
        # Garde de seconde loi identique à Elbel0DEjector.model_at_solution().
        lhs = (1.0 + w) * s_out
        rhs = s_m + w * s_s
        if lhs < rhs - _SECOND_LAW_REL_TOL * abs(rhs):
            cache[w] = None
            return None
        denom = vap.h_J_per_kg - liq.h_J_per_kg
        if denom <= 0.0:
            cache[w] = None
            return None
        x_sep = (h0_mix - liq.h_J_per_kg) / denom
        if not (0.0 < x_sep < 1.0):
            cache[w] = None
            return None
        out = (p_d, x_sep, h0_mix, s_out, h_mot_is)
        cache[w] = out
        return out

    scan = find_log_roots(
        lambda w: (None if (ev := evaluate(w)) is None else ev[1] - 1.0 / (1.0 + w)),
        w_min=_W_MIN,
        w_max=_W_MAX,
        n_scan=_N_SCAN,
        rel_tol=_ROOT_REL_TOL,
        max_iter=_ROOT_MAX_ITER,
    )
    unique_roots = list(scan.roots)
    if not unique_roots:
        return fail("infeasible", f"{_NO_ROOT} (valid scan points: {scan.n_valid}/{_N_SCAN}, roots found: 0)")

    best: tuple[float, float, float, float, float, float] | None = None
    for w in unique_roots:
        ev = evaluate(w)
        if ev is None:
            continue
        p_d, x_sep, h0_mix, _s_out, h_mot_is = ev
        try:
            sep_liquid = props.state("P", p_d, "Q", 0.0)
            sep_vapor = props.state("P", p_d, "Q", 1.0)
            comp_out = comp_spec.model.compress(props, sep_vapor, p_cond, params)
        except PropertyDomainError:
            continue
        denom = comp_out.h_J_per_kg - sep_vapor.h_J_per_kg
        q_ev = evap_out.h_J_per_kg - sep_liquid.h_J_per_kg
        if denom > 0.0 and q_ev > 0.0:
            cop_val = w * q_ev / denom
            if best is None or cop_val > best[0]:
                best = (cop_val, w, p_d, x_sep, h0_mix, h_mot_is)
    if best is None:
        return fail("infeasible", f"{_NO_ROOT} (roots found: {len(unique_roots)}, no feasible candidate)")

    _cop_tmp, w_sol, p_d, x_sep, h0_mix, h_mot_is = best
    try:
        sep_vapor = props.state("P", p_d, "Q", 1.0)
        sep_liquid = props.state("P", p_d, "Q", 0.0)
        comp_discharge = comp_spec.model.compress(props, sep_vapor, p_cond, params)
        evap_inlet = props.state("P", p_evap, "H", sep_liquid.h_J_per_kg)
        nozzle_exit_st = props.state("P", p_d, "H", h_mot_is)
        mixed_st = props.state("P", p_d, "H", h0_mix)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    refrigerating_effect = evap_out.h_J_per_kg - sep_liquid.h_J_per_kg
    m_suction = conditions.Q_evap_W / refrigerating_effect
    m_motive = m_suction / w_sol
    electric_power = m_motive * (comp_discharge.h_J_per_kg - sep_vapor.h_J_per_kg)
    condenser_duty = m_motive * (comp_discharge.h_J_per_kg - cond_out.h_J_per_kg)
    if electric_power <= 0.0:
        return fail("infeasible", f"non-positive compressor power W = {electric_power!r} W")

    comp_vol = m_motive / sep_vapor.rho_kg_per_m3
    inactive = inactive_param_warnings(
        (
            *comp_spec.parameters,
        ),
        params,
    )
    # Signale explicitement les paramètres HEM inactifs (eta_nozzle/eta_mix/eta_diffuser) si fournis.
    hem_inactive = tuple(
        f"parameter {name!r} is inactive for ejector_model=1 (elbel_0d) and was ignored"
        for name in ("eta_nozzle", "eta_mix", "eta_diffuser")
        if name in params and params[name] is not None
    )
    warnings = (ELBEL_0D_WARNING, *inactive, *hem_inactive)
    used = parameters_used_dict(conditions, params)
    used["ejector_model"] = 1.0

    diagnostics: dict[str, float] = {
        "w_entrainment_ratio": w_sol,
        "ejector_discharge_pressure_Pa": p_d,
        "discharge_to_evap_pressure_ratio": p_d / p_evap,
        "pressure_lift_Pa": p_d - p_evap,
        "w_solver_iterations": float(scan.total_iterations),
        "separator_quality": x_sep,
        "n_roots": float(len(unique_roots)),
        "ejector_suction_volume_flow_m3_per_s": m_suction / evap_out.rho_kg_per_m3,
    }
    # La garde de seconde loi a déjà été vérifiée dans evaluate(w) sur s_out.
    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        cop_basis="electric",
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m_suction,
        condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=comp_vol,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=comp_discharge.T_K,
        state_points=(
            to_state_point(1, "evaporator outlet / ejector suction", evap_out, "evap_outlet"),
            to_state_point(2, "compressor discharge / condenser inlet", comp_discharge, "comp_discharge"),
            to_state_point(3, "condenser outlet / ejector motive inlet", cond_out, "cond_outlet"),
            to_state_point(4, "motive nozzle exit (Elbel 0D isentropic reference)", nozzle_exit_st, "nozzle_exit"),
            to_state_point(5, "mixing section (Elbel 0D mixed state)", mixed_st, "mixing_section"),
            to_state_point(6, "ejector outlet (separator inlet)", mixed_st, "ejector_outlet"),
            to_state_point(7, "separator vapor outlet / compressor suction", sep_vapor, "sep_vapor_out"),
            to_state_point(8, "separator liquid outlet", sep_liquid, "sep_liquid_out"),
            to_state_point(9, "expansion outlet / evaporator inlet", evap_inlet, "evap_inlet"),
        ),
        parameters_used=used,
        warnings=warnings,
        stage_pressure_ratios=(p_cond / p_d,),
        stage_discharge_temperatures_K=(comp_discharge.T_K,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"motive": m_motive, "suction": m_suction, "condenser": m_motive},
        stage_suction_volume_flows_m3_per_s=(comp_vol,),
        stage_intercooler_duties_W=(),
        diagnostics=diagnostics,
    )


__all__ = [
    "ELBEL_0D_WARNING",
    "FLASHING_WARNING",
    "run_ejector_expansion_elbel",
]
