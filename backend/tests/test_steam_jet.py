"""Tests for the single-ejector steam-jet cycle (Step 3a).

Efficiencies are fixtures, not literature values (Rule #3):
# TODO: verify source for eta_nozzle / eta_mix / eta_diffuser / eta_pump values.
"""

import math

import pytest

from r718_cycles.components.ejector import HEM_WARNING, ejector_point
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.steam_jet import NO_ROOT_REASON, run_steam_jet
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

C_TO_K = 273.15
PARAMS: dict[str, float] = {
    "T_gen_K": 120.0 + C_TO_K,
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
    "eta_pump": 0.7,  # fixture — TODO: verify source
}


@pytest.fixture(scope="module")
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture(scope="module")
def result(conditions: Conditions) -> Result:
    return run_steam_jet(conditions, PARAMS)


def _by_role(result: Result) -> dict[str, object]:
    return {sp.role: sp for sp in result.state_points}  # type: ignore[misc]


def test_ok_structure_and_basis(result: Result) -> None:
    assert result.status == "ok"
    assert result.topology_id == "steam_jet_single"
    assert result.cop_basis == "thermal"
    assert result.cop is not None and result.thermal_input_power_W is not None
    assert result.cop == pytest.approx(1000.0 / result.thermal_input_power_W, rel=1e-9)
    assert HEM_WARNING in result.warnings
    assert [sp.id for sp in result.state_points] == list(range(1, 9))
    assert [sp.role for sp in result.state_points] == [
        "generator_outlet",
        "nozzle_exit",
        "evap_outlet",
        "mixing_section",
        "ejector_outlet",
        "cond_outlet",
        "pump_outlet",
        "evap_inlet",
    ]
    assert set(result.mass_flows_kg_per_s) == {"motive", "suction", "condenser"}


def test_overall_energy_balance(conditions: Conditions, result: Result) -> None:
    assert result.condenser_duty_W is not None
    assert result.thermal_input_power_W is not None
    assert result.electric_power_W is not None
    assert result.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + result.thermal_input_power_W + result.electric_power_W,
        rel=1e-6,
    )


def test_solved_w_satisfies_discharge_pressure(result: Result, conditions: Conditions) -> None:
    w = result.diagnostics["w_entrainment_ratio"]
    motive = DEFAULT_BACKEND.state("T", PARAMS["T_gen_K"], "Q", 1.0)
    suction = DEFAULT_BACKEND.state("T", conditions.T_evap_K, "Q", 1.0)
    point = ejector_point(
        DEFAULT_BACKEND,
        motive.h_J_per_kg,
        motive.P_Pa,
        suction.h_J_per_kg,
        suction.P_Pa,
        w,
        PARAMS["eta_nozzle"],
        PARAMS["eta_mix"],
        PARAMS["eta_diffuser"],
    )
    assert point.status == "ok"
    p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    assert point.P_out_Pa == pytest.approx(p_cond, rel=1e-6)
    # Solver stopped on tolerance, well inside the iteration cap.
    assert 1 <= result.diagnostics["w_solver_iterations"] <= 200
    assert point.diffuser_root_iterations >= 1


def test_diagnostics_report_ejector_quantities(result: Result) -> None:
    for key in (
        "w_entrainment_ratio",
        "nozzle_exit_velocity_m_per_s",
        "nozzle_exit_quality",
        "mixing_velocity_m_per_s",
        "throat_area_m2",
        "nozzle_exit_area_m2",
        "mixing_area_m2",
        "nozzle_exit_to_throat_area_ratio",
        "mixing_to_throat_area_ratio",
    ):
        assert key in result.diagnostics, key
        assert result.diagnostics[key] > 0
    # w is consistent with the reported mass flows.
    flows = result.mass_flows_kg_per_s
    assert result.diagnostics["w_entrainment_ratio"] == pytest.approx(
        flows["suction"] / flows["motive"], rel=1e-9
    )
    # Nozzle exit quality matches state point 2.
    assert result.diagnostics["nozzle_exit_quality"] == pytest.approx(
        result.state_points[1].x, rel=1e-9  # type: ignore[arg-type]
    )


def test_infeasible_when_generator_too_cold(conditions: Conditions) -> None:
    result = run_steam_jet(conditions, {**PARAMS, "T_gen_K": 60.0 + C_TO_K})
    assert result.status == "infeasible"
    assert result.reason == NO_ROOT_REASON
    assert result.cop is None


def test_out_of_domain_below_triple_point() -> None:
    conditions = Conditions(T_evap_K=250.0, T_cond_K=318.15, Q_evap_W=1000.0)
    result = run_steam_jet(conditions, PARAMS)
    assert result.status == "out_of_domain"


@pytest.mark.parametrize(
    "missing",
    ["T_gen_K", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump"],
)
def test_missing_required_parameters_infeasible(conditions: Conditions, missing: str) -> None:
    params = {k: v for k, v in PARAMS.items() if k != missing}
    result = run_steam_jet(conditions, params)
    assert result.status == "infeasible"
    assert result.reason is not None and missing in result.reason


def test_motive_superheat(conditions: Conditions) -> None:
    result = run_steam_jet(conditions, {**PARAMS, "motive_superheat_K": 20.0})
    assert result.status == "ok"
    assert result.state_points[0].T_K == pytest.approx(
        PARAMS["T_gen_K"] + 20.0, rel=1e-12
    )


def test_registry_entry() -> None:
    spec = TOPOLOGIES["steam_jet_single"]
    by_name = {p.name: p for p in spec.parameters}
    assert set(by_name) == {
        "T_gen_K",
        "ejector_model",
        "eta_nozzle",
        "eta_mix",
        "eta_diffuser",
        "eta_pump",
        "motive_superheat_K",
    }
    assert by_name["motive_superheat_K"].default == 0.0
    for name in ("T_gen_K", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump"):
        assert by_name[name].default is None  # required
