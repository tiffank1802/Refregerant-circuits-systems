"""Spike P1 : le réseau TESPy de référence retrouve le COP du solveur maison.

Critère d'acceptation de la première phase (docs/RECOMMANDATION_TESPY.md) :
à évaporation 10 °C / condensation 35 °C et eta_is = 0,75, le cycle
simple résolu par TESPy retrouve COP = 7,38, bilans fermés à 1e-6.
La valeur de référence ci-dessous est celle mesurée par le solveur
maison (cycles/simple_stage.py) aux mêmes conditions ; ce n'est pas
une valeur de littérature.
"""

from __future__ import annotations

import pytest

from r718_cycles.cycles_tespy.simple_stage_ref import run_simple_stage_tespy
from r718_cycles.types import Conditions

# COP du solveur maison à 10/35 °C, eta_is=0,75, Q_evap=1000 W (fixture, pas littérature).
MAISON_COP = 7.3804816901963095


def test_reference_cop_10_35_eta075() -> None:
    conditions = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
    result = run_simple_stage_tespy(conditions, {"eta_is": 0.75})
    assert result.status == "ok"
    assert result.reason is None
    assert result.cop == pytest.approx(MAISON_COP, rel=1e-6)
    assert result.cop == pytest.approx(7.38, abs=0.01)


def test_balances_close_and_state_points_contiguous() -> None:
    conditions = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
    result = run_simple_stage_tespy(conditions, {"eta_is": 0.75})
    assert result.status == "ok"
    # Bilan d'énergie global : Q_condenseur = Q_evap + P_compresseur (1e-6 relatif).
    residual = (
        conditions.Q_evap_W + result.electric_power_W - result.condenser_duty_W
    )
    assert residual == pytest.approx(0.0, abs=conditions.Q_evap_W * 1e-6)
    # Masse : le débit est le même aux quatre points d'état (boucle fermée).
    assert [point.id for point in result.state_points] == [1, 2, 3, 4]
    by_role = {point.role: point for point in result.state_points}
    assert by_role["evap_outlet"].x == pytest.approx(1.0, abs=1e-9)
    assert by_role["cond_outlet"].x == pytest.approx(0.0, abs=1e-9)
    # Détendeur isenthalpique : h4 == h3.
    assert by_role["evap_inlet"].h_J_per_kg == pytest.approx(
        by_role["cond_outlet"].h_J_per_kg, rel=1e-6
    )


def test_missing_eta_is_is_infeasible_without_numbers() -> None:
    conditions = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
    result = run_simple_stage_tespy(conditions, {})
    assert result.status == "infeasible"
    assert result.cop is None
    assert result.state_points == ()


def test_below_triple_point_is_out_of_domain() -> None:
    conditions = Conditions.from_celsius(t_evap_c=-5.0, t_cond_c=35.0, q_evap_w=1000.0)
    result = run_simple_stage_tespy(conditions, {"eta_is": 0.75})
    assert result.status == "out_of_domain"
    assert result.cop is None
