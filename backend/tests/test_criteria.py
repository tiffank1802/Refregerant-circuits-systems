"""Tests for Step 4a criteria.

Hand-calculated reference values below are from steam-table arithmetic
(independent of the implementation): at 5/45 C, 1 kW, eta_is = 0.7,
W_el ~= 257.5 W (h1 ~= 2510.1, h2s ~= 2928.6, h2 ~= 3107.9 kJ/kg);
cold exergy = 1000*(308.15/278.15 - 1) ~= 107.9 W; Carnot COP =
278.15/40 ~= 6.954. Wide tolerance 2e-3 relative as specified.
CriteriaParams fixtures are illustrative, not sourced:
# TODO: verify source for T0 / primary-energy factors / tip speed / psi values.
"""

import copy
import math
from pathlib import Path

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.ejector_boost import run_ejector_boost
from r718_cycles.cycles.ejector_expansion import run_ejector_expansion
from r718_cycles.cycles.n_stage_flash import run_n_stage_flash
from r718_cycles.cycles.n_stage_intercooler import run_n_stage_intercooler
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.cycles.steam_jet import run_steam_jet
from r718_cycles.cycles.two_stage_flash import run_two_stage_flash
from r718_cycles.cycles.two_stage_intercooler import run_two_stage_intercooler
from r718_cycles.criteria import TOPOLOGY_STAGE_MAP, CriteriaParams, evaluate_criteria
from r718_cycles.types import Conditions, Result

C_TO_K = 273.15
REL = 2e-3  # wide tolerance for hand-calculated references
BASE_PARAMS = CriteriaParams(
    T0_K=308.15,
    primary_energy_per_electric=2.5,  # fixture — TODO: verify source
    primary_energy_per_heat=1.11,  # fixture — TODO: verify source
    tip_speed_m_per_s=350.0,  # fixture — TODO: verify source
    work_coefficient=0.5,  # fixture — TODO: verify source
)
EJECTOR_FIXTURES: dict[str, float] = {
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
}


@pytest.fixture(scope="module")
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture(scope="module")
def simple_result(conditions: Conditions) -> Result:
    return run_simple_stage(conditions, {"eta_is": 0.7})


def test_hand_calculated_simple_stage_values(
    conditions: Conditions, simple_result: Result
) -> None:
    crit = evaluate_criteria(simple_result, conditions, BASE_PARAMS)
    assert crit.values["cold_exergy_W"] == pytest.approx(107.9, rel=REL)
    assert crit.values["exergy_efficiency"] == pytest.approx(0.419, rel=REL)
    assert crit.values["carnot_ratio"] == pytest.approx(0.559, rel=REL)
    assert crit.values["primary_cop"] == pytest.approx(1.553, rel=REL)
    assert crit.values["n_wheels"] == 10.0
    assert crit.values["n_wheels_continuous"] == pytest.approx(9.76, rel=REL)
    assert crit.values["tip_mach_first_wheel"] == pytest.approx(0.848, rel=REL)
    assert crit.cop_basis == "electric"


def test_hand_calculated_steam_jet_exergy(conditions: Conditions) -> None:
    result = run_steam_jet(
        conditions,
        {**EJECTOR_FIXTURES, "eta_pump": 0.7, "T_gen_K": 120.0 + C_TO_K},
    )
    assert result.status == "ok"
    crit = evaluate_criteria(result, conditions, BASE_PARAMS)
    # Hand calc: Q_gen ~= 3.771 kW at T_heat = 393.15 K gives heat exergy
    # ~= 815 W; 107.9/(815 + pump) ~= 0.132.
    assert crit.values["exergy_efficiency"] == pytest.approx(0.132, rel=REL)


def test_electric_exergy_invariant(
    conditions: Conditions, simple_result: Result
) -> None:
    crit = evaluate_criteria(simple_result, conditions, BASE_PARAMS)
    expected = (simple_result.cop or 0.0) * (BASE_PARAMS.T0_K / conditions.T_evap_K - 1.0)
    assert crit.values["exergy_efficiency"] == pytest.approx(expected, rel=1e-9)
    assert crit.values["exergy_efficiency"] <= 1.0
    assert crit.values["carnot_ratio"] <= 1.0


def _evap_flow_key(topology_id: str) -> str | None:
    return {
        "simple_stage": "evaporator",
        "two_stage_flash_tank": "evaporator",
        "ejector_expansion": "suction",
        "steam_jet_single": "suction",
        "ejector_boost": "suction",
        "n_stage_flash_cascade": "m1",
        "n_stage_intercooler": "m1",
    }.get(topology_id)


def test_evaporator_vapor_flow_all_cycles(conditions: Conditions) -> None:
    from r718_cycles.props import DEFAULT_BACKEND

    p_mid = math.sqrt(
        DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        * DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    )
    results: dict[str, Result] = {
        "simple_stage": run_simple_stage(conditions, {"eta_is": 0.7}),
        "two_stage_flash_tank": run_two_stage_flash(
            conditions, {"eta_is": 0.7, "P_int_Pa": p_mid}
        ),
        "two_stage_intercooler": run_two_stage_intercooler(
            conditions,
            {"eta_is": 0.7, "P_int_Pa": p_mid, "T_int_out_K": 40.0 + C_TO_K},
        ),
        "n_stage_flash_cascade": run_n_stage_flash(
            conditions, {"eta_is": 0.7, "n_stages": 3.0}
        ),
        "n_stage_intercooler": run_n_stage_intercooler(
            conditions,
            {"eta_is": 0.7, "n_stages": 3.0, "T_int_out_K": 40.0 + C_TO_K},
        ),
        "steam_jet_single": run_steam_jet(
            conditions,
            {**EJECTOR_FIXTURES, "eta_pump": 0.7, "T_gen_K": 120.0 + C_TO_K},
        ),
        "ejector_expansion": run_ejector_expansion(
            conditions, {"eta_is": 0.7, **EJECTOR_FIXTURES}
        ),
        "ejector_boost": run_ejector_boost(
            conditions,
            {
                **EJECTOR_FIXTURES,
                "eta_is": 0.7,
                "eta_pump": 0.7,
                "T_gen_K": 120.0 + C_TO_K,
                "P_mid_Pa": p_mid,
            },
        ),
    }
    for topology_id, result in results.items():
        assert result.status == "ok", topology_id
        crit = evaluate_criteria(result, conditions, BASE_PARAMS)
        evap_state = next(sp for sp in result.state_points if sp.role == "evap_outlet")
        expected = result.mass_flow_kg_per_s / evap_state.rho_kg_per_m3  # per 1 kW
        assert crit.values["evaporator_vapor_volume_flow_m3_per_s_per_kW"] == (
            pytest.approx(expected, rel=1e-9)
        ), topology_id
        # mass_flow_kg_per_s is the evaporator flow in every cycle: verify
        # against the topology's own named flow key where one exists.
        key = _evap_flow_key(topology_id)
        if key is not None:
            assert result.mass_flow_kg_per_s == pytest.approx(
                result.mass_flows_kg_per_s[key], rel=1e-12
            ), topology_id
        # Compressor suction volume (Result field) matches criteria where present.
        if topology_id == "steam_jet_single":
            assert crit.values["compressor_suction_volume_flow_m3_per_s_per_kW"] is None
            assert "compressor_suction_volume_flow_m3_per_s_per_kW" in crit.reasons
        else:
            assert crit.values["compressor_suction_volume_flow_m3_per_s_per_kW"] == (
                pytest.approx(result.suction_volume_flow_m3_per_s, rel=1e-9)  # per 1 kW
            ), topology_id


def test_stage_map_covers_all_topologies() -> None:
    for topology_id in TOPOLOGIES:
        assert topology_id in TOPOLOGY_STAGE_MAP, topology_id


def test_carnot_ratio_none_for_hybrid(conditions: Conditions) -> None:
    from r718_cycles.props import DEFAULT_BACKEND

    p_mid = math.sqrt(
        DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        * DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    )
    result = run_ejector_boost(
        conditions,
        {**EJECTOR_FIXTURES, "eta_is": 0.7, "eta_pump": 0.7,
         "T_gen_K": 120.0 + C_TO_K, "P_mid_Pa": p_mid},
    )
    crit = evaluate_criteria(result, conditions, BASE_PARAMS)
    assert crit.values["carnot_ratio"] is None
    assert "electric" in crit.reasons["carnot_ratio"]
    assert crit.cop_basis == "hybrid"


def test_steam_jet_compressor_size_none_ejector_size_present(
    conditions: Conditions,
) -> None:
    result = run_steam_jet(
        conditions,
        {**EJECTOR_FIXTURES, "eta_pump": 0.7, "T_gen_K": 120.0 + C_TO_K},
    )
    crit = evaluate_criteria(result, conditions, BASE_PARAMS)
    for key in (
        "compressor_suction_volume_flow_m3_per_s_per_kW",
        "compressor_specific_work_total_J_per_kg",
        "n_wheels", "n_wheels_continuous", "tip_mach_first_wheel",
    ):
        assert crit.values[key] is None and key in crit.reasons, key
    for key in (
        "ejector_throat_area_m2_per_kW", "ejector_nozzle_exit_area_m2_per_kW",
        "ejector_mixing_area_m2_per_kW", "ejector_nozzle_exit_to_throat_ratio",
        "ejector_mixing_to_throat_ratio",
    ):
        assert crit.values[key] is not None and crit.values[key] > 0, key


def test_t0_below_evap_none_and_above_cond_warning(
    conditions: Conditions, simple_result: Result
) -> None:
    cold = evaluate_criteria(
        simple_result, conditions,
        CriteriaParams(T0_K=273.15, primary_energy_per_electric=2.5,
                       primary_energy_per_heat=1.11, tip_speed_m_per_s=350.0,
                       work_coefficient=0.5),
    )
    assert cold.values["cold_exergy_W"] is None
    assert "cold_exergy_W" in cold.reasons
    assert cold.values["exergy_efficiency"] is None

    hot = evaluate_criteria(
        simple_result, conditions,
        CriteriaParams(T0_K=320.0, primary_energy_per_electric=2.5,
                       primary_energy_per_heat=1.11, tip_speed_m_per_s=350.0,
                       work_coefficient=0.5),
    )
    assert any("above the condensing" in w for w in hot.warnings)


def test_non_ok_result_all_none(conditions: Conditions) -> None:
    bad_conditions = Conditions.from_celsius(5.0, 45.0, 0.0)
    bad_result = run_simple_stage(bad_conditions, {"eta_is": 0.7})
    assert bad_result.status == "infeasible"
    crit = evaluate_criteria(bad_result, conditions, BASE_PARAMS)
    assert crit.values and all(v is None for v in crit.values.values())
    assert set(crit.reasons) == set(crit.values)


def test_does_not_mutate_result(conditions: Conditions, simple_result: Result) -> None:
    snapshot = copy.deepcopy(simple_result)
    evaluate_criteria(simple_result, conditions, BASE_PARAMS)
    assert simple_result == snapshot


def test_no_pandas_or_scipy_in_criteria() -> None:
    criteria_dir = Path(__file__).resolve().parent.parent / "r718_cycles" / "criteria"
    for path in criteria_dir.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "import pandas" not in text, path
        assert "import scipy" not in text and "from scipy" not in text, path


def test_heat_clamp_and_zero_pe_heat_warnings(conditions: Conditions) -> None:
    result = run_steam_jet(
        conditions,
        {**EJECTOR_FIXTURES, "eta_pump": 0.7, "T_gen_K": 120.0 + C_TO_K},
    )
    clamped = evaluate_criteria(
        result, conditions,
        CriteriaParams(T0_K=308.15, primary_energy_per_electric=2.5,
                       primary_energy_per_heat=1.11, tip_speed_m_per_s=350.0,
                       work_coefficient=0.5, heat_source_temperature_K=308.15),
    )
    assert clamped.values["heat_exergy_W"] == 0.0
    assert any("clamped" in w for w in clamped.warnings)

    waste = evaluate_criteria(
        result, conditions,
        CriteriaParams(T0_K=308.15, primary_energy_per_electric=2.5,
                       primary_energy_per_heat=0.0, tip_speed_m_per_s=350.0,
                       work_coefficient=0.5),
    )
    assert any("must not be used alone" in w for w in waste.warnings)


def test_criteria_params_validation() -> None:
    with pytest.raises(ValueError):
        CriteriaParams(T0_K=308.15, primary_energy_per_electric=0.0,
                       primary_energy_per_heat=1.11, tip_speed_m_per_s=350.0,
                       work_coefficient=0.5)
    with pytest.raises(ValueError):
        CriteriaParams(T0_K=308.15, primary_energy_per_electric=2.5,
                       primary_energy_per_heat=1.11, tip_speed_m_per_s=350.0,
                       work_coefficient=1.5)
