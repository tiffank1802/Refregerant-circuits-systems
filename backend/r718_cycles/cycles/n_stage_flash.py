"""N-stage vapour compression with open flash-tank intercooling cascade.

Generalisation of ``two_stage_flash`` to N stages. Tanks k = 1..N-1 sit at
pressures P_k (P_0 = P_evap, P_N = P_cond). Compressor 1 takes saturated
vapour from the evaporator; compressor k+1 takes saturated vapour from
tank k. Condenser liquid is flashed isenthalpically (h unchanged) into
tank N-1; tank-k liquid is flashed into tank k-1; tank-1 liquid is flashed
into the evaporator. Stage pressures default to equal pressure ratios and
can be overridden with ``P_int_1_Pa`` .. ``P_int_{N-1}_Pa`` (see
``cycles/common.intermediate_pressures``).

State-point numbering (contiguous 1..4N; the number depends on N) and the
stable machine-readable role ids (``StatePoint.role``, part of the JSON
contract; unique within a result, deterministic for a given N):

    1            evap_outlet            evaporator outlet (comp-1 suction)
    2            comp1_discharge        into tank 1 (or condenser if N=1)
    3            cond_outlet            condenser outlet (saturated liquid)
    4            evap_inlet             expansion outlet        [N=1 only]
                 tank{N-1}_inlet        condenser liquid flashed into tank N-1
    then for k = N-1 down to 1:
                 tank{k}_liquid_out     saturated liquid leaving tank k
                 tank{k}_vapor_out      saturated vapor leaving tank k
                 comp{k+1}_discharge    into tank k (or condenser if k+1=N)
                 tank{k-1}_inlet        tank-k liquid flashed into tank k-1
                                        [k>1], or evap_inlet [k=1]

Loop order: 1 -> 2 -> tank 1 -> comp2 -> … -> tank N-1 -> compN ->
condenser -> 3 -> 4 -> tank N-1 -> … -> tank 1 -> evaporator -> 1.
For N=1 this reduces to ``simple_stage`` numbering and for N=2 to
``two_stage_flash`` numbering.

Role-id naming scheme (all cycles): ``evap_outlet``, ``evap_inlet``,
``cond_outlet``, ``comp{k}_discharge``, ``intercooler{k}_outlet``,
``tank{k}_liquid_out``, ``tank{k}_vapor_out``, ``tank{k}_inlet``.

Assumptions (Rule #6):
- Same constant isentropic efficiency ``eta_is`` (required, no default)
  for all stages; adiabatic compressors, negligible KE/PE.
- Each tank is a steady direct-contact mixer at P_k with saturated liquid
  and vapour outlets in phase equilibrium; no heat/work transfer.
- All throttling is isenthalpic/adiabatic; evaporator outlet saturated
  vapour, condenser outlet saturated liquid; no pressure drops.
- ``T_source_K`` unused (echoed); ``thermal_input_power_W`` = 0.0.

With hf_k/hg_k the saturated liquid/vapour enthalpies at P_k and
hf_N := condenser-outlet liquid enthalpy, tank-k mass+energy balances
(vapour out m_{k+1}, liquid out m_k) give
``m_{k+1} = m_k * (h_out,k - hf_k) / (hg_k - hf_{k+1})`` where h_out,k is
the compressor-k discharge enthalpy. ``m_1`` follows from
``Q_evap = m_1 * (h_in,1 - h_evap_inlet)``. ``W = sum_k m_k*(h_out,k -
h_in,k)``, ``Q_cond = m_N*(h_out,N - h_cond_outlet)``. Any non-positive
denominator or mass flow is ``infeasible``.
"""

from __future__ import annotations

from collections.abc import Mapping

from r718_cycles.components.compressor import compress
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    eta_problem,
    failure_result,
    intermediate_pressures,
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
    """Run the flash-tank cascade. See module docstring for assumptions.

    Required: ``eta_is`` in (0, 1], integer ``n_stages`` >= 1. Optional:
    all of ``P_int_1_Pa`` .. ``P_int_{N-1}_Pa`` (strictly increasing).
    """
    check_param_types(params)
    reason = eta_problem(params) or conditions_problem(conditions)
    if reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason)
    n_stages, reason = parse_n_stages(params)
    if reason is not None or n_stages is None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason or "invalid n_stages")
    eta_is = float(params["eta_is"])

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
        # suction[k], discharge[k] are 1-indexed by stage.
        suction: dict[int, FluidState] = {1: evap_out, **{k + 1: tank_vapor[k] for k in range(1, n)}}
        discharge = {
            k: compress(props, suction[k], pressures[k], eta_is) for k in range(1, n + 1)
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
            f"flash of condenser liquid to P_{n - 1} / tank {n - 1} inlet",
            f"tank{n - 1}_inlet",
        )
        for k in range(n - 1, 0, -1):
            add(tank_liquid[k], f"flash-tank {k} liquid outlet", f"tank{k}_liquid_out")
            add(
                tank_vapor[k],
                f"flash-tank {k} vapor outlet / compressor {k + 1} suction",
                f"tank{k}_vapor_out",
            )
            add(
                discharge[k + 1],
                f"compressor {k + 1} discharge / condenser inlet" if k + 1 == n
                else f"compressor {k + 1} discharge / flash-tank {k} inlet",
                f"comp{k + 1}_discharge",
            )
            if k > 1:
                add(
                    down_stream[k],
                    f"flash of tank {k} liquid to P_{k - 1} / tank {k - 1} inlet",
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
        warnings=(),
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
