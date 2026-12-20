"""Cycle à compression N-étages avec cascade de ballons flash ouverts.

Généralisation du cycle à ballon flash à N étages : entre chaque paire de
compresseurs, un ballon flash à la pression intermédiaire correspondante,
alimenté par la détente du liquide de l'étage supérieur. La vapeur du
ballon k alimente le compresseur k+1 ; son liquide est détendu vers le
ballon k-1 (ou l'évaporateur pour k = 1).

Boucle : 1 -> comp1 -> ballon 1 -> comp2 -> … -> ballon N-1 -> compN ->
condenseur -> 3 -> détente vers ballon N-1 -> … -> ballon 1 -> détente ->
évaporateur -> 1. (L'ordre numérique des points d'état ci-dessous regroupe
la branche condenseur, comme au cycle à deux étages.)

Points d'état (contigus 1..4N, soit M = 4N) et rôles stables :

| index | rôle | définition |
|---|---|---|
| 1 | `evap_outlet` | vapeur saturée à P_evap (aspiration compresseur 1) |
| 2 | `comp1_discharge` | refoulement compresseur 1 à P_1 |
| 3 | `cond_outlet` | liquide saturé à P_cond |
| 4 | `tank{N-1}_inlet` | liquide de 3 détendu à P_{N-1} (ou `evap_inlet` si N = 1) |
| puis, pour k = N-1 … 1 | `tank{k}_liquid_out` | liquide saturé du ballon k à P_k |
| | `tank{k}_vapor_out` | vapeur saturée du ballon k (aspiration compresseur k+1) |
| | `comp{k+1}_discharge` | refoulement du compresseur k+1 |
| | `tank{k-1}_inlet` / `evap_inlet` | liquide du ballon k détendu vers le ballon k-1 / l'évaporateur |

Pour N = 1, on retrouve la numérotation du cycle simple ; pour N = 2,
celle du cycle à ballon flash à deux étages.

Pressions intermédiaires : par défaut, rapport de pression égal par étage,
``P_k = P_evap * (P_cond/P_evap)^(k/N)`` (k = 0..N, P_0 = P_evap,
P_N = P_cond). Surcharge optionnelle : toutes les clés ``P_int_1_Pa`` …
``P_int_{N-1}_Pa`` ensemble, strictement croissantes et entre les
saturations, sinon `infeasible`.

Paramètres requis : ``eta_is`` (1, tous les étages, sans défaut),
``n_stages`` (entier >= 1, lu comme un nombre).

Hypothèses : compresseurs adiabatiques à eta_is constant ; ballons =
mélangeurs directs permanents à sorties saturées, sans échange ni travail ;
détentes isenthalpiques ; sorties saturées ; aucune perte de pression.

Bilans par ballon, avec hf_k/hg_k les enthalpies saturées liquide/vapeur à
P_k et la convention hf_N := h3 (enthalpie du liquide condenseur, point 3) :
entrées du ballon k = refoulement compresseur k (débit m_k, enthalpie
h_out_k) + liquide venant de l'étage supérieur (débit m_{k+1}, enthalpie
hf_{k+1}) ; sorties = m_{k+1} en vapeur (hg_k) et m_k en liquide (hf_k).
D'où la récurrence ``m_{k+1} = m_k * (h_out_k - hf_k) / (hg_k - hf_{k+1})``
pour k = 1..N-1, avec ``m_1 = Q_evap / (h_in_1 - h_evap_inlet)`` (h_in_1 =
enthalpie de l'état 1 ; h_evap_inlet = hf_1 si N > 1, h3 si N = 1).
``W = somme_k m_k*(h_out_k - h_in_k)`` ;
``Q_cond = m_N*(h_out_N - h3)`` ; bilan télescopique
``Q_cond = Q_evap + W``. Tout dénominateur <= 0 ou débit m_k <= 0 est
`infeasible`.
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
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, StatePoint

TOPOLOGY_ID = "n_stage_flash_cascade"


def run_n_stage_flash(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute la cascade de ballons flash à N étages.

Rôle :
    À utiliser pour balayer le nombre d'étages avec ballons flash en
    cascade : chaque ballon alimente l'étage suivant en vapeur et
    l'étage précédent en liquide détendu. Les pressions
    intermédiaires sont égales par défaut, ou imposées par les clés
    P_int_k_Pa.
Entrées (unités) :
    ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis),
    ``n_stages`` (entier >= 1, requis, lu comme un nombre), et soit
    aucune clé ``P_int_k_Pa``, soit toutes les clés P_int_1..P_int_{N-1}
    (Pa) ; ``backend`` optionnel.

Sorties (unités) :
    ``Result`` (SI) : COP électrique (1), ``W`` et ``Q_cond`` (W), débits
    ``m1``..``mN`` (kg/s), rapports de pression et températures de
    refoulement par étage, débits volumiques aspirés par étage
    (m3/s), 4N points d'état.

Équations :
    Pressions par défaut : P_k = P_evap*(P_cond/P_evap)^(k/N) ; sinon les
    clés P_int_k_Pa fournies. Débits par la récurrence du ballon
    (docstring du module) ; bilan télescopique Q_cond = Q_evap + W.

Hypothèses :
    Celles du module : même eta_is partout, séparation complète,
    détentes isenthalpiques, sorties saturées.

Limites :
    Pour N = 1, aucun ballon : le cycle se réduit au cycle simple.
    Les pressions intermédiaires ne sont pas optimisées ici (2c ne
    concerne que le cas à deux étages).

Statuts :
    ``infeasible`` si eta_is manque/hors (0, 1], si n_stages manque, n'est
    pas entier ou < 1, si Q_evap <= 0 ou T_cond <= T_evap, si un jeu
    partiel de clés P_int_* est fourni, si elles ne sont pas strictement
    croissantes/entre les saturations, ou si un dénominateur/débit
    calculé est <= 0 ; ``out_of_domain`` si T_evap est sous le point
    triple ou hors domaine ; ``TypeError`` si un type est faux.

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
    n_stages, reason = parse_n_stages(params)
    if reason is not None or n_stages is None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason or "invalid n_stages")

    domain_reason = triple_point_problem(conditions)
    if domain_reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", domain_reason)

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        pressures, reason = intermediate_pressures(n_stages, params, p_evap, p_cond)
        if reason is not None or pressures is None:
            return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason or "invalid pressures")
        n = n_stages

        evap_out = props.state("T", conditions.T_evap_K, "Q", 1.0)
        cond_out = props.state("T", conditions.T_cond_K, "Q", 0.0)
        tank_liquid = {k: props.state("P", pressures[k], "Q", 0.0) for k in range(1, n)}
        tank_vapor = {k: props.state("P", pressures[k], "Q", 1.0) for k in range(1, n)}
        # suction[k]/discharge[k] sont indexés par étage à partir de 1.
        suction: dict[int, FluidState] = {1: evap_out, **{k + 1: tank_vapor[k] for k in range(1, n)}}
        discharge = {
            k: comp_spec.model.compress(props, suction[k], pressures[k], params) for k in range(1, n + 1)
        }
        cond_flash = props.state("P", pressures[n - 1], "H", cond_out.h_J_per_kg)
        down_stream = {
            k: props.state("P", pressures[k - 1], "H", tank_liquid[k].h_J_per_kg)
            for k in range(1, n)
        }
        evap_inlet = down_stream[1] if n > 1 else cond_flash
    except PropertyDomainError as exc:
        return failure_result(TOPOLOGY_ID, conditions, params, "out_of_domain", str(exc))

    refrigerating_effect = evap_out.h_J_per_kg - evap_inlet.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive refrigerating effect = {refrigerating_effect!r} J/kg",
        )

    mass: dict[int, float] = {1: conditions.Q_evap_W / refrigerating_effect}
    for k in range(1, n):
        hf_next = cond_out.h_J_per_kg if k + 1 == n else tank_liquid[k + 1].h_J_per_kg
        denominator = tank_vapor[k].h_J_per_kg - hf_next
        if denominator <= 0.0:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                f"non-positive tank-{k} energy-balance denominator = {denominator!r} J/kg",
            )
        mass[k + 1] = (
            mass[k] * (discharge[k].h_J_per_kg - tank_liquid[k].h_J_per_kg) / denominator
        )
        if mass[k + 1] <= 0.0:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                f"non-positive mass flow m{k + 1} = {mass[k + 1]!r} kg/s from tank-{k} balance",
            )

    electric_power = sum(
        mass[k] * (discharge[k].h_J_per_kg - suction[k].h_J_per_kg) for k in range(1, n + 1)
    )
    if electric_power <= 0.0:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            f"non-positive total compressor power W = {electric_power!r} W",
        )
    condenser_duty = mass[n] * (discharge[n].h_J_per_kg - cond_out.h_J_per_kg)

    points: list[StatePoint] = []

    def add(state: FluidState, label: str, role: str) -> None:
        points.append(to_state_point(len(points) + 1, label, state, role))

    add(evap_out, "evaporator outlet / compressor-1 suction", "evap_outlet")
    add(
        discharge[1],
        "compressor-1 discharge / condenser inlet" if n == 1
        else "compressor-1 discharge / flash-tank 1 inlet",
        "comp1_discharge",
    )
    add(cond_out, "condenser outlet / expansion inlet", "cond_outlet")
    if n == 1:
        add(cond_flash, "expansion outlet / evaporator inlet", "evap_inlet")
    else:
        add(
            cond_flash,
            f"flash of condenser liquid to P_{n - 1} / flash-tank {n - 1} inlet",
            f"tank{n - 1}_inlet",
        )
        for k in range(n - 1, 0, -1):
            add(tank_liquid[k], f"flash-tank {k} liquid outlet", f"tank{k}_liquid_out")
            add(
                tank_vapor[k],
                f"flash-tank {k} vapor outlet / compressor-{k + 1} suction",
                f"tank{k}_vapor_out",
            )
            add(
                discharge[k + 1],
                f"compressor-{k + 1} discharge / condenser inlet" if k + 1 == n
                else f"compressor-{k + 1} discharge / flash-tank {k + 1} inlet",
                f"comp{k + 1}_discharge",
            )
            if k > 1:
                add(
                    down_stream[k],
                    f"flash of tank {k} liquid to P_{k - 1} / flash-tank {k - 1} inlet",
                    f"tank{k - 1}_inlet",
                )
            else:
                add(
                    down_stream[1],
                    "flash of tank 1 liquid to P_evap / evaporator inlet",
                    "evap_inlet",
                )

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=mass[1],
        condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=mass[1] / suction[1].rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=discharge[n].T_K,
        state_points=tuple(points),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=model_inactive_warnings(params, has_compressor=True),
        stage_pressure_ratios=tuple(
            pressures[k] / pressures[k - 1] for k in range(1, n + 1)
        ),
        stage_discharge_temperatures_K=tuple(discharge[k].T_K for k in range(1, n + 1)),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={f"m{k}": mass[k] for k in range(1, n + 1)},
        stage_suction_volume_flows_m3_per_s=tuple(
            mass[k] / suction[k].rho_kg_per_m3 for k in range(1, n + 1)
        ),
        stage_intercooler_duties_W=(),
    )


n_stage_flash_cascade = run_n_stage_flash
