"""N-stage vapour compression with closed intercooler cascade.

Generalisation of ``two_stage_intercooler`` to N stages with a single
mass flow. After each stage k < N the vapour is cooled at constant P_k to
``T_int_out_K`` (required, same for all intercoolers), rejecting heat to an
external sink outside the refrigerant loop. Stage pressures default to
equal pressure ratios and can be overridden with ``P_int_1_Pa`` ..
``P_int_{N-1}_Pa`` (see ``cycles/common.intermediate_pressures``). With
N=1 there is no intercooler: ``T_int_out_K`` is still required by the
parameter contract but is ignored (not validated, no sink warning), and
the cycle reduces to ``simple_stage``. With N=1 there is also no
intercooler duty: ``intercooler_duty_W`` is ``None`` and
``stage_intercooler_duties_W`` is empty.

State-point numbering (contiguous 1..2N+2; the number depends on N) in
loop order, with stable machine-readable role ids (``StatePoint.role``,
part of the JSON contract; unique, deterministic for a given N):

    1                 evap_outlet          evaporator outlet
    per stage k:      comp{k}_discharge    compressor-k discharge at P_k
                      intercooler{k}_outlet  [k<N] cooled vapour, comp-k+1 suction
    then:             cond_outlet          condenser outlet (saturated liquid)
                      evap_inlet           isenthalpic expansion outlet

Loop: 1 -> comp1 -> intercooler1 -> comp2 -> … -> compN -> condenser ->
cond_outlet -> evap_inlet -> evaporator -> 1. For N=1 this is
``simple_stage`` numbering, for N=2 ``two_stage_intercooler`` numbering.

Role-id naming scheme (all cycles): ``evap_outlet``, ``evap_inlet``,
``cond_outlet``, ``comp{k}_discharge``, ``intercooler{k}_outlet``,
``tank{k}_liquid_out``, ``tank{k}_vapor_out``, ``tank{k}_inlet``.

Assumptions (Rule #6):
- Same constant isentropic efficiency ``eta_is`` (required, no default)
  for all stages; adiabatic compressors, negligible KE/PE.
- Each intercooler is at constant P_k (no pressure drop) with outlet
  temperature fixed at ``T_int_out_K``; rejected heat leaves the loop.
  Per intercooler: ``Tsat(P_k) <= T_int_out_K <= T_discharge,k`` within
  the 1e-6 K tolerances of ``two_stage_intercooler`` (saturated-vapour
  PX evaluation at exact saturation; zero-duty clamp at equality with
  the discharge temperature), otherwise ``infeasible``.
- Optional ``T_sink_K`` (default None): if given and ``T_int_out_K`` is
  colder than the sink (and N > 1), one sink warning is reported.
- Evaporator outlet saturated vapour; condenser outlet saturated liquid
  expanding isenthalpically straight to P_evap; no other pressure drops.
- ``T_source_K`` unused (echoed); ``thermal_input_power_W`` = 0.0.

Balances with single mass flow m: ``m = Q_evap/(h_in,1 - h_evap_inlet)``,
``W = sum_k m*(h_dis,k - h_in,k)``, per-intercooler duties
``Q_int,k = m*(h_dis,k - h_after,k)`` (reported as a tuple and summed in
``intercooler_duty_W``), ``Q_cond = m*(h_dis,N - h_cond_out)``
``= Q_evap + W - sum(Q_int,k)``; ``COP = Q_evap/W``.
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
    """Run the intercooler cascade. See module docstring for assumptions.

    Required: ``eta_is``, integer ``n_stages`` >= 1, ``T_int_out_K``
    (ignored when ``n_stages`` = 1). Optional: ``T_sink_K``, all of
    ``P_int_1_Pa`` .. ``P_int_{N-1}_Pa``.
    """
    check_param_types(params, allow_none=frozenset({"T_sink_K"}))
    reason = eta_problem(params) or conditions_problem(conditions)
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
    eta_is = float(params["eta_is"])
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
            discharge[k] = compress(props, suction[k], pressures[k], eta_is)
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

    warnings: tuple[str, ...] = ()
    if n > 1 and t_sink is not None and t_int_out < t_sink:
        warnings = (SINK_WARNING,)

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
