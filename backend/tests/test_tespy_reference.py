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

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.simple_stage import run_simple_stage as run_simple_stage_house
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


def test_flows_and_powers_scale_linearly_with_capacity() -> None:
    """Débits et puissances : mise à l'échelle linéaire de la capacité.

    Le réseau est résolu au débit de référence ; l'absence de composant
    dépendant de la taille (aucune géométrie dimensionnée) impose que
    les grandeurs extensives soient proportionnelles à Q_evap_W et que
    le COP, intensif, reste invariant.
    """
    base = run_simple_stage_tespy(
        Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0),
        {"eta_is": 0.75},
    )
    bigger = run_simple_stage_tespy(
        Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=5000.0),
        {"eta_is": 0.75},
    )
    assert base.status == "ok"
    assert bigger.status == "ok"
    # Facteur d'échelle exact (5) sur les grandeurs extensives.
    assert bigger.mass_flow_kg_per_s / base.mass_flow_kg_per_s == pytest.approx(
        5.0, rel=1e-9
    )
    assert bigger.electric_power_W / base.electric_power_W == pytest.approx(5.0, rel=1e-9)
    assert bigger.condenser_duty_W / base.condenser_duty_W == pytest.approx(5.0, rel=1e-9)
    # COP intensif : invariant à la capacité.
    assert bigger.cop == pytest.approx(base.cop, rel=1e-9)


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


def test_registered_simple_stage_matches_house_solver() -> None:
    """Parité registre (TESPy) vs solveur maison sur une petite grille.

    Le ``simple_stage`` enregistré est résolu par le réseau TESPy ; le
    solveur maison reste la référence. COP, puissances, débits et états
    doivent concorder (tolérance 1e-6), avec les mêmes rôles, libellés et
    sémantique du titre (None au refoulement surchauffé, 1/0 aux sorties
    saturées).
    """
    spec = TOPOLOGIES["simple_stage"]
    cases = [
        (5.0, 45.0, 1000.0, 0.7),
        (10.0, 35.0, 1000.0, 0.75),
        (2.0, 30.0, 300.0, 0.6),
        (20.0, 60.0, 5000.0, 0.85),
        (25.0, 80.0, 2000.0, 0.75),
    ]
    for t_evap_c, t_cond_c, q_w, eta_is in cases:
        conditions = Conditions.from_celsius(
            t_evap_c=t_evap_c, t_cond_c=t_cond_c, q_evap_w=q_w
        )
        params = {"eta_is": eta_is}
        house = run_simple_stage_house(conditions, params)
        registered = spec.run(conditions, params)
        assert house.status == registered.status == "ok"
        assert registered.cop == pytest.approx(house.cop, rel=1e-6)
        assert registered.electric_power_W == pytest.approx(
            house.electric_power_W, rel=1e-6
        )
        assert registered.condenser_duty_W == pytest.approx(
            house.condenser_duty_W, rel=1e-6
        )
        assert registered.mass_flow_kg_per_s == pytest.approx(
            house.mass_flow_kg_per_s, rel=1e-6
        )
        assert registered.suction_volume_flow_m3_per_s == pytest.approx(
            house.suction_volume_flow_m3_per_s, rel=1e-6
        )
        assert registered.pressure_ratio == pytest.approx(
            house.pressure_ratio, rel=1e-6
        )
        assert [sp.role for sp in registered.state_points] == [
            sp.role for sp in house.state_points
        ]
        for got, expected in zip(
            registered.state_points, house.state_points, strict=True
        ):
            assert got.label == expected.label
            assert got.T_K == pytest.approx(expected.T_K, rel=1e-6, abs=1e-4)
            assert got.h_J_per_kg == pytest.approx(expected.h_J_per_kg, rel=1e-6)
            if expected.x is None:
                assert got.x is None
            else:
                assert got.x == pytest.approx(expected.x, rel=1e-6, abs=1e-9)


def test_registered_simple_stage_failures_match_house() -> None:
    """Statuts d'échec identiques entre registre TESPy et solveur maison."""
    spec = TOPOLOGIES["simple_stage"]
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    for params in ({}, {"eta_is": 0.0}, {"eta_is": 1.5}):
        house = run_simple_stage_house(conditions, params)
        registered = spec.run(conditions, params)
        assert registered.status == house.status == "infeasible"
        assert registered.cop is None
        assert registered.state_points == ()
    below = Conditions.from_celsius(t_evap_c=-5.0, t_cond_c=45.0, q_evap_w=1000.0)
    registered = spec.run(below, {"eta_is": 0.7})
    assert registered.status == "out_of_domain"
    assert registered.cop is None
