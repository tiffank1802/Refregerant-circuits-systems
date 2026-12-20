"""Tests for the single-stage vapour-compression cycle.

``eta_is`` values used here (0.7, 1.0) are test fixtures, not literature
values (AGENTS.md Rule #3). Balances must close to 1e-6 (Rule #8).
"""

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.types import Conditions, Result

ETA_FIXTURE = 0.7  # test fixture only — TODO: verify source if ever adopted as a default


@pytest.fixture
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture
def result(conditions: Conditions) -> Result:
    return run_simple_stage(conditions, {"eta_is": ETA_FIXTURE})


def _state(result: Result, point_id: int):
    return next(sp for sp in result.state_points if sp.id == point_id)


# --- sanity at the 5/45 C reference case (wide tolerances) ------------------

def test_reference_case_is_ok(result: Result) -> None:
    assert result.status == "ok"
    assert result.reason is None
    assert [sp.id for sp in result.state_points] == [1, 2, 3, 4]
    assert result.topology_id == "simple_stage"


def test_reference_pressures(result: Result) -> None:
    # Saturated water: ~0.87 kPa at 5 C, ~9.6 kPa at 45 C.
    assert _state(result, 1).P_Pa == pytest.approx(870.0, rel=0.10)
    assert _state(result, 2).P_Pa == pytest.approx(9600.0, rel=0.10)
    assert _state(result, 3).P_Pa == pytest.approx(9600.0, rel=0.10)
    assert _state(result, 4).P_Pa == pytest.approx(870.0, rel=0.10)


def test_reference_qualities(result: Result) -> None:
    assert _state(result, 1).x == 1.0  # saturated vapour (evaporator outlet)
    assert _state(result, 3).x == 0.0  # saturated liquid (condenser outlet)
    # State 4 (after isenthalpic flash): x = (hf@45C - hf@5C)/hfg@5C ~ 0.067
    # for real water properties — order of several percent, band kept wide.
    x4 = _state(result, 4).x
    assert x4 is not None
    assert 0.04 < x4 < 0.09
    # State 2 is superheated vapour: quality must be None, never a number.
    assert _state(result, 2).x is None


def test_isentropic_cop_is_of_order_5_to_6(conditions: Conditions) -> None:
    result = run_simple_stage(conditions, {"eta_is": 1.0})
    assert result.status == "ok"
    assert result.cop is not None
    assert 5.0 < result.cop < 6.0


# --- balances (Rule #8: close to 1e-6) ---------------------------------------

def test_energy_balance_closes(conditions: Conditions, result: Result) -> None:
    assert result.status == "ok"
    h1, h2, h3, h4 = (_state(result, i).h_J_per_kg for i in (1, 2, 3, 4))
    mdot = result.mass_flow_kg_per_s
    assert mdot is not None and result.electric_power_W is not None
    assert result.condenser_duty_W is not None
    # Component-level duties reconstructed from the state points.
    assert mdot * (h1 - h4) == pytest.approx(conditions.Q_evap_W, rel=1e-6)
    assert mdot * (h2 - h1) == pytest.approx(result.electric_power_W, rel=1e-6)
    assert mdot * (h2 - h3) == pytest.approx(result.condenser_duty_W, rel=1e-6)
    # Whole-cycle closure: heat rejected = cooling duty + compressor work.
    assert result.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + result.electric_power_W, rel=1e-6
    )


def test_expansion_is_isenthalpic(result: Result) -> None:
    assert _state(result, 4).h_J_per_kg == pytest.approx(
        _state(result, 3).h_J_per_kg, rel=1e-9
    )


def test_cop_definition_and_below_carnot(conditions: Conditions, result: Result) -> None:
    assert result.cop is not None and result.electric_power_W is not None
    assert result.cop == pytest.approx(conditions.Q_evap_W / result.electric_power_W, rel=1e-9)
    carnot_cop = conditions.T_evap_K / (conditions.T_cond_K - conditions.T_evap_K)
    assert result.cop < carnot_cop


def test_pressure_ratio_and_suction_volume_flow(result: Result) -> None:
    assert result.pressure_ratio is not None
    assert result.pressure_ratio == pytest.approx(
        _state(result, 2).P_Pa / _state(result, 1).P_Pa, rel=1e-9
    )
    assert result.suction_volume_flow_m3_per_s is not None
    assert result.mass_flow_kg_per_s is not None
    assert result.suction_volume_flow_m3_per_s == pytest.approx(
        result.mass_flow_kg_per_s / _state(result, 1).rho_kg_per_m3, rel=1e-9
    )
    assert result.discharge_temperature_K == pytest.approx(_state(result, 2).T_K, rel=1e-12)


# --- behaviour at eta_is = 1 --------------------------------------------------

def test_eta_equal_one_is_best_case(conditions: Conditions, result: Result) -> None:
    ideal = run_simple_stage(conditions, {"eta_is": 1.0})
    assert ideal.status == "ok"
    assert ideal.electric_power_W is not None and result.electric_power_W is not None
    assert ideal.cop is not None and result.cop is not None
    assert ideal.discharge_temperature_K is not None
    assert result.discharge_temperature_K is not None
    # Reversible-adiabat compressor: least work, highest COP, lowest discharge T.
    assert ideal.electric_power_W < result.electric_power_W
    assert ideal.cop > result.cop
    assert ideal.discharge_temperature_K < result.discharge_temperature_K
    assert _state(ideal, 2).h_J_per_kg < _state(result, 2).h_J_per_kg


# --- failure handling: reported in Result, never raised for physics (Rule #5)

@pytest.mark.parametrize(
    "conditions,eta_is",
    [
        (Conditions.from_celsius(45.0, 5.0, 1000.0), ETA_FIXTURE),  # T_cond <= T_evap
        (Conditions.from_celsius(5.0, 5.0, 1000.0), ETA_FIXTURE),  # T_cond == T_evap
        (Conditions.from_celsius(5.0, 45.0, 0.0), ETA_FIXTURE),  # Q == 0
        (Conditions.from_celsius(5.0, 45.0, -1000.0), ETA_FIXTURE),  # Q < 0
        (Conditions.from_celsius(5.0, 45.0, 1000.0), 0.0),  # eta == 0
        (Conditions.from_celsius(5.0, 45.0, 1000.0), 1.5),  # eta > 1
        (Conditions.from_celsius(5.0, 45.0, 1000.0), math.inf),  # eta non-finite
    ],
)
def test_physically_infeasible_returns_result_not_exception(
    conditions: Conditions, eta_is: float
) -> None:
    result = run_simple_stage(conditions, {"eta_is": eta_is})
    assert result.status == "infeasible"
    assert result.reason
    assert result.cop is None
    assert result.electric_power_W is None
    assert result.state_points == ()


def test_missing_eta_is_infeasible(conditions: Conditions) -> None:
    result = run_simple_stage(conditions, {})
    assert result.status == "infeasible"
    assert "eta_is" in (result.reason or "")


def test_below_triple_point_is_out_of_domain() -> None:
    conditions = Conditions(T_evap_K=250.0, T_cond_K=318.15, Q_evap_W=1000.0)
    result = run_simple_stage(conditions, {"eta_is": ETA_FIXTURE})
    assert result.status == "out_of_domain"
    assert result.reason
    assert result.cop is None


def test_programmer_errors_raise(conditions: Conditions) -> None:
    with pytest.raises(TypeError):
        Conditions(T_evap_K="278.15", T_cond_K=318.15, Q_evap_W=1000.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Conditions(T_evap_K=math.nan, T_cond_K=318.15, Q_evap_W=1000.0)
    with pytest.raises(TypeError):
        run_simple_stage(conditions, {"eta_is": "0.7"})  # type: ignore[dict-item]


# --- contract / registry ------------------------------------------------------

def test_conditions_optional_source_temperature() -> None:
    plain = Conditions.from_celsius(5.0, 45.0, 1000.0)
    assert plain.T_source_K is None
    with_source = Conditions.from_celsius(5.0, 45.0, 1000.0, t_source_c=90.0)
    assert with_source.T_source_K == pytest.approx(363.15)
    # The electric cycle ignores T_source_K physically but echoes it.
    r_plain = run_simple_stage(plain, {"eta_is": ETA_FIXTURE})
    r_source = run_simple_stage(with_source, {"eta_is": ETA_FIXTURE})
    assert r_source.cop == pytest.approx(r_plain.cop)  # type: ignore[arg-type]
    assert r_source.parameters_used["T_source_K"] == pytest.approx(363.15)


def test_registry_entry_and_required_parameter() -> None:
    assert "simple_stage" in TOPOLOGIES
    spec = TOPOLOGIES["simple_stage"]
    by_name = {p.name: p for p in spec.parameters}
    assert set(by_name) == {"compressor_model", "eta_is"}
    assert by_name["compressor_model"].default == 0.0
    assert by_name["eta_is"].default is None  # required: no invented literature default
    conditions = Conditions.from_celsius(5.0, 45.0, 1000.0)
    via_registry = spec.run(conditions, {"eta_is": ETA_FIXTURE})
    direct = run_simple_stage(conditions, {"eta_is": ETA_FIXTURE})
    assert via_registry.status == direct.status == "ok"
    assert via_registry.cop == pytest.approx(direct.cop)  # type: ignore[arg-type]
