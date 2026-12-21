"""Tests du cycle ouvert R718 éjecteur évaporateur + bi-étagé intercooler (SERENADE fig. 12)."""

from __future__ import annotations

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.open_ejector_evap import run_open_ejector_evap
from r718_cycles.cycles.open_ejector_evap_two_stage import (
    TOPOLOGY_ID,
    run_open_ejector_evap_two_stage,
)
from r718_cycles.types import Conditions

C_TO_K = 273.15

# Point SERENADE (15/40 °C, 9 kW, 2 bar boucle froide, P_int = 3.8 kPa, T_int_out = 35 °C)
# Rendements éjecteur et pompes illustratifs — # TODO: verify source
SERENADE_FIG12_CONDITIONS = Conditions.from_celsius(t_evap_c=15.0, t_cond_c=40.0, q_evap_w=9000.0)
SERENADE_FIG12_PARAMS: dict[str, float] = {
    "eta_is": 0.7,
    "eta_nozzle": 0.85,  # TODO: verify source
    "eta_mix": 0.85,  # TODO: verify source
    "eta_diffuser": 0.85,  # TODO: verify source
    "P_int_Pa": 3800.0,
    "T_int_out_K": 35.0 + C_TO_K,
    "T_sink_K": 32.0 + C_TO_K,
    "T_cold_return_K": 20.0 + C_TO_K,
    "T_hot_return_K": 32.0 + C_TO_K,
    "P_cold_loop_Pa": 200_000.0,
    "P_hot_loop_Pa": 101_325.0,
    "eta_pump_cold": 0.7,  # TODO: verify source
    "eta_pump_hot": 0.7,  # TODO: verify source
}


def test_open_ejector_evap_two_stage_registered() -> None:
    assert TOPOLOGY_ID in TOPOLOGIES
    assert TOPOLOGIES[TOPOLOGY_ID].run is run_open_ejector_evap_two_stage


def test_open_ejector_evap_two_stage_balances_and_gain() -> None:
    res = run_open_ejector_evap_two_stage(SERENADE_FIG12_CONDITIONS, SERENADE_FIG12_PARAMS)
    assert res.status == "ok", res.reason
    assert res.cop_basis == "electric"
    assert len(res.state_points) == 18
    assert [sp.id for sp in res.state_points] == list(range(1, 19))
    assert len(res.stage_pressure_ratios) == 2
    assert len(res.stage_discharge_temperatures_K) == 2
    assert res.intercooler_duty_W is not None and res.intercooler_duty_W > 0.0

    # Fermeture bilan global : Q_cond + Q_int = Q_evap + W_comp + W_pumps (règle 8)
    expected_heat_rejected = SERENADE_FIG12_CONDITIONS.Q_evap_W + res.electric_power_W
    assert (res.condenser_duty_W + res.intercooler_duty_W) == pytest.approx(
        expected_heat_rejected, rel=1e-6
    )

    # Le bi-étagé avec intercooler réduit le travail de compression vs mono-étage (fig. 10)
    one_stage = run_open_ejector_evap(
        SERENADE_FIG12_CONDITIONS,
        {k: v for k, v in SERENADE_FIG12_PARAMS.items() if k not in ("P_int_Pa", "T_int_out_K", "T_sink_K")},
    )
    assert one_stage.status == "ok"
    assert res.diagnostics["compressor_power_W"] < one_stage.diagnostics["compressor_power_W"]
    assert res.cop > one_stage.cop
    assert res.discharge_temperature_K < one_stage.discharge_temperature_K


def test_open_ejector_evap_two_stage_validation_and_sink_warning() -> None:
    bad_p = {**SERENADE_FIG12_PARAMS, "P_int_Pa": 100.0}
    assert run_open_ejector_evap_two_stage(SERENADE_FIG12_CONDITIONS, bad_p).status == "infeasible"

    cold_ic = {**SERENADE_FIG12_PARAMS, "T_int_out_K": 30.0 + C_TO_K, "T_sink_K": 35.0 + C_TO_K}
    res_warn = run_open_ejector_evap_two_stage(SERENADE_FIG12_CONDITIONS, cold_ic)
    assert res_warn.status == "ok"
    assert any("T_sink_K" in w for w in res_warn.warnings)
