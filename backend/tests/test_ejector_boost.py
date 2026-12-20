"""Tests for the compressor+ejector boost hybrid cycle (Step 3c).

Efficiencies are fixtures, not literature values (Rule #3):
# TODO: verify source for eta_is / eta_nozzle / eta_mix / eta_diffuser / eta_pump.
Gains vs ``simple_stage`` are printed by the example, not asserted here.
"""

import math

import pytest

from r718_cycles.components.ejector import HEM_WARNING, ejector_point
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.ejector_boost import (
    HYBRID_COP_WARNING,
    WET_REASON,
    run_ejector_boost,
)
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

C_TO_K = 273.15
PARAMS: dict[str, float] = {
    "eta_is": 0.7,  # fixture — TODO: verify source
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
    "eta_pump": 0.7,  # fixture — TODO: verify source
    "T_gen_K": 120.0 + C_TO_K,
}


@pytest.fixture(scope="module")
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture(scope="module")
def p_mid(conditions: Conditions) -> float:
    return math.sqrt(
        DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        * DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    )


@pytest.fixture(scope="module")
def result(conditions: Conditions, p_mid: float) -> Result:
    return run_ejector_boost(conditions, {**PARAMS, "P_mid_Pa": p_mid})


def _by_role(result: Result) -> dict[str, object]:
    return {sp.role: sp for sp in result.state_points}  # type: ignore[misc]


def test_ok_structure(result: Result) -> None:
    assert result.status == "ok"
    assert result.topology_id == "ejector_boost"
    assert result.cop_basis == "hybrid"
    assert result.warnings == (HEM_WARNING, HYBRID_COP_WARNING)
    assert [sp.id for sp in result.state_points] == list(range(1, 10))
    assert [sp.role for sp in result.state_points] == [
        "evap_outlet", "gen_outlet", "nozzle_exit", "mixing_section",
        "ejector_outlet", "comp_discharge", "cond_outlet", "pump_outlet",
        "evap_inlet",
    ]
    assert set(result.mass_flows_kg_per_s) == {"motive", "suction", "compressor", "condenser"}


def test_energy_balance_and_cop_definitions(conditions: Conditions, result: Result) -> None:
    assert result.condenser_duty_W is not None
    assert result.thermal_input_power_W is not None
    assert result.electric_power_W is not None
    assert result.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + result.thermal_input_power_W + result.electric_power_W,
        rel=1e-6,
    )
    # Headline COP is electric-only; thermal COP is a diagnostic.
    assert result.cop == pytest.approx(conditions.Q_evap_W / result.electric_power_W, rel=1e-9)
    assert result.diagnostics["cop_thermal"] == pytest.approx(
        conditions.Q_evap_W / result.thermal_input_power_W, rel=1e-9
    )
    assert result.diagnostics["heat_per_kW_cold"] == pytest.approx(
        result.thermal_input_power_W / conditions.Q_evap_W, rel=1e-9
    )
    assert result.diagnostics["compressor_power_W"] + result.diagnostics["pump_power_W"] == (
        pytest.approx(result.electric_power_W, rel=1e-9)
    )


def test_p_out_equals_p_mid_at_solution(
    result: Result, p_mid: float
) -> None:
    by_role = _by_role(result)
    motive = by_role["gen_outlet"]  # type: ignore[attr-defined]
    suction = by_role["evap_outlet"]  # type: ignore[attr-defined]
    point = ejector_point(
        DEFAULT_BACKEND,
        motive.h_J_per_kg,
        motive.P_Pa,
        suction.h_J_per_kg,
        suction.P_Pa,
        result.diagnostics["w_entrainment_ratio"],
        PARAMS["eta_nozzle"],
        PARAMS["eta_mix"],
        PARAMS["eta_diffuser"],
    )
    assert point.status == "ok"
    assert point.P_out_Pa == pytest.approx(p_mid, rel=1e-6)


def test_compressor_inlet_is_vapor_and_diagnostics(result: Result, p_mid: float) -> None:
    by_role = _by_role(result)
    state5 = by_role["ejector_outlet"]  # type: ignore[attr-defined]
    assert state5.x is None or state5.x == 1.0  # superheated or saturated vapour
    t_sat_mid = DEFAULT_BACKEND.saturation_temperature(p_mid)
    assert result.diagnostics["compressor_inlet_superheat_K"] == pytest.approx(
        state5.T_K - t_sat_mid, rel=1e-9  # type: ignore[attr-defined]
    )
    assert result.diagnostics["compressor_inlet_superheat_K"] >= -1e-6
    assert result.diagnostics["n_roots"] >= 1
    for key in (
        "w_entrainment_ratio", "nozzle_exit_quality", "nozzle_exit_velocity_m_per_s",
        "mixing_velocity_m_per_s", "throat_area_m2", "nozzle_exit_area_m2",
        "mixing_area_m2", "ejector_suction_volume_flow_m3_per_s",
        "compressor_specific_work_J_per_kg",
    ):
        assert result.diagnostics[key] > 0, key
    # Suction volumes: Result field = compressor (state 5); diagnostics = ejector (state 1).
    assert result.suction_volume_flow_m3_per_s == pytest.approx(
        result.mass_flows_kg_per_s["compressor"] / state5.rho_kg_per_m3, rel=1e-9  # type: ignore[attr-defined]
    )
    assert result.diagnostics["ejector_suction_volume_flow_m3_per_s"] == pytest.approx(
        result.mass_flows_kg_per_s["suction"] / by_role["evap_outlet"].rho_kg_per_m3,  # type: ignore[attr-defined]
        rel=1e-9,
    )
    assert len(result.stage_pressure_ratios) == 1
    assert result.discharge_temperature_K == pytest.approx(
        by_role["comp_discharge"].T_K, rel=1e-12  # type: ignore[attr-defined]
    )


def test_wet_compressor_inlet_infeasible() -> None:
    """Deterministic wet fixture: at T_evap=5 C, T_cond=T_gen=350 C and
    P_mid at exponent 2/3, hg(T) has passed its maximum (~237 C), so the
    mixed stagnation enthalpy at the P_out=P_mid root (≈0.91 quality) lies
    below hg(P_mid) — the compressor inlet is two-phase. Documented extreme
    fixture reaching the wet branch with otherwise valid parameters."""
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=350.0, q_evap_w=1000.0)
    p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    p_mid = p_evap * (p_cond / p_evap) ** (2.0 / 3.0)
    result = run_ejector_boost(
        conditions, {**PARAMS, "T_gen_K": 350.0 + C_TO_K, "P_mid_Pa": p_mid}
    )
    assert result.status == "infeasible"
    assert result.reason == WET_REASON


@pytest.mark.parametrize("which", ["below_evap", "at_evap", "at_cond", "above_cond"])
def test_p_mid_out_of_bounds_infeasible(conditions: Conditions, which: str) -> None:
    p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    p_mid = {
        "below_evap": 0.9 * p_evap,
        "at_evap": p_evap,
        "at_cond": p_cond,
        "above_cond": 1.1 * p_cond,
    }[which]
    result = run_ejector_boost(conditions, {**PARAMS, "P_mid_Pa": p_mid})
    assert result.status == "infeasible"
    assert result.reason is not None and "P_mid_Pa" in result.reason


def test_p_gen_below_p_mid_infeasible(conditions: Conditions, p_mid: float) -> None:
    result = run_ejector_boost(
        conditions, {**PARAMS, "T_gen_K": 20.0 + C_TO_K, "P_mid_Pa": p_mid}
    )
    assert result.status == "infeasible"
    assert result.reason is not None and "P_gen" in result.reason


@pytest.mark.parametrize(
    "missing",
    ["eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump", "T_gen_K", "P_mid_Pa"],
)
def test_missing_parameters_infeasible(
    conditions: Conditions, p_mid: float, missing: str
) -> None:
    params = {**PARAMS, "P_mid_Pa": p_mid}
    del params[missing]
    result = run_ejector_boost(conditions, params)
    assert result.status == "infeasible"
    assert result.reason is not None and missing in result.reason


def test_triple_point_out_of_domain(conditions: Conditions, p_mid: float) -> None:
    cold = Conditions(T_evap_K=250.0, T_cond_K=318.15, Q_evap_W=1000.0)
    assert run_ejector_boost(cold, {**PARAMS, "P_mid_Pa": p_mid}).status == "out_of_domain"
    assert run_ejector_boost(
        conditions, {**PARAMS, "T_gen_K": 250.0, "P_mid_Pa": p_mid}
    ).status == "out_of_domain"


def test_motive_superheat(conditions: Conditions, p_mid: float) -> None:
    result = run_ejector_boost(
        conditions, {**PARAMS, "P_mid_Pa": p_mid, "motive_superheat_K": 20.0}
    )
    assert result.status == "ok"
    assert result.state_points[1].T_K == pytest.approx(PARAMS["T_gen_K"] + 20.0, rel=1e-12)


def test_registry_entry() -> None:
    spec = TOPOLOGIES["ejector_boost"]
    by_name = {p.name: p for p in spec.parameters}
    assert set(by_name) == {
        "compressor_model", "ejector_model",
        "eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump",
        "T_gen_K", "P_mid_Pa", "motive_superheat_K",
    }
    assert by_name["motive_superheat_K"].default == 0.0
    for name in by_name:
        if name not in ("motive_superheat_K", "compressor_model", "ejector_model"):
            assert by_name[name].default is None
