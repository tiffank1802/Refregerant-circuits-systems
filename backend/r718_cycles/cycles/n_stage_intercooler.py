"""Cycle à compression N-étages avec cascade d'échangeurs intermédiaires fermés.

Après chaque compresseur k < N, la vapeur est refroidie à pression constante
P_k jusqu'à la même température de sortie imposée T_int_out_K, la chaleur
partant vers un puits externe. Un seul débit massique traverse la boucle.

Boucle (ordre numérique = ordre de boucle) : 1 -> comp1 -> échangeur 1 ->
comp2 -> … -> compN -> condenseur -> détendeur -> évaporateur -> 1.

Points d'état (contigus 1..2N+2, soit M = 2N+2) et rôles stables :

| index | rôle | définition |
|---|---|---|
| 1 | `evap_outlet` | vapeur saturée à P_evap (aspiration compresseur 1) |
| par étage k | `comp{k}_discharge` | refoulement du compresseur k à P_k |
| (si k < N) | `intercooler{k}_outlet` | sortie échangeur k à P_k, T_int_out_K |
| avant-dernier | `cond_outlet` | liquide saturé à T_cond |
| dernier | `evap_inlet` | détendeur isenthalpique à P_evap |

Pour N = 1 on retrouve la numérotation du cycle simple (4 points, sans
échangeur : T_int_out_K est alors requis par le contrat mais ignoré) ;
pour N = 2, celle du cycle à échangeur à deux étages.

Pressions intermédiaires : par défaut rapport égal par étage,
``P_k = P_evap * (P_cond/P_evap)^(k/N)`` ; surcharge optionnelle par
toutes les clés ``P_int_1_Pa`` … ``P_int_{N-1}_Pa`` ensemble, strictement
croissantes et entre les saturations, sinon `infeasible`.

Paramètres requis : ``eta_is`` (1), ``n_stages`` (entier >= 1),
``T_int_out_K`` (K) ; optionnel : ``T_sink_K`` (K) — un seul avertissement
est émis si T_int_out_K est plus froide que le puits (et N > 1).

Hypothèses : compresseurs à eta_is constant ; échangeurs à pression
constante, sortie imposée à T_int_out_K commune ; sorties saturées ;
détendeur isenthalpique ; pompe absente (le duty du générateur n'existe pas).

Contraintes par échangeur : ``Tsat(P_k) <= T_int_out_K <= T_refoulement,k``
à tolérances près (voir le cycle à deux étages), sinon `infeasible`.

Énergie (débit unique m) : ``Q_evap = m*(h_1 - h_evap_inlet)`` ;
``W = somme_k m*(h_out_k - h_in_k)`` ; duties d'échangeur
``Q_int_k = m*(h_out_k - h_après_k)`` (tuple par étage, total en
``intercooler_duty_W``) ; ``Q_cond = Q_evap + W - somme(Q_int_k)``.
"""

from __future__ import annotations

from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    eta_problem,
    failure_result,
    intermediate_pressures,
    model_inactive_warnings,
    parameters_used_dict,
    parse_n_stages,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.cycles.two_stage_intercooler import (
    SATURATION_TOL_K as _SAT_TOL_K,
)
from r718_cycles.cycles.two_stage_intercooler import SINK_WARNING
from r718_cycles.cycles.two_stage_intercooler import (
    ZERO_DUTY_TOL_K as _ZERO_TOL_K,
)
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, StatePoint

TOPOLOGY_ID = "n_stage_intercooler"


def run_n_stage_intercooler(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute la cascade d'échangeurs intermédiaires à N étages.

Rôle :
    À utiliser pour balayer N avec un refroidissement intermédiaire
    fermé à température de sortie commune : chaque étage voit la
    même consigne T_int_out_K et le débit est unique. C'est
    l'analogue fermé de la cascade flash, directement comparable à N
    égal.
Entrées (unités) :
    ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1), ``n_stages``
    (entier >= 1), ``T_int_out_K`` (K) requis ; ``T_sink_K`` (K)
    optionnel ; clés ``P_int_k_Pa`` optionnelles (jeu complet) ;
    ``backend`` optionnel.

Sorties (unités) :
    ``Result`` (SI) : COP électrique (1), ``W`` et ``Q_cond`` (W),
    duties d'échangeur par étage et total (W), débits ``m1``..``mN``
    (kg/s, tous égaux), rapports/températures par étage, 2N+2 points.

Équations :
    Pressions égales par défaut ou P_int_k_Pa fournis ; par étage k < N :
    refroidissement à P_k jusqu'à T_int_out_K (garde Tsat/refoulement) ;
    bilan Q_cond = Q_evap + W - somme(Q_int_k) (docstring du module).

Hypothèses :
    Celles du module ; à N = 1, T_int_out_K est ignoré (aucun échangeur,
    aucun avertissement de puits, duty total None).

Limites :
    Même température de sortie pour tous les échangeurs ; puits externe
    non modélisé ; pressions intermédiaires non optimisées.

Statuts :
    ``infeasible`` si eta_is manque/hors (0, 1], si n_stages manque, n'est
    pas entier ou < 1, si T_int_out_K manque, si Q_evap <= 0 ou
    T_cond <= T_evap, si les clés P_int_* sont partielles/désordonnées/
    hors bornes, si T_int_out_K viole une garde d'échangeur, ou si
    l'effet frigorifique/W n'est pas positif ; ``out_of_domain`` si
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
    n_stages, reason = parse_n_stages(params)
    if reason is not None or n_stages is None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason or "invalid n_stages")
    if "T_int_out_K" not in params or params["T_int_out_K"] is None:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            "missing required parameter: T_int_out_K",
        )
    t_int_out = float(params["T_int_out_K"])
    t_sink_raw = params.get("T_sink_K")
    t_sink = float(t_sink_raw) if t_sink_raw is not None else None

    domain_reason = triple_point_problem(conditions)
    if domain_reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", domain_reason)

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    n = n_stages
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        pressures, reason = intermediate_pressures(n, params, p_evap, p_cond)
        if reason is not None or pressures is None:
            return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason or "invalid pressures")

        evap_out = props.state("T", conditions.T_evap_K, "Q", 1.0)
        cond_out = props.state("T", conditions.T_cond_K, "Q", 0.0)
        suction: dict[int, FluidState] = {1: evap_out}
        discharge: dict[int, FluidState] = {}
        after_intercooler: dict[int, FluidState] = {}
        for k in range(1, n + 1):
            discharge[k] = comp_spec.model.compress(props, suction[k], pressures[k], params)
            if k < n:
                t_sat_k = props.saturation_temperature(pressures[k])
                if t_int_out < t_sat_k - _SAT_TOL_K:
                    return failure_result(
                        TOPOLOGY_ID, conditions, params, "infeasible",
                        f"T_int_out_K must be >= Tsat(P_{k}) (compressor-{k + 1} suction "
                        f"would be liquid otherwise; got T_int_out_K={t_int_out!r}, "
                        f"Tsat(P_{k})={t_sat_k!r})",
                    )
                if t_int_out > discharge[k].T_K + _ZERO_TOL_K:
                    return failure_result(
                        TOPOLOGY_ID, conditions, params, "infeasible",
                        f"T_int_out_K must not exceed the stage-{k} discharge temperature "
                        f"(intercooler only cools; got T_int_out_K={t_int_out!r}, "
                        f"T_discharge,{k}={discharge[k].T_K!r})",
                    )
                if abs(t_int_out - discharge[k].T_K) <= _ZERO_TOL_K:
                    after = discharge[k]
                elif abs(t_int_out - t_sat_k) <= _SAT_TOL_K:
                    after = props.state("P", pressures[k], "Q", 1.0)
                else:
                    after = props.state("P", pressures[k], "T", t_int_out)
                after_intercooler[k] = after
                suction[k + 1] = after
        evap_inlet = props.state("P", p_evap, "H", cond_out.h_J_per_kg)
    except PropertyDomainError as exc:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", str(exc))

    refrigerating_effect = evap_out.h_J_per_kg - evap_inlet.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive refrigerating effect = {refrigerating_effect!r} J/kg",
        )
    mdot = conditions.Q_evap_W / refrigerating_effect
    duties = tuple(
        mdot * (discharge[k].h_J_per_kg - after_intercooler[k].h_J_per_kg)
        for k in range(1, n)
    )
    electric_power = sum(
        mdot * (discharge[k].h_J_per_kg - suction[k].h_J_per_kg) for k in range(1, n + 1)
    )
    if electric_power <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive total compressor power W = {electric_power!r} W",
        )
    condenser_duty = mdot * (discharge[n].h_J_per_kg - cond_out.h_J_per_kg)

    warnings: tuple[str, ...] = model_inactive_warnings(params, has_compressor=True)
    if n > 1 and t_sink is not None and t_int_out < t_sink:
        warnings = (SINK_WARNING, *warnings)

    points: list[StatePoint] = []

    def add(state: FluidState, label: str, role: str) -> None:
        points.append(to_state_point(len(points) + 1, label, state, role))

    add(evap_out, "evaporator outlet / compressor-1 suction", "evap_outlet")
    for k in range(1, n + 1):
        add(
            discharge[k],
            f"compressor-{k} discharge / "
            + ("condenser inlet" if k == n else f"intercooler-{k} inlet"),
            f"comp{k}_discharge",
        )
        if k < n:
            add(
                after_intercooler[k],
                f"intercooler-{k} outlet / compressor-{k + 1} suction",
                f"intercooler{k}_outlet",
            )
    add(cond_out, "condenser outlet / expansion inlet", "cond_outlet")
    add(evap_inlet, "expansion outlet / evaporator inlet", "evap_inlet")

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=mdot,
        condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=mdot / suction[1].rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=discharge[n].T_K,
        state_points=tuple(points),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=tuple(
            pressures[k] / pressures[k - 1] for k in range(1, n + 1)
        ),
        stage_discharge_temperatures_K=tuple(discharge[k].T_K for k in range(1, n + 1)),
        intercooler_duty_W=sum(duties) if duties else None,
        mass_flows_kg_per_s={f"m{k}": mdot for k in range(1, n + 1)},
        stage_suction_volume_flows_m3_per_s=tuple(
            mdot / suction[k].rho_kg_per_m3 for k in range(1, n + 1)
        ),
        stage_intercooler_duties_W=duties,
    )


n_stage_intercooler = run_n_stage_intercooler
