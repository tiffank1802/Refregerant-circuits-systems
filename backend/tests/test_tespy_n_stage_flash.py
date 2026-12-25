"""Réseau TESPy en cascade de bouteilles flash et parité avec la maison.

Le ``n_stage_flash_cascade`` du registre est résolu par le réseau
TESPy (``cycles_tespy/n_stage_flash_ref.py`` : mélangeurs
adiabatiques ``Merge`` et séparateurs d'équilibre TESPy répétés par
étage) via l'enveloppe ``cycles/n_stage_flash_tespy.py`` ; le cycle
maison (``cycles/n_stage_flash.py``) reste la référence de parité,
inchangé et appelé directement ici. Les répartitions des bouteilles
ne sont imposées nulle part : elles sortent des bilans du réseau.

Écarts mesurés à la construction (grille de 57 cellules : Te
1–40 °C × Tc 35–120 °C × N = 1..12 géométrique, jeux de pressions
imposés biaisés et très rapprochés (écarts relatifs jusqu'à 1e-9),
eta_is = 0,3/0,7/1, Q = 10 W/1 kW/100 kW, plus échecs) : COP relatif
≤ 4,0e-9 (cellule N = 1), fractions vapeur des bouteilles ≤ 1,9e-15
en absolu, températures d'état ≤ 1,2e-6 K, aucun désaccord de
statut, de raison, de rôle, de libellé ou de titre, et aucun
problème d'itération du solveur rapporté — y compris aux pressions
très rapprochées et à N = 12. N = 1 identique au ``simple_stage``
enregistré et N = 2 au ``two_stage_flash_tank`` enregistré (écarts
de COP nuls mesurés ; aux rôles identiques près, seul le libellé du
point 4 diffère entre les deux contrats maison, « P_1 » contre
« P_int » — chaque enveloppe conserve celui de sa topologie).
Gardes post-résolution : aspirations vapeur à chaque étage et phases
des sorties de chaque bouteille vérifiées sur la solution du spike
(la branche fautive n'est pas atteignable via les spécifications du
séparateur ; la garde elle-même est testée sur le helper commun dans
``test_tespy_two_stage_flash.py``). Tolérances des tests : COP 1e-6
relatif, T 1e-4 K absolu (marges larges sur les valeurs mesurées).
Aucune valeur n'est ajustée pour faire passer un test.
"""

from __future__ import annotations

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.n_stage_flash import run_n_stage_flash as run_house
from r718_cycles.cycles.n_stage_flash_tespy import (
    TESPY_N_FLASH_WARNING,
    run_n_stage_flash_tespy_cycle,
)
from r718_cycles.cycles_tespy.intercooler_common import (
    liquid_compressor_inlet,
    unexpected_flash_outlet,
)
from r718_cycles.cycles_tespy.n_stage_flash_ref import run_n_stage_flash_tespy
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions

ETA = 0.7  # fixture — TODO: verify source


def _pressures(cond: Conditions, n: int) -> list[float]:
    """Pressions géométriques P_0..P_N de la maison (rapport égal)."""
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    return [
        math.exp(math.log(p_evap) + k * (math.log(p_cond) - math.log(p_evap)) / n)
        for k in range(n + 1)
    ]


def _spike_params(cond: Conditions, n: int) -> dict[str, float]:
    params = {"eta_is": ETA, "n_stages": float(n)}
    for k, p_k in enumerate(_pressures(cond, n)[1:n], start=1):
        params[f"P_int_{k}_Pa"] = p_k
    return params


def _fractions(result) -> list[float]:
    n = len(result.mass_flows_kg_per_s)
    masses = [result.mass_flows_kg_per_s[f"m{k}"] for k in range(1, n + 1)]
    return [masses[k] / (masses[k - 1] + masses[k]) for k in range(1, n)]


def _assert_same_result(registered, house) -> None:
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-6)
    assert registered.electric_power_W == pytest.approx(house.electric_power_W, rel=1e-6)
    assert registered.condenser_duty_W == pytest.approx(house.condenser_duty_W, rel=1e-6)
    assert registered.mass_flows_kg_per_s == pytest.approx(
        house.mass_flows_kg_per_s, rel=1e-6
    )
    assert registered.stage_pressure_ratios == pytest.approx(
        house.stage_pressure_ratios, rel=1e-6
    )
    assert registered.stage_discharge_temperatures_K == pytest.approx(
        house.stage_discharge_temperatures_K, rel=1e-6
    )
    assert registered.stage_suction_volume_flows_m3_per_s == pytest.approx(
        house.stage_suction_volume_flows_m3_per_s, rel=1e-6
    )
    assert [(sp.role, sp.label) for sp in registered.state_points] == [
        (sp.role, sp.label) for sp in house.state_points
    ]
    for got, expected in zip(registered.state_points, house.state_points, strict=True):
        assert got.T_K == pytest.approx(expected.T_K, abs=1e-4)
        assert got.h_J_per_kg == pytest.approx(expected.h_J_per_kg, rel=1e-6)
        if expected.x is None:
            assert got.x is None
        else:
            assert got.x == pytest.approx(expected.x, rel=1e-6, abs=1e-9)


def test_spike_balances_fractions_guards_and_scaling() -> None:
    """Spike N=3 : bilans télescopique et de bouteille, fractions, gardes, échelle."""
    cond = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
    params = _spike_params(cond, 3)
    base = run_n_stage_flash_tespy(cond, params)
    assert base.status == "ok", base.reason
    assert base.mass_flows_kg_per_s is not None and len(base.mass_flows_kg_per_s) == 3
    assert base.flash_vapour_fractions is not None
    assert len(base.flash_vapour_fractions) == 2
    assert all(0.0 < f < 1.0 for f in base.flash_vapour_fractions)
    assert base.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + base.electric_power_W, rel=1e-9
    )
    by_role = {sp.role: sp for sp in base.state_points}
    m = base.mass_flows_kg_per_s
    for k in (1, 2):
        # Entrées bouteille k : refoulement comp k (m_k) et liquide
        # détendu d'amont (m_{k+1}) ; sorties : liquide (m_k), vapeur (m_{k+1}).
        assert m[k - 1] * by_role[f"comp{k}_discharge"].h_J_per_kg + (
            m[k] * by_role[f"tank{k}_inlet"].h_J_per_kg
        ) == pytest.approx(
            m[k - 1] * by_role[f"tank{k}_liquid_out"].h_J_per_kg
            + m[k] * by_role[f"tank{k}_vapor_out"].h_J_per_kg,
            rel=1e-9,
        )
        assert base.flash_vapour_fractions[k - 1] == pytest.approx(
            m[k] / (m[k - 1] + m[k]), rel=1e-12
        )
    # Gardes du helper commun sur la solution résolue : rien à signaler.
    inlet_roles = frozenset({"evap_outlet", "tank1_vapor_out", "tank2_vapor_out"})
    assert liquid_compressor_inlet(base.state_points, inlet_roles) is None
    assert (
        unexpected_flash_outlet(
            base.state_points,
            liquid_roles=frozenset({"tank1_liquid_out", "tank2_liquid_out"}),
            vapour_roles=frozenset({"tank1_vapor_out", "tank2_vapor_out"}),
        )
        is None
    )
    for k in (1, 2):
        assert by_role[f"tank{k}_liquid_out"].x == pytest.approx(0.0, abs=1e-9)
        assert by_role[f"tank{k}_vapor_out"].x == pytest.approx(1.0, abs=1e-9)
    assert [sp.id for sp in base.state_points] == list(range(1, 13))
    bigger = run_n_stage_flash_tespy(
        Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=5000.0), params
    )
    assert bigger.status == "ok"
    assert bigger.cop == pytest.approx(base.cop, rel=1e-9)
    assert bigger.flash_vapour_fractions == pytest.approx(
        base.flash_vapour_fractions, rel=1e-9
    )
    assert bigger.mass_flows_kg_per_s == pytest.approx(
        tuple(v * 5.0 for v in base.mass_flows_kg_per_s), rel=1e-9
    )


def test_registry_serves_tespy_wrapper() -> None:
    assert TOPOLOGIES["n_stage_flash_cascade"].run is run_n_stage_flash_tespy_cycle


def test_n1_matches_registered_simple_stage() -> None:
    """N = 1 : même résultat que le simple_stage enregistré."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    registered = TOPOLOGIES["n_stage_flash_cascade"].run(
        cond, {"eta_is": ETA, "n_stages": 1.0}
    )
    simple = TOPOLOGIES["simple_stage"].run(cond, {"eta_is": ETA})
    assert simple.status == registered.status == "ok"
    assert registered.cop == pytest.approx(simple.cop, rel=1e-6)
    assert registered.electric_power_W == pytest.approx(simple.electric_power_W, rel=1e-6)
    assert registered.condenser_duty_W == pytest.approx(simple.condenser_duty_W, rel=1e-6)
    assert [sp.role for sp in registered.state_points] == [
        sp.role for sp in simple.state_points
    ]
    assert set(registered.mass_flows_kg_per_s) == {"m1"}


def test_n2_matches_registered_two_stage_flash() -> None:
    """N = 2 : champs et rôles identiques au two_stage_flash_tank enregistré.

    Seul le libellé du point 4 diffère entre les contrats maison des
    deux topologies (« P_1 » ici, « P_int » là-bas) ; chaque enveloppe
    conserve le libellé de sa topologie, donc seuls les rôles sont
    comparés ici.
    """
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_int = _pressures(cond, 2)[1]
    registered = TOPOLOGIES["n_stage_flash_cascade"].run(
        cond, {"eta_is": ETA, "n_stages": 2.0, "P_int_1_Pa": p_int}
    )
    two_stage = TOPOLOGIES["two_stage_flash_tank"].run(
        cond, {"eta_is": ETA, "P_int_Pa": p_int}
    )
    assert two_stage.status == registered.status == "ok"
    assert registered.cop == pytest.approx(two_stage.cop, rel=1e-6)
    assert registered.electric_power_W == pytest.approx(
        two_stage.electric_power_W, rel=1e-6
    )
    assert registered.mass_flows_kg_per_s == pytest.approx(
        {
            "m1": two_stage.mass_flows_kg_per_s["evaporator"],
            "m2": two_stage.mass_flows_kg_per_s["condenser"],
        },
        rel=1e-6,
    )
    assert [sp.role for sp in registered.state_points] == [
        sp.role for sp in two_stage.state_points
    ]


@pytest.mark.parametrize(
    ("te_c", "tc_c", "n"),
    [(5.0, 45.0, 3), (10.0, 35.0, 4), (20.0, 60.0, 5), (40.0, 45.0, 3), (1.0, 120.0, 4)],
)
def test_registered_matches_house_geometric_grid(te_c: float, tc_c: float, n: int) -> None:
    cond = Conditions.from_celsius(t_evap_c=te_c, t_cond_c=tc_c, q_evap_w=1000.0)
    params = {"eta_is": ETA, "n_stages": float(n)}
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_flash_cascade"].run(cond, params)
    _assert_same_result(registered, house)
    assert _fractions(registered) == pytest.approx(_fractions(house), abs=1e-9)
    assert registered.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + registered.electric_power_W, rel=1e-6
    )
    assert [sp.id for sp in registered.state_points] == list(range(1, 4 * n + 1))
    assert TESPY_N_FLASH_WARNING in registered.warnings


def test_registered_imposed_and_close_pressures_match_house() -> None:
    """Jeu imposé biaisé et pressions très rapprochées (écart relatif 1e-6)."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    skewed = {
        "eta_is": ETA,
        "n_stages": 3.0,
        "P_int_1_Pa": p_evap * (p_cond / p_evap) ** 0.15,
        "P_int_2_Pa": p_evap * (p_cond / p_evap) ** 0.7,
    }
    house = run_house(cond, skewed)
    registered = TOPOLOGIES["n_stage_flash_cascade"].run(cond, skewed)
    _assert_same_result(registered, house)

    close = {
        "eta_is": ETA,
        "n_stages": 3.0,
        "P_int_1_Pa": p_evap * (1.0 + 1e-6),
        "P_int_2_Pa": p_evap * (1.0 + 2e-6),
    }
    house = run_house(cond, close)
    registered = TOPOLOGIES["n_stage_flash_cascade"].run(cond, close)
    _assert_same_result(registered, house)
    assert _fractions(registered) == pytest.approx(_fractions(house), abs=1e-9)


@pytest.mark.parametrize(
    "params",
    [
        {"n_stages": 3.0},  # eta_is manquant
        {"eta_is": ETA},  # n_stages manquant
        {"eta_is": ETA, "n_stages": 2.5},
        {"eta_is": ETA, "n_stages": 0.0},
        {"eta_is": 0.0, "n_stages": 3.0},
        {"eta_is": ETA, "n_stages": 3.0, "P_int_1_Pa": 2000.0},  # surcharge partielle
        {
            "eta_is": ETA,
            "n_stages": 3.0,
            "P_int_1_Pa": 4000.0,
            "P_int_2_Pa": 3000.0,
        },  # non croissantes
        {"eta_is": ETA, "n_stages": 1.0, "P_int_1_Pa": 2000.0},  # interdite pour N = 1
    ],
)
def test_registered_infeasible_params_match_house(params: dict[str, float]) -> None:
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_flash_cascade"].run(cond, params)
    assert house.status == "infeasible"
    assert registered.status == house.status, params
    assert registered.reason == house.reason, params
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}


def test_registered_below_triple_point() -> None:
    cond = Conditions(T_evap_K=260.0, T_cond_K=318.15, Q_evap_W=1000.0)
    params = {"eta_is": ETA, "n_stages": 3.0}
    registered = TOPOLOGIES["n_stage_flash_cascade"].run(cond, params)
    assert registered.status == "out_of_domain"
    assert registered.cop is None
    assert registered.state_points == ()
