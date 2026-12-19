"""Two-stage vapour compression with open flash-tank intercooling.

The stage-1 discharge vapour is desuperheated by direct contact, inside a
flash tank, with a throttled stream of condenser liquid. The tank liquid
outlet feeds the evaporator; the tank vapour outlet feeds compressor 2.

State-point numbering (contiguous 1..8, the convention for all cycles —
ids are part of the JSON contract / UI):

    1  evaporator outlet              saturated vapour at T_evap
    2  compressor-1 discharge         superheated at P_int
    3  condenser outlet               saturated liquid at T_cond
    4  flash of 3 to P_int            isenthalpic (h4 = h3), tank inlet
    5  flash-tank liquid outlet       saturated liquid at P_int
    6  flash-tank vapour outlet       saturated vapour at P_int
    7  compressor-2 discharge         superheated at P_cond
    8  flash of 5 to P_evap           isenthalpic (h8 = h5), evaporator inlet

Loop order: 1 -> 2 -> tank (mixing with 4) -> outlets 6 -> 7 -> condenser
-> 3 -> 4 -> tank; and 5 -> 8 -> evaporator -> 1.

Assumptions (Rule #6):
- Same constant isentropic efficiency ``eta_is`` (required parameter, no
  default — Rule #3) for both compressor stages; adiabatic compressors,
  negligible kinetic/potential energy (see ``components/compressor.py``).
- Flash tank is a steady direct-contact mixer at ``P_int_Pa`` (required
  parameter in this step; optimising it is Step 2c, not done here).
  Tank outlets are saturated liquid (5) and saturated vapour (6) in phase
  equilibrium at ``P_int``; the tank itself has no heat/work transfer.
- Throttling valves are isenthalpic and adiabatic; evaporator outlet is
  saturated vapour, condenser outlet saturated liquid (x = 0 at T_cond).
- No pressure drops anywhere; ``T_source_K`` unused (echoed only).
- ``thermal_input_power_W`` is 0.0 (electric cycle).

Mass flows: ``m1`` circulates through evaporator and compressor 1;
``m3`` through compressor 2 and condenser. Tank balances (mass: in
``m1 + m3``, out ``m1 + m3``; energy below) give

    m3*h4 + m1*h2 = m3*h6 + m1*h5   =>   m3 = m1*(h2 - h5)/(h6 - h4)
    m1 = Q_evap / (h1 - h8),  h8 = h5

``Q_evap = m1*(h1 - h8)``; ``W = m1*(h2 - h1) + m3*(h7 - h6)``;
``Q_cond = m3*(h7 - h3) = Q_evap + W``; ``COP = Q_evap/W``.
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

TOPOLOGY_ID = "two_stage_flash_tank"


def run_two_stage_flash(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Run the flash-tank two-stage cycle. See module docstring for assumptions.

    Required parameters: ``eta_is`` in (0, 1], ``P_int_Pa``.
    """
    check_param_types(params)
    reason = eta_problem(params) or conditions_problem(conditions)
    if reason is not None:
        return failure_result(TOPOLOGY_ID, conditions, params, "infeasible", reason)
    if "P_int_Pa" not in params:
        return failure_result(
            TOPOLOGY_ID, conditions, params, "infeasible",
            "missing required parameter: P_int_Pa",
        )
    eta_is = float(params["eta_is"])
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
        state2 = compress(props, state1, p_int, eta_is)  # stage-1 discharge
        state3 = props.state("T", conditions.T_cond_K, "Q", 0.0)  # saturated liquid
        state4 = props.state("P", p_int, "H", state3.h_J_per_kg)  # flash into tank
        state5 = props.state("P", p_int, "Q", 0.0)  # tank liquid outlet
        state6 = props.state("P", p_int, "Q", 1.0)  # tank vapour outlet
        state7 = compress(props, state6, p_cond, eta_is)  # stage-2 discharge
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
            to_state_point(2, "compressor-1 discharge / flash-tank inlet", state2, "comp1_discharge"),
            to_state_point(3, "condenser outlet / expansion inlet", state3, "cond_outlet"),
            to_state_point(4, "flash of condenser liquid to P_int / tank inlet", state4, "tank1_inlet"),
            to_state_point(5, "flash-tank liquid outlet", state5, "tank1_liquid_out"),
            to_state_point(6, "flash-tank vapour outlet / compressor-2 suction", state6, "tank1_vapor_out"),
            to_state_point(7, "compressor-2 discharge / condenser inlet", state7, "comp2_discharge"),
            to_state_point(8, "flash of tank liquid to P_evap / evaporator inlet", state8, "evap_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=(),
        stage_pressure_ratios=(p_int / p_evap, p_cond / p_int),
        stage_discharge_temperatures_K=(state2.T_K, state7.T_K),
        stage_suction_volume_flows_m3_per_s=(
            m1 / state1.rho_kg_per_m3,
            m3 / state6.rho_kg_per_m3,
        ),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"evaporator": m1, "condenser": m3},
    )


# Name matching the module/topology id, for import convenience.
two_stage_flash_tank = run_two_stage_flash
