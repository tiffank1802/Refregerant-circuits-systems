"""Tests for the ejector expansion cycle (Step 3b).

Efficiencies are fixtures, not literature values (Rule #3):
# TODO: verify source for eta_is / eta_nozzle / eta_mix / eta_diffuser values.
The COP gain over ``simple_stage`` is printed by the example and deliberately
not asserted here.
"""

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.ejector_expansion import FLASHING_WARNING, run_ejector_expansion
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

C_TO_K = 273.15
PARAMS: dict[str, float] = {
    "eta_is": 0.7,  # fixture — TODO: verify source
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
}


@pytest.fixture(scope="module")
def conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture(scope="module")
def result(conditions: Conditions) -> Result:
    return run_ejector_expansion(conditions, PARAMS)


def _by_role(result: Result) -> dict[str, object]:
    return {sp.role: sp for sp in result.state_points}  # type: ignore[misc]


def test_ok_structure(result: Result) -> None:
    assert result.status == "ok"
    assert result.topology_id == "ejector_expansion"
    assert result.cop_basis == "electric"
    assert result.warnings == (FLASHING_WARNING,)
    assert [sp.id for sp in result.state_points] == list(range(1, 10))
    assert [sp.role for sp in result.state_points] == [
        "evap_outlet",
        "comp_discharge",
        "cond_outlet",
        "nozzle_exit",
        "mixing_section",
        "ejector_outlet",
        "sep_vapor_out",
        "sep_liquid_out",
        "evap_inlet",
    ]
    assert set(result.mass_flows_kg_per_s) == {"motive", "suction", "condenser"}


def test_energy_balance(conditions: Conditions, result: Result) -> None:
    assert result.condenser_duty_W is not None
    assert result.electric_power_W is not None
    assert result.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + result.electric_power_W, rel=1e-6
    )
    assert result.cop == pytest.approx(
        conditions.Q_evap_W / result.electric_power_W, rel=1e-9
    )


def test_cop_below_carnot(conditions: Conditions, result: Result) -> None:
    carnot = conditions.T_evap_K / (conditions.T_cond_K - conditions.T_evap_K)
    assert result.cop is not None and result.cop < carnot


def test_separator_closure(result: Result) -> None:
    w = result.diagnostics["w_entrainment_ratio"]
    x_sep = result.diagnostics["separator_quality"]
    assert x_sep == pytest.approx(1.0 / (1.0 + w), rel=1e-9)
    # Closure identity w = (hg(P_d) - h_3) / (h_1 - hf(P_d)).
    p_d = result.diagnostics["ejector_discharge_pressure_Pa"]
    hg = DEFAULT_BACKEND.state("P", p_d, "Q", 1.0).h_J_per_kg
    hf = DEFAULT_BACKEND.state("P", p_d, "Q", 0.0).h_J_per_kg
    by_role = _by_role(result)
    w_identity = (hg - by_role["cond_outlet"].h_J_per_kg) / (  # type: ignore[attr-defined]
        by_role["evap_outlet"].h_J_per_kg - hf  # type: ignore[attr-defined]
    )
    assert w == pytest.approx(w_identity, rel=1e-6)
    # Mass closure: separator vapour = motive/compressor, liquid = suction.
    flows = result.mass_flows_kg_per_s
    assert flows["condenser"] == pytest.approx(flows["motive"], rel=1e-12)
    assert flows["suction"] == pytest.approx(w * flows["motive"], rel=1e-9)


def test_separator_states_saturated_at_pd(result: Result, conditions: Conditions) -> None:
    by_role = _by_role(result)
    p_d = result.diagnostics["ejector_discharge_pressure_Pa"]
    vapor = by_role["sep_vapor_out"]  # type: ignore[attr-defined]
    liquid = by_role["sep_liquid_out"]  # type: ignore[attr-defined]
    assert vapor.x == 1.0
    assert liquid.x == 0.0
    assert vapor.P_Pa == pytest.approx(p_d, rel=1e-9)
    assert liquid.P_Pa == pytest.approx(p_d, rel=1e-9)
    p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
    assert p_d >= p_evap
    assert result.diagnostics["discharge_to_evap_pressure_ratio"] == pytest.approx(
        p_d / p_evap, rel=1e-9
    )
    assert result.diagnostics["pressure_lift_Pa"] == pytest.approx(p_d - p_evap, rel=1e-9)


def test_diagnostics_and_suction_volumes(result: Result) -> None:
    for key in (
        "w_entrainment_ratio",
        "separator_quality",
        "nozzle_exit_quality",
        "nozzle_exit_velocity_m_per_s",
        "mixing_velocity_m_per_s",
        "throat_area_m2",
        "nozzle_exit_area_m2",
        "mixing_area_m2",
        "nozzle_exit_to_throat_area_ratio",
        "mixing_to_throat_area_ratio",
        "ejector_suction_volume_flow_m3_per_s",
    ):
        assert key in result.diagnostics, key
        assert result.diagnostics[key] > 0
    assert result.diagnostics["n_roots"] >= 1
    by_role = _by_role(result)
    # Result suction volume = compressor suction (state 7, motive flow).
    assert result.suction_volume_flow_m3_per_s == pytest.approx(
        result.mass_flows_kg_per_s["motive"] / by_role["sep_vapor_out"].rho_kg_per_m3,  # type: ignore[attr-defined]
        rel=1e-9,
    )
    # Diagnostics ejector suction volume = state-1 suction flow / density.
    assert result.diagnostics["ejector_suction_volume_flow_m3_per_s"] == pytest.approx(
        result.mass_flows_kg_per_s["suction"] / by_role["evap_outlet"].rho_kg_per_m3,  # type: ignore[attr-defined]
        rel=1e-9,
    )
    # Stage tuples: compressor ratio only, consistent lengths.
    assert len(result.stage_pressure_ratios) == 1
    assert result.stage_pressure_ratios[0] == pytest.approx(
        result.state_points[2].P_Pa / result.diagnostics["ejector_discharge_pressure_Pa"],
        rel=1e-9,
    )
    assert len(result.stage_discharge_temperatures_K) == 1
    assert len(result.stage_suction_volume_flows_m3_per_s) == 1


def test_out_of_domain_below_triple_point() -> None:
    conditions = Conditions(T_evap_K=250.0, T_cond_K=318.15, Q_evap_W=1000.0)
    result = run_ejector_expansion(conditions, PARAMS)
    assert result.status == "out_of_domain"


@pytest.mark.parametrize("missing", ["eta_is", "eta_nozzle", "eta_mix", "eta_diffuser"])
def test_missing_parameters_infeasible(conditions: Conditions, missing: str) -> None:
    params = {k: v for k, v in PARAMS.items() if k != missing}
    result = run_ejector_expansion(conditions, params)
    assert result.status == "infeasible"
    assert result.reason is not None and missing in result.reason


def test_no_feasible_root_infeasible_with_counts() -> None:
    """Deterministic infeasible fixture (documented): at T_cond = 100 C with
    eta_is = 0.05 the separator closure root exists (all 40 scan points valid,
    1 root), but the compressor discharge enthalpy at P_cond leaves the
    CoolProp domain, so no feasible candidate remains. The reason reports
    both counts. (For valid parameters the closure residual generically
    changes sign on (1e-3, 10], so a pure no-sign-change case does not occur;
    this exercises the spec's 'infeasible if the ejector-side point is not
    ok at the root' branch instead.)"""
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=100.0, q_evap_w=1000.0)
    result = run_ejector_expansion(conditions, {**PARAMS, "eta_is": 0.05})
    assert result.status == "infeasible"
    assert result.cop is None
    assert result.reason is not None
    assert "valid scan points: 40/40" in result.reason
    assert "roots found: 1" in result.reason


def test_registry_entry() -> None:
    spec = TOPOLOGIES["ejector_expansion"]
    by_name = {p.name: p for p in spec.parameters}
    assert set(by_name) == {
        "compressor_model",
        "ejector_model",
        "eta_is",
        "eta_nozzle",
        "eta_mix",
        "eta_diffuser",
        "eta_elbel",
    }
    assert by_name["compressor_model"].default == 0.0
    assert by_name["ejector_model"].default == 0.0
    assert by_name["ejector_model"].choices is not None and len(by_name["ejector_model"].choices) == 2
    assert by_name["eta_elbel"].depends_on == "ejector_model"
    assert by_name["eta_elbel"].active_values == (1,)
    for name in ("eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_elbel"):
        assert by_name[name].default is None


def test_elbel_0d_tespy_ejector_branch(conditions: Conditions) -> None:
    """Branche Elbel 0D TESPy (ejector_model = 1) sur ejector_expansion."""
    # TODO: verify source for eta_elbel / eta_is fixtures below.
    params_elbel = {"ejector_model": 1.0, "eta_is": 0.7, "eta_elbel": 0.65}
    res = run_ejector_expansion(conditions, params_elbel)
    assert res.status == "ok", res.reason
    assert res.cop is not None and res.cop > 0.0
    assert res.electric_power_W is not None and res.electric_power_W > 0.0
    assert res.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + res.electric_power_W, rel=1e-6
    )
    assert [sp.id for sp in res.state_points] == list(range(1, 10))
    assert res.diagnostics["separator_quality"] == pytest.approx(
        1.0 / (1.0 + res.diagnostics["w_entrainment_ratio"]), rel=1e-6
    )
    assert "throat_area_m2" not in res.diagnostics
    assert any("Elbel0DEjector" in w for w in res.warnings)

    # Paramètres HEM inactifs signalés sans bloquer le calcul.
    res_inactive = run_ejector_expansion(conditions, {**params_elbel, "eta_nozzle": 0.9})
    assert res_inactive.status == "ok"
    assert any("eta_nozzle" in w and "inactive" in w for w in res_inactive.warnings)

    # eta_elbel inactif quand ejector_model = 0 est également signalé.
    res_hem_inactive = run_ejector_expansion(conditions, {**PARAMS, "eta_elbel": 0.65})
    assert res_hem_inactive.status == "ok"
    assert any("eta_elbel" in w and "inactive" in w for w in res_hem_inactive.warnings)

    # Paramètre manquant hors ok -> aucun nombre (règle n°5).
    res_missing = run_ejector_expansion(conditions, {"ejector_model": 1.0, "eta_is": 0.7})
    assert res_missing.status == "infeasible"
    assert res_missing.cop is None and res_missing.diagnostics == {} and res_missing.state_points == ()
