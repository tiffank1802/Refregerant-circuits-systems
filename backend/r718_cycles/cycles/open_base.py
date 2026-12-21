"""Cycle frigorifique ouvert R718 à contact direct (SERENADE, figure 7).

Dans un cycle ouvert à contact direct, l'eau des boucles froide et chaude joue
à la fois le rôle de fluide caloporteur et de fluide frigorigène : il n'y a pas
de paroi d'échangeur entre l'eau de boucle et la vapeur dans les deux enceintes
sous vide (évaporateur et condenseur).

Boucle :
- Vapeur : 1 (sortie évaporateur) -> compresseur -> 2 (entrée condenseur).
- Boucle froide : 3 (liquide fond évaporateur) -> pompe froide -> 4 ->
  charge froide (Q_evap) -> 5 -> détendeur boucle froide -> 6 -> évaporateur.
- Boucle chaude : 7 (liquide fond condenseur) -> pompe chaude -> 8 ->
  puits chaud (Q_cond) -> 9 -> détendeur boucle chaude -> 10 -> condenseur.
- Retour condensat : 7 -> détendeur condensat -> 11 -> évaporateur (débit m_v).

Points d'état (contigus 1..11 ; rôles = identifiants stables du contrat) :

| index | rôle | phase typique | définition |
|---|---|---|---|
| 1 | `evap_outlet` | vapeur saturée (x=1) | sortie vapeur évaporateur à P_evap |
| 2 | `comp1_discharge` | vapeur surchauffée | refoulement compresseur à P_cond |
| 3 | `evap_liquid_out` | liquide saturé (x=0) | liquide fond évaporateur à P_evap |
| 4 | `cold_pump_outlet` | liquide sous-refroidi | sortie pompe froide à P_cold_loop |
| 5 | `cold_load_outlet` | liquide sous-refroidi | retour charge froide à P_cold_loop, T_cold_return |
| 6 | `evap_inlet` | diphasique / liquide | détente isenthalpique vers P_evap |
| 7 | `cond_outlet` | liquide saturé (x=0) | liquide fond condenseur à P_cond (branchement) |
| 8 | `hot_pump_outlet` | liquide sous-refroidi | sortie pompe chaude à P_hot_loop |
| 9 | `hot_sink_outlet` | liquide sous-refroidi | retour puits chaud à P_hot_loop, T_hot_return |
| 10 | `cond_inlet` | liquide sous-refroidi | détente isenthalpique vers P_cond |
| 11 | `makeup_inlet` | diphasique | condensat détendu de P_cond à P_evap |

Bilans (travail des pompes inclus dans l'enthalpie des boucles, Modèle B) :
- ``w_p_cold = v_f(P_evap) * (P_cold_loop - P_evap) / eta_pump_cold``
- ``m_cold = Q_evap / (h5 - h4)`` ; ``W_pump_cold = m_cold * w_p_cold``
- Bilan enceinte évaporateur : ``m_v = (Q_evap + W_pump_cold) / (h1 - h7)``
- ``W_comp = m_v * (h2 - h1)``
- ``w_p_hot = v_f(P_cond) * (P_hot_loop - P_cond) / eta_pump_hot``
- Bilan enceinte condenseur : ``m_hot = m_v * (h2 - h7) / (h7 - h9)``
- ``W_pump_hot = m_hot * w_p_hot`` ; ``Q_cond = m_hot * (h8 - h9)``
- Bilan global exact : ``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot``.
- ``COP cycle = Q_evap / W_comp`` (compresseur seul) ;
- ``COP machine = Q_evap / (W_comp + W_pump_cold + W_pump_hot)`` (champ ``cop``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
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
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "open_base"
_REQUIRED_PARAMS = (
    "T_cold_return_K",
    "T_hot_return_K",
    "P_cold_loop_Pa",
    "P_hot_loop_Pa",
    "eta_pump_cold",
    "eta_pump_hot",
)


def run_open_base(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle ouvert R718 à contact direct (SERENADE, figure 7).

    Rôle :
        À utiliser pour évaluer et comparer un cycle ouvert à contact direct
        (où l'eau des boucles froide et chaude est directement le réfrigérant)
        aux cycles fermés. Calcule simultanément le COP cycle (compresseur seul)
        et le COP machine (compresseur + deux pompes de boucle) avec bilan
        d'énergie fermé incluant l'échauffement hydraulique des pompes.

    Entrées (unités) :
        ``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        ``params`` : ``eta_is`` (1), ``T_cold_return_K`` (K), ``T_hot_return_K`` (K),
        ``P_cold_loop_Pa`` (Pa), ``P_hot_loop_Pa`` (Pa), ``eta_pump_cold`` (1),
        ``eta_pump_hot`` (1), et ``compressor_model`` optionnel (défaut 0) ;
        ``backend`` optionnel.

    Sorties (unités) :
        ``Result`` (SI, ``cop_basis="electric"``) : ``cop`` = COP machine (1),
        ``electric_power_W`` = W_comp + W_pump_cold + W_pump_hot (W),
        ``condenser_duty_W`` (W), ``mass_flow_kg_per_s`` = débit vapeur (kg/s),
        ``mass_flows_kg_per_s`` (``vapor``, ``cold_loop``, ``hot_loop``, ``makeup``),
        ``diagnostics`` (``cop_cycle``, ``cop_machine``, puissances séparées),
        et 11 points d'état contigus.

    Équations :
        Pompes incompressibles ; détentes isenthalpiques ; bilans de masse et
        d'énergie sur les deux enceintes à contact direct ; fermeture exacte
        ``Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot`` (voir module).

    Hypothèses :
        Sorties vapeur et liquide saturées dans les deux enceintes ; aucune
        perte de charge interne ; retour condensat vers l'évaporateur par
        détendeur isenthalpique ; travail des pompes dissipé en enthalpie.

    Limites :
        Modèle stationnaire sans pertes thermiques d'enceinte ni gaz
        incondensables ; non validé contre des mesures expérimentales.

    Statuts :
        ``infeasible`` si un paramètre manque/est hors bornes, si
        ``T_cold_return_K <= T_evap_K``, ``T_hot_return_K >= T_cond_K``,
        ``P_cold_loop_Pa <= P_evap`` ou ``P_hot_loop_Pa <= P_cond``, ou si un
        écart enthalpique ou débit est <= 0 ; ``out_of_domain`` sous le point
        triple ou hors domaine backend ; ``TypeError`` si un type est faux.

    Références :
        Rapport ADEME/APRED SERENADE (2019), figure 7 (cibles OCR indicatives ;
        # TODO: verify source sur les paramètres de pompes et rendements).
    """
    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    comp_spec, model_reason = resolve_compressor_model(params)
    if model_reason is not None or comp_spec is None:
        return fail("infeasible", model_reason or "invalid compressor_model")
    if (reason := comp_spec.model.validate_params(params) or conditions_problem(conditions)) is not None:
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
        return fail(
            "infeasible",
            f"T_cold_return_K ({t_cold_ret!r}) must exceed T_evap_K ({conditions.T_evap_K!r})",
        )
    if t_hot_ret >= conditions.T_cond_K:
        return fail(
            "infeasible",
            f"T_hot_return_K ({t_hot_ret!r}) must be below T_cond_K ({conditions.T_cond_K!r})",
        )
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
        state2 = comp_spec.model.compress(props, state1, p_cond, params)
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
        state11 = props.state("P", p_evap, "H", state7.h_J_per_kg)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    dh_cold_load = state5.h_J_per_kg - state4.h_J_per_kg
    if dh_cold_load <= 0.0:
        return fail("infeasible", f"non-positive cold-loop enthalpy rise h5-h4 = {dh_cold_load!r} J/kg")
    m_cold = conditions.Q_evap_W / dh_cold_load
    w_pump_cold = m_cold * w_p_cold_spec

    dh_evap_vapor = state1.h_J_per_kg - state7.h_J_per_kg
    if dh_evap_vapor <= 0.0:
        return fail("infeasible", f"non-positive vapor enthalpy span h1-h7 = {dh_evap_vapor!r} J/kg")
    m_vapor = (conditions.Q_evap_W + w_pump_cold) / dh_evap_vapor
    w_comp_spec = state2.h_J_per_kg - state1.h_J_per_kg
    if w_comp_spec <= 0.0:
        return fail("infeasible", f"non-positive compressor specific work = {w_comp_spec!r} J/kg")
    w_comp = m_vapor * w_comp_spec

    dh_hot_vessel = state7.h_J_per_kg - state10.h_J_per_kg
    if dh_hot_vessel <= 0.0:
        return fail("infeasible", f"non-positive hot-loop enthalpy drop h7-h10 = {dh_hot_vessel!r} J/kg")
    m_hot = m_vapor * (state2.h_J_per_kg - state7.h_J_per_kg) / dh_hot_vessel
    w_pump_hot = m_hot * w_p_hot_spec
    w_pump_total = w_pump_cold + w_pump_hot
    electric_power = w_comp + w_pump_total
    q_cond = m_hot * (state8.h_J_per_kg - state9.h_J_per_kg)

    # COP cycle = compresseur seul ; COP machine = compresseur + deux pompes de boucle.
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
        suction_volume_flow_m3_per_s=m_vapor / state1.rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=state2.T_K,
        state_points=(
            to_state_point(1, "evaporator vapor outlet / compressor suction", state1, "evap_outlet"),
            to_state_point(2, "compressor discharge / condenser vapor inlet", state2, "comp1_discharge"),
            to_state_point(3, "evaporator liquid outlet / cold pump suction", state3, "evap_liquid_out"),
            to_state_point(4, "cold pump outlet / cooling load inlet", state4, "cold_pump_outlet"),
            to_state_point(5, "cooling load outlet / cold valve inlet", state5, "cold_load_outlet"),
            to_state_point(6, "cold valve outlet / evaporator spray inlet", state6, "evap_inlet"),
            to_state_point(7, "condenser liquid outlet (hot pump & makeup split)", state7, "cond_outlet"),
            to_state_point(8, "hot pump outlet / heat sink inlet", state8, "hot_pump_outlet"),
            to_state_point(9, "heat sink outlet / hot valve inlet", state9, "hot_sink_outlet"),
            to_state_point(10, "hot valve outlet / condenser spray inlet", state10, "cond_inlet"),
            to_state_point(11, "condensate makeup valve outlet / evaporator inlet", state11, "makeup_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=model_inactive_warnings(params, has_compressor=True),
        stage_pressure_ratios=(p_cond / p_evap,),
        stage_discharge_temperatures_K=(state2.T_K,),
        stage_suction_volume_flows_m3_per_s=(m_vapor / state1.rho_kg_per_m3,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={
            "vapor": m_vapor,
            "cold_loop": m_cold,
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
        },
    )


open_base = run_open_base
