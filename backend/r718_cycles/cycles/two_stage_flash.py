"""Cycle à compression en deux étages avec ballon flash ouvert (contact direct).

Le refoulement du premier compresseur est désurchauffé par contact direct,
dans un ballon flash à la pression intermédiaire, avec un flux de liquide
condensé détendu. La vapeur du ballon alimente le second compresseur ; le
liquide du ballon alimente l'évaporateur.

Boucle : 1 -> 2 -> ballon (avec 4) -> 6 -> 7 -> condenseur -> 3 -> 4 ->
ballon ; et 5 -> 8 -> évaporateur -> 1.

Points d'état (contigus 1..8 ; rôles = identifiants stables du contrat) :

| index | rôle | définition |
|---|---|---|
| 1 | `evap_outlet` | vapeur saturée à P_evap (aspiration compresseur 1) |
| 2 | `comp1_discharge` | refoulement compresseur 1 à P_int (surchauffé) |
| 3 | `cond_outlet` | liquide saturé à P_cond |
| 4 | `tank1_inlet` | liquide de 3 détendu isenthalpiquement à P_int (entrée ballon) |
| 5 | `tank1_liquid_out` | liquide saturé à P_int (sortie basse du ballon) |
| 6 | `tank1_vapor_out` | vapeur saturée à P_int (aspiration compresseur 2) |
| 7 | `comp2_discharge` | refoulement compresseur 2 à P_cond |
| 8 | `evap_inlet` | liquide du ballon détendu à P_evap |

Paramètres requis : ``eta_is`` (1, même rendement pour les deux étages,
sans défaut), ``P_int_Pa`` (Pa, strictement entre P_evap et P_cond).
Conditions : T_evap_K, T_cond_K (K), Q_evap_W (W) ; `T_source_K` inutilisé.

Hypothèses : compresseurs adiabatiques à eta_is constant (composant
compresseur) ; ballon = mélangeur direct en régime permanent, sorties
saturées liquide/vapeur à P_int, sans échange de chaleur ni travail ;
détentes isenthalpiques ; sorties saturées aux échangeurs ; aucune perte
de pression ; ``thermal_input_power_W`` nul (cycle électrique).

Bilans (m1 = débit évaporateur/compresseur 1 ; m3 = débit compresseur 2 /
condenseur) : bilan d'énergie du ballon
``m3*h4 + m1*h2 = m3*h6 + m1*h5`` (h4 = h3 par la détente), d'où
``m3 = m1*(h2 - h5)/(h6 - h4)``. ``Q_evap = m1*(h1 - h8)`` avec h8 = h5 ;
``W = m1*(h2-h1) + m3*(h7-h6)`` ; ``Q_cond = m3*(h7-h3) = Q_evap + W``.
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

TOPOLOGY_ID = "two_stage_flash_tank"


def run_two_stage_flash(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle deux-étages à ballon flash ouvert.

Rôle :
    À utiliser pour comparer le désurchauffage par contact direct à
    l'échangeur fermé : le premier compresseur refoule dans le
    ballon, où le liquide détendu absorbe la surchauffe. La pression
    intermédiaire est imposée par l'appelant ; le bilan du ballon
    fixe le débit du second étage.
Entrées (unités) :
    ``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
    ``params`` : ``eta_is`` (1, (0, 1], requis) et ``P_int_Pa`` (Pa,
    strictement entre P_evap et P_cond, requis) ; ``backend`` optionnel.

Sorties (unités) :
    ``Result`` (SI) : COP électrique (1), puissances (W), débits m1/m3
    (kg/s, clés `evaporator`/`condenser`), rapports de pression par
    étage (1), températures de refoulement (K), débits volumiques
    aspirés par étage (m3/s), huit points d'état.

Équations :
    Ballon : m3 = m1*(h2 - h5)/(h6 - h4) avec h4 = h3 (détente) ;
    m1 = Q_evap/(h1 - h5) ; W et Q_cond comme en docstring de module.
    Voir la docstring du module pour les équations complètes.

Hypothèses :
    Celles du module : même eta_is aux deux étages, séparation complète
    au ballon, détentes isenthalpiques, sorties saturées.

Limites :
    Gain de l'expansion éjectée ici remplacée par un ballon : voir les
    limites du module ; la pression intermédiaire est imposée, pas optimisée.

Statuts :
    ``infeasible`` si un paramètre requis manque ou eta_is est hors
    (0, 1], si Q_evap <= 0 ou T_cond <= T_evap, si P_int n'est pas
    strictement entre les pressions de saturation, si un dénominateur
    ou un débit calculé est <= 0, ou si W <= 0 ; ``out_of_domain`` si
    T_evap est sous le point triple ou hors domaine backend ;
    ``TypeError`` si un type est faux.

Références :
    TODO: à compléter après vérification des sources.
"""
    check_param_types(params)
    comp_spec, model_reason = resolve_compressor_model(params)
    if model_reason is not None or comp_spec is None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", model_reason or "invalid compressor_model")
    reason = comp_spec.model.validate_params(params) or conditions_problem(conditions)
    if reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason)
    if "P_int_Pa" not in params:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            "missing required parameter: P_int_Pa",
        )
    p_int = float(params["P_int_Pa"])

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

        state1 = props.state("T", conditions.T_evap_K, "Q", 1.0)  # saturated vapour
        state2 = comp_spec.model.compress(props, state1, p_int, params)  # stage-1 discharge
        state3 = props.state("T", conditions.T_cond_K, "Q", 0.0)  # saturated liquid
        state4 = props.state("P", p_int, "H", state3.h_J_per_kg)  # flash into tank
        state5 = props.state("P", p_int, "Q", 0.0)  # tank liquid outlet
        state6 = props.state("P", p_int, "Q", 1.0)  # tank vapour outlet
        state7 = comp_spec.model.compress(props, state6, p_cond, params)  # stage-2 discharge
        state8 = props.state("P", p_evap, "H", state5.h_J_per_kg)  # flash to evaporator
    except PropertyDomainError as exc:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", str(exc))

    refrigerating_effect = state1.h_J_per_kg - state8.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive refrigerating effect h1-h8 = {refrigerating_effect!r} J/kg",
        )
    tank_denominator = state6.h_J_per_kg - state4.h_J_per_kg
    if tank_denominator <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive tank energy denominator h6-h4 = {tank_denominator!r} J/kg",
        )

    m1 = conditions.Q_evap_W / refrigerating_effect
    m3 = m1 * (state2.h_J_per_kg - state5.h_J_per_kg) / tank_denominator
    if m3 <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive condenser mass flow m3 = {m3!r} kg/s from tank balance",
        )

    electric_power = m1 * (state2.h_J_per_kg - state1.h_J_per_kg) + m3 * (
        state7.h_J_per_kg - state6.h_J_per_kg
    )
    if electric_power <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive total compressor power W = {electric_power!r} W",
        )
    condenser_duty = m3 * (state7.h_J_per_kg - state3.h_J_per_kg)

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m1,
        condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=m1 / state1.rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=state7.T_K,
        state_points=(
            to_state_point(1, "evaporator outlet / compressor-1 suction", state1, "evap_outlet"),
            to_state_point(2, "compressor-1 discharge / flash-tank 1 inlet", state2, "comp1_discharge"),
            to_state_point(3, "condenser outlet / expansion inlet", state3, "cond_outlet"),
            to_state_point(4, "flash of condenser liquid to P_int / flash-tank 1 inlet", state4, "tank1_inlet"),
            to_state_point(5, "flash-tank 1 liquid outlet", state5, "tank1_liquid_out"),
            to_state_point(6, "flash-tank 1 vapor outlet / compressor-2 suction", state6, "tank1_vapor_out"),
            to_state_point(7, "compressor-2 discharge / condenser inlet", state7, "comp2_discharge"),
            to_state_point(8, "flash of tank 1 liquid to P_evap / evaporator inlet", state8, "evap_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=model_inactive_warnings(params, has_compressor=True),
        stage_pressure_ratios=(p_int / p_evap, p_cond / p_int),
        stage_discharge_temperatures_K=(state2.T_K, state7.T_K),
        stage_suction_volume_flows_m3_per_s=(
            m1 / state1.rho_kg_per_m3,
            m3 / state6.rho_kg_per_m3,
        ),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"evaporator": m1, "condenser": m3},
    )


# Nom aligné sur le module/l'identifiant de topologie, pour la commodité d'import.
two_stage_flash_tank = run_two_stage_flash
