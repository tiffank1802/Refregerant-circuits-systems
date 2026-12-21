"""Tests du cycle ouvert R718 avec éjecteur côté évaporateur (SERENADE fig. 10)."""

from __future__ import annotations

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.open_base import run_open_base
from r718_cycles.cycles.open_ejector_evap import TOPOLOGY_ID, run_open_ejector_evap
from r718_cycles.types import Conditions

C_TO_K = 273.15

# Point SERENADE p. 20 (eau 15 -> 20 °C, 2 bar en entrée d'éjecteur, cond 40 °C, 9 kW)
# Rendements éjecteur et pompes illustratifs — # TODO: verify source
SERENADE_FIG10_CONDITIONS = Conditions.from_celsius(t_evap_c=15.0, t_cond_c=40.0, q_evap_w=9000.0)
SERENADE_FIG10_PARAMS: dict[str, float] = {
    "eta_is": 0.7,
    "eta_nozzle": 0.85,  # TODO: verify source
    "eta_mix": 0.85,  # TODO: verify source
    "eta_diffuser": 0.85,  # TODO: verify source
    "T_cold_return_K": 20.0 + C_TO_K,
    "T_hot_return_K": 32.0 + C_TO_K,
    "P_cold_loop_Pa": 200_000.0,
    "P_hot_loop_Pa": 101_325.0,
    "eta_pump_cold": 0.7,  # TODO: verify source
    "eta_pump_hot": 0.7,  # TODO: verify source
}


def test_open_ejector_evap_registered() -> None:
    assert TOPOLOGY_ID in TOPOLOGIES
    assert TOPOLOGIES[TOPOLOGY_ID].run is run_open_ejector_evap


def test_open_ejector_evap_balances_and_lift() -> None:
    res = run_open_ejector_evap(SERENADE_FIG10_CONDITIONS, SERENADE_FIG10_PARAMS)
    assert res.status == "ok", res.reason
    assert res.cop_basis == "electric"
    assert len(res.state_points) == 16
    assert [sp.id for sp in res.state_points] == list(range(1, 17))

    w_comp = res.diagnostics["compressor_power_W"]
    w_p_cold = res.diagnostics["cold_pump_power_W"]
    w_p_hot = res.diagnostics["hot_pump_power_W"]
    w_pumps = res.diagnostics["pump_power_W"]
    assert w_pumps == pytest.approx(w_p_cold + w_p_hot, rel=1e-12)
    assert res.electric_power_W == pytest.approx(w_comp + w_pumps, rel=1e-12)

    # Fermeture bilan énergétique global à 1e-6 (règle 8)
    expected_q_cond = SERENADE_FIG10_CONDITIONS.Q_evap_W + res.electric_power_W
    assert res.condenser_duty_W == pytest.approx(expected_q_cond, rel=1e-6)

    # Pré-compression réelle par l'éjecteur : P_d > P_evap et réduction de W_comp vs open_base
    assert res.diagnostics["pressure_lift_Pa"] > 0.0
    assert res.diagnostics["cop_cycle"] == pytest.approx(9000.0 / w_comp, rel=1e-12)
    assert res.diagnostics["cop_machine"] == pytest.approx(res.cop, rel=1e-12)
    assert res.diagnostics["cop_machine"] < res.diagnostics["cop_cycle"]

    base = run_open_base(
        SERENADE_FIG10_CONDITIONS,
        {k: v for k, v in SERENADE_FIG10_PARAMS.items() if not k.startswith(("eta_nozzle", "eta_mix", "eta_diffuser"))},
    )
    assert base.status == "ok"
    assert w_comp < base.diagnostics["compressor_power_W"]


def test_open_ejector_evap_validation_errors() -> None:
    missing = {k: v for k, v in SERENADE_FIG10_PARAMS.items() if k != "eta_nozzle"}
    assert run_open_ejector_evap(SERENADE_FIG10_CONDITIONS, missing).status == "infeasible"

    bad_temp = {**SERENADE_FIG10_PARAMS, "T_cold_return_K": 14.0 + C_TO_K}
    assert run_open_ejector_evap(SERENADE_FIG10_CONDITIONS, bad_temp).status == "infeasible"

    sub_triple = Conditions(T_evap_K=270.0, T_cond_K=313.15, Q_evap_W=9000.0)
    assert run_open_ejector_evap(sub_triple, SERENADE_FIG10_PARAMS).status == "out_of_domain"
