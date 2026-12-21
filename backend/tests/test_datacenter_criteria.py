"""Tests des critères Datacenter (PUE, WUE, taille échangeurs/enceintes)."""

from __future__ import annotations

import pytest

from r718_cycles.criteria.datacenter import DatacenterParams, evaluate_datacenter_criteria
from r718_cycles.cycles.open_base import run_open_base
from r718_cycles.cycles.simple_stage import run_simple_stage
from r718_cycles.types import Conditions

C_TO_K = 273.15


def test_datacenter_pue_wue_and_sizing() -> None:
    cond = Conditions.from_celsius(15.0, 40.0, 9000.0)
    res_open = run_open_base(
        cond,
        {
            "eta_is": 0.7,
            "T_cold_return_K": 20.0 + C_TO_K,
            "T_hot_return_K": 32.0 + C_TO_K,
            "P_cold_loop_Pa": 200_000.0,
            "P_hot_loop_Pa": 101_325.0,
            "eta_pump_cold": 0.7,
            "eta_pump_hot": 0.7,
        },
    )
    res_closed = run_simple_stage(cond, {"eta_is": 0.7})

    params_wet = DatacenterParams(
        pinch_evap_K=3.0,
        pinch_cond_K=3.0,
        u_evap_W_per_m2K=2500.0,
        u_cond_W_per_m2K=2500.0,
        vapor_velocity_max_m_per_s=2.0,
        rejection_mode="wet",
        concentration_ratio=4.0,
    )
    dc_open = evaluate_datacenter_criteria(res_open, cond, params_wet)
    dc_closed = evaluate_datacenter_criteria(res_closed, cond, params_wet)

    assert dc_open.pue == pytest.approx(1.0 + 1.0 / res_open.cop, rel=1e-9)
    assert dc_closed.pue == pytest.approx(1.0 + 1.0 / res_closed.cop, rel=1e-9)
    assert dc_open.wue_L_per_kWh is not None and dc_open.wue_L_per_kWh > 0.0
    assert dc_open.evaporator_size_value is not None and dc_open.evaporator_size_value > 0.0
    assert dc_closed.evaporator_size_value is not None and dc_closed.evaporator_size_value > 0.0

    params_dry = DatacenterParams(
        pinch_evap_K=3.0,
        pinch_cond_K=3.0,
        u_evap_W_per_m2K=2500.0,
        u_cond_W_per_m2K=2500.0,
        vapor_velocity_max_m_per_s=2.0,
        rejection_mode="dry",
        concentration_ratio=4.0,
    )
    dc_dry = evaluate_datacenter_criteria(res_open, cond, params_dry)
    assert dc_dry.water_consumption_kg_per_s == 0.0
    assert dc_dry.wue_L_per_kWh == 0.0
