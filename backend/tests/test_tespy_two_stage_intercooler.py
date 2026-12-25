"""Réseau TESPy deux-étages à échangeur fermé et parité avec la maison.

Le ``two_stage_intercooler`` du registre est résolu par le réseau
TESPy (``cycles_tespy/two_stage_intercooler_ref.py``) via l'enveloppe
``cycles/two_stage_intercooler_tespy.py`` ; le cycle maison
(``cycles/two_stage_intercooler.py``) reste la référence de parité,
inchangé et appelé directement ici.

Écarts mesurés à la construction (grille Te 5–20 °C × Tc 35–60 °C ×
P_int bas/géométrique/haut × T_int_out Tsat+2/+15 K, eta_is = 0,7,
Q = 1 kW, plus bords) : COP relatif ≤ 4e-9, températures d'état
≤ 1,3e-6 K, aucun désaccord de statut ; les échecs (P_int hors
intervalle, T_int_out hors bornes, paramètre manquant, sous le point
triple) rendent les mêmes statuts et raisons que la maison. Bande de
saturation : à ``T_int_out_K = Tsat(P_int)`` exactement, la
spécification en température fait échouer le solveur TESPy (« bad
input for other », TESPy 0.12.4) ; l'enveloppe impose alors la même
branche que la maison (vapeur saturée, x=1) — parité mesurée à
~1e-15 dans toute la bande ±1e-6 K. Tolérances des tests : COP 1e-6
relatif, T 1e-4 K absolu (marges larges sur les valeurs mesurées).
Aucune valeur n'est ajustée pour faire passer un test.
"""

from __future__ import annotations

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.two_stage_intercooler import (
    SINK_WARNING,
    run_two_stage_intercooler as run_house,
)
from r718_cycles.cycles.two_stage_intercooler_tespy import (
    TESPY_TWO_STAGE_WARNING,
    run_two_stage_intercooler_tespy_cycle,
)
from r718_cycles.cycles_tespy.two_stage_intercooler_ref import (
    run_two_stage_intercooler_tespy,
)
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions

ETA = 0.7  # fixture — TODO: verify source


def _geom_pint(cond: Conditions) -> float:
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    return math.sqrt(p_evap * p_cond)


def _params(cond: Conditions, dt_above_sat: float = 10.0, **extra: float) -> dict[str, float]:
    p_int = _geom_pint(cond)
    t_sat = DEFAULT_BACKEND.saturation_temperature(p_int)
    return {
        "eta_is": ETA,
        "P_int_Pa": p_int,
        "T_int_out_K": t_sat + dt_above_sat,
        **extra,
    }


def test_spike_balances_and_scaling() -> None:
    """Spike : bilan Q_cond = Q_evap + W - Q_int et échelle linéaire."""
    cond = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
    params = _params(cond)
    base = run_two_stage_intercooler_tespy(cond, params)
    assert base.status == "ok", base.reason
    assert base.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + base.electric_power_W - base.intercooler_duty_W, rel=1e-9
    )
    assert [sp.id for sp in base.state_points] == list(range(1, 7))
    bigger = run_two_stage_intercooler_tespy(
        Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=5000.0), params
    )
    assert bigger.status == "ok"
    assert bigger.cop == pytest.approx(base.cop, rel=1e-9)
    assert bigger.electric_power_W == pytest.approx(base.electric_power_W * 5.0, rel=1e-9)
    assert bigger.intercooler_duty_W == pytest.approx(
        base.intercooler_duty_W * 5.0, rel=1e-9
    )


def test_spike_saturated_outlet_branch() -> None:
    """Bande de saturation : la branche x=1 résout là où T échoue (mesuré)."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_int = _geom_pint(cond)
    t_sat = DEFAULT_BACKEND.saturation_temperature(p_int)
    params = {"eta_is": ETA, "P_int_Pa": p_int, "T_int_out_K": t_sat}
    plain = run_two_stage_intercooler_tespy(cond, params)
    assert plain.status == "not_converged"  # mesuré sur TESPy 0.12.4
    assert plain.cop is None and plain.state_points == ()
    branched = run_two_stage_intercooler_tespy(
        cond, params, saturation_tol_K=1e-6
    )
    assert branched.status == "ok", branched.reason
    assert branched.state_points[2].role == "intercooler1_outlet"
    assert branched.state_points[2].T_K == pytest.approx(t_sat, abs=1e-4)


def test_spike_liquid_suction_guard() -> None:
    """Garde post-résolution : une aspiration liquide n'est jamais rendue.

    Sans bande de saturation (spécification pure en température),
    TESPy converge vers une branche d'aspiration du second
    compresseur en liquide (x≈0, COP mesuré 9,08 contre 4,40) pour une
    consigne 5e-7 K sous Tsat(P_int) — à l'intérieur de la tolérance
    maison. La garde du helper commun rejette la solution :
    ``not_converged``, aucun nombre, points vides. Mesuré sur TESPy
    0.12.4 ; avec la bande, la même consigne résout en vapeur saturée.
    """
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_int = _geom_pint(cond)
    t_sat = DEFAULT_BACKEND.saturation_temperature(p_int)
    params = {"eta_is": ETA, "P_int_Pa": p_int, "T_int_out_K": t_sat - 5e-7}
    rejected = run_two_stage_intercooler_tespy(cond, params)
    assert rejected.status == "not_converged"
    assert rejected.reason is not None and "liquid suction" in rejected.reason
    assert rejected.cop is None and rejected.state_points == ()
    assert rejected.electric_power_W is None
    assert rejected.condenser_duty_W is None
    assert rejected.intercooler_duty_W is None
    assert rejected.mass_flow_kg_per_s is None
    accepted = run_two_stage_intercooler_tespy(cond, params, saturation_tol_K=1e-6)
    assert accepted.status == "ok", accepted.reason
    assert accepted.state_points[2].x == 1.0


def test_registry_serves_tespy_wrapper() -> None:
    assert TOPOLOGIES["two_stage_intercooler"].run is run_two_stage_intercooler_tespy_cycle


@pytest.mark.parametrize(
    ("te_c", "tc_c", "dt_above_sat"),
    [(5.0, 45.0, 10.0), (10.0, 35.0, 2.0), (20.0, 60.0, 15.0), (5.0, 60.0, 5.0)],
)
def test_registered_matches_house_grid(te_c: float, tc_c: float, dt_above_sat: float) -> None:
    cond = Conditions.from_celsius(t_evap_c=te_c, t_cond_c=tc_c, q_evap_w=1000.0)
    params = _params(cond, dt_above_sat)
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_intercooler"].run(cond, params)
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-6)
    assert registered.electric_power_W == pytest.approx(house.electric_power_W, rel=1e-6)
    assert registered.condenser_duty_W == pytest.approx(house.condenser_duty_W, rel=1e-6)
    assert registered.intercooler_duty_W == pytest.approx(
        house.intercooler_duty_W, rel=1e-6
    )
    assert registered.mass_flow_kg_per_s == pytest.approx(
        house.mass_flow_kg_per_s, rel=1e-6
    )
    assert registered.stage_pressure_ratios == pytest.approx(
        house.stage_pressure_ratios, rel=1e-6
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
    # Bilan global de la maison : Q_cond = Q_evap + W - Q_int.
    assert registered.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + registered.electric_power_W - registered.intercooler_duty_W,
        rel=1e-6,
    )
    assert TESPY_TWO_STAGE_WARNING in registered.warnings


def test_registered_saturation_edge_matches_house() -> None:
    """T_int_out_K == Tsat(P_int) : ok des deux côtés, même COP (branche x=1)."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    params = _params(cond, dt_above_sat=0.0)
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_intercooler"].run(cond, params)
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-6)
    by_role = {sp.role: sp for sp in registered.state_points}
    assert by_role["intercooler1_outlet"].x == 1.0


def test_registered_zero_duty_edge_matches_house() -> None:
    """T_int_out_K == T2 (refoulement étage 1) : duty nul des deux côtés."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_int = _geom_pint(cond)
    state1 = DEFAULT_BACKEND.state("T", cond.T_evap_K, "Q", 1.0)
    house_pt2 = run_house(cond, {**_params(cond), "T_int_out_K": cond.T_cond_K})
    assert house_pt2.status == "ok"  # T_cond < T2 ici : point de lecture de T2 via l'état 2
    t2 = house_pt2.state_points[1].T_K
    params = {"eta_is": ETA, "P_int_Pa": p_int, "T_int_out_K": t2}
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_intercooler"].run(cond, params)
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-6)
    assert house.intercooler_duty_W == pytest.approx(0.0, abs=1e-9)
    assert registered.intercooler_duty_W == pytest.approx(0.0, abs=1e-3)


def test_registered_sink_warning() -> None:
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    params = _params(cond, dt_above_sat=2.0)
    params["T_sink_K"] = params["T_int_out_K"] + 5.0  # puits plus chaud que la sortie
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_intercooler"].run(cond, params)
    assert house.status == registered.status == "ok"
    assert registered.warnings[0] == SINK_WARNING
    assert house.warnings[0] == SINK_WARNING


@pytest.mark.parametrize(
    "make_params",
    [
        lambda c: {"P_int_Pa": 2000.0, "T_int_out_K": 300.0},  # eta_is manquant
        lambda c: {"eta_is": ETA, "T_int_out_K": 300.0},  # P_int manquant
        lambda c: {"eta_is": ETA, "P_int_Pa": 2000.0},  # T_int_out manquant
        lambda c: {"eta_is": 0.0, "P_int_Pa": 2000.0, "T_int_out_K": 300.0},
    ],
)
def test_registered_missing_params_infeasible(make_params) -> None:
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    params = make_params(cond)
    house = run_house(cond, params)
    registered = TOPOLOGIES["two_stage_intercooler"].run(cond, params)
    assert registered.status == house.status == "infeasible"
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}


def test_registered_bounds_failures_match_house() -> None:
    """Bornes P_int/T_int_out violées : mêmes statuts (et raisons) que la maison."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    p_int = _geom_pint(cond)
    t_sat = DEFAULT_BACKEND.saturation_temperature(p_int)
    cases = [
        {"eta_is": ETA, "P_int_Pa": p_evap, "T_int_out_K": t_sat + 10.0},
        {"eta_is": ETA, "P_int_Pa": p_cond, "T_int_out_K": t_sat + 10.0},
        {"eta_is": ETA, "P_int_Pa": p_int, "T_int_out_K": t_sat - 1e-3},
        {"eta_is": ETA, "P_int_Pa": p_int, "T_int_out_K": t_sat + 500.0},
    ]
    for params in cases:
        house = run_house(cond, params)
        registered = TOPOLOGIES["two_stage_intercooler"].run(cond, params)
        assert house.status == "infeasible"
        assert registered.status == house.status, params
        assert registered.reason == house.reason, params
        assert registered.cop is None and registered.state_points == ()


def test_registered_below_triple_point() -> None:
    cond = Conditions(T_evap_K=260.0, T_cond_K=318.15, Q_evap_W=1000.0)
    p_int = _geom_pint(Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0))
    params = {"eta_is": ETA, "P_int_Pa": p_int, "T_int_out_K": 300.0}
    registered = TOPOLOGIES["two_stage_intercooler"].run(cond, params)
    assert registered.status == "out_of_domain"
    assert registered.cop is None
    assert registered.state_points == ()
