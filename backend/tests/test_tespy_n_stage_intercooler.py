"""Réseau TESPy N-étages à échangeurs fermés et parité avec la maison.

Le ``n_stage_intercooler`` du registre est résolu par le réseau
TESPy (``cycles_tespy/n_stage_intercooler_ref.py``) via l'enveloppe
``cycles/n_stage_intercooler_tespy.py`` ; le cycle maison
(``cycles/n_stage_intercooler.py``) reste la référence de parité,
inchangé et appelé directement ici. La bande de saturation et la
garde d'aspiration sont celles du helper commun
``cycles_tespy/intercooler_common.py``, partagé avec le deux-étages.

Écarts mesurés à la construction (grille de 119 cellules : Te
1–20 °C × Tc 35–120 °C × N = 1..5, pressions géométriques et jeu
imposé, eta_is = 0,7, Q = 1 kW, plus bords) : COP relatif ≤ 4,0e-9,
températures d'état ≤ 1,2e-6 K, duties d'échangeur ≤ ~1e-8 relatif
hors cellules à duty quasi nul, aucun désaccord de statut, de raison
d'échec, de rôle ou de titre ; N = 1 identique au ``simple_stage``
enregistré et N = 2 au ``two_stage_intercooler`` enregistré (même
réseau, écarts nuls mesurés). Bords de saturation par étage : avec la
température commune de la maison, seul le dernier échangeur peut
être à saturation en régime faisable (``T_int_out_K = Tsat(P_{N-1})``,
bande ±1e-6 K comprise, parité ~1e-15 sur le COP) ; aux étages
antérieurs, la consigne exactement saturante rend les deux
implémentations ``infeasible`` pour la même raison (étage suivant).
Garde d'aspiration : sans bande, une consigne 5e-7 K sous
``Tsat(P_{N-1})`` converge côté TESPy vers une aspiration du dernier
compresseur en liquide (x≈0, mesuré) ; la garde rejette la solution
(``not_converged``, aucun nombre). Tolérances des tests : COP 1e-6
relatif, T 1e-4 K absolu (marges larges sur les valeurs mesurées).
Aucune valeur n'est ajustée pour faire passer un test.
"""

from __future__ import annotations

import math

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.n_stage_intercooler import (
    SINK_WARNING,
    run_n_stage_intercooler as run_house,
)
from r718_cycles.cycles.n_stage_intercooler_tespy import (
    TESPY_N_STAGE_WARNING,
    run_n_stage_intercooler_tespy_cycle,
)
from r718_cycles.cycles.two_stage_intercooler import SATURATION_TOL_K
from r718_cycles.cycles_tespy.n_stage_intercooler_ref import (
    run_n_stage_intercooler_tespy,
)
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


def _spike_params(cond: Conditions, n: int, t_int_out: float) -> dict[str, float]:
    params = {"eta_is": ETA, "n_stages": float(n), "T_int_out_K": t_int_out}
    for k, p_k in enumerate(_pressures(cond, n)[1:n], start=1):
        params[f"P_int_{k}_Pa"] = p_k
    return params


def _assert_same_result(registered, house) -> None:
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-6)
    assert registered.electric_power_W == pytest.approx(house.electric_power_W, rel=1e-6)
    assert registered.condenser_duty_W == pytest.approx(house.condenser_duty_W, rel=1e-6)
    assert registered.mass_flow_kg_per_s == pytest.approx(
        house.mass_flow_kg_per_s, rel=1e-6
    )
    assert registered.stage_pressure_ratios == pytest.approx(
        house.stage_pressure_ratios, rel=1e-6
    )
    assert registered.stage_discharge_temperatures_K == pytest.approx(
        house.stage_discharge_temperatures_K, rel=1e-6
    )
    assert registered.stage_intercooler_duties_W == pytest.approx(
        house.stage_intercooler_duties_W, rel=1e-6, abs=1e-6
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


def test_spike_balances_and_scaling() -> None:
    """Spike : bilan Q_cond = Q_evap + W - somme(Q_int_k), échelle linéaire."""
    cond = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
    params = _spike_params(cond, 3, 313.15)
    base = run_n_stage_intercooler_tespy(cond, params)
    assert base.status == "ok", base.reason
    assert base.intercooler_duties_W is not None and len(base.intercooler_duties_W) == 2
    assert base.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + base.electric_power_W - sum(base.intercooler_duties_W), rel=1e-9
    )
    assert [sp.id for sp in base.state_points] == list(range(1, 9))
    bigger = run_n_stage_intercooler_tespy(
        Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=5000.0), params
    )
    assert bigger.status == "ok" and bigger.intercooler_duties_W is not None
    assert bigger.cop == pytest.approx(base.cop, rel=1e-9)
    assert bigger.electric_power_W == pytest.approx(base.electric_power_W * 5.0, rel=1e-9)
    assert bigger.intercooler_duties_W == pytest.approx(
        tuple(d * 5.0 for d in base.intercooler_duties_W), rel=1e-9
    )


def test_spike_saturated_last_intercooler_branch() -> None:
    """Dernier échangeur à Tsat exactement : T pure échoue, bande x=1 résout."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    t_sat_last = DEFAULT_BACKEND.saturation_temperature(_pressures(cond, 3)[2])
    params = _spike_params(cond, 3, t_sat_last)
    plain = run_n_stage_intercooler_tespy(cond, params)
    assert plain.status == "not_converged"  # mesuré sur TESPy 0.12.4
    assert plain.cop is None and plain.state_points == ()
    branched = run_n_stage_intercooler_tespy(cond, params, saturation_tol_K=SATURATION_TOL_K)
    assert branched.status == "ok", branched.reason
    last_outlet = branched.state_points[4]
    assert last_outlet.role == "intercooler2_outlet"
    assert last_outlet.x == 1.0
    assert last_outlet.T_K == pytest.approx(t_sat_last, abs=1e-4)


def test_spike_liquid_suction_guard() -> None:
    """Garde post-résolution : une aspiration liquide n'est jamais rendue.

    Sans bande de saturation, une consigne 5e-7 K sous
    ``Tsat(P_{N-1})`` fait converger TESPy vers une aspiration du
    dernier compresseur en liquide (x≈0 mesuré en spike direct) ; la
    garde du helper commun rejette la solution : ``not_converged``,
    aucun nombre. Avec la bande, la même consigne résout en vapeur
    saturée — c'est le chemin de l'enveloppe.
    """
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    t_sat_last = DEFAULT_BACKEND.saturation_temperature(_pressures(cond, 3)[2])
    params = _spike_params(cond, 3, t_sat_last - 5e-7)
    rejected = run_n_stage_intercooler_tespy(cond, params)
    assert rejected.status == "not_converged"
    assert rejected.reason is not None and "liquid suction" in rejected.reason
    assert "compressor-3" in rejected.reason
    assert rejected.cop is None and rejected.state_points == ()
    assert rejected.electric_power_W is None
    assert rejected.condenser_duty_W is None
    assert rejected.intercooler_duties_W is None
    assert rejected.mass_flow_kg_per_s is None
    accepted = run_n_stage_intercooler_tespy(
        cond, params, saturation_tol_K=SATURATION_TOL_K
    )
    assert accepted.status == "ok", accepted.reason
    assert accepted.state_points[4].x == 1.0


def test_registry_serves_tespy_wrapper() -> None:
    assert TOPOLOGIES["n_stage_intercooler"].run is run_n_stage_intercooler_tespy_cycle


def test_n1_matches_registered_simple_stage() -> None:
    """N = 1 : même résultat que le simple_stage enregistré (T ignorée)."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    registered = TOPOLOGIES["n_stage_intercooler"].run(
        cond, {"eta_is": ETA, "n_stages": 1.0, "T_int_out_K": 1000.0}
    )
    simple = TOPOLOGIES["simple_stage"].run(cond, {"eta_is": ETA})
    assert simple.status == registered.status == "ok"
    assert registered.cop == pytest.approx(simple.cop, rel=1e-6)
    assert registered.electric_power_W == pytest.approx(simple.electric_power_W, rel=1e-6)
    assert registered.condenser_duty_W == pytest.approx(simple.condenser_duty_W, rel=1e-6)
    assert [sp.role for sp in registered.state_points] == [
        sp.role for sp in simple.state_points
    ]
    assert registered.stage_intercooler_duties_W == ()
    assert registered.intercooler_duty_W is None
    assert set(registered.mass_flows_kg_per_s) == {"m1"}


def test_n2_matches_registered_two_stage() -> None:
    """N = 2 : même résultat que le two_stage_intercooler enregistré."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_int = _pressures(cond, 2)[1]
    registered = TOPOLOGIES["n_stage_intercooler"].run(
        cond,
        {
            "eta_is": ETA,
            "n_stages": 2.0,
            "T_int_out_K": 313.15,
            "P_int_1_Pa": p_int,
        },
    )
    two_stage = TOPOLOGIES["two_stage_intercooler"].run(
        cond, {"eta_is": ETA, "P_int_Pa": p_int, "T_int_out_K": 313.15}
    )
    assert two_stage.status == registered.status == "ok"
    assert registered.cop == pytest.approx(two_stage.cop, rel=1e-6)
    assert registered.electric_power_W == pytest.approx(
        two_stage.electric_power_W, rel=1e-6
    )
    assert registered.intercooler_duty_W == pytest.approx(
        two_stage.intercooler_duty_W, rel=1e-6
    )
    assert [sp.role for sp in registered.state_points] == [
        sp.role for sp in two_stage.state_points
    ]


@pytest.mark.parametrize(
    ("te_c", "tc_c", "n", "dt_above_sat_last"),
    [(5.0, 45.0, 3, 10.0), (10.0, 35.0, 4, 2.0), (20.0, 60.0, 5, 15.0), (5.0, 60.0, 3, 5.0)],
)
def test_registered_matches_house_grid(
    te_c: float, tc_c: float, n: int, dt_above_sat_last: float
) -> None:
    cond = Conditions.from_celsius(t_evap_c=te_c, t_cond_c=tc_c, q_evap_w=1000.0)
    t_int_out = (
        DEFAULT_BACKEND.saturation_temperature(_pressures(cond, n)[n - 1]) + dt_above_sat_last
    )
    params = {"eta_is": ETA, "n_stages": float(n), "T_int_out_K": t_int_out}
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_intercooler"].run(cond, params)
    _assert_same_result(registered, house)
    assert registered.condenser_duty_W == pytest.approx(
        cond.Q_evap_W
        + registered.electric_power_W
        - sum(registered.stage_intercooler_duties_W),
        rel=1e-6,
    )
    assert registered.intercooler_duty_W == pytest.approx(
        sum(registered.stage_intercooler_duties_W), rel=1e-12
    )
    assert [sp.id for sp in registered.state_points] == list(range(1, 2 * n + 3))
    assert TESPY_N_STAGE_WARNING in registered.warnings


def test_registered_pressure_override_matches_house() -> None:
    """Jeu complet P_int_1_Pa/P_int_2_Pa imposé (N = 3 non géométrique)."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    params = {
        "eta_is": ETA,
        "n_stages": 3.0,
        "T_int_out_K": 313.15,
        "P_int_1_Pa": p_evap * (p_cond / p_evap) ** 0.2,
        "P_int_2_Pa": p_evap * (p_cond / p_evap) ** 0.55,
    }
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_intercooler"].run(cond, params)
    _assert_same_result(registered, house)


@pytest.mark.parametrize("dt", [0.0, -5e-7, 5e-7])
def test_registered_last_stage_saturation_edge_matches_house(dt: float) -> None:
    """Dernier échangeur dans la bande de saturation : ok des deux côtés."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    t_sat_last = DEFAULT_BACKEND.saturation_temperature(_pressures(cond, 3)[2])
    params = {"eta_is": ETA, "n_stages": 3.0, "T_int_out_K": t_sat_last + dt}
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_intercooler"].run(cond, params)
    _assert_same_result(registered, house)
    by_role = {sp.role: sp for sp in registered.state_points}
    assert by_role["intercooler2_outlet"].x == 1.0


def test_registered_early_stage_saturation_infeasible_matches_house() -> None:
    """Consigne saturante au 1er étage (N = 3, T commune) : les deux rejettent.

    ``T_int_out_K = Tsat(P_1)`` est sous ``Tsat(P_2)`` moins la
    tolérance : la maison comme l'enveloppe rendent ``infeasible``
    avec la même raison (garde du second échangeur).
    """
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    t_sat_1 = DEFAULT_BACKEND.saturation_temperature(_pressures(cond, 3)[1])
    params = {"eta_is": ETA, "n_stages": 3.0, "T_int_out_K": t_sat_1}
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_intercooler"].run(cond, params)
    assert house.status == registered.status == "infeasible"
    assert registered.reason == house.reason
    assert registered.cop is None and registered.state_points == ()


def test_registered_zero_duty_first_intercooler_matches_house() -> None:
    """T_int_out_K = refoulement étage 1 (N = 3) : duty nul au 1er échangeur."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    house_ref = run_house(cond, {"eta_is": ETA, "n_stages": 3.0, "T_int_out_K": 313.15})
    assert house_ref.status == "ok"
    t2 = house_ref.state_points[1].T_K  # comp1_discharge
    params = {"eta_is": ETA, "n_stages": 3.0, "T_int_out_K": t2}
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_intercooler"].run(cond, params)
    _assert_same_result(registered, house)
    assert house.stage_intercooler_duties_W[0] == pytest.approx(0.0, abs=1e-9)
    assert registered.stage_intercooler_duties_W[0] == pytest.approx(0.0, abs=1e-3)


def test_registered_sink_warning() -> None:
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    params = {
        "eta_is": ETA,
        "n_stages": 2.0,
        "T_int_out_K": 301.65,
        "T_sink_K": 308.15,  # puits plus chaud que la sortie commune
    }
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_intercooler"].run(cond, params)
    assert house.status == registered.status == "ok"
    assert registered.warnings[0] == SINK_WARNING
    assert house.warnings[0] == SINK_WARNING


@pytest.mark.parametrize(
    "params",
    [
        {"n_stages": 3.0, "T_int_out_K": 313.15},  # eta_is manquant
        {"eta_is": ETA, "T_int_out_K": 313.15},  # n_stages manquant
        {"eta_is": ETA, "n_stages": 2.5, "T_int_out_K": 313.15},
        {"eta_is": ETA, "n_stages": 0.0, "T_int_out_K": 313.15},
        {"eta_is": ETA, "n_stages": 3.0},  # T_int_out_K manquant
        {"eta_is": 0.0, "n_stages": 3.0, "T_int_out_K": 313.15},
        # surcharge partielle (P_int_2_Pa manquant pour N = 3)
        {"eta_is": ETA, "n_stages": 3.0, "T_int_out_K": 313.15, "P_int_1_Pa": 2000.0},
        # pressions non croissantes
        {
            "eta_is": ETA,
            "n_stages": 3.0,
            "T_int_out_K": 313.15,
            "P_int_1_Pa": 4000.0,
            "P_int_2_Pa": 3000.0,
        },
        # T_int_out_K au-dessus de tout refoulement
        {"eta_is": ETA, "n_stages": 2.0, "T_int_out_K": 1000.0},
    ],
)
def test_registered_infeasible_params_match_house(params: dict[str, float]) -> None:
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    house = run_house(cond, params)
    registered = TOPOLOGIES["n_stage_intercooler"].run(cond, params)
    assert house.status == "infeasible"
    assert registered.status == house.status, params
    assert registered.reason == house.reason, params
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}


def test_registered_below_triple_point() -> None:
    cond = Conditions(T_evap_K=260.0, T_cond_K=318.15, Q_evap_W=1000.0)
    params = {"eta_is": ETA, "n_stages": 3.0, "T_int_out_K": 300.0}
    registered = TOPOLOGIES["n_stage_intercooler"].run(cond, params)
    assert registered.status == "out_of_domain"
    assert registered.cop is None
    assert registered.state_points == ()
