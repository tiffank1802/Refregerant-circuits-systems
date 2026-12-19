"""Stage-field contract tests for every topology.

Eta values are test fixtures, not literature values (project rule: no
invented literature values).
"""

from __future__ import annotations

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.types import Conditions

# Test (a): every topology reports stage suction volume flows consistent
# with the stage count and with the overall suction volume flow.


@pytest.mark.parametrize("topology_id", sorted(TOPOLOGIES))
def test_stage_fields_contract(
    topology_id: str,
    contract_conditions: Conditions,
    contract_params: dict,
) -> None:
    result = TOPOLOGIES[topology_id].run(contract_conditions, contract_params[topology_id])
    assert result.status == "ok", result.reason
    flows = result.stage_suction_volume_flows_m3_per_s
    assert len(flows) == len(result.stage_pressure_ratios)
    assert all(v > 0.0 for v in flows)
    if flows and topology_id != "steam_jet_single":
        suction = result.suction_volume_flow_m3_per_s
        assert suction is not None
        assert flows[0] == pytest.approx(suction, rel=1e-12)


# Test (b): the flash-tank two-stage cycle equals the two-stage flash cascade.


def test_two_stage_flash_matches_n_stage_flash_cascade(
    contract_conditions: Conditions,
    contract_params: dict,
) -> None:
    two_params = contract_params["two_stage_flash_tank"]
    result_two = TOPOLOGIES["two_stage_flash_tank"].run(contract_conditions, two_params)
    n_params = {
        "eta_is": two_params["eta_is"],
        "n_stages": 2.0,
        "P_int_1_Pa": two_params["P_int_Pa"],
    }
    result_n = TOPOLOGIES["n_stage_flash_cascade"].run(contract_conditions, n_params)
    flows_two = result_two.stage_suction_volume_flows_m3_per_s
    flows_n = result_n.stage_suction_volume_flows_m3_per_s
    assert len(flows_two) == 2
    assert len(flows_n) == 2
    for x, y in zip(flows_two, flows_n):
        assert x == pytest.approx(y, rel=1e-9)


# Test (c): the closed-intercooler two-stage cycle equals the N-stage
# intercooler cascade (with the same intermediate pressure and outlet
# temperature).


def test_two_stage_intercooler_matches_n_stage_intercooler(
    contract_conditions: Conditions,
    contract_params: dict,
) -> None:
    params_two = contract_params["two_stage_intercooler"]
    result_two = TOPOLOGIES["two_stage_intercooler"].run(contract_conditions, params_two)
    params_n = {
        "eta_is": params_two["eta_is"],
        "n_stages": 2.0,
        "P_int_1_Pa": params_two["P_int_Pa"],
        "T_int_out_K": params_two["T_int_out_K"],
        "T_sink_K": params_two["T_sink_K"],
    }
    result_n = TOPOLOGIES["n_stage_intercooler"].run(contract_conditions, params_n)
    flows_two = result_two.stage_suction_volume_flows_m3_per_s
    flows_n = result_n.stage_suction_volume_flows_m3_per_s
    assert len(flows_two) == 2
    assert len(flows_n) == 2
    for x, y in zip(flows_two, flows_n):
        assert x == pytest.approx(y, rel=1e-9)
    duties_two = result_two.stage_intercooler_duties_W
    duties_n = result_n.stage_intercooler_duties_W
    assert len(duties_two) == 1
    assert len(duties_n) == 1
    for x, y in zip(duties_two, duties_n):
        assert x == pytest.approx(y, rel=1e-9)
    total_two = sum(duties_two)
    assert total_two == pytest.approx(result_two.intercooler_duty_W, rel=1e-12)
    total_n = sum(duties_n)
    assert total_n == pytest.approx(result_n.intercooler_duty_W, rel=1e-12)


# Test (d): with n_stages = 1 there is no intercooler, so the total duty
# is None and the per-stage duty tuple is empty.


def test_n_stage_intercooler_with_one_stage_has_no_intercooler(
    contract_conditions: Conditions,
    contract_params: dict,
) -> None:
    params = dict(contract_params["n_stage_intercooler"])
    params["n_stages"] = 1.0
    result = TOPOLOGIES["n_stage_intercooler"].run(contract_conditions, params)
    assert result.intercooler_duty_W is None
    assert result.stage_intercooler_duties_W == ()
