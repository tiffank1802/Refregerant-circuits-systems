"""Réseau TESPy à jet de vapeur et parité avec la maison.

Le ``steam_jet_single`` du registre est résolu par le réseau TESPy
(``cycles_tespy/steam_jet_ref.py`` : générateur, évaporateur,
éjecteur HEM à pression constante, condenseur, division du condensat
entre pompe de retour et détendeur) via l'enveloppe
``cycles/steam_jet_tespy.py`` ; le cycle maison
(``cycles/steam_jet.py``) reste la référence de parité, inchangé et
appelé directement ici. Le taux d'entraînement n'est imposé nulle
part : il sort des bilans du réseau, fermés par la pression du nœud
de sortie éjecteur (condenseur à ``pr = 1``).

Écarts mesurés à la construction (grille de 154 cellules : Te
1–20 °C × Tcond 35–60 °C × Tgen 46–180 °C × surchauffe 0/30 K,
rendements fixture, unitaires et faibles, Q = 10 W/1 kW/100 kW, plus
bornes) : aucun désaccord de statut ni de raison (128 cellules ``ok``
des deux côtés, 26 cellules ``infeasible`` des deux côtés avec des
raisons identiques — garde ``P_gen <= P_cond`` ou preuve directe aux
bornes de recherche), COP thermique relatif ≤ 1,2e-7, ``w`` absolu
≤ 1,2e-10, températures d'état ≤ 7,5e-5 K, diagnostics d'éjecteur
relatifs ≤ 1,6e-9, puissance pompe relative ≤ 2,2e-4 (grandeur
auxiliaire très faible). Le diagnostic maison ``w_solver_iterations``
n'a pas d'équivalent réseau et est absent côté TESPy, sans valeur de
remplacement. Tolérances des tests : COP et bilans 1e-6 relatif,
T 1e-3 K absolu, ``w`` 1e-8 absolu (marges larges sur les valeurs
mesurées). Aucune valeur n'est ajustée pour faire passer un test.
"""

from __future__ import annotations

import pytest

from r718_cycles.components.ejector import HEM_WARNING
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.steam_jet import NO_ROOT_REASON, run_steam_jet as run_house
from r718_cycles.cycles.steam_jet_tespy import (
    TESPY_STEAM_JET_WARNING,
    _infeasibility_proof_reason,
    run_steam_jet_tespy_cycle,
)
from r718_cycles.cycles_tespy.intercooler_common import liquid_compressor_inlet
from r718_cycles.cycles_tespy.steam_jet_ref import (
    TespySteamJetResult,
    run_steam_jet_tespy,
)
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions

C_TO_K = 273.15
PARAMS: dict[str, float] = {
    "T_gen_K": 120.0 + C_TO_K,
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
    "eta_pump": 0.7,  # fixture — TODO: verify source
}
SPIKE_PARAMS: dict[str, float] = {
    "T_gen_K": PARAMS["T_gen_K"],
    "eta_nozzle": PARAMS["eta_nozzle"],
    "eta_mix": PARAMS["eta_mix"],
    "eta_diffuser": PARAMS["eta_diffuser"],
    "eta_pump": PARAMS["eta_pump"],
}


def _nominal_cond() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


def _assert_same_result(registered, house) -> None:
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-6)
    assert registered.thermal_input_power_W == pytest.approx(
        house.thermal_input_power_W, rel=1e-6
    )
    assert registered.condenser_duty_W == pytest.approx(
        house.condenser_duty_W, rel=1e-6
    )
    # Puissance pompe : grandeur auxiliaire très faible, écart relatif
    # mesuré jusqu'à 2,2e-4 sur la grille ; le bilan d'énergie global
    # ci-dessous la contraint à 1e-6 près.
    assert registered.electric_power_W == pytest.approx(
        house.electric_power_W, rel=1e-3
    )
    assert registered.mass_flows_kg_per_s == pytest.approx(
        house.mass_flows_kg_per_s, rel=1e-6
    )
    assert registered.suction_volume_flow_m3_per_s == pytest.approx(
        house.suction_volume_flow_m3_per_s, rel=1e-6
    )
    assert registered.pressure_ratio == pytest.approx(house.pressure_ratio, rel=1e-9)
    assert registered.discharge_temperature_K == pytest.approx(
        house.discharge_temperature_K, abs=1e-3
    )
    assert [(sp.role, sp.label) for sp in registered.state_points] == [
        (sp.role, sp.label) for sp in house.state_points
    ]
    assert [sp.id for sp in registered.state_points] == list(range(1, 9))
    for got, expected in zip(registered.state_points, house.state_points, strict=True):
        assert got.T_K == pytest.approx(expected.T_K, abs=1e-3)
        assert got.h_J_per_kg == pytest.approx(
            expected.h_J_per_kg, rel=1e-5, abs=1.0
        )
        if expected.x is None:
            assert got.x is None
        else:
            assert got.x == pytest.approx(expected.x, rel=1e-6, abs=1e-9)
    assert set(registered.diagnostics) == set(house.diagnostics) - {
        "w_solver_iterations"
    }
    assert "w_solver_iterations" not in registered.diagnostics
    for key, expected in house.diagnostics.items():
        if key == "w_solver_iterations":
            continue
        assert registered.diagnostics[key] == pytest.approx(expected, rel=1e-6), key


def test_spike_balances_scaling_guards_and_model_at_solution() -> None:
    """Spike nominal : bilan global, échelle linéaire, gardes, modèle à la solution."""
    cond = _nominal_cond()
    base = run_steam_jet_tespy(cond, SPIKE_PARAMS)
    assert base.status == "ok", base.reason
    assert base.ejector_point is not None and base.ejector_point.status == "ok"
    # Fermeture satisfaite à la solution : la décharge du modèle égale
    # la pression condenseur (le réseau l'impose par le nœud de sortie).
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    assert base.ejector_point.P_out_Pa == pytest.approx(p_cond, rel=1e-6)
    # Bilan d'énergie global du réseau bouclé.
    assert base.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + base.thermal_input_power_W + base.electric_power_W,
        rel=1e-6,
    )
    assert base.cop == pytest.approx(
        cond.Q_evap_W / base.thermal_input_power_W, rel=1e-12
    )
    assert base.w_entrainment_ratio == pytest.approx(
        base.m_suction_kg_per_s / base.m_motive_kg_per_s, rel=1e-12
    )
    assert 0.0 < base.w_entrainment_ratio < 1.0
    # Gardes du helper commun sur la solution résolue : rien à signaler.
    assert (
        liquid_compressor_inlet(
            base.state_points, frozenset({"evap_outlet", "generator_outlet"})
        )
        is None
    )
    assert [sp.id for sp in base.state_points] == [1, 3, 5, 6, 7, 8]
    bigger = run_steam_jet_tespy(
        Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=5000.0),
        SPIKE_PARAMS,
    )
    assert bigger.status == "ok"
    assert bigger.cop == pytest.approx(base.cop, rel=1e-9)
    assert bigger.w_entrainment_ratio == pytest.approx(
        base.w_entrainment_ratio, rel=1e-9
    )
    assert bigger.m_motive_kg_per_s == pytest.approx(
        5.0 * base.m_motive_kg_per_s, rel=1e-9
    )
    assert bigger.m_suction_kg_per_s == pytest.approx(
        5.0 * base.m_suction_kg_per_s, rel=1e-9
    )


def test_registry_serves_tespy_wrapper() -> None:
    assert TOPOLOGIES["steam_jet_single"].run is run_steam_jet_tespy_cycle


def test_nominal_matches_house() -> None:
    cond = _nominal_cond()
    house = run_house(cond, PARAMS)
    registered = TOPOLOGIES["steam_jet_single"].run(cond, PARAMS)
    _assert_same_result(registered, house)
    assert registered.cop_basis == "thermal"
    assert registered.topology_id == "steam_jet_single"
    assert TESPY_STEAM_JET_WARNING in registered.warnings
    assert HEM_WARNING in registered.warnings
    assert registered.condenser_duty_W == pytest.approx(
        cond.Q_evap_W
        + registered.thermal_input_power_W
        + registered.electric_power_W,
        rel=1e-6,
    )
    assert registered.diagnostics["w_entrainment_ratio"] == pytest.approx(
        registered.mass_flows_kg_per_s["suction"]
        / registered.mass_flows_kg_per_s["motive"],
        rel=1e-9,
    )
    assert registered.diagnostics["nozzle_exit_quality"] == pytest.approx(
        registered.state_points[1].x, rel=1e-9
    )


def test_motive_superheat_matches_house() -> None:
    cond = Conditions.from_celsius(t_evap_c=20.0, t_cond_c=35.0, q_evap_w=1000.0)
    params = {**PARAMS, "T_gen_K": 90.0 + C_TO_K, "motive_superheat_K": 30.0}
    house = run_house(cond, params)
    registered = TOPOLOGIES["steam_jet_single"].run(cond, params)
    _assert_same_result(registered, house)
    assert registered.state_points[0].T_K == pytest.approx(
        90.0 + C_TO_K + 30.0, rel=1e-9
    )
    assert registered.state_points[0].x is None


@pytest.mark.parametrize(
    ("te_c", "tc_c", "tg_c"),
    [
        (5.0, 45.0, 120.0),
        (10.0, 35.0, 90.0),
        (20.0, 60.0, 150.0),
        (1.0, 35.0, 180.0),
        (5.0, 45.0, 70.0),  # moteur faible, w petit
    ],
)
def test_registered_matches_house_grid(te_c: float, tc_c: float, tg_c: float) -> None:
    cond = Conditions.from_celsius(t_evap_c=te_c, t_cond_c=tc_c, q_evap_w=1000.0)
    params = {**PARAMS, "T_gen_K": tg_c + C_TO_K}
    house = run_house(cond, params)
    registered = TOPOLOGIES["steam_jet_single"].run(cond, params)
    _assert_same_result(registered, house)


@pytest.mark.parametrize(
    "params",
    [
        {**PARAMS, "T_gen_K": 60.0 + C_TO_K},  # décharge maximale sous P_cond
        {**PARAMS, "T_gen_K": 50.0 + C_TO_K},  # idem, plus proche du bord
        {**PARAMS, "eta_nozzle": 0.5, "eta_mix": 0.6, "eta_diffuser": 0.5},
    ],
)
def test_registered_infeasible_matches_house(params: dict[str, float]) -> None:
    cond = _nominal_cond()
    house = run_house(cond, params)
    registered = TOPOLOGIES["steam_jet_single"].run(cond, params)
    assert house.status == "infeasible"
    assert registered.status == house.status
    assert registered.reason == house.reason
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}


def test_registered_generator_below_condenser_pressure() -> None:
    """P_gen <= P_cond : même garde, même raison que la maison."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=60.0, q_evap_w=1000.0)
    params = {**PARAMS, "T_gen_K": 50.0 + C_TO_K}
    house = run_house(cond, params)
    registered = TOPOLOGIES["steam_jet_single"].run(cond, params)
    assert house.status == registered.status == "infeasible"
    assert registered.reason == house.reason


@pytest.mark.parametrize(
    "missing",
    ["T_gen_K", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump"],
)
def test_registered_missing_parameters_match_house(missing: str) -> None:
    cond = _nominal_cond()
    params = {k: v for k, v in PARAMS.items() if k != missing}
    house = run_house(cond, params)
    registered = TOPOLOGIES["steam_jet_single"].run(cond, params)
    assert house.status == registered.status == "infeasible"
    assert registered.reason == house.reason
    assert missing in (registered.reason or "")


def test_registered_below_triple_point() -> None:
    cond = Conditions(T_evap_K=250.0, T_cond_K=318.15, Q_evap_W=1000.0)
    house = run_house(cond, PARAMS)
    registered = TOPOLOGIES["steam_jet_single"].run(cond, PARAMS)
    assert house.status == registered.status == "out_of_domain"
    assert registered.cop is None
    assert registered.state_points == ()


def test_infeasibility_proof_helper_boundaries() -> None:
    """La preuve aux bornes : racine absente prouvée, ou aucune preuve."""
    from r718_cycles.components.ejector_models import resolve_ejector_model

    cond = _nominal_cond()
    ej_spec, reason = resolve_ejector_model(PARAMS)
    assert reason is None and ej_spec is not None
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    suction_h = DEFAULT_BACKEND.state("T", cond.T_evap_K, "Q", 1.0).h_J_per_kg

    # Cas faisable nominal : les deux bornes encadrent une racine, la
    # preuve retourne None (l'échec réseau resterait not_converged).
    motive_ok = DEFAULT_BACKEND.state("T", PARAMS["T_gen_K"], "Q", 1.0)
    assert (
        _infeasibility_proof_reason(
            ej_spec.model,
            motive_ok.h_J_per_kg,
            motive_ok.P_Pa,
            suction_h,
            p_evap,
            p_cond,
            PARAMS,
        )
        is None
    )
    # Générateur trop froid : P_out(1e-4) <= P_cond, preuve complète.
    t_cold = 60.0 + C_TO_K
    motive_cold = DEFAULT_BACKEND.state("T", t_cold, "Q", 1.0)
    assert (
        _infeasibility_proof_reason(
            ej_spec.model,
            motive_cold.h_J_per_kg,
            motive_cold.P_Pa,
            suction_h,
            p_evap,
            p_cond,
            PARAMS,
        )
        == NO_ROOT_REASON
    )


def test_not_converged_never_mapped_to_infeasible_without_proof(monkeypatch) -> None:
    """Échec réseau sans preuve aux bornes : not_converged, jamais infeasible.

    Le spike est remplacé par un échec sec sur des paramètres
    faisables : les évaluations directes aux bornes ne prouvent rien
    au nominal, l'enveloppe doit donc retourner ``not_converged`` avec
    la raison du réseau, sans aucun nombre.
    """

    def _fake_tespy(conditions, params):
        return TespySteamJetResult(
            status="not_converged",
            reason="TESPy solver did not converge (simulated)",
            cop=None,
            thermal_input_power_W=None,
            electric_power_W=None,
            condenser_duty_W=None,
            m_motive_kg_per_s=None,
            m_suction_kg_per_s=None,
            w_entrainment_ratio=None,
            state_points=(),
            ejector_point=None,
        )

    monkeypatch.setattr(
        "r718_cycles.cycles.steam_jet_tespy.run_steam_jet_tespy", _fake_tespy
    )
    registered = TOPOLOGIES["steam_jet_single"].run(_nominal_cond(), PARAMS)
    assert registered.status == "not_converged"
    assert registered.reason == "TESPy solver did not converge (simulated)"
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}
