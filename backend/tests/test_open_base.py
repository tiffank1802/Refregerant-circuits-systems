"""Tests du cycle ouvert à contact direct open_base (SERENADE, figure 7)."""

from __future__ import annotations

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.open_base import run_open_base
from r718_cycles.types import Conditions

# Cibles SERENADE (OCR, figure 7) : Q_in = 9 kW, 15/20 °C, 40/32 °C, eta_is = 0.7.
# Les pressions de boucle et rendements pompes sont des fixtures illustratives
# (# TODO: verify source) qui reconstruisent ~0,25 kW de puissance de pompage.
SERENADE_CONDITIONS = Conditions.from_celsius(15.0, 40.0, 9000.0)
SERENADE_PARAMS = {  # TODO: verify source
    "eta_is": 0.7,
    "T_cold_return_K": 273.15 + 20.0,
    "T_hot_return_K": 273.15 + 32.0,
    "P_cold_loop_Pa": 101325.0,
    "P_hot_loop_Pa": 101325.0,
    "eta_pump_cold": 0.30,
    "eta_pump_hot": 0.28,
}


def test_open_base_energy_and_mass_balances_close() -> None:
    res = run_open_base(SERENADE_CONDITIONS, SERENADE_PARAMS)
    assert res.status == "ok", res.reason
    assert res.cop_basis == "electric"
    assert len(res.state_points) == 11
    assert [sp.id for sp in res.state_points] == list(range(1, 12))

    # Bilan d'énergie global : Q_cond = Q_evap + W_comp + W_pump_cold + W_pump_hot (1e-6).
    w_comp = res.diagnostics["compressor_power_W"]
    w_pump = res.diagnostics["pump_power_W"]
    assert res.electric_power_W == pytest.approx(w_comp + w_pump, rel=1e-9)
    assert res.condenser_duty_W == pytest.approx(
        SERENADE_CONDITIONS.Q_evap_W + res.electric_power_W, rel=1e-6
    )

    # Détentes isenthalpiques exactes : h6 = h5, h10 = h9, h11 = h7.
    by_role = {sp.role: sp for sp in res.state_points}
    assert by_role["evap_inlet"].h_J_per_kg == pytest.approx(
        by_role["cold_load_outlet"].h_J_per_kg, rel=1e-9
    )
    assert by_role["cond_inlet"].h_J_per_kg == pytest.approx(
        by_role["hot_sink_outlet"].h_J_per_kg, rel=1e-9
    )
    assert by_role["makeup_inlet"].h_J_per_kg == pytest.approx(
        by_role["cond_outlet"].h_J_per_kg, rel=1e-9
    )

    # COP machine < COP cycle < COP Carnot.
    cop_carnot = SERENADE_CONDITIONS.T_evap_K / (
        SERENADE_CONDITIONS.T_cond_K - SERENADE_CONDITIONS.T_evap_K
    )
    cop_cycle = res.diagnostics["cop_cycle"]
    cop_machine = res.diagnostics["cop_machine"]
    assert res.cop == pytest.approx(cop_machine, rel=1e-12)
    assert 0.0 < cop_machine < cop_cycle < cop_carnot


def test_open_base_serenade_targets_reported(capsys: pytest.CaptureFixture[str]) -> None:
    """Compare le calcul aux cibles OCR du rapport SERENADE (rapporté, sans assertion serrée)."""
    res = run_open_base(SERENADE_CONDITIONS, SERENADE_PARAMS)
    assert res.status == "ok", res.reason

    m_v_g_s = (res.mass_flows_kg_per_s["vapor"]) * 1000.0
    m_cold = res.mass_flows_kg_per_s["cold_loop"]
    w_comp_kw = res.diagnostics["compressor_power_W"] / 1000.0
    w_pump_kw = res.diagnostics["pump_power_W"] / 1000.0
    cop_mach = res.diagnostics["cop_machine"]
    cop_cyc = res.diagnostics["cop_cycle"]

    print(
        f"\n[SERENADE fig. 7] m_v={m_v_g_s:.3f} g/s (cible 3.8-3.9) | "
        f"W_comp={w_comp_kw:.3f} kW (cible 1.28-1.30) | "
        f"m_cold={m_cold:.3f} kg/s (cible ~0.43) | "
        f"W_pumps={w_pump_kw:.3f} kW (cible ~0.25) | "
        f"COP_machine={cop_mach:.2f} (cible ~5.8) | COP_cycle={cop_cyc:.2f}"
    )
    captured = capsys.readouterr().out
    assert "[SERENADE fig. 7]" in captured
    assert m_v_g_s > 0.0 and w_comp_kw > 0.0 and cop_mach > 1.0


def test_open_base_infeasible_and_domain_guards() -> None:
    # Retour boucle froide <= T_evap -> infeasible
    bad_cold = {**SERENADE_PARAMS, "T_cold_return_K": 273.15 + 15.0}
    assert run_open_base(SERENADE_CONDITIONS, bad_cold).status == "infeasible"

    # Retour boucle chaude >= T_cond -> infeasible
    bad_hot = {**SERENADE_PARAMS, "T_hot_return_K": 273.15 + 40.0}
    assert run_open_base(SERENADE_CONDITIONS, bad_hot).status == "infeasible"

    # Pression boucle froide <= P_evap -> infeasible
    bad_p = {**SERENADE_PARAMS, "P_cold_loop_Pa": 1000.0}
    assert run_open_base(SERENADE_CONDITIONS, bad_p).status == "infeasible"

    # Sous le point triple -> out_of_domain
    cold_cond = Conditions(T_evap_K=260.0, T_cond_K=313.15, Q_evap_W=9000.0)
    assert run_open_base(cold_cond, SERENADE_PARAMS).status == "out_of_domain"

    # Type faux -> TypeError
    with pytest.raises(TypeError):
        run_open_base(SERENADE_CONDITIONS, {**SERENADE_PARAMS, "eta_is": "0.7"})  # type: ignore[dict-item]


def test_open_base_registry_entry() -> None:
    spec = TOPOLOGIES["open_base"]
    by_name = {p.name for p in spec.parameters}
    assert by_name == {
        "compressor_model",
        "eta_is",
        "T_cold_return_K",
        "T_hot_return_K",
        "P_cold_loop_Pa",
        "P_hot_loop_Pa",
        "eta_pump_cold",
        "eta_pump_hot",
    }
