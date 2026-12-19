"""Tests for intermediate-pressure optimisation (Step 2c).

``eta_is = 0.7`` is a test fixture, not a literature value (Rule #3).
"""

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.optimization import optimize_P_int
from r718_cycles.optimization.intermediate_pressure import IntermediatePressureOptimum
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions

ETA_FIXTURE = 0.7
C_TO_K = 273.15


@pytest.fixture(scope="module")
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture(scope="module")
def bounds(conditions: Conditions) -> tuple[float, float]:
    return (
        DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K),
        DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K),
    )


def _brute_force_best_cop(
    cycle_id: str, conditions: Conditions, params: dict[str, float], n: int = 200
) -> float:
    p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
    best: float | None = None
    for i in range(1, n + 1):
        p_int = math.exp(
            math.log(p_evap) + i * (math.log(p_cond) - math.log(p_evap)) / (n + 1)
        )
        res = TOPOLOGIES[cycle_id].run(conditions, {**params, "P_int_Pa": p_int})
        if res.status == "ok" and res.cop is not None and (best is None or res.cop > best):
            best = res.cop
    assert best is not None
    return best


CASES: list[tuple[str, dict[str, float]]] = [
    ("two_stage_flash_tank", {"eta_is": ETA_FIXTURE}),
    (
        "two_stage_intercooler",
        {"eta_is": ETA_FIXTURE, "T_int_out_K": 40.0 + C_TO_K, "T_sink_K": 308.15},
    ),
]


@pytest.mark.parametrize(("cycle_id", "params"), CASES, ids=["flash", "intercooler40"])
def test_optimum_basic_properties(
    cycle_id: str,
    params: dict[str, float],
    conditions: Conditions,
    bounds: tuple[float, float],
) -> None:
    opt: IntermediatePressureOptimum = optimize_P_int(cycle_id, conditions, params)
    p_evap, p_cond = bounds
    assert opt.status == "ok"
    assert opt.converged
    assert opt.P_int_optimum_Pa is not None
    assert p_evap < opt.P_int_optimum_Pa < p_cond
    assert opt.cop_optimum is not None and opt.cop_geometric_mean is not None
    assert opt.cop_optimum >= opt.cop_geometric_mean
    assert opt.relative_gain_vs_geometric_mean == pytest.approx(
        opt.cop_optimum / opt.cop_geometric_mean - 1.0, rel=1e-12
    )
    assert opt.n_evaluations >= 25
    assert opt.result is not None and opt.result.status == "ok"
    assert opt.result.cop == pytest.approx(opt.cop_optimum, rel=1e-12)


@pytest.mark.parametrize(("cycle_id", "params"), CASES, ids=["flash", "intercooler40"])
def test_optimum_agrees_with_direct_cycle_call(
    cycle_id: str, params: dict[str, float], conditions: Conditions
) -> None:
    opt = optimize_P_int(cycle_id, conditions, params)
    assert opt.P_int_optimum_Pa is not None
    direct = TOPOLOGIES[cycle_id].run(
        conditions, {**params, "P_int_Pa": opt.P_int_optimum_Pa}
    )
    assert direct.status == "ok"
    assert direct.cop == pytest.approx(opt.cop_optimum, rel=1e-9)  # type: ignore[arg-type]


@pytest.mark.parametrize(("cycle_id", "params"), CASES, ids=["flash", "intercooler40"])
def test_optimum_matches_brute_force_grid(
    cycle_id: str, params: dict[str, float], conditions: Conditions
) -> None:
    opt = optimize_P_int(cycle_id, conditions, params)
    brute_best = _brute_force_best_cop(cycle_id, conditions, params, n=200)
    assert opt.cop_optimum == pytest.approx(brute_best, rel=1e-4)


def test_geometric_mean_infeasible_and_boundary_optimum(
    conditions: Conditions, bounds: tuple[float, float]
) -> None:
    """T_int_out = 15 C: at the geometric mean, Tsat(P_int) = 23.5 C > T_int_out,
    so grid point #13 is infeasible (cop_geometric_mean must be None, not a
    failure), while lower-P_int grid points are feasible and the optimum sits
    on the feasibility boundary P_int = Psat(T_int_out_K)."""
    t_int_out = 15.0 + C_TO_K
    params = {"eta_is": ETA_FIXTURE, "T_int_out_K": t_int_out, "T_sink_K": 308.15}
    opt = optimize_P_int("two_stage_intercooler", conditions, params)
    assert opt.status == "ok"
    assert opt.cop_geometric_mean is None
    assert opt.relative_gain_vs_geometric_mean is None
    assert opt.at_feasibility_boundary
    p_boundary = DEFAULT_BACKEND.saturation_pressure(t_int_out)
    assert opt.P_int_optimum_Pa == pytest.approx(p_boundary, rel=1e-9)
    # At the boundary the intercooler outlet is saturated vapour.
    assert opt.result is not None
    state3 = next(sp for sp in opt.result.state_points if sp.id == 3)
    assert state3.x == 1.0


def test_infeasible_when_fewer_than_three_grid_points_ok(conditions: Conditions) -> None:
    # Missing eta_is: every grid evaluation is infeasible -> reported, not raised.
    opt = optimize_P_int("two_stage_flash_tank", conditions, {})
    assert opt.status == "infeasible"
    assert opt.reason is not None and "only 0 of 25" in opt.reason
    assert opt.P_int_optimum_Pa is None
    assert opt.cop_optimum is None and opt.cop_geometric_mean is None
    assert opt.result is None
    assert opt.n_evaluations == 25
    assert not opt.at_feasibility_boundary


def test_unsupported_cycle_raises_value_error(conditions: Conditions) -> None:
    with pytest.raises(ValueError, match="supports"):
        optimize_P_int("simple_stage", conditions, {"eta_is": ETA_FIXTURE})
