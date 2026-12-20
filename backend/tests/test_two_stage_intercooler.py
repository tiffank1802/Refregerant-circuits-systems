"""Tests for the two-stage cycle with closed intercooler (2b).

``eta_is = 0.7`` is a test fixture, not a literature value (Rule #3).
Balances must close to 1e-6 (Rule #8).
"""

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.two_stage_intercooler import (
    SINK_WARNING,
    run_two_stage_intercooler,
)
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

ETA_FIXTURE = 0.7
C_TO_K = 273.15


@pytest.fixture(scope="module")
def pressures() -> tuple[float, float, float, float]:
    p_evap = DEFAULT_BACKEND.saturation_pressure(5.0 + C_TO_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(45.0 + C_TO_K)
    p_int = math.sqrt(p_evap * p_cond)
    t_sat_int = DEFAULT_BACKEND.saturation_temperature(p_int)
    return p_evap, p_cond, p_int, t_sat_int


@pytest.fixture
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture
def params(pressures: tuple[float, float, float, float]) -> dict[str, float]:
    _, _, p_int, t_sat_int = pressures
    return {"eta_is": ETA_FIXTURE, "P_int_Pa": p_int, "T_int_out_K": t_sat_int + 5.0}


@pytest.fixture
def result(conditions: Conditions, params: dict[str, float]) -> Result:
    return run_two_stage_intercooler(conditions, params)


def _state(result: Result, point_id: int):
    return next(sp for sp in result.state_points if sp.id == point_id)


def test_ok_and_contiguous_numbering(result: Result) -> None:
    assert result.status == "ok"
    assert result.topology_id == "two_stage_intercooler"
    assert [sp.id for sp in result.state_points] == [1, 2, 3, 4, 5, 6]
    assert result.warnings == ()


def test_energy_balance_including_intercooler(conditions: Conditions, result: Result) -> None:
    mdot = result.mass_flow_kg_per_s
    assert mdot is not None and result.electric_power_W is not None
    h = {sp.id: sp.h_J_per_kg for sp in result.state_points}
    assert mdot * (h[1] - h[6]) == pytest.approx(conditions.Q_evap_W, rel=1e-6)
    work = mdot * (h[2] - h[1]) + mdot * (h[4] - h[3])
    assert work == pytest.approx(result.electric_power_W, rel=1e-6)
    assert result.intercooler_duty_W == pytest.approx(mdot * (h[2] - h[3]), rel=1e-6)
    assert result.condenser_duty_W == pytest.approx(mdot * (h[4] - h[5]), rel=1e-6)
    # Whole loop: Q_evap + W = Q_int (rejected) + Q_cond.
    assert result.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + result.electric_power_W - result.intercooler_duty_W,  # type: ignore[operator]
        rel=1e-6,
    )
    assert result.cop == pytest.approx(
        conditions.Q_evap_W / result.electric_power_W, rel=1e-9
    )


def test_intercooler_is_at_constant_pressure(result: Result, params: dict[str, float]) -> None:
    assert _state(result, 2).P_Pa == pytest.approx(params["P_int_Pa"], rel=1e-12)
    assert _state(result, 3).P_Pa == pytest.approx(params["P_int_Pa"], rel=1e-12)
    assert _state(result, 6).h_J_per_kg == pytest.approx(_state(result, 5).h_J_per_kg, rel=1e-9)


def test_stage_ratios_and_discharge_temperatures(result: Result) -> None:
    assert len(result.stage_pressure_ratios) == 2
    assert result.stage_pressure_ratios[0] == pytest.approx(
        _state(result, 2).P_Pa / _state(result, 1).P_Pa, rel=1e-9
    )
    assert result.stage_pressure_ratios[1] == pytest.approx(
        _state(result, 4).P_Pa / _state(result, 3).P_Pa, rel=1e-9
    )
    assert result.stage_discharge_temperatures_K[0] == pytest.approx(
        _state(result, 2).T_K, rel=1e-12
    )
    assert result.stage_discharge_temperatures_K[1] == pytest.approx(
        _state(result, 4).T_K, rel=1e-12
    )
    assert result.discharge_temperature_K == pytest.approx(_state(result, 4).T_K, rel=1e-12)


def test_t_int_out_equal_t_sat_gives_saturated_vapour_suction(
    conditions: Conditions, pressures: tuple[float, float, float, float]
) -> None:
    _, _, p_int, t_sat_int = pressures
    result = run_two_stage_intercooler(
        conditions,
        {"eta_is": ETA_FIXTURE, "P_int_Pa": p_int, "T_int_out_K": t_sat_int},
    )
    assert result.status == "ok"
    assert _state(result, 3).x == 1.0
    assert _state(result, 3).T_K == pytest.approx(t_sat_int, rel=1e-9)


def test_t_int_out_below_t_sat_infeasible(
    conditions: Conditions, pressures: tuple[float, float, float, float]
) -> None:
    _, _, p_int, t_sat_int = pressures
    result = run_two_stage_intercooler(
        conditions,
        {"eta_is": ETA_FIXTURE, "P_int_Pa": p_int, "T_int_out_K": t_sat_int - 0.1},
    )
    assert result.status == "infeasible"
    assert result.cop is None


def test_t_int_out_equal_t2_is_zero_duty_limit(
    conditions: Conditions, params: dict[str, float], result: Result
) -> None:
    p_int_only = {"eta_is": ETA_FIXTURE, "P_int_Pa": params["P_int_Pa"]}
    t2 = result.stage_discharge_temperatures_K[0]
    at_t2 = run_two_stage_intercooler(conditions, {**p_int_only, "T_int_out_K": t2})
    assert at_t2.status == "ok"
    assert at_t2.intercooler_duty_W == pytest.approx(0.0, abs=1e-9)
    assert _state(at_t2, 3).h_J_per_kg == pytest.approx(_state(at_t2, 2).h_J_per_kg, rel=1e-12)
    # Within the numerical tolerance above T2: still the zero-duty limit.
    near_t2 = run_two_stage_intercooler(conditions, {**p_int_only, "T_int_out_K": t2 + 5e-7})
    assert near_t2.status == "ok"
    assert near_t2.intercooler_duty_W == pytest.approx(0.0, abs=1e-9)


def test_t_int_out_above_t2_infeasible(
    conditions: Conditions, params: dict[str, float], result: Result
) -> None:
    t2 = result.stage_discharge_temperatures_K[0]
    above = run_two_stage_intercooler(
        conditions,
        {"eta_is": ETA_FIXTURE, "P_int_Pa": params["P_int_Pa"], "T_int_out_K": t2 + 1.0},
    )
    assert above.status == "infeasible"
    assert above.reason is not None and "T2" in above.reason


def test_sink_warning_only_when_outlet_colder_than_sink(
    conditions: Conditions, params: dict[str, float]
) -> None:
    # Default fixture outlet is Tsat(P_int)+5 K (~28.5 C).
    warm_sink = run_two_stage_intercooler(
        conditions, {**params, "T_sink_K": 45.0 + C_TO_K}
    )
    assert warm_sink.status == "ok"
    assert warm_sink.warnings == (SINK_WARNING,)

    cold_sink = run_two_stage_intercooler(conditions, {**params, "T_sink_K": 0.0 + C_TO_K})
    assert cold_sink.status == "ok"
    assert cold_sink.warnings == ()

    assert run_two_stage_intercooler(conditions, params).warnings == ()


@pytest.mark.parametrize("which", ["p_evap", "p_cond"])
def test_p_int_boundary_infeasible(
    conditions: Conditions,
    pressures: tuple[float, float, float, float],
    params: dict[str, float],
    which: str,
) -> None:
    p_evap, p_cond, _, _ = pressures
    p_int = p_evap if which == "p_evap" else p_cond
    result = run_two_stage_intercooler(conditions, {**params, "P_int_Pa": p_int})
    assert result.status == "infeasible"


def test_missing_required_params_infeasible(
    conditions: Conditions, params: dict[str, float]
) -> None:
    for missing in ("eta_is", "P_int_Pa", "T_int_out_K"):
        incomplete = {k: v for k, v in params.items() if k != missing}
        assert run_two_stage_intercooler(conditions, incomplete).status == "infeasible"


def test_below_triple_point_out_of_domain(params: dict[str, float]) -> None:
    conditions = Conditions(T_evap_K=250.0, T_cond_K=318.15, Q_evap_W=1000.0)
    result = run_two_stage_intercooler(conditions, params)
    assert result.status == "out_of_domain"


def test_registry_entry() -> None:
    spec = TOPOLOGIES["two_stage_intercooler"]
    by_name = {p.name: p for p in spec.parameters}
    assert set(by_name) == {"compressor_model", "eta_is", "P_int_Pa", "T_int_out_K", "T_sink_K"}
    assert by_name["T_sink_K"].default is None
    assert all(by_name[name].default is None for name in ("eta_is", "P_int_Pa", "T_int_out_K"))
