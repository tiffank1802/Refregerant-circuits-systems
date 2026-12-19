"""Tests for Step 4b sweeps/selection (small grids + synthetic frames)."""

import json
import math
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest

from r718_cycles.criteria import CriteriaParams, evaluate_criteria
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.sweeps import (
    Constraints,
    apply_constraints,
    compute_breakeven,
    default_variants,
    run_sweep,
    select_best,
    to_map,
)
from r718_cycles.types import Conditions

C_TO_K = 273.15
SCENARIOS: dict[str, CriteriaParams] = {
    "waste": CriteriaParams(  # fixture values — TODO: verify source
        T0_K=308.15, primary_energy_per_electric=2.5, primary_energy_per_heat=0.0,
        tip_speed_m_per_s=350.0, work_coefficient=0.5,
    ),
    "boiler": CriteriaParams(  # fixture values — TODO: verify source
        T0_K=308.15, primary_energy_per_electric=2.5, primary_energy_per_heat=1.11,
        tip_speed_m_per_s=350.0, work_coefficient=0.5,
    ),
}


def _small_variants():
    variants = default_variants(
        eta_is=0.7, eta_nozzle=0.9, eta_mix=0.95, eta_diffuser=0.9, eta_pump=0.7,
        intercooler_sink_K=308.15, intercooler_approach_K=5.0, t_gen_C=[120.0],
    )
    keep = {"simple_stage", "steam_jet_Tgen120C", "ejector_boost_Tgen120C_exp0.50"}
    return [v for v in variants if v.name in keep]


def _small_sweep() -> pd.DataFrame:
    return run_sweep(
        _small_variants(),
        [5.0 + C_TO_K, 15.0 + C_TO_K, 25.0 + C_TO_K],
        [25.0 + C_TO_K, 35.0 + C_TO_K, 45.0 + C_TO_K],
        1000.0,
        SCENARIOS,
        condenser_pinch_K=10.0,
    )


def test_sweep_row_count_and_short_circuit() -> None:
    df = _small_sweep()
    assert len(df) == 3 * 3 * 3
    short = df[(df["T_evap_C"] == 25.0) & (df["T_cond_C"] == 25.0)]
    assert len(short) == 3
    assert (short["status"] == "infeasible").all()
    assert short["COP"].isna().all()
    assert short["cold_exergy_W"].isna().all()
    assert df.attrs["n_evaluations"] >= 24
    assert df.attrs["elapsed_s"] >= 0.0
    for column in (
        "exergy_efficiency__boiler", "primary_cop__waste", "free_cooling_margin_K",
        "criteria_reasons", "has_compressor", "T_heat_K",
        "has_heat_input", "n_ejectors", "n_compression_stages",
    ):
        assert column in df.columns, column


def test_sweep_row_matches_direct_call() -> None:
    df = _small_sweep()
    row = df[
        (df["variant"] == "simple_stage")
        & (df["T_evap_C"] == 5.0)
        & (df["T_cond_C"] == 45.0)
    ].iloc[0]
    conditions = Conditions.from_celsius(5.0, 45.0, 1000.0)
    direct = run_simple_stage(conditions, {"eta_is": 0.7})
    crit = evaluate_criteria(
        direct, conditions, replace(SCENARIOS["boiler"], T0_K=45.0 + C_TO_K - 10.0)
    )
    assert row["COP"] == pytest.approx(direct.cop, rel=1e-12)
    for key, value in crit.values.items():
        if value is None:
            assert pd.isna(row[key]), key
        else:
            assert row[key] == pytest.approx(value, rel=1e-12), key


def test_free_cooling_logic() -> None:
    df = _small_sweep()
    # T0 = T_cond - 10 K: at (15, 25) T0 == T_evap -> free cooling, exergy None.
    point = df[(df["T_evap_C"] == 15.0) & (df["T_cond_C"] == 25.0)].iloc[0]
    assert bool(point["free_cooling_possible"]) is True
    assert point["free_cooling_margin_K"] == pytest.approx(0.0, abs=1e-9)
    assert pd.isna(point["cold_exergy_W"])
    reasons = json.loads(point["criteria_reasons"])
    assert "cold_exergy_W" in reasons
    # At (5, 45): T0 = 35 C > T_evap -> not free cooling, margin -30 K.
    warm = df[(df["T_evap_C"] == 5.0) & (df["T_cond_C"] == 45.0)].iloc[0]
    assert bool(warm["free_cooling_possible"]) is False
    assert warm["free_cooling_margin_K"] == pytest.approx(-30.0, abs=1e-9)


def test_sweep_deterministic() -> None:
    first, second = _small_sweep(), _small_sweep()
    pd.testing.assert_frame_equal(first, second)
    assert first.attrs["n_evaluations"] == second.attrs["n_evaluations"]


def test_scenario_psi_mismatch_raises() -> None:
    bad = {
        "a": SCENARIOS["waste"],
        "b": replace(SCENARIOS["boiler"], work_coefficient=0.6),
    }
    with pytest.raises(ValueError, match="share work_coefficient"):
        run_sweep(_small_variants(), [278.15], [318.15], 1000.0, bad, 10.0)


def _synthetic_frame() -> pd.DataFrame:
    rows = [
        # (5,45): tie alpha/beta at 0.5, gamma thermal 0.9 but tip Mach 0.9.
        dict(variant="alpha", topology="simple_stage", cop_basis="electric",
             T_evap_C=5.0, T_cond_C=45.0, status="ok", exergy_efficiency__boiler=0.5,
             tip_mach_first_wheel=0.8, n_wheels_continuous=5.0,
             compressor_suction_volume_flow_m3_per_s_per_kW=0.06,
             discharge_temperature_K=500.0, has_compressor=True, free_cooling_possible=False),
        dict(variant="beta", topology="simple_stage", cop_basis="electric",
             T_evap_C=5.0, T_cond_C=45.0, status="ok", exergy_efficiency__boiler=0.5,
             tip_mach_first_wheel=0.8, n_wheels_continuous=5.0,
             compressor_suction_volume_flow_m3_per_s_per_kW=0.06,
             discharge_temperature_K=500.0, has_compressor=True, free_cooling_possible=False),
        dict(variant="gamma", topology="ejector_boost", cop_basis="hybrid",
             T_evap_C=5.0, T_cond_C=45.0, status="ok", exergy_efficiency__boiler=0.9,
             tip_mach_first_wheel=0.9, n_wheels_continuous=5.0,
             compressor_suction_volume_flow_m3_per_s_per_kW=0.06,
             discharge_temperature_K=500.0, has_compressor=True, free_cooling_possible=False),
        # (15,35): delta has NaN tip Mach but has_compressor; eps is steam-jet like.
        dict(variant="delta", topology="simple_stage", cop_basis="electric",
             T_evap_C=15.0, T_cond_C=35.0, status="ok", exergy_efficiency__boiler=0.6,
             tip_mach_first_wheel=math.nan, n_wheels_continuous=3.0,
             compressor_suction_volume_flow_m3_per_s_per_kW=0.03,
             discharge_temperature_K=400.0, has_compressor=True, free_cooling_possible=False),
        dict(variant="eps", topology="steam_jet_single", cop_basis="thermal",
             T_evap_C=15.0, T_cond_C=35.0, status="ok", exergy_efficiency__boiler=0.4,
             tip_mach_first_wheel=math.nan, n_wheels_continuous=math.nan,
             compressor_suction_volume_flow_m3_per_s_per_kW=math.nan,
             discharge_temperature_K=400.0, has_compressor=False, free_cooling_possible=False),
    ]
    return pd.DataFrame(rows)


def test_select_best_ties_and_constraints() -> None:
    df = _synthetic_frame()
    best = select_best(df, "exergy_efficiency", "boiler",
                       constraints=Constraints(max_tip_mach=0.85))
    row5 = best[best["T_evap_C"] == 5.0].iloc[0]
    assert row5["winner"] == "alpha"  # alphabetical tie-break over beta
    assert row5["runner_up"] == "beta"
    assert row5["margin"] == pytest.approx(0.0, abs=1e-12)
    assert row5["n_feasible"] == 2
    row15 = best[best["T_evap_C"] == 15.0].iloc[0]
    # delta: NaN tip Mach under active constraint = unknown = violated.
    # eps: no compressor -> tip-Mach constraint not applicable -> feasible.
    assert row15["winner"] == "eps"
    assert row15["n_feasible"] == 1

    hybrid_only = select_best(df, "exergy_efficiency", "boiler", restrict_basis="hybrid")
    assert hybrid_only[hybrid_only["T_evap_C"] == 5.0].iloc[0]["winner"] == "gamma"


def test_apply_constraints_compressor_not_applicable_without_compressor() -> None:
    df = _synthetic_frame()
    out = apply_constraints(
        df, Constraints(max_tip_mach=0.85, max_n_wheels_continuous=6.0)
    )
    steam_row = out[out["variant"] == "eps"].iloc[0]
    assert steam_row["violations"] == []
    assert bool(steam_row["feasible"]) is True
    delta_row = out[out["variant"] == "delta"].iloc[0]
    assert "max_tip_mach=unknown" in delta_row["violations"]
    assert bool(delta_row["feasible"]) is False


def test_compute_breakeven_synthetic() -> None:
    df = pd.DataFrame([
        dict(variant="elec", topology="simple_stage", cop_basis="electric",
             T_evap_C=5.0, T_cond_C=45.0, status="ok", feasible=True,
             electric_power_W=100.0, thermal_input_power_W=0.0,
             primary_energy_W__boiler=250.0),
        dict(variant="therm", topology="steam_jet_single", cop_basis="thermal",
             T_evap_C=5.0, T_cond_C=45.0, status="ok", feasible=True,
             electric_power_W=40.0, thermal_input_power_W=1000.0,
             primary_energy_W__boiler=999.0),
        dict(variant="therm2", topology="steam_jet_single", cop_basis="thermal",
             T_evap_C=5.0, T_cond_C=45.0, status="ok", feasible=True,
             electric_power_W=200.0, thermal_input_power_W=1000.0,
             primary_energy_W__boiler=999.0),
        dict(variant="lonely", topology="steam_jet_single", cop_basis="thermal",
             T_evap_C=15.0, T_cond_C=35.0, status="ok", feasible=True,
             electric_power_W=10.0, thermal_input_power_W=500.0,
             primary_energy_W__boiler=999.0),
    ])
    out = compute_breakeven(df, {"boiler": SCENARIOS["boiler"]})
    therm = out[out["variant"] == "therm"].iloc[0]
    assert therm["pe_heat_breakeven__boiler"] == pytest.approx((250.0 - 40.0 * 2.5) / 1000.0)
    assert bool(therm["wins_with_free_heat__boiler"]) is True
    therm2 = out[out["variant"] == "therm2"].iloc[0]
    assert therm2["pe_heat_breakeven__boiler"] == pytest.approx((250.0 - 200.0 * 2.5) / 1000.0)
    assert therm2["pe_heat_breakeven__boiler"] < 0  # never wins, even with free heat
    assert bool(therm2["wins_with_free_heat__boiler"]) is False
    lonely = out[out["variant"] == "lonely"].iloc[0]
    assert pd.isna(lonely["pe_heat_breakeven__boiler"])
    assert "no feasible electric reference" in lonely["breakeven_reason__boiler"]


def test_to_map_structure() -> None:
    df = _synthetic_frame()
    best = select_best(df, "exergy_efficiency", "boiler")
    result_map = to_map(best)
    assert result_map["T_evap_C"] == [5.0, 15.0]
    assert result_map["T_cond_C"] == [35.0, 45.0]
    assert result_map["winner"][0][1] == "gamma"  # unconstrained: 0.9 hybrid wins
    assert result_map["value"][0][0] is None  # no (5,35) point in synthetic frame
    assert result_map["free_cooling_possible"][0][1] is False


def test_parsimony_minimization_direction() -> None:
    # Minimize n_wheels_continuous__: best is 4.0 (complex, 3 stages);
    # 5.4 is exactly +35% (tolerance edge, inclusive) -> parsimony picks
    # the 1-stage variant. 5.41 would be outside the tolerance.
    base = dict(topology="simple_stage", cop_basis="electric", T_evap_C=5.0,
                T_cond_C=45.0, status="ok", has_compressor=True,
                has_heat_input=False, n_ejectors=0, thermal_input_power_W=0.0,
                exergy_efficiency__boiler=0.5, free_cooling_possible=False)
    df = pd.DataFrame([
        {**base, "variant": "complex", "n_compression_stages": 3,
         "n_wheels_continuous__boiler": 4.0},
        {**base, "variant": "simple", "n_compression_stages": 1,
         "n_wheels_continuous__boiler": 5.4},
    ])
    best = select_best(df, "n_wheels_continuous", "boiler", parsimony_tol=0.35)
    row = best.iloc[0]
    assert row["winner"] == "complex"  # unconstrained minimum
    assert row["parsimonious_winner"] == "simple"  # within tol, fewer stages
    assert bool(row["parsimony_applied"]) is True
    assert row["n_compression_stages"] == 1.0

    df_edge = df.copy()
    df_edge.loc[df_edge["variant"] == "simple", "n_wheels_continuous__boiler"] = 5.41
    best_edge = select_best(df_edge, "n_wheels_continuous", "boiler", parsimony_tol=0.35)
    assert best_edge.iloc[0]["parsimonious_winner"] == "complex"  # outside tol


def test_parsimony_complexity_order_override() -> None:
    base = dict(topology="x", cop_basis="electric", T_evap_C=5.0, T_cond_C=45.0,
                status="ok", has_compressor=True, free_cooling_possible=False,
                exergy_efficiency__boiler=0.5)
    df = pd.DataFrame([
        {**base, "variant": "with_ejector", "has_heat_input": True,
         "n_ejectors": 1, "n_compression_stages": 1, "exergy_efficiency__boiler": 0.50},
        {**base, "variant": "plain", "has_heat_input": False,
         "n_ejectors": 0, "n_compression_stages": 3, "exergy_efficiency__boiler": 0.49},
    ])
    # Default order starts with has_heat_input -> plain (no heat) wins.
    default_pick = select_best(df, "exergy_efficiency", "boiler", parsimony_tol=0.05)
    assert default_pick.iloc[0]["parsimonious_winner"] == "plain"
    # Reordered to stages first -> with_ejector (1 stage) wins.
    override = select_best(
        df, "exergy_efficiency", "boiler", parsimony_tol=0.05,
        complexity_order=("n_compression_stages", "n_ejectors", "has_heat_input"),
    )
    assert override.iloc[0]["parsimonious_winner"] == "with_ejector"


def test_sensitivity_smallest_feasible_limits() -> None:
    from r718_cycles.sweeps import smallest_feasible_limits

    df = pd.DataFrame([
        dict(variant="e1", cop_basis="electric", T_evap_C=5.0, T_cond_C=45.0,
             status="ok", n_wheels_continuous=3.5, discharge_temperature_K=450.0),
        dict(variant="e2", cop_basis="electric", T_evap_C=5.0, T_cond_C=45.0,
             status="ok", n_wheels_continuous=7.0, discharge_temperature_K=400.0),
        dict(variant="t1", cop_basis="thermal", T_evap_C=5.0, T_cond_C=45.0,
             status="ok", n_wheels_continuous=1.0, discharge_temperature_K=300.0),
        dict(variant="t2", cop_basis="thermal", T_evap_C=15.0, T_cond_C=35.0,
             status="ok", n_wheels_continuous=1.0, discharge_temperature_K=300.0),
    ])
    result = smallest_feasible_limits(
        df, wheel_limits=[3.0, 4.0, 5.0, 6.0, 8.0],
        discharge_limits_K=[423.15, 473.15, 523.15],
    )
    point = result[(result["T_evap_C"] == 5.0)].iloc[0]
    assert point["smallest_max_n_wheels_continuous"] == 4.0  # e1 (3.5); thermal ignored
    assert point["smallest_max_discharge_temperature_K"] == 423.15  # e2 (400 K)
    lonely = result[(result["T_evap_C"] == 15.0)].iloc[0]
    assert pd.isna(lonely["smallest_max_n_wheels_continuous"])
    assert pd.isna(lonely["smallest_max_discharge_temperature_K"])


def test_breakeven_unconstrained_reference() -> None:
    df = pd.DataFrame([
        dict(variant="elec", topology="simple_stage", cop_basis="electric",
             T_evap_C=5.0, T_cond_C=45.0, status="ok", has_compressor=True,
             electric_power_W=100.0, thermal_input_power_W=0.0,
             n_wheels_continuous=10.0, primary_energy_W__boiler=250.0),
        dict(variant="therm", topology="steam_jet_single", cop_basis="thermal",
             T_evap_C=5.0, T_cond_C=45.0, status="ok", has_compressor=False,
             electric_power_W=40.0, thermal_input_power_W=1000.0,
             n_wheels_continuous=math.nan, primary_energy_W__boiler=999.0),
    ])
    constrained = Constraints(max_n_wheels_continuous=6.0)
    out = compute_breakeven(df, {"boiler": SCENARIOS["boiler"]}, constraints=constrained)
    therm = out[out["variant"] == "therm"].iloc[0]
    # Electric reference violates the wheel limit: constrained NaN, flag False,
    # but the unconstrained reference (same electric variant) gives a finite value.
    assert pd.isna(therm["pe_heat_breakeven__boiler"])
    assert therm["pe_heat_breakeven_unconstrained__boiler"] == pytest.approx(
        (250.0 - 40.0 * 2.5) / 1000.0
    )
    assert bool(therm["electric_feasible_under_constraints"]) is False


def test_to_map_provenance_and_units() -> None:
    df = _synthetic_frame()
    best = select_best(df, "exergy_efficiency", "boiler", parsimony_tol=0.1)
    provenance = {"illustrative": True, "eta_is": 0.7, "criterion": "exergy_efficiency"}
    result_map = to_map(best, provenance=provenance, value_unit="dimensionless")
    assert result_map["provenance"] == provenance
    assert result_map["units"]["T_evap_C"] == "degC"
    assert result_map["units"]["value"] == "dimensionless"
    assert result_map["units"]["n_compression_stages"] == "count"
    assert "parsimonious_winner" in result_map
    assert "n_compression_stages" in result_map
    # Default provenance still marks the map illustrative.
    assert to_map(best)["provenance"]["illustrative"] is True


def test_pandas_only_in_sweeps_package() -> None:
    package_dir = Path(__file__).resolve().parents[1] / "r718_cycles"
    for path in package_dir.rglob("*.py"):
        if "sweeps" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        assert "import pandas" not in text and "from pandas" not in text, path
