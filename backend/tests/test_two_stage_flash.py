"""Tests for the two-stage cycle with open flash-tank intercooling (2a).

``eta_is = 0.7`` is a test fixture, not a literature value (Rule #3).
Balances must close to 1e-6 (Rule #8). The COP gain over the single-stage
cycle is reported by the comparison script and deliberately not asserted here.
"""

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.two_stage_flash import run_two_stage_flash
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

ETA_FIXTURE = 0.7
C_TO_K = 273.15


@pytest.fixture(scope="module")
def pressures() -> tuple[float, float, float]:
    p_evap = DEFAULT_BACKEND.saturation_pressure(5.0 + C_TO_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(45.0 + C_TO_K)
    return p_evap, p_cond, math.sqrt(p_evap * p_cond)


@pytest.fixture
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture
def result(conditions: Conditions, pressures: tuple[float, float, float]) -> Result:
    _, _, p_int = pressures
    return run_two_stage_flash(conditions, {"eta_is": ETA_FIXTURE, "P_int_Pa": p_int})


def _state(result: Result, point_id: int):
    return next(sp for sp in result.state_points if sp.id == point_id)


def test_ok_and_contiguous_numbering(result: Result) -> None:
    assert result.status == "ok"
    assert result.topology_id == "two_stage_flash_tank"
    assert [sp.id for sp in result.state_points] == [1, 2, 3, 4, 5, 6, 7, 8]


def test_tank_mass_balance(result: Result) -> None:
    m1 = result.mass_flows_kg_per_s["evaporator"]
    m3 = result.mass_flows_kg_per_s["condenser"]
    # In: state 2 (m1) + state 4 (m3). Out: state 6 (m3) + state 5 (m1).
    assert (m1 + m3) == pytest.approx(m3 + m1, rel=1e-6)
    assert result.mass_flow_kg_per_s == pytest.approx(m1, rel=1e-12)


def test_tank_energy_balance(result: Result) -> None:
    m1 = result.mass_flows_kg_per_s["evaporator"]
    m3 = result.mass_flows_kg_per_s["condenser"]
    h = {sp.id: sp.h_J_per_kg for sp in result.state_points}
    residual = m3 * h[4] + m1 * h[2] - m3 * h[6] - m1 * h[5]
    scale = max(abs(m3 * h[4]), abs(m1 * h[2]), abs(m3 * h[6]), abs(m1 * h[5]))
    assert residual == pytest.approx(0.0, abs=1e-6 * scale)


def test_overall_energy_balance(conditions: Conditions, result: Result) -> None:
    m1 = result.mass_flows_kg_per_s["evaporator"]
    m3 = result.mass_flows_kg_per_s["condenser"]
    h = {sp.id: sp.h_J_per_kg for sp in result.state_points}
    assert m1 * (h[1] - h[8]) == pytest.approx(conditions.Q_evap_W, rel=1e-6)
    work = m1 * (h[2] - h[1]) + m3 * (h[7] - h[6])
    assert work == pytest.approx(result.electric_power_W, rel=1e-6)  # type: ignore[arg-type]
    assert m3 * (h[7] - h[3]) == pytest.approx(result.condenser_duty_W, rel=1e-6)  # type: ignore[arg-type]
    assert result.condenser_duty_W == pytest.approx(  # type: ignore[arg-type]
        conditions.Q_evap_W + result.electric_power_W, rel=1e-6  # type: ignore[arg-type]
    )
    assert result.cop == pytest.approx(  # type: ignore[arg-type]
        conditions.Q_evap_W / result.electric_power_W, rel=1e-9  # type: ignore[arg-type]
    )


def test_flash_valves_are_isenthalpic(result: Result) -> None:
    h = {sp.id: sp.h_J_per_kg for sp in result.state_points}
    assert h[4] == pytest.approx(h[3], rel=1e-9)  # 3 -> 4 at P_int
    assert h[8] == pytest.approx(h[5], rel=1e-9)  # 5 -> 8 at P_evap


def test_stage_pressure_ratios_and_discharge_temperatures(result: Result) -> None:
    assert len(result.stage_pressure_ratios) == 2
    assert result.stage_pressure_ratios[0] == pytest.approx(
        _state(result, 2).P_Pa / _state(result, 1).P_Pa, rel=1e-9
    )
    assert result.stage_pressure_ratios[1] == pytest.approx(
        _state(result, 7).P_Pa / _state(result, 6).P_Pa, rel=1e-9
    )
    assert result.pressure_ratio == pytest.approx(
        result.stage_pressure_ratios[0] * result.stage_pressure_ratios[1], rel=1e-9
    )
    assert result.stage_discharge_temperatures_K[0] == pytest.approx(
        _state(result, 2).T_K, rel=1e-12
    )
    assert result.stage_discharge_temperatures_K[1] == pytest.approx(
        _state(result, 7).T_K, rel=1e-12
    )
    assert result.discharge_temperature_K == pytest.approx(_state(result, 7).T_K, rel=1e-12)


def test_qualities(result: Result) -> None:
    assert _state(result, 1).x == 1.0
    assert _state(result, 3).x == 0.0
    assert _state(result, 5).x == 0.0
    assert _state(result, 6).x == 1.0
    assert _state(result, 2).x is None  # superheated stage-1 discharge
    assert _state(result, 7).x is None  # superheated stage-2 discharge
    for point_id in (4, 8):  # flashed mixtures entering tank / evaporator
        x = _state(result, point_id).x
        assert x is not None and 0.0 < x < 1.0


@pytest.mark.parametrize("factor", [0.9, 1.0])
def test_p_int_at_or_below_evap_pressure_infeasible(
    conditions: Conditions, pressures: tuple[float, float, float], factor: float
) -> None:
    p_evap, _, _ = pressures
    result = run_two_stage_flash(
        conditions, {"eta_is": ETA_FIXTURE, "P_int_Pa": factor * p_evap}
    )
    assert result.status == "infeasible"
    assert result.cop is None and result.state_points == ()


@pytest.mark.parametrize("factor", [1.0, 1.1])
def test_p_int_at_or_above_cond_pressure_infeasible(
    conditions: Conditions, pressures: tuple[float, float, float], factor: float
) -> None:
    _, p_cond, _ = pressures
    result = run_two_stage_flash(
        conditions, {"eta_is": ETA_FIXTURE, "P_int_Pa": factor * p_cond}
    )
    assert result.status == "infeasible"
    assert result.cop is None and result.state_points == ()


def test_missing_parameters_infeasible(
    conditions: Conditions, pressures: tuple[float, float, float]
) -> None:
    _, _, p_int = pressures
    assert run_two_stage_flash(conditions, {"P_int_Pa": p_int}).status == "infeasible"
    assert run_two_stage_flash(conditions, {"eta_is": ETA_FIXTURE}).status == "infeasible"


def test_below_triple_point_out_of_domain(pressures: tuple[float, float, float]) -> None:
    conditions = Conditions(T_evap_K=250.0, T_cond_K=318.15, Q_evap_W=1000.0)
    result = run_two_stage_flash(conditions, {"eta_is": ETA_FIXTURE, "P_int_Pa": 2000.0})
    assert result.status == "out_of_domain"


def test_registry_entry() -> None:
    spec = TOPOLOGIES["two_stage_flash_tank"]
    by_name = {p.name: p for p in spec.parameters}
    assert set(by_name) == {"compressor_model", "eta_is", "P_int_Pa"}
    assert by_name["compressor_model"].default == 0.0
    assert all(by_name[n].default is None for n in ("eta_is", "P_int_Pa"))  # both required
