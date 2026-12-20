"""Cycle frigorifique thermique à un seul éjecteur de vapeur (jet de vapeur).

La vapeur motrice du générateur entraîne la vapeur de l'évaporateur dans
l'éjecteur, qui refoule au condenseur ; le condensat se divise entre la
pompe vers le générateur et le détendeur vers l'évaporateur.

Boucle : 1 -> 2 -> (mélange avec 3) -> 4 -> 5 -> condenseur -> 6 ->
[pompe -> 7 -> générateur -> 1] et [détendeur -> 8 -> évaporateur -> 3].

Points d'état (contigus 1..8 ; rôles = identifiants stables du contrat) :

| index | rôle | définition |
|---|---|---|
| 1 | `generator_outlet` | vapeur motrice à l'arrêt (saturée à T_gen, ou surchauffée) |
| 2 | `nozzle_exit` | jet moteur après la tuyère (interne à l'éjecteur) |
| 3 | `evap_outlet` | vapeur aspirée saturée à P_evap |
| 4 | `mixing_section` | état statique mélangé à P_evap (interne) |
| 5 | `ejector_outlet` | sortie diffuseur à P_cond (probablement surchauffée) |
| 6 | `cond_outlet` | liquide saturé à P_cond (se divise ici) |
| 7 | `pump_outlet` | condensat pompé à P_gen |
| 8 | `evap_inlet` | sortie du détendeur isenthalpique |

Correspondance avec docs/ejector_model.md : les indices du modèle (m, s, 1, mix, out) sont locaux au composant éjecteur et correspondent aux points du cycle : m -> 1, 1 -> 2, s -> 3, mix -> 4, out -> 5.

Paramètres requis : ``T_gen_K`` (K), ``eta_nozzle``, ``eta_mix``,
``eta_diffuser``, ``eta_pump`` (1) ; optionnel : ``motive_superheat_K``
(K, défaut 0 = saturé). Voir docs/ejector_model.md pour le modèle
d'éjecteur (E1)-(E16) et la fermeture (E17).

Hypothèses : celles de ``components/ejector_point.py`` ; sorties saturées
aux échangeurs ; pompe incompressible ; aucune autre perte de pression ;
`T_source_K` inutilisé (recopié). La sortie éjecteur étant probablement
surchauffée, le condenseur inclut une désurchauffe.

Fermeture (E17) : w est résolu pour P_out(w) = P_cond par évaluation en
w = 1e-4, doublement de la borne haute jusqu'à 10 (`w_max`, borne de
recherche documentée ; valeurs réalistes très inférieures), puis
bissection en ln(w) (tolérance ~1e-10, 200 itérations au plus).

Énergie : ``Q_evap = m_s*(h_3-h_6)`` (duty donné),
``Q_gen = m_m*(h_1-h_7)``,
``Q_cond = (m_m+m_s)*(h_5-h_6)`` ; bilan
``Q_evap + Q_gen + W_pompe = Q_cond``. COP thermique
``Q_evap/Q_gen`` (`cop_basis="thermal"`, non comparable aux COP
électriques). Les scalaires éjecteur sont dans ``diagnostics``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.ejector import (
    HEM_WARNING,
    EjectorPoint,
)
from r718_cycles.components.ejector_models import resolve_ejector_model
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    model_inactive_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result

TOPOLOGY_ID = "steam_jet_single"
NO_ROOT_REASON = (
    "condenser pressure above the maximum discharge pressure for this "
    "motive pressure; raise T_gen or lower T_cond"
)

_W_MIN = 1e-4
_W_MAX = 10.0  # documented search cap; realistic values are much lower (order 0.2-1.5)
_ROOT_REL_TOL = 1e-10  # log(w) bracket width ~ relative tolerance on w
_ROOT_MAX_ITER = 200

_REQUIRED = ("T_gen_K", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump")


def run_steam_jet(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle à jet de vapeur mono-éjecteur.

Rôle :
    À utiliser pour évaluer le cycle thermique mono-éjecteur à un
    point de conception : le générateur impose la vapeur motrice,
    l'éjecteur élève la vapeur aspirée jusqu'à la pression du
    condenseur, et la pompe recycle le condensat moteur. La fonction
    résout d'abord le taux d'entraînement, puis en déduit les débits
    et les duties des trois échangeurs.
Entrées (unités) :
    ``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
    ``params`` : ``T_gen_K`` (K), ``eta_nozzle``, ``eta_mix``,
    ``eta_diffuser``, ``eta_pump`` (1, requis, sans défaut),
    ``motive_superheat_K`` (K, optionnel, défaut 0) ; ``backend`` optionnel.

Sorties (unités) :
    ``Result`` (SI) : COP thermique (1), ``thermal_input_power_W`` (W),
    puissance pompe électrique (W), débits (kg/s), sections et vitesses
    éjecteur en ``diagnostics`` (m², m/s, 1).

Équations :
    Composant éjecteur (E1)-(E12), sections (E13)-(E16) et fermeture
    (E17) de docs/ejector_model.md ; bilan
    ``Q_evap + Q_gen + W_pompe = Q_cond``.

Hypothèses :
    Celles du module (HEM, mélange à pression constante, aspiration au
    repos) ; géométrie issue du point calculé, jamais en entrée.

Limites :
    Voir le module : HEM à ~1000 m/s, pas de blocage sonique du débit aspiré
    aspiré, rendement constants, point de conception unique.

Statuts :
    ``infeasible`` si un paramètre requis manque ou est hors bornes, si
    ``P_gen <= P_cond``, si Q_evap/Q_gen ne sont pas positifs, ou sans
    racine dans (1e-4, 10] (raison NO_ROOT_REASON) ; ``out_of_domain`` si
    T_evap ou T_gen est sous le point triple ou hors domaine backend.
    Les types faux lèvent ``TypeError``.

Références :
    TODO: à compléter après vérification des sources.
"""
    check_param_types(params)
    ej_spec, ej_model_reason = resolve_ejector_model(params)
    if ej_model_reason is not None or ej_spec is None:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            ej_model_reason or "invalid ejector_model",
        )
    if (ej_param_reason := ej_spec.model.validate_params(params)) is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", ej_param_reason)
    for name in ("T_gen_K", "eta_pump"):
        if name not in params or params[name] is None:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                f"missing required parameter: {name}",
            )
    eta_pump = float(params["eta_pump"])
    if not math.isfinite(eta_pump) or not (0.0 < eta_pump <= 1.0):
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"eta_pump must lie in (0, 1], got {eta_pump!r}",
        )
    superheat_raw = params.get("motive_superheat_K", 0.0)
    superheat = float(superheat_raw) if superheat_raw is not None else 0.0
    if not math.isfinite(superheat) or superheat < 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"motive_superheat_K must be finite and >= 0, got {superheat!r}",
        )
    reason = conditions_problem(conditions)
    if reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason)
    t_gen = float(params["T_gen_K"])
    if not math.isfinite(t_gen):
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible", f"T_gen_K must be finite, got {t_gen!r}"
        )
    if conditions.T_evap_K < 273.16 or t_gen < 273.16:
        bad = "T_evap_K" if conditions.T_evap_K < 273.16 else "T_gen_K"
        value = conditions.T_evap_K if bad == "T_evap_K" else t_gen
        return failure_result(
            TOPOLOGY_ID, conditions, params, "out_of_domain",
            f"{bad}={value!r} is below the water triple point (273.16 K)",
        )
    triple_reason = triple_point_problem(conditions)
    if triple_reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", triple_reason)

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_gen = props.saturation_pressure(t_gen)
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        if p_gen <= p_cond:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                "generator pressure must exceed condensing pressure "
                f"(got P_gen={p_gen!r} <= P_cond={p_cond!r}); raise T_gen or lower T_cond",
            )

        motive = (
            props.state("T", t_gen, "Q", 1.0)
            if superheat == 0.0
            else props.state("P", p_gen, "T", t_gen + superheat)
        )
        evap_out = props.state("T", conditions.T_evap_K, "Q", 1.0)
        cond_out = props.state("T", conditions.T_cond_K, "Q", 0.0)
    except PropertyDomainError as exc:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", str(exc))

    cache: dict[float, EjectorPoint] = {}

    def evaluate(w: float) -> EjectorPoint:
        if w not in cache:
            cache[w] = ej_spec.model.evaluate_point(
                props,
                motive.h_J_per_kg,
                p_gen,
                evap_out.h_J_per_kg,
                p_evap,
                w,
                params,
            )
        return cache[w]

    def p_out_of(point: EjectorPoint) -> float | None:
        return point.P_out_Pa if point.status == "ok" else None

    def _no_root() -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", NO_ROOT_REASON)

    point_lo = evaluate(_W_MIN)
    p_lo = p_out_of(point_lo)
    if p_lo is None or p_lo <= p_cond:
        return _no_root()

    # (E17) Borne haute doublée jusqu'à P_out < P_cond (plafond w_max = 10).
    w_hi = 0.5
    while True:
        point_hi = evaluate(w_hi)
        p_hi = p_out_of(point_hi)
        if p_hi is not None and p_hi <= p_cond:
            break
        if w_hi >= _W_MAX:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                f"no entrainment-ratio root in (1e-4, {_W_MAX}]: P_out({_W_MAX}) "
                f"is still above P_cond (P_cond={p_cond!r} Pa)",
            )
        w_hi = min(_W_MAX, 2.0 * w_hi)

    # (E17) Bissection en ln(w) : P_out décroît avec w, le signe borne la racine.
    log_lo, log_hi = math.log(_W_MIN), math.log(w_hi)
    iterations = 0
    for iterations in range(1, _ROOT_MAX_ITER + 1):
        log_mid = 0.5 * (log_lo + log_hi)
        p_mid = p_out_of(evaluate(math.exp(log_mid)))
        if p_mid is not None and p_mid > p_cond:
            log_lo = log_mid
        else:  # below P_cond, or a non-ok point excluded from the bracket
            log_hi = log_mid
        if log_hi - log_lo <= _ROOT_REL_TOL:
            break
    w_root = math.exp(0.5 * (log_lo + log_hi))
    point = evaluate(w_root)
    if point.status != "ok" or point.P_out_Pa is None or point.nozzle_exit_state is None \
            or point.mixed_state is None or point.outlet_state is None:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"entrainment-ratio root find did not reach a feasible ejector point "
            f"(status={point.status!r}, reason={point.reason!r})",
        )

    refrigerating_effect = evap_out.h_J_per_kg - cond_out.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive refrigerating effect = {refrigerating_effect!r} J/kg",
        )
    m_suction = conditions.Q_evap_W / refrigerating_effect
    m_motive = m_suction / w_root

    sections = ej_spec.model.size_sections(props, point, m_motive, params)
    if sections.status != "ok":
        return failure_result(
            TOPOLOGY_ID, conditions, params, sections.status,
            f"ejector sizing failed: {sections.reason}",
        )

    try:
        v_f = 1.0 / cond_out.rho_kg_per_m3
        pump_work_specific = v_f * (p_gen - p_cond) / eta_pump
        h_pump_out = cond_out.h_J_per_kg + pump_work_specific
        pump_out = props.state("P", p_gen, "H", h_pump_out)
        evap_inlet = props.state("P", p_evap, "H", cond_out.h_J_per_kg)
    except PropertyDomainError as exc:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", str(exc))

    pump_power = m_motive * pump_work_specific
    q_gen = m_motive * (motive.h_J_per_kg - h_pump_out)
    if q_gen <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive generator duty Q_gen = {q_gen!r} W",
        )
    # (E12) Sortie éjecteur probablement surchauffée : Q_cond inclut la désurchauffe.
    # (E12) Sortie éjecteur probablement surchauffée : Q_cond inclut la désurchauffe.
    q_cond = (m_motive + m_suction) * (point.outlet_state.h_J_per_kg - cond_out.h_J_per_kg)

    diagnostics: dict[str, float] = {
        "w_entrainment_ratio": w_root,
        "nozzle_exit_velocity_m_per_s": point.u_motive_m_per_s or 0.0,
        "mixing_velocity_m_per_s": point.u_mix_m_per_s or 0.0,
        "ejector_discharge_pressure_Pa": point.P_out_Pa,
        "throat_area_m2": sections.throat_area_m2 or 0.0,
        "nozzle_exit_area_m2": sections.nozzle_exit_area_m2 or 0.0,
        "mixing_area_m2": sections.mixing_area_m2 or 0.0,
        "nozzle_exit_to_throat_area_ratio": sections.nozzle_exit_to_throat_ratio or 0.0,
        "mixing_to_throat_area_ratio": sections.mixing_to_throat_ratio or 0.0,
        "w_solver_iterations": float(iterations),
    }
    if point.x_nozzle_exit is not None:
        diagnostics["nozzle_exit_quality"] = point.x_nozzle_exit

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / q_gen,
        cop_basis="thermal",
        electric_power_W=pump_power,
        thermal_input_power_W=q_gen,
        mass_flow_kg_per_s=m_suction,
        condenser_duty_W=q_cond,
        suction_volume_flow_m3_per_s=m_suction / evap_out.rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=point.outlet_state.T_K,
        state_points=(
            to_state_point(1, "generator outlet / motive nozzle inlet", motive, "generator_outlet"),
            to_state_point(2, "motive nozzle exit", point.nozzle_exit_state, "nozzle_exit"),
            to_state_point(3, "evaporator outlet / ejector suction", evap_out, "evap_outlet"),
            to_state_point(4, "mixing section (constant-pressure mixing)", point.mixed_state, "mixing_section"),
            to_state_point(5, "ejector outlet / condenser inlet", point.outlet_state, "ejector_outlet"),
            to_state_point(6, "condenser outlet (splits to pump and valve)", cond_out, "cond_outlet"),
            to_state_point(7, "pump outlet / generator inlet", pump_out, "pump_outlet"),
            to_state_point(8, "expansion outlet / evaporator inlet", evap_inlet, "evap_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=(*(point.warnings or (HEM_WARNING,)), *model_inactive_warnings(params, has_ejector=True)),
        stage_pressure_ratios=(),
        stage_discharge_temperatures_K=(),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={
            "motive": m_motive,
            "suction": m_suction,
            "condenser": m_motive + m_suction,
        },
        diagnostics=diagnostics,
    )


steam_jet_single = run_steam_jet
