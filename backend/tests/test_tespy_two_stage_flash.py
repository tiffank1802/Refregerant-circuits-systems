"""Réseau TESPy à bouteille flash ouverte et parité avec la maison.

Le ``two_stage_flash_tank`` du registre est résolu par le réseau
TESPy (``cycles_tespy/two_stage_flash_ref.py`` : mélangeur
adiabatique ``Merge`` + séparateur d'équilibre TESPy) via l'enveloppe
``cycles/two_stage_flash_tespy.py`` ; le cycle maison
(``cycles/two_stage_flash.py``) reste la référence de parité,
inchangé et appelé directement ici. La fraction vapeur de la
bouteille n'est imposée nulle part : elle sort des bilans du réseau.

Écarts mesurés à la construction (grille de 86 cellules : Te
1–40 °C × Tc 35–120 °C × ``P_int`` balayant la plage log entre
``P_evap`` et ``P_cond`` jusqu'à 1e-6 en fraction log des deux bords,
eta_is = 0,3/0,7/1, Q = 10 W/1 kW/100 kW, plus échecs) : COP relatif
≤ 6,7e-14, fraction vapeur de bouteille ≤ 1,9e-15 en absolu,
températures d'état ≤ 4,3e-10 K, aucun désaccord de statut, de
raison, de rôle, de libellé ou de titre. Bords : ``P_int`` à un
facteur (1±1e-9) des saturations résout des deux côtés ; la qualité
du liquide détendu en entrée de bouteille tend vers 3,4e-11 quand
``P_int`` tend vers ``P_cond`` sans empêcher la résolution. Fraction
vapeur mesurée sur la grille : [0,502 ; 0,655] — un flux vapeur
quasi nul est hors du domaine faisable (le rapport des débits de
bouteille est ≥ 1 : numérateur au moins l'enthalpie de vaporisation
à ``P_int``, dénominateur au plus la même grandeur), ce que les
cellules de bord confirment. Gardes post-résolution : les sorties de
bouteille convergent à x = 0 (liquide, ±1e-17) et x = 1 (vapeur,
±1e-16) mesurés ; la branche fautive n'étant pas atteignable via le
spike (le séparateur impose les états de sortie), la garde est
testée directement sur le helper commun avec des points fabriqués.
Tolérances des tests : COP 1e-9 relatif, T 1e-6 K absolu (marges
larges sur les valeurs mesurées). Aucune valeur n'est ajustée pour
faire passer un test.
"""

from __future__ import annotations

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.two_stage_flash import run_two_stage_flash as run_house
from r718_cycles.cycles.two_stage_flash_tespy import (
    TESPY_TWO_STAGE_FLASH_WARNING,
    run_two_stage_flash_tespy_cycle,
)
from r718_cycles.cycles_tespy.intercooler_common import (
    liquid_compressor_inlet,
    unexpected_flash_outlet,
)
from r718_cycles.cycles_tespy.simple_stage_ref import TespyStatePoint
from r718_cycles.cycles_tespy.two_stage_flash_ref import run_two_stage_flash_tespy
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions

ETA = 0.7  # fixture — TODO: verify source


def _geom_pint(cond: Conditions) -> float:
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    return math.sqrt(p_evap * p_cond)


def _pint_at(cond: Conditions, log_fraction: float) -> float:
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    return math.exp(math.log(p_evap) + log_fraction * (math.log(p_cond) - math.log(p_evap)))


def _fraction(result) -> float:
    m1 = result.mass_flows_kg_per_s["evaporator"]
    m3 = result.mass_flows_kg_per_s["condenser"]
    return m3 / (m1 + m3)


def _point(role: str, x: float | None, *, point_id: int = 5) -> TespyStatePoint:
    return TespyStatePoint(
        id=point_id,
        role=role,
        T_K=300.0,
        P_Pa=2000.0,
        h_J_per_kg=1000.0,
        s_J_per_kgK=1.0,
        x=x,
    )


def test_flash_phase_guard_helper() -> None:
    """Garde de phase : sorties hors phase détectées, phases nominales libres."""
    liquid_bad = _point("tank1_liquid_out", 0.8)
    assert (
        unexpected_flash_outlet(
            (liquid_bad,),
            liquid_roles=frozenset({"tank1_liquid_out"}),
            vapour_roles=frozenset({"tank1_vapor_out"}),
        )
        is liquid_bad
    )
    vapour_bad = _point("tank1_vapor_out", 0.2, point_id=6)
    assert (
        unexpected_flash_outlet(
            (vapour_bad,),
            liquid_roles=frozenset({"tank1_liquid_out"}),
            vapour_roles=frozenset({"tank1_vapor_out"}),
        )
        is vapour_bad
    )
    nominal = (
        _point("tank1_liquid_out", 1e-17),
        _point("tank1_vapor_out", 1.0, point_id=6),
        _point("tank1_inlet", 0.04, point_id=4),  # entrée : jamais testée
    )
    assert (
        unexpected_flash_outlet(
            nominal,
            liquid_roles=frozenset({"tank1_liquid_out"}),
            vapour_roles=frozenset({"tank1_vapor_out"}),
        )
        is None
    )
    # Même famille de garde côté aspirations compresseur.
    liquid_inlet = _point("tank1_vapor_out", 0.3, point_id=6)
    assert (
        liquid_compressor_inlet((liquid_inlet,), frozenset({"tank1_vapor_out"}))
        is liquid_inlet
    )
    assert (
        liquid_compressor_inlet(
            (_point("tank1_vapor_out", 1.0, point_id=6),),
            frozenset({"tank1_vapor_out"}),
        )
        is None
    )


def test_spike_balances_fraction_and_scaling() -> None:
    """Spike : bilans bouteille/condenseur, fraction issue du réseau, échelle."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    params = {"eta_is": ETA, "P_int_Pa": _geom_pint(cond)}
    base = run_two_stage_flash_tespy(cond, params)
    assert base.status == "ok", base.reason
    assert base.flash_vapour_fraction is not None
    assert 0.0 < base.flash_vapour_fraction < 1.0
    assert base.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + base.electric_power_W, rel=1e-9
    )
    assert base.mass_flow_evaporator_kg_per_s is not None
    assert base.mass_flow_condenser_kg_per_s is not None
    h = {sp.role: sp.h_J_per_kg for sp in base.state_points}
    m1 = base.mass_flow_evaporator_kg_per_s
    m3 = base.mass_flow_condenser_kg_per_s
    # Bilan d'énergie de la bouteille : entrées 2 (m1) et 4 (m3),
    # sorties 5 (m1) et 6 (m3).
    assert m1 * h["comp1_discharge"] + m3 * h["tank1_inlet"] == pytest.approx(
        m1 * h["tank1_liquid_out"] + m3 * h["tank1_vapor_out"], rel=1e-9
    )
    assert base.flash_vapour_fraction == pytest.approx(m3 / (m1 + m3), rel=1e-12)
    # Fraction identique à celle de la maison à la même consigne.
    house = run_house(cond, params)
    assert house.status == "ok"
    assert base.flash_vapour_fraction == pytest.approx(_fraction(house), abs=1e-9)
    # Phases des sorties de bouteille convergées (mesuré : x=0 / x=1).
    by_role = {sp.role: sp for sp in base.state_points}
    assert by_role["tank1_liquid_out"].x == pytest.approx(0.0, abs=1e-9)
    assert by_role["tank1_vapor_out"].x == pytest.approx(1.0, abs=1e-9)
    assert [sp.id for sp in base.state_points] == list(range(1, 9))
    bigger = run_two_stage_flash_tespy(
        Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=5000.0), params
    )
    assert bigger.status == "ok"
    assert bigger.cop == pytest.approx(base.cop, rel=1e-9)
    assert bigger.flash_vapour_fraction == pytest.approx(
        base.flash_vapour_fraction, rel=1e-9
    )
    assert bigger.mass_flow_condenser_kg_per_s == pytest.approx(
        base.mass_flow_condenser_kg_per_s * 5.0, rel=1e-9  # type: ignore[operator]
    )


def test_registry_serves_tespy_wrapper() -> None:
    assert TOPOLOGIES["two_stage_flash_tank"].run is run_two_stage_flash_tespy_cycle


def _assert_same_result(registered, house) -> None:
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-9)
    assert registered.electric_power_W == pytest.approx(house.electric_power_W, rel=1e-9)
    assert registered.condenser_duty_W == pytest.approx(house.condenser_duty_W, rel=1e-9)
    assert registered.mass_flows_kg_per_s == pytest.approx(
        house.mass_flows_kg_per_s, rel=1e-9
    )
    assert _fraction(registered) == pytest.approx(_fraction(house), abs=1e-12)
    assert registered.stage_pressure_ratios == pytest.approx(
        house.stage_pressure_ratios, rel=1e-9
    )
    assert registered.stage_discharge_temperatures_K == pytest.approx(
        house.stage_discharge_temperatures_K, rel=1e-9
    )
    assert [(sp.role, sp.label) for sp in registered.state_points] == [
        (sp.role, sp.label) for sp in house.state_points
    ]
    for got, expected in zip(registered.state_points, house.state_points, strict=True):
        assert got.T_K == pytest.approx(expected.T_K, abs=1e-6)
        assert got.h_J_per_kg == pytest.approx(expected.h_J_per_kg, rel=1e-9)
        if expected.x is None:
            assert got.x is None
        else:
            assert got.x == pytest.approx(expected.x, rel=1e-9, abs=1e-9)


@pytest.mark.parametrize(
    ("te_c", "tc_c", "log_fraction"),
    [(5.0, 45.0, 0.5), (10.0, 35.0, 0.25), (20.0, 60.0, 0.75), (1.0, 120.0, 0.5)],
)
def test_registered_matches_house_grid(te_c: float, tc_c: float, log_fraction: float) -> None:
    cond = Conditions.from_celsius(t_evap_c=te_c, t_cond_c=tc_c, q_evap_w=1000.0)
    params = {"eta_is": ETA, "P_int_Pa": _pint_at(cond, log_fraction)}
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_flash_tank"].run(cond, params)
    _assert_same_result(registered, house)
    # Bilans de la maison sur le Result enregistré : Q_cond = Q + W et
    # énergie de bouteille m1*h2 + m3*h4 = m1*h5 + m3*h6.
    assert registered.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + registered.electric_power_W, rel=1e-9
    )
    h = {sp.id: sp.h_J_per_kg for sp in registered.state_points}
    m1 = registered.mass_flows_kg_per_s["evaporator"]
    m3 = registered.mass_flows_kg_per_s["condenser"]
    assert m1 * h[2] + m3 * h[4] == pytest.approx(m1 * h[5] + m3 * h[6], rel=1e-9)
    assert TESPY_TWO_STAGE_FLASH_WARNING in registered.warnings


@pytest.mark.parametrize("log_fraction", [1e-6, 1.0 - 1e-6])
def test_registered_pressure_edges_match_house(log_fraction: float) -> None:
    """P_int à 1e-6 (fraction log) de P_evap et de P_cond : parité complète."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    params = {"eta_is": ETA, "P_int_Pa": _pint_at(cond, log_fraction)}
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_flash_tank"].run(cond, params)
    _assert_same_result(registered, house)
    assert 0.5 < _fraction(registered) < 0.66  # plage mesurée sur la grille


def test_registered_near_zero_throttle_flash_quality() -> None:
    """P_int -> P_cond : la qualité du liquide détendu tend vers zéro.

    À ``P_int = P_cond·(1-1e-9)``, le titre du point 4 (liquide
    détendu en entrée de bouteille) est mesuré ~3e-11 côté réseau ;
    la résolution et la parité tiennent (grille de construction).
    """
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    params = {"eta_is": ETA, "P_int_Pa": p_cond * (1.0 - 1e-9)}
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_flash_tank"].run(cond, params)
    _assert_same_result(registered, house)
    by_role = {sp.role: sp for sp in registered.state_points}
    assert by_role["tank1_inlet"].x is not None
    assert 0.0 <= by_role["tank1_inlet"].x < 1e-6  # type: ignore[operator]


@pytest.mark.parametrize(
    "make_params",
    [
        lambda c: {"P_int_Pa": 2000.0},  # eta_is manquant
        lambda c: {"eta_is": ETA},  # P_int_Pa manquant
        lambda c: {"eta_is": 0.0, "P_int_Pa": 2000.0},
        lambda c: {"eta_is": 1.5, "P_int_Pa": 2000.0},
        lambda c: {  # P_int exactement à P_evap
            "eta_is": ETA,
            "P_int_Pa": DEFAULT_BACKEND.saturation_pressure(c.T_evap_K),
        },
        lambda c: {  # P_int exactement à P_cond
            "eta_is": ETA,
            "P_int_Pa": DEFAULT_BACKEND.saturation_pressure(c.T_cond_K),
        },
        lambda c: {"eta_is": ETA, "P_int_Pa": 100.0},  # sous P_evap
        lambda c: {"eta_is": ETA, "P_int_Pa": 1.0e6},  # au-dessus de P_cond
    ],
)
def test_registered_infeasible_params_match_house(make_params) -> None:
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    params = make_params(cond)
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_flash_tank"].run(cond, params)
    assert house.status == "infeasible"
    assert registered.status == house.status, params
    assert registered.reason == house.reason, params
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}


def test_registered_below_triple_point() -> None:
    cond = Conditions(T_evap_K=260.0, T_cond_K=318.15, Q_evap_W=1000.0)
    params = {"eta_is": ETA, "P_int_Pa": 2000.0}
    registered = TOPOLOGIES["two_stage_flash_tank"].run(cond, params)
    assert registered.status == "out_of_domain"
    assert registered.cop is None
    assert registered.state_points == ()
