"""Tests for the N-stage intercooler cascade (Step 2d).

``eta_is = 0.7`` is a test fixture, not a literature value (Rule #3).
Regression equivalence to the Step 1/2 cycles is checked at 1e-9 relative
on COP and all powers; balances at 1e-6 (Rule #8).
"""

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.n_stage_intercooler import run_n_stage_intercooler
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.cycles.two_stage_intercooler import SINK_WARNING, run_two_stage_intercooler
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

ETA_FIXTURE = 0.7
C_TO_K = 273.15
T_INT_OUT_K = 40.0 + C_TO_K
T_SINK_K = 308.15
POWER_FIELDS = (
    "cop",
    "electric_power_W",
    "thermal_input_power_W",
    "mass_flow_kg_per_s",
    "condenser_duty_W",
    "suction_volume_flow_m3_per_s",
    "pressure_ratio",
    "discharge_temperature_K",
)


@pytest.fixture(scope="module")
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


def _assert_same_powers(actual: Result, expected: Result, rel: float = 1e-9) -> None:
    assert actual.status == expected.status == "ok"
    for name in POWER_FIELDS:
        a, e = getattr(actual, name), getattr(expected, name)
        assert a == pytest.approx(e, rel=rel), name  # type: ignore[arg-type]


def _run(conditions: Conditions, n: int, **extra: float) -> Result:
    params: dict[str, float] = {
        "eta_is": ETA_FIXTURE,
        "n_stages": float(n),
        "T_int_out_K": T_INT_OUT_K,
        **extra,
    }
    return run_n_stage_intercooler(conditions, params)


def test_n1_reproduces_simple_stage(conditions: Conditions) -> None:
    actual = _run(conditions, 1)
    _assert_same_powers(actual, run_simple_stage(conditions, {"eta_is": ETA_FIXTURE}))
    assert actual.stage_intercooler_duties_W == ()
    assert actual.intercooler_duty_W == pytest.approx(0.0, abs=1e-12)
    assert set(actual.mass_flows_kg_per_s) == {"m1"}
    assert [sp.role for sp in actual.state_points] == [
        "evap_outlet",
        "comp1_discharge",
        "cond_outlet",
        "evap_inlet",
    ]


def test_n1_ignores_t_int_out(conditions: Conditions) -> None:
    # Required by the contract but unused (here: absurdly hot) when N=1.
    result = run_n_stage_intercooler(
        conditions,
        {"eta_is": ETA_FIXTURE, "n_stages": 1.0, "T_int_out_K": 1000.0, "T_sink_K": 2000.0},
    )
    assert result.status == "ok"
    assert result.warnings == ()


def test_n2_reproduces_two_stage_intercooler(conditions: Conditions) -> None:
    p_int = math.sqrt(
        DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        * DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    )
    actual = _run(conditions, 2, P_int_1_Pa=p_int, T_sink_K=T_SINK_K)
    expected = run_two_stage_intercooler(
        conditions,
        {
            "eta_is": ETA_FIXTURE,
            "P_int_Pa": p_int,
            "T_int_out_K": T_INT_OUT_K,
            "T_sink_K": T_SINK_K,
        },
    )
    _assert_same_powers(actual, expected)
    assert len(actual.stage_intercooler_duties_W) == 1
    assert actual.stage_intercooler_duties_W[0] == pytest.approx(
        expected.intercooler_duty_W, rel=1e-9  # type: ignore[arg-type]
    )
    assert [sp.role for sp in actual.state_points] == [sp.role for sp in expected.state_points]


@pytest.mark.parametrize("n", [2, 3, 4, 5])
def test_balance_including_intercooler_duties(conditions: Conditions, n: int) -> None:
    result = _run(conditions, n, T_sink_K=T_SINK_K)
    assert result.status == "ok"
    assert result.condenser_duty_W == pytest.approx(  # type: ignore[arg-type]
        conditions.Q_evap_W
        + result.electric_power_W  # type: ignore[operator]
        - sum(result.stage_intercooler_duties_W),
        rel=1e-6,
    )
    assert result.intercooler_duty_W == pytest.approx(
        sum(result.stage_intercooler_duties_W), rel=1e-12
    )
    assert len(result.stage_intercooler_duties_W) == n - 1
    assert [sp.id for sp in result.state_points] == list(range(1, 2 * n + 3))
    assert len({sp.role for sp in result.state_points}) == 2 * n + 2
    assert len({sp.label for sp in result.state_points}) == 2 * n + 2
    product = math.prod(result.stage_pressure_ratios)
    assert product == pytest.approx(result.pressure_ratio, rel=1e-9)
    # Every stage flow keyed m1..mN, all equal to the single mass flow.
    assert set(result.mass_flows_kg_per_s) == {f"m{k}" for k in range(1, n + 1)}
    assert all(
        v == pytest.approx(result.mass_flow_kg_per_s, rel=1e-12)  # type: ignore[arg-type]
        for v in result.mass_flows_kg_per_s.values()
    )
    assert len(result.stage_suction_volume_flows_m3_per_s) == n


def test_role_sequence_n3(conditions: Conditions) -> None:
    result = _run(conditions, 3)
    assert [sp.role for sp in result.state_points] == [
        "evap_outlet",
        "comp1_discharge",
        "intercooler1_outlet",
        "comp2_discharge",
        "intercooler2_outlet",
        "comp3_discharge",
        "cond_outlet",
        "evap_inlet",
    ]


def test_t_int_out_below_saturation_at_a_stage_infeasible(conditions: Conditions) -> None:
    # N=3 equal ratios: Tsat(P_2) ~ 30.7 C > T_int_out = 20 C.
    result = _run(conditions, 3, T_int_out_K=20.0 + C_TO_K)
    assert result.status == "infeasible"
    assert result.reason


def test_t_int_out_above_discharge_infeasible(conditions: Conditions) -> None:
    result = _run(conditions, 2, T_int_out_K=250.0 + C_TO_K)
    assert result.status == "infeasible"
    assert result.reason


def test_sink_warning(conditions: Conditions) -> None:
    warm = _run(conditions, 2, T_int_out_K=28.5 + C_TO_K, T_sink_K=T_SINK_K)
    assert warm.status == "ok"
    assert warm.warnings == (SINK_WARNING,)
    cold = _run(conditions, 2, T_sink_K=T_SINK_K)  # T_int_out = 40 C > sink 35 C
    assert cold.warnings == ()


@pytest.mark.parametrize(
    "params",
    [
        {"eta_is": ETA_FIXTURE, "n_stages": 2.5, "T_int_out_K": T_INT_OUT_K},
        {"eta_is": ETA_FIXTURE, "n_stages": 2.0},  # missing T_int_out_K
    ],
)
def test_infeasible_params(conditions: Conditions, params: dict[str, float]) -> None:
    assert run_n_stage_intercooler(conditions, params).status == "infeasible"


def test_registry_entry_states_t_int_out_ignored_at_n1() -> None:
    spec = TOPOLOGIES["n_stage_intercooler"]
    by_name = {p.name: p for p in spec.parameters}
    assert set(by_name) == {"eta_is", "n_stages", "T_int_out_K", "T_sink_K"}
    assert "ignored when n_stages = 1" in by_name["n_stages"].description
    assert "ignored when n_stages = 1" in by_name["T_int_out_K"].description
