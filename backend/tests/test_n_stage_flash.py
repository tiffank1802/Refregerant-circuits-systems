"""Tests for the N-stage flash-tank cascade (Step 2d).

``eta_is = 0.7`` is a test fixture, not a literature value (Rule #3).
Regression equivalence to the Step 1/2 cycles is checked at 1e-9 relative
on COP and all powers; balances at 1e-6 (Rule #8).
"""

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.n_stage_flash import run_n_stage_flash
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.cycles.two_stage_flash import run_two_stage_flash
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result, StatePoint

ETA_FIXTURE = 0.7
C_TO_K = 273.15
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


def _by_role(result: Result) -> dict[str, StatePoint]:
    return {sp.role: sp for sp in result.state_points}


def _run(conditions: Conditions, n: int, **extra: float) -> Result:
    return run_n_stage_flash(conditions, {"eta_is": ETA_FIXTURE, "n_stages": float(n), **extra})


def test_n1_reproduces_simple_stage(conditions: Conditions) -> None:
    _assert_same_powers(_run(conditions, 1), run_simple_stage(conditions, {"eta_is": ETA_FIXTURE}))


def test_n2_reproduces_two_stage_flash(conditions: Conditions) -> None:
    p_int = math.sqrt(
        DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        * DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    )
    actual = _run(conditions, 2, P_int_1_Pa=p_int)
    expected = run_two_stage_flash(conditions, {"eta_is": ETA_FIXTURE, "P_int_Pa": p_int})
    _assert_same_powers(actual, expected)
    # State-for-state equivalence too (same contiguous numbering/roles).
    assert [sp.role for sp in actual.state_points] == [sp.role for sp in expected.state_points]


@pytest.mark.parametrize("n", [2, 3, 4, 5])
def test_telescoping_balance_and_reporting(conditions: Conditions, n: int) -> None:
    result = _run(conditions, n)
    assert result.status == "ok"
    assert result.condenser_duty_W == pytest.approx(  # type: ignore[arg-type]
        conditions.Q_evap_W + result.electric_power_W, rel=1e-6  # type: ignore[arg-type]
    )
    # Contiguous ids, unique roles and labels.
    assert [sp.id for sp in result.state_points] == list(range(1, 4 * n + 1))
    assert len({sp.role for sp in result.state_points}) == 4 * n
    assert len({sp.label for sp in result.state_points}) == 4 * n
    # Stage ratios multiply to the overall ratio.
    product = math.prod(result.stage_pressure_ratios)
    assert product == pytest.approx(result.pressure_ratio, rel=1e-9)
    assert len(result.stage_pressure_ratios) == n
    assert len(result.stage_discharge_temperatures_K) == n
    # All stage flows keyed m1..mN, all positive; suction flows per stage.
    assert set(result.mass_flows_kg_per_s) == {f"m{k}" for k in range(1, n + 1)}
    assert all(v > 0 for v in result.mass_flows_kg_per_s.values())
    assert len(result.stage_suction_volume_flows_m3_per_s) == n
    assert result.suction_volume_flow_m3_per_s == pytest.approx(
        result.stage_suction_volume_flows_m3_per_s[0], rel=1e-12
    )


def test_tank_balances_at_n3(conditions: Conditions) -> None:
    result = _run(conditions, 3)
    assert result.status == "ok"
    by_role = _by_role(result)
    m = result.mass_flows_kg_per_s
    for k in (1, 2):
        inlet = by_role[f"tank{k}_inlet"]
        residual = (
            m[f"m{k}"] * by_role[f"comp{k}_discharge"].h_J_per_kg
            + m[f"m{k + 1}"] * inlet.h_J_per_kg
            - m[f"m{k + 1}"] * by_role[f"tank{k}_vapor_out"].h_J_per_kg
            - m[f"m{k}"] * by_role[f"tank{k}_liquid_out"].h_J_per_kg
        )
        scale = max(
            abs(m[f"m{k}"] * by_role[f"comp{k}_discharge"].h_J_per_kg),
            abs(m[f"m{k + 1}"] * by_role[f"tank{k}_vapor_out"].h_J_per_kg),
        )
        assert residual == pytest.approx(0.0, abs=1e-6 * scale)


def test_role_sequence_n3(conditions: Conditions) -> None:
    result = _run(conditions, 3)
    assert [sp.role for sp in result.state_points] == [
        "evap_outlet",
        "comp1_discharge",
        "cond_outlet",
        "tank2_inlet",
        "tank2_liquid_out",
        "tank2_vapor_out",
        "comp3_discharge",
        "tank1_inlet",
        "tank1_liquid_out",
        "tank1_vapor_out",
        "comp2_discharge",
        "evap_inlet",
    ]


@pytest.mark.parametrize(
    "params",
    [
        {"eta_is": ETA_FIXTURE, "n_stages": 0.0},
        {"eta_is": ETA_FIXTURE, "n_stages": -1.0},
        {"eta_is": ETA_FIXTURE, "n_stages": 2.5},
        {"eta_is": ETA_FIXTURE},  # missing n_stages
    ],
)
def test_infeasible_n_stages(conditions: Conditions, params: dict[str, float]) -> None:
    result = run_n_stage_flash(conditions, params)
    assert result.status == "infeasible"
    assert result.cop is None


@pytest.mark.parametrize(
    "params",
    [
        # Partial override set for N=3 (P_int_2_Pa missing).
        {"eta_is": ETA_FIXTURE, "n_stages": 3.0, "P_int_1_Pa": 2000.0},
        # Unordered overrides.
        {"eta_is": ETA_FIXTURE, "n_stages": 3.0, "P_int_1_Pa": 5000.0, "P_int_2_Pa": 2000.0},
        # Below P_evap / above P_cond.
        {"eta_is": ETA_FIXTURE, "n_stages": 3.0, "P_int_1_Pa": 500.0, "P_int_2_Pa": 3000.0},
        {"eta_is": ETA_FIXTURE, "n_stages": 3.0, "P_int_1_Pa": 2000.0, "P_int_2_Pa": 20000.0},
        # Unexpected extra key (index >= N).
        {"eta_is": ETA_FIXTURE, "n_stages": 3.0, "P_int_1_Pa": 2000.0, "P_int_2_Pa": 4000.0, "P_int_3_Pa": 6000.0},
        # Any override key with N=1.
        {"eta_is": ETA_FIXTURE, "n_stages": 1.0, "P_int_1_Pa": 2000.0},
    ],
)
def test_infeasible_pressure_overrides(conditions: Conditions, params: dict[str, float]) -> None:
    result = run_n_stage_flash(conditions, params)
    assert result.status == "infeasible"
    assert result.reason


def test_registry_entry() -> None:
    spec = TOPOLOGIES["n_stage_flash_cascade"]
    by_name = {p.name: p for p in spec.parameters}
    assert set(by_name) == {"compressor_model", "eta_is", "n_stages"}
    assert by_name["compressor_model"].default == 0.0
    assert all(by_name[n].default is None for n in ("eta_is", "n_stages"))
