"""Cycle frigorifique ouvert R718 avec éjecteur côté évaporateur (SERENADE, fig. 10).

L'eau pressurisée de la boucle froide (pompe froide -> charge froide) alimente
la tuyère motrice (primaire) d'un éjecteur diphasique qui aspire la vapeur du
ballon basse pression ``sep2`` (P_evap) et la pré-comprime jusqu'à la pression
intermédiaire P_d du séparateur ``sep1``. La vapeur saturée de ``sep1`` est
comprimée vers le condenseur à contact direct ; le liquide de ``sep1`` retourne
à ``sep2`` par le détendeur ``eV2`` et le condensat par ``eV1``.

Boucle :
- Boucle froide / éjecteur : 3 (liquide sep2) -> pompe froide -> 4 -> charge
  froide (Q_evap) -> 5 (primaire éjecteur) ; 1 (vapeur sep2, secondaire) ->
  mélange (6, 7) -> 8 (sortie éjecteur à P_d) -> sep1.
- Séparateur sep1 : 9 (vapeur saturée à P_d) -> compresseur -> 2 (entrée
  condenseur) ; 10 (liquide saturé à P_d) -> détendeur eV2 -> 11 -> sep2.
- Boucle chaude : 12 (liquide condenseur) -> pompe chaude -> 13 -> puits
  chaud (Q_cond) -> 14 -> détendeur chaud -> 15 -> condenseur.
- Retour condensat : 12 -> détendeur eV1 -> 16 -> sep2 (débit m_v).

Points d'état (contigus 1..16 ; rôles = identifiants stables du contrat) :

| index | rôle | phase typique | définition |
|---|---|---|---|
| 1 | `evap_outlet` | vapeur saturée (x=1) | sortie vapeur sep2 à P_evap (secondaire éjecteur) |
| 2 | `comp1_discharge` | vapeur surchauffée | refoulement compresseur à P_cond |
| 3 | `evap_liquid_out` | liquide saturé (x=0) | liquide fond sep2 à P_evap (aspiration pompe froide) |
| 4 | `cold_pump_outlet` | liquide sous-refroidi | sortie pompe froide à P_cold_loop |
| 5 | `cold_load_outlet` | liquide sous-refroidi | sortie charge froide (primaire éjecteur) |
| 6 | `nozzle_exit` | diphasique | sortie tuyère motrice éjecteur à P_evap (interne) |
| 7 | `mixing_section` | diphasique | section de mélange à P_evap (interne) |
| 8 | `ejector_outlet` | diphasique | sortie diffuseur éjecteur à P_d (entrée sep1) |
| 9 | `sep1_vapor_out` | vapeur saturée (x=1) | sortie vapeur sep1 à P_d (aspiration compresseur) |
| 10 | `sep1_liquid_out` | liquide saturé (x=0) | sortie liquide sep1 à P_d (entrée eV2) |
| 11 | `sep1_return_inlet` | diphasique | sortie détendeur eV2 à P_evap (retour sep2) |
| 12 | `cond_outlet` | liquide saturé (x=0) | liquide fond condenseur à P_cond (pompe chaude + eV1) |
| 13 | `hot_pump_outlet` | liquide sous-refroidi | sortie pompe chaude à P_hot_loop |
| 14 | `hot_sink_outlet` | liquide sous-refroidi | retour puits chaud à P_hot_loop, T_hot_return |
| 15 | `cond_inlet` | liquide sous-refroidi | sortie détendeur boucle chaude à P_cond |
| 16 | `makeup_inlet` | diphasique | sortie détendeur eV1 à P_evap (retour sep2) |

Fermeture (bilan d'énergie de sep2) :
- ``m_cold = Q_evap / (h5 - h4)`` ; ``W_pump_cold = m_cold * w_p_cold``.
- Pour un taux d'entraînement ``w = m_s / m_cold``, l'éjecteur donne P_d et
  h0_mix, d'où le titre ``x_sep1(w)`` et ``m_v_sep = x_sep1 * m_cold * (1 + w)``.
- Bilan énergétique global évaporateur/sep2 :
  ``m_v_bal = (Q_evap + W_pump_cold) / (h9(P_d) - h12)``.
- Le résidu ``r(w) = m_v_sep(w) - m_v_bal(w) = 0`` est résolu par balayage
  logarithmique + bissection (``find_log_roots``).
- Bilan global exact : ``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot``.
- ``COP cycle = Q_evap / W_comp`` ; ``COP machine = Q_evap / (W_comp + W_pumps)``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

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

TOPOLOGY_ID = "open_ejector_evap"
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
_NO_ROOT = "no entrainment-ratio root in (1e-4, 2] satisfying sep1/sep2 energy closure"


@dataclass
class _Candidate:
    """Racine de fermeture évaluée (éjecteur + séparateur sep1 + compresseur)."""

    w: float
    point: EjectorPoint
    sep1_vapor: FluidState
    sep1_liquid: FluidState
    x_sep1: float
    m_vapor: float
    comp_discharge: FluidState
    w_comp: float


def _require(state: FluidState | None) -> FluidState:
    assert state is not None
    return state


def run_open_ejector_evap(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle ouvert R718 avec éjecteur côté évaporateur (SERENADE, fig. 10).

    Rôle :
        À utiliser pour évaluer l'apport d'un éjecteur diphasique côté
        évaporateur (alimenté par la pompe de boucle froide) sur la
        pré-compression de la vapeur avant le compresseur mono-étage, en
        conservant la même base de calcul (COP cycle et COP machine) que
        ``open_base``.

    Entrées (unités) :
        ``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        ``params`` : paramètres compresseur (``eta_is``), éjecteur
        (``eta_nozzle``, ``eta_mix``, ``eta_diffuser``), boucles ouvertes
        (``T_cold_return_K``, ``T_hot_return_K``, ``P_cold_loop_Pa``,
        ``P_hot_loop_Pa``, ``eta_pump_cold``, ``eta_pump_hot``), et sélecteurs
        optionnels ``compressor_model`` / ``ejector_model`` ; ``backend``.

    Sorties (unités) :
        ``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
        ``electric_power_W`` = W_comp + W_pump_cold + W_pump_hot (W),
        ``condenser_duty_W`` (W), ``mass_flow_kg_per_s`` = débit vapeur comprimé
        (kg/s), ``mass_flows_kg_per_s``, ``diagnostics`` (``cop_cycle``,
        ``cop_machine``, puissances, ``w_entrainment_ratio``, ``pressure_lift_Pa``,
        aires éjecteur), et 16 points d'état contigus.

    Équations :
        Pompes incompressibles ; éjecteur 1D HEM (E1)-(E16) ; fermeture
        énergétique ``sep1``/``sep2`` ``m_v_sep(w) = (Q_evap + W_pump_cold)/(h9-h12)`` ;
        bilan global ``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot``.

    Hypothèses :
        Sorties saturées dans ``sep1``, ``sep2`` et le condenseur ; séparation
        complète ; éjecteur HEM (avertissement flashing) ; tout le débit de
        boucle froide alimente la tuyère motrice ; pertes de charge internes nulles.

    Limites :
        Modèle stationnaire HEM sans hors-équilibre de détente flash ni vanne
        de by-pass partiel ; non validé contre des mesures expérimentales.

    Statuts :
        ``infeasible`` si un paramètre manque/est hors bornes, si les pressions
        ou températures de boucle sont incohérentes, si aucune racine de
        fermeture n'existe ou si le dimensionnement éjecteur échoue ;
        ``out_of_domain`` sous le point triple ou hors domaine backend ;
        ``TypeError`` si un type est faux.

    Références :
        Rapport ADEME/APRED SERENADE (2019), figure 10 (p. 19) et section
        2.2.2.2.2 (p. 20) (# TODO: verify source sur rendements et pertes de charge).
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
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    dh_cold_load = state5.h_J_per_kg - state4.h_J_per_kg
    if dh_cold_load <= 0.0:
        return fail("infeasible", f"non-positive cold-loop enthalpy rise h5-h4 = {dh_cold_load!r} J/kg")
    m_cold = conditions.Q_evap_W / dh_cold_load
    w_pump_cold = m_cold * w_p_cold_spec
    q_evap_net = conditions.Q_evap_W + w_pump_cold

    cache: dict[float, tuple[EjectorPoint, FluidState | None, FluidState | None, float | None, float | None]] = {}

    def evaluate(w: float) -> tuple[EjectorPoint, FluidState | None, FluidState | None, float | None, float | None]:
        if w in cache:
            return cache[w]
        point = ej_spec.model.evaluate_point(
            props, state5.h_J_per_kg, p_cold_loop, state1.h_J_per_kg, p_evap, w, params
        )
        sep_v = sep_l = None
        x_sep = res = None
        if (
            point.status == "ok"
            and point.P_out_Pa is not None
            and point.h0_mix_J_per_kg is not None
            and p_evap < point.P_out_Pa < p_cond
        ):
            try:
                liq = props.state("P", point.P_out_Pa, "Q", 0.0)
                vap = props.state("P", point.P_out_Pa, "Q", 1.0)
                denom = vap.h_J_per_kg - liq.h_J_per_kg
                span = vap.h_J_per_kg - state12.h_J_per_kg
                if denom > 0.0 and span > 0.0:
                    x = (point.h0_mix_J_per_kg - liq.h_J_per_kg) / denom
                    if 0.0 < x < 1.0:
                        m_v_sep = x * m_cold * (1.0 + w)
                        m_v_bal = q_evap_net / span
                        sep_v, sep_l, x_sep, res = vap, liq, x, m_v_sep - m_v_bal
            except PropertyDomainError:
                pass
        cache[w] = (point, sep_v, sep_l, x_sep, res)
        return cache[w]

    scan = find_log_roots(
        lambda w: evaluate(w)[4],
        w_min=_W_MIN,
        w_max=_W_MAX,
        n_scan=_N_SCAN,
        rel_tol=_ROOT_REL_TOL,
        max_iter=_ROOT_MAX_ITER,
    )
    if not scan.roots:
        return fail("infeasible", f"{_NO_ROOT} (valid scan points: {scan.n_valid}/{_N_SCAN}, roots found: 0)")

    candidates: list[_Candidate] = []
    for w in scan.roots:
        point, sep_v, sep_l, x_sep, _ = evaluate(w)
        if point.status != "ok" or sep_v is None or sep_l is None or x_sep is None:
            continue
        try:
            comp_out = comp_spec.model.compress(props, sep_v, p_cond, params)
        except PropertyDomainError:
            continue
        m_v = x_sep * m_cold * (1.0 + w)
        w_comp = m_v * (comp_out.h_J_per_kg - sep_v.h_J_per_kg)
        if w_comp > 0.0:
            candidates.append(_Candidate(w, point, sep_v, sep_l, x_sep, m_v, comp_out, w_comp))
    if not candidates:
        return fail("infeasible", f"{_NO_ROOT} (roots found: {len(scan.roots)}, no feasible compressor state)")

    best = min(candidates, key=lambda c: c.w_comp)
    point, state9, state10 = best.point, best.sep1_vapor, best.sep1_liquid
    p_d = point.P_out_Pa
    assert p_d is not None

    sections = ej_spec.model.size_sections(props, point, m_cold, params)
    if sections.status != "ok":
        return fail(sections.status, f"ejector sizing failed: {sections.reason}")
    try:
        state11 = props.state("P", p_evap, "H", state10.h_J_per_kg)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    dh_hot_vessel = state12.h_J_per_kg - state15.h_J_per_kg
    if dh_hot_vessel <= 0.0:
        return fail("infeasible", f"non-positive hot-loop enthalpy drop h12-h15 = {dh_hot_vessel!r} J/kg")
    m_hot = best.m_vapor * (best.comp_discharge.h_J_per_kg - state12.h_J_per_kg) / dh_hot_vessel
    w_pump_hot = m_hot * w_p_hot_spec
    w_pump_total = w_pump_cold + w_pump_hot
    electric_power = best.w_comp + w_pump_total
    q_cond = m_hot * (state13.h_J_per_kg - state14.h_J_per_kg)

    m_suction = best.w * m_cold
    m_sep1_liq = (1.0 - best.x_sep1) * m_cold * (1.0 + best.w)
    comp_suction_vol = best.m_vapor / state9.rho_kg_per_m3
    cop_cycle = conditions.Q_evap_W / best.w_comp
    cop_machine = conditions.Q_evap_W / electric_power

    diagnostics: dict[str, float] = {
        "cop_cycle": cop_cycle,
        "cop_machine": cop_machine,
        "compressor_power_W": best.w_comp,
        "pump_power_W": w_pump_total,
        "cold_pump_power_W": w_pump_cold,
        "hot_pump_power_W": w_pump_hot,
        "w_entrainment_ratio": best.w,
        "ejector_discharge_pressure_Pa": p_d,
        "pressure_lift_Pa": p_d - p_evap,
        "discharge_to_evap_pressure_ratio": p_d / p_evap,
        "separator_quality": best.x_sep1,
        "nozzle_exit_velocity_m_per_s": point.u_motive_m_per_s or 0.0,
        "mixing_velocity_m_per_s": point.u_mix_m_per_s or 0.0,
        "throat_area_m2": sections.throat_area_m2 or 0.0,
        "nozzle_exit_area_m2": sections.nozzle_exit_area_m2 or 0.0,
        "mixing_area_m2": sections.mixing_area_m2 or 0.0,
        "w_solver_iterations": float(scan.total_iterations),
        "n_roots": float(len(scan.roots)),
    }

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=cop_machine,
        cop_basis="electric",
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=best.m_vapor,
        condenser_duty_W=q_cond,
        suction_volume_flow_m3_per_s=comp_suction_vol,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=best.comp_discharge.T_K,
        state_points=(
            to_state_point(1, "sep2 vapor outlet / ejector suction", state1, "evap_outlet"),
            to_state_point(2, "compressor discharge / condenser vapor inlet", best.comp_discharge, "comp1_discharge"),
            to_state_point(3, "sep2 liquid outlet / cold pump suction", state3, "evap_liquid_out"),
            to_state_point(4, "cold pump outlet / cooling load inlet", state4, "cold_pump_outlet"),
            to_state_point(5, "cooling load outlet / ejector motive inlet", state5, "cold_load_outlet"),
            to_state_point(6, "ejector motive nozzle exit", _require(point.nozzle_exit_state), "nozzle_exit"),
            to_state_point(7, "ejector mixing section", _require(point.mixed_state), "mixing_section"),
            to_state_point(8, "ejector diffuser outlet / sep1 inlet", _require(point.outlet_state), "ejector_outlet"),
            to_state_point(9, "sep1 vapor outlet / compressor suction", state9, "sep1_vapor_out"),
            to_state_point(10, "sep1 liquid outlet / eV2 inlet", state10, "sep1_liquid_out"),
            to_state_point(11, "eV2 outlet / sep2 liquid return", state11, "sep1_return_inlet"),
            to_state_point(12, "condenser liquid outlet (hot pump & eV1 split)", state12, "cond_outlet"),
            to_state_point(13, "hot pump outlet / heat sink inlet", state13, "hot_pump_outlet"),
            to_state_point(14, "heat sink outlet / hot valve inlet", state14, "hot_sink_outlet"),
            to_state_point(15, "hot valve outlet / condenser spray inlet", state15, "cond_inlet"),
            to_state_point(16, "eV1 condensate makeup outlet / sep2 inlet", state16, "makeup_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=(FLASHING_WARNING, *model_inactive_warnings(params, has_compressor=True, has_ejector=True)),
        stage_pressure_ratios=(p_cond / p_d,),
        stage_discharge_temperatures_K=(best.comp_discharge.T_K,),
        stage_suction_volume_flows_m3_per_s=(comp_suction_vol,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={
            "vapor": best.m_vapor,
            "cold_loop": m_cold,
            "suction": m_suction,
            "ejector_total": m_cold + m_suction,
            "sep1_liquid": m_sep1_liq,
            "hot_loop": m_hot,
            "makeup": best.m_vapor,
        },
        diagnostics=diagnostics,
    )


open_ejector_evap = run_open_ejector_evap
