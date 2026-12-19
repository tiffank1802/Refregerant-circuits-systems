"""Two-stage vapour compression with a closed intercooler heat exchanger.

After compressor 1, the vapour is cooled at constant ``P_int_Pa`` in a heat
exchanger to ``T_int_out_K`` (both required parameters), rejecting the heat
to an external sink outside the refrigerant loop. Compressor 2 then
compresses the cooled vapour to condensing pressure. One mass flow
circulates through the whole loop.

State-point numbering (contiguous 1..6, the convention for all cycles —
ids are part of the JSON contract / UI):

    1  evaporator outlet              saturated vapour at T_evap
    2  compressor-1 discharge         superheated at P_int
    3  intercooler outlet             at P_int, T_int_out_K (compressor-2 suction)
    4  compressor-2 discharge         superheated at P_cond
    5  condenser outlet               saturated liquid at T_cond
    6  expansion outlet               isenthalpic flash of 5 (h6 = h5)

Loop order: 1 -> 2 -> 3 (intercooler) -> 4 -> condenser -> 5 -> 6 ->
evaporator -> 1.

Assumptions (Rule #6):
- Same constant isentropic efficiency ``eta_is`` (required, no default —
  Rule #3) for both stages; adiabatic compressors, negligible
  kinetic/potential energy (see ``components/compressor.py``).
- Intercooler is at constant pressure ``P_int`` (no pressure drop) with
  outlet temperature fixed by the required parameter ``T_int_out_K``;
  the rejected heat ``Q_int = m*(h2 - h3)`` leaves the refrigerant loop
  to an external sink that is not modelled further.
- ``T_int_out_K`` must satisfy ``Tsat(P_int) <= T_int_out_K <= T2`` (stage-1
  discharge temperature), otherwise ``infeasible``: below saturation the
  compressor-2 suction would be liquid, and above ``T2`` the exchanger
  would have to heat. The saturation bound is applied with the 1e-6 K
  ``SATURATION_TOL_K`` tolerance, since inverse saturation evaluations are
  not exact at the 1e-7 K level. Equality with ``T2`` within a small numerical
  tolerance (1e-6 K) is the no-intercooling limit (zero duty, state 3
  taken as state 2). At exactly ``Tsat(P_int)`` state 3 is saturated
  vapour (evaluated via PX, since CoolProp rejects exact-saturation PT).
- Optional ``T_sink_K`` (default None): if given and ``T_int_out_K`` is
  colder than the sink, a warning is reported on the result (not an error).
- Evaporator outlet saturated vapour; condenser outlet saturated liquid
  (x = 0 at T_cond) expanding isenthalpically straight to ``P_evap``.
- No other pressure drops; ``T_source_K`` unused (echoed only);
  ``thermal_input_power_W`` is 0.0 (electric cycle).

Balances with single mass flow ``m``:
``m = Q_evap/(h1 - h6)``; ``W = m*(h2 - h1) + m*(h4 - h3)``;
``Q_cond = m*(h4 - h5) = Q_evap + W - Q_int``; ``COP = Q_evap/W``.
``P_int_Pa`` must lie strictly between the saturation pressures or the
result is ``infeasible``.
"""

from __future__ import annotations

from collections.abc import Mapping

from r718_cycles.components.compressor import compress
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    eta_problem,
    failure_result,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result

TOPOLOGY_ID = "two_stage_intercooler"

# Numerical tolerances [K] for the two equality limits of T_int_out_K.
ZERO_DUTY_TOL_K = 1e-6
SATURATION_TOL_K = 1e-6

SINK_WARNING = "intercooler outlet colder than the heat sink, a colder source is required"


def run_two_stage_intercooler(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Run the closed-intercooler two-stage cycle. See module docstring.

    Required parameters: ``eta_is`` in (0, 1], ``P_int_Pa``, ``T_int_out_K``.
    Optional: ``T_sink_K``.
    """
    check_param_types(params, allow_none=frozenset({"T_sink_K"}))
    reason = eta_problem(params) or conditions_problem(conditions)
    if reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason)
    for required in ("P_int_Pa", "T_int_out_K"):
        if required not in params or params[required] is None:
            return failure_result(
                TOPOLOGY_ID, conditions, params, "infeasible",
                f"missing required parameter: {required}",
            )
    eta_is = float(params["eta_is"])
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
        state2 = compress(props, state1, p_int, eta_is)  # stage-1 discharge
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
        state4 = compress(props, state3, p_cond, eta_is)  # stage-2 discharge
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

    warnings: tuple[str, ...] = ()
    if t_sink is not None and t_int_out < t_sink:
        warnings = (SINK_WARNING,)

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
            to_state_point(3, "intercooler outlet / compressor-2 suction", state3, "intercooler1_outlet"),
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


# Name matching the module/topology id, for import convenience.
two_stage_intercooler = run_two_stage_intercooler
