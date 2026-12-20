"""Cycle à compression en deux étages avec échangeur intermédiaire fermé.

Après le premier compresseur, la vapeur est refroidie à pression constante
dans un échangeur dont la chaleur part vers un puits externe (hors boucle
frigorifique), puis le second compresseur la comprime jusqu'au condenseur.
Un seul débit massique traverse toute la boucle.

Boucle : 1 -> 2 -> échangeur -> 3 -> compresseur 2 -> 4 -> condenseur -> 5
-> détendeur -> 6 -> évaporateur -> 1.

Points d'état (contigus 1..6 ; rôles = identifiants stables du contrat) :

| index | rôle | définition |
|---|---|---|
| 1 | `evap_outlet` | vapeur saturée à P_evap (aspiration compresseur 1) |
| 2 | `comp1_discharge` | refoulement compresseur 1 à P_int (surchauffé) |
| 3 | `intercooler1_outlet` | sortie échangeur à P_int, T_int_out_K (aspiration compresseur 2) |
| 4 | `comp2_discharge` | refoulement compresseur 2 à P_cond |
| 5 | `cond_outlet` | liquide saturé à T_cond |
| 6 | `evap_inlet` | détendeur isenthalpique du liquide de 5 à P_evap |

Paramètres requis : ``eta_is`` (1, les deux étages), ``P_int_Pa`` (Pa),
``T_int_out_K`` (K) ; optionnel : ``T_sink_K`` (K, température du puits :
un avertissement est émis si la sortie d'échangeur est plus froide).

Hypothèses : compresseurs du composant compresseur ; échangeur à pression
constante P_int, sortie à T_int_out_K imposée, chaleur rejetée hors boucle ;
sorties saturées ; détendeur isenthalpique ; aucune autre perte de pression.

Contraintes sur T_int_out_K : ``Tsat(P_int) <= T_int_out_K <= T2`` (température
de refoulement du 1er étage), à la tolérance de saturation près ; l'égalité
avec T2 est la limite sans refroidissement intermédiaire (duty nul).

Énergie (débit unique m) : ``Q_evap = m*(h1 - h6)`` ;
``W = m*(h2-h1) + m*(h4-h3)`` ; duty d'échangeur ``Q_int = m*(h2-h3)``
(rapporté en `intercooler_duty_W`) ; ``Q_cond = m*(h4-h5)`` ; bilan
``Q_cond = Q_evap + W - Q_int``.
"""

from __future__ import annotations

from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    eta_problem,
    failure_result,
    model_inactive_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result

TOPOLOGY_ID = "two_stage_intercooler"

# Tolérances numériques [K] pour les deux limites d'égalité de T_int_out_K.
ZERO_DUTY_TOL_K = 1e-6
SATURATION_TOL_K = 1e-6

SINK_WARNING = "intercooler outlet colder than the heat sink, a colder source is required"


def run_two_stage_intercooler(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle deux-étages à échangeur intermédiaire fermé.

Rôle :
    À utiliser pour évaluer la variante à échangeur fermé du deux-
    étages : le refroidissement intermédiaire est une température de
    sortie imposée et la chaleur part hors de la boucle. Elle sert
    de référence au refroidissement direct par ballon à pression
    intermédiaire égale.
Entrées (unités) :
    ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1), ``P_int_Pa`` (Pa),
    ``T_int_out_K`` (K) requis ; ``T_sink_K`` (K) optionnel ; ``backend``
    optionnel.

Sorties (unités) :
    ``Result`` (SI) : COP électrique (1), puissances (W), duty d'échangeur
    (W, total et par étage unique), débits volumiques aspirés par
    étage (m3/s), six points d'état.

Équations :
    Échangeur : Q_int = m*(h2 - h3) à P_int constant ; m = Q_evap/(h1 - h6)
    (h6 = h5 par le détendeur) ; bilan Q_cond = Q_evap + W - Q_int.
    Voir la docstring du module.

Hypothèses :
    Celles du module ; à T_int_out_K = Tsat(P_int) l'aspiration du
    compresseur 2 est une vapeur saturée (évaluée par (P, x=1)).

Limites :
    Le puits externe n'est pas modélisé (ni débit ni température variable) ;
    l'échangeur est réduit à sa température de sortie imposée.

Statuts :
    ``infeasible`` si un paramètre requis manque ou eta_is est hors
    (0, 1], si Q_evap <= 0 ou T_cond <= T_evap, si P_int n'est pas
    strictement entre les saturations, si T_int_out_K < Tsat(P_int)
    (au-delà de la tolérance) ou > T2 (au-delà de la tolérance), si
    l'effet frigorifique ou W n'est pas positif ; ``out_of_domain`` si
    T_evap est sous le point triple ou hors domaine ; ``TypeError`` si
    un type est faux.

Références :
    TODO: à compléter après vérification des sources.
"""
    check_param_types(params, allow_none=frozenset({"T_sink_K"}))
    comp_spec, model_reason = resolve_compressor_model(params)
    if model_reason is not None or comp_spec is None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", model_reason or "invalid compressor_model")
    reason = comp_spec.model.validate_params(params) or conditions_problem(conditions)
    if reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason)
    for required in ("P_int_Pa", "T_int_out_K"):
        if required not in params or params[required] is None:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                f"missing required parameter: {required}",
            )
    p_int = float(params["P_int_Pa"])
    t_int_out = float(params["T_int_out_K"])
    t_sink_raw = params.get("T_sink_K")
    t_sink = float(t_sink_raw) if t_sink_raw is not None else None

    domain_reason = triple_point_problem(conditions)
    if domain_reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", domain_reason)

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        if not (p_evap < p_int < p_cond):
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                "P_int_Pa must lie strictly between P_evap and P_cond "
                f"(got P_int_Pa={p_int!r}, P_evap={p_evap!r}, P_cond={p_cond!r})",
            )
        t_sat_int = props.saturation_temperature(p_int)
        if t_int_out < t_sat_int - SATURATION_TOL_K:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                "T_int_out_K must be >= Tsat(P_int_Pa) (compressor-2 suction "
                f"would be liquid otherwise; got T_int_out_K={t_int_out!r}, "
                f"Tsat(P_int_Pa)={t_sat_int!r})",
            )

        state1 = props.state("T", conditions.T_evap_K, "Q", 1.0)  # saturated vapour
        state2 = comp_spec.model.compress(props, state1, p_int, params)  # stage-1 discharge
        if t_int_out > state2.T_K + ZERO_DUTY_TOL_K:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                "T_int_out_K must not exceed the stage-1 discharge temperature "
                f"T2 (intercooler only cools; got T_int_out_K={t_int_out!r}, "
                f"T2={state2.T_K!r})",
            )
        if abs(t_int_out - state2.T_K) <= ZERO_DUTY_TOL_K:
            state3 = state2  # no-intercooling limit: zero intercooler duty
        elif abs(t_int_out - t_sat_int) <= SATURATION_TOL_K:
            state3 = props.state("P", p_int, "Q", 1.0)  # saturated vapour suction
        else:
            state3 = props.state("P", p_int, "T", t_int_out)  # intercooler outlet
        state4 = comp_spec.model.compress(props, state3, p_cond, params)  # stage-2 discharge
        state5 = props.state("T", conditions.T_cond_K, "Q", 0.0)  # saturated liquid
        state6 = props.state("P", p_evap, "H", state5.h_J_per_kg)  # isenthalpic flash
    except PropertyDomainError as exc:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", str(exc))

    refrigerating_effect = state1.h_J_per_kg - state6.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive refrigerating effect h1-h6 = {refrigerating_effect!r} J/kg",
        )

    mdot = conditions.Q_evap_W / refrigerating_effect
    intercooler_duty = mdot * (state2.h_J_per_kg - state3.h_J_per_kg)
    electric_power = mdot * (state2.h_J_per_kg - state1.h_J_per_kg) + mdot * (
        state4.h_J_per_kg - state3.h_J_per_kg
    )
    if electric_power <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive total compressor power W = {electric_power!r} W",
        )
    condenser_duty = mdot * (state4.h_J_per_kg - state5.h_J_per_kg)

    warnings: tuple[str, ...] = model_inactive_warnings(params, has_compressor=True)
    if t_sink is not None and t_int_out < t_sink:
        warnings = (SINK_WARNING, *warnings)

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=mdot,
        condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=mdot / state1.rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=state4.T_K,
        state_points=(
            to_state_point(1, "evaporator outlet / compressor-1 suction", state1, "evap_outlet"),
            to_state_point(2, "compressor-1 discharge / intercooler inlet", state2, "comp1_discharge"),
            to_state_point(3, "intercooler-1 outlet / compressor-2 suction", state3, "intercooler1_outlet"),
            to_state_point(4, "compressor-2 discharge / condenser inlet", state4, "comp2_discharge"),
            to_state_point(5, "condenser outlet / expansion inlet", state5, "cond_outlet"),
            to_state_point(6, "expansion outlet / evaporator inlet", state6, "evap_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=(p_int / p_evap, p_cond / p_int),
        stage_discharge_temperatures_K=(state2.T_K, state4.T_K),
        stage_suction_volume_flows_m3_per_s=(
            mdot / state1.rho_kg_per_m3,
            mdot / state3.rho_kg_per_m3,
        ),
        stage_intercooler_duties_W=(intercooler_duty,),
        intercooler_duty_W=intercooler_duty,
        mass_flows_kg_per_s={"evaporator": mdot, "condenser": mdot},
    )


# Nom aligné sur le module/l'identifiant de topologie, pour la commodité d'import.
two_stage_intercooler = run_two_stage_intercooler
