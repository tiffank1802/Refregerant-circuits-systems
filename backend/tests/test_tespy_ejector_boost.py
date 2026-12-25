"""Réseau TESPy hybride compresseur + éjecteur et parité avec la maison.

Le ``ejector_boost`` du registre est résolu par le réseau TESPy
(``cycles_tespy/ejector_boost_ref.py`` : générateur, évaporateur,
éjecteur HEM à pression constante, compresseur, condenseur, division
du condensat entre pompe de retour et détendeur) via l'enveloppe
``cycles/ejector_boost_tespy.py`` ; le cycle maison
(``cycles/ejector_boost.py``) reste la référence de parité, inchangé
et appelé directement ici. Le taux d'entraînement n'est imposé nulle
part : il sort des bilans du réseau, fermés par la pression
intermédiaire imposée en sortie d'éjecteur.

Écarts mesurés à la construction (grille de 162 cellules : Te
5/10/20 °C × Tcond 35/45/60 °C × Tgen 90/120/180 °C × exposant de
P_mid 0,3/0,5/0,7 × surchauffe 0/30 K, rendements fixture) : aucune
cellule ``ok`` des deux côtés ne diverge — la recherche maison y
trouve toujours une racine unique (``n_roots`` = 1) — COP électrique
relatif ≤ 1,9e-6, ``w`` absolu ≤ 5,1e-9, températures d'état
≤ 7,5e-5 K, diagnostics relatifs ≤ 1,2e-7, puissance pompe relative
≤ 2,2e-4 (grandeur auxiliaire très faible). Les diagnostics maison
de comptage de recherche (``w_solver_iterations``, ``n_roots``) n'ont
pas d'équivalent réseau et sont absents côté TESPy, sans valeur de
remplacement synthétisée. Aux bords, les cellules sans racine
(générateur trop froid) et la cellule extrême à entrée compresseur
humide (350 °C) sont ``infeasible`` des deux côtés, la raison réseau
étant alors une preuve directe aux bornes de recherche plutôt que le
texte de balayage maison. Tolérances des tests : COP 1e-5 relatif,
bilans et diagnostics 1e-6 relatif (pompe 1e-3), T 1e-3 K absolu,
``w`` 1e-7 absolu (marges larges sur les valeurs mesurées). Aucune
valeur n'est ajustée pour faire passer un test.
"""

from __future__ import annotations

import pytest

from r718_cycles.components.ejector import HEM_WARNING
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.ejector_boost import (
    HYBRID_COP_WARNING,
    WET_REASON,
    run_ejector_boost as run_house,
)
from r718_cycles.cycles.ejector_boost_tespy import (
    TESPY_EJECTOR_BOOST_WARNING,
    _infeasibility_proof_reason,
    run_ejector_boost_tespy_cycle,
)
from r718_cycles.cycles_tespy.ejector_boost_ref import (
    WET_COMPRESSION_REASON,
    TespyEjectorBoostResult,
    run_ejector_boost_tespy,
)
from r718_cycles.cycles_tespy.intercooler_common import liquid_compressor_inlet
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions

C_TO_K = 273.15
PARAMS: dict[str, float] = {
    "eta_is": 0.7,  # fixture — TODO: verify source
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
    "eta_pump": 0.7,  # fixture — TODO: verify source
    "T_gen_K": 120.0 + C_TO_K,
}


def _p_mid(t_evap_c: float, t_cond_c: float, exponent: float = 0.5) -> float:
    cond = Conditions.from_celsius(
        t_evap_c=t_evap_c, t_cond_c=t_cond_c, q_evap_w=1000.0
    )
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    return p_evap * (p_cond / p_evap) ** exponent


P_MID_NOMINAL = _p_mid(5.0, 45.0)
FULL_PARAMS: dict[str, float] = {**PARAMS, "P_mid_Pa": P_MID_NOMINAL}
SPIKE_PARAMS: dict[str, float] = dict(FULL_PARAMS)


def _nominal_cond() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


def _assert_same_result(registered, house) -> None:
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-5)
    assert registered.thermal_input_power_W == pytest.approx(
        house.thermal_input_power_W, rel=1e-6
    )
    assert registered.electric_power_W == pytest.approx(
        house.electric_power_W, rel=1e-6
    )
    assert registered.condenser_duty_W == pytest.approx(
        house.condenser_duty_W, rel=1e-6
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
    assert registered.stage_pressure_ratios == pytest.approx(
        house.stage_pressure_ratios, rel=1e-9
    )
    assert registered.stage_discharge_temperatures_K == pytest.approx(
        house.stage_discharge_temperatures_K, abs=1e-3
    )
    assert registered.stage_suction_volume_flows_m3_per_s == pytest.approx(
        house.stage_suction_volume_flows_m3_per_s, rel=1e-6
    )
    assert [(sp.role, sp.label) for sp in registered.state_points] == [
        (sp.role, sp.label) for sp in house.state_points
    ]
    assert [sp.id for sp in registered.state_points] == list(range(1, 10))
    for got, expected in zip(registered.state_points, house.state_points, strict=True):
        assert got.T_K == pytest.approx(expected.T_K, abs=1e-3)
        assert got.h_J_per_kg == pytest.approx(
            expected.h_J_per_kg, rel=1e-5, abs=1.0
        )
        if expected.x is None:
            assert got.x is None
        else:
            assert got.x == pytest.approx(expected.x, rel=1e-6, abs=1e-9)
    # Comptages de la recherche maison : aucun équivalent réseau, et
    # surtout aucune valeur synthétisée à leur place.
    assert set(registered.diagnostics) == set(house.diagnostics) - {
        "w_solver_iterations",
        "n_roots",
    }
    assert "w_solver_iterations" not in registered.diagnostics
    assert "n_roots" not in registered.diagnostics
    for key, expected in house.diagnostics.items():
        if key in ("w_solver_iterations", "n_roots"):
            continue
        # Pompe : grandeur auxiliaire très faible, écart relatif
        # mesuré jusqu'à 2,2e-4 sur la grille ; le bilan d'énergie
        # global ci-dessous la contraint à 1e-6 près.
        tol = 1e-3 if key == "pump_power_W" else 1e-6
        assert registered.diagnostics[key] == pytest.approx(expected, rel=tol), key


def test_spike_balances_scaling_guards_and_model_at_solution() -> None:
    """Spike nominal : bilan global, échelle linéaire, gardes, modèle à la solution."""
    cond = _nominal_cond()
    base = run_ejector_boost_tespy(cond, SPIKE_PARAMS)
    assert base.status == "ok", base.reason
    assert base.ejector_point is not None and base.ejector_point.status == "ok"
    # Fermeture satisfaite à la solution : la décharge du modèle égale
    # la pression intermédiaire imposée sur la connexion de sortie.
    assert base.ejector_point.P_out_Pa == pytest.approx(P_MID_NOMINAL, rel=1e-6)
    # Bilan d'énergie global du réseau bouclé.
    assert base.condenser_duty_W == pytest.approx(
        cond.Q_evap_W + base.thermal_input_power_W + base.electric_power_W,
        rel=1e-6,
    )
    assert base.cop == pytest.approx(
        cond.Q_evap_W / base.electric_power_W, rel=1e-12
    )
    assert base.electric_power_W == pytest.approx(
        base.compressor_power_W + base.pump_power_W, rel=1e-12
    )
    assert base.w_entrainment_ratio == pytest.approx(
        base.m_suction_kg_per_s / base.m_motive_kg_per_s, rel=1e-12
    )
    assert base.m_compressor_kg_per_s == pytest.approx(
        base.m_motive_kg_per_s + base.m_suction_kg_per_s, rel=1e-12
    )
    assert 0.0 < base.w_entrainment_ratio < 1.0
    # Gardes du helper commun sur la solution résolue : rien à signaler.
    assert (
        liquid_compressor_inlet(
            base.state_points,
            frozenset({"evap_outlet", "gen_outlet", "ejector_outlet"}),
        )
        is None
    )
    assert [sp.id for sp in base.state_points] == [1, 2, 5, 6, 7, 8, 9]
    bigger = run_ejector_boost_tespy(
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
    assert TOPOLOGIES["ejector_boost"].run is run_ejector_boost_tespy_cycle


def test_nominal_matches_house() -> None:
    cond = _nominal_cond()
    house = run_house(cond, FULL_PARAMS)
    registered = TOPOLOGIES["ejector_boost"].run(cond, FULL_PARAMS)
    _assert_same_result(registered, house)
    assert registered.cop_basis == "hybrid"
    assert registered.topology_id == "ejector_boost"
    assert TESPY_EJECTOR_BOOST_WARNING in registered.warnings
    assert HEM_WARNING in registered.warnings
    assert HYBRID_COP_WARNING in registered.warnings
    assert registered.condenser_duty_W == pytest.approx(
        cond.Q_evap_W
        + registered.thermal_input_power_W
        + registered.electric_power_W,
        rel=1e-6,
    )
    assert registered.diagnostics["cop_thermal"] == pytest.approx(
        cond.Q_evap_W / registered.thermal_input_power_W, rel=1e-12
    )
    assert registered.diagnostics["w_entrainment_ratio"] == pytest.approx(
        registered.mass_flows_kg_per_s["suction"]
        / registered.mass_flows_kg_per_s["motive"],
        rel=1e-9,
    )
    assert registered.diagnostics["nozzle_exit_quality"] == pytest.approx(
        registered.state_points[2].x, rel=1e-9
    )
    assert registered.diagnostics["compressor_inlet_superheat_K"] >= -1e-6


def test_motive_superheat_matches_house() -> None:
    cond = _nominal_cond()
    params = {**FULL_PARAMS, "motive_superheat_K": 20.0}
    house = run_house(cond, params)
    registered = TOPOLOGIES["ejector_boost"].run(cond, params)
    _assert_same_result(registered, house)
    assert registered.state_points[1].T_K == pytest.approx(
        PARAMS["T_gen_K"] + 20.0, rel=1e-9
    )
    assert registered.state_points[1].x is None


@pytest.mark.parametrize(
    ("te_c", "tc_c", "tg_c", "exponent", "superheat"),
    [
        (5.0, 45.0, 120.0, 0.5, 0.0),
        (10.0, 35.0, 90.0, 0.3, 0.0),
        (20.0, 60.0, 150.0, 0.7, 30.0),
        (5.0, 35.0, 70.0, 0.5, 0.0),  # moteur faible, w petit
        (10.0, 60.0, 180.0, 0.7, 0.0),
    ],
)
def test_registered_matches_house_grid(
    te_c: float, tc_c: float, tg_c: float, exponent: float, superheat: float
) -> None:
    cond = Conditions.from_celsius(t_evap_c=te_c, t_cond_c=tc_c, q_evap_w=1000.0)
    params = {
        **PARAMS,
        "T_gen_K": tg_c + C_TO_K,
        "P_mid_Pa": _p_mid(te_c, tc_c, exponent),
        "motive_superheat_K": superheat,
    }
    house = run_house(cond, params)
    registered = TOPOLOGIES["ejector_boost"].run(cond, params)
    _assert_same_result(registered, house)


@pytest.mark.parametrize("tg_c", [25.0, 30.0])
def test_registered_no_root_proven_at_lower_bound(tg_c: float) -> None:
    """Générateur trop froid : preuve directe ``P_out(1e-3) <= P_mid``."""
    cond = _nominal_cond()
    params = {**FULL_PARAMS, "T_gen_K": tg_c + C_TO_K}
    house = run_house(cond, params)
    registered = TOPOLOGIES["ejector_boost"].run(cond, params)
    assert house.status == registered.status == "infeasible"
    assert (house.reason or "").startswith(
        "no entrainment-ratio root in (1e-3, 10] satisfying P_out(w) = P_mid"
    )
    assert (registered.reason or "").startswith(
        "no entrainment-ratio root in (0.001, 10.0] satisfying "
        "P_out(w) = P_mid"
    )
    assert "already at or below" in (registered.reason or "")
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}


def test_registered_wet_compressor_inlet_matches_house() -> None:
    """Cellule extrême 350 °C : entrée compresseur humide prouvée aux bornes."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=350.0, q_evap_w=1000.0)
    params = {
        **PARAMS,
        "T_gen_K": 350.0 + C_TO_K,
        "P_mid_Pa": _p_mid(5.0, 350.0, 2.0 / 3.0),
    }
    house = run_house(cond, params)
    registered = TOPOLOGIES["ejector_boost"].run(cond, params)
    assert house.status == registered.status == "infeasible"
    assert house.reason == registered.reason == WET_REASON
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}


def test_spike_extreme_wet_is_not_converged_without_numbers() -> None:
    """Spike seul à 350 °C : échec réseau converti en statut, jamais en nombre."""
    cond = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=350.0, q_evap_w=1000.0)
    params = {
        **SPIKE_PARAMS,
        "T_gen_K": 350.0 + C_TO_K,
        "P_mid_Pa": _p_mid(5.0, 350.0, 2.0 / 3.0),
    }
    res = run_ejector_boost_tespy(cond, params)
    assert res.status == "not_converged"
    assert res.cop is None
    assert res.state_points == ()
    assert res.ejector_point is None


def test_registered_generator_below_p_mid() -> None:
    """P_gen <= P_mid : même garde, même raison que la maison."""
    cond = _nominal_cond()
    params = {**FULL_PARAMS, "T_gen_K": 20.0 + C_TO_K}
    house = run_house(cond, params)
    registered = TOPOLOGIES["ejector_boost"].run(cond, params)
    assert house.status == registered.status == "infeasible"
    assert registered.reason == house.reason


@pytest.mark.parametrize("which", ["below_evap", "at_cond", "above_cond"])
def test_registered_p_mid_out_of_bounds_matches_house(which: str) -> None:
    cond = _nominal_cond()
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(cond.T_cond_K)
    p_mid = {
        "below_evap": 0.9 * p_evap,
        "at_cond": p_cond,
        "above_cond": 1.1 * p_cond,
    }[which]
    params = {**FULL_PARAMS, "P_mid_Pa": p_mid}
    house = run_house(cond, params)
    registered = TOPOLOGIES["ejector_boost"].run(cond, params)
    assert house.status == registered.status == "infeasible"
    assert registered.reason == house.reason
    assert "P_mid_Pa" in (registered.reason or "")


@pytest.mark.parametrize(
    "missing",
    ["eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump", "T_gen_K", "P_mid_Pa"],
)
def test_registered_missing_parameters_match_house(missing: str) -> None:
    cond = _nominal_cond()
    params = {k: v for k, v in FULL_PARAMS.items() if k != missing}
    house = run_house(cond, params)
    registered = TOPOLOGIES["ejector_boost"].run(cond, params)
    assert house.status == registered.status == "infeasible"
    assert registered.reason == house.reason
    assert missing in (registered.reason or "")


def test_registered_below_triple_point() -> None:
    cond = Conditions(T_evap_K=250.0, T_cond_K=318.15, Q_evap_W=1000.0)
    house = run_house(cond, FULL_PARAMS)
    registered = TOPOLOGIES["ejector_boost"].run(cond, FULL_PARAMS)
    assert house.status == registered.status == "out_of_domain"
    assert registered.cop is None
    assert registered.state_points == ()
    cold_gen = {**FULL_PARAMS, "T_gen_K": 250.0}
    house2 = run_house(_nominal_cond(), cold_gen)
    registered2 = TOPOLOGIES["ejector_boost"].run(_nominal_cond(), cold_gen)
    assert house2.status == registered2.status == "out_of_domain"
    assert registered2.reason == house2.reason


def test_infeasibility_proof_helper_boundaries() -> None:
    """La preuve aux bornes : racine absente, racine humide, ou aucune preuve."""
    from r718_cycles.components.ejector_models import resolve_ejector_model

    cond = _nominal_cond()
    ej_spec, reason = resolve_ejector_model(FULL_PARAMS)
    assert reason is None and ej_spec is not None
    p_evap = DEFAULT_BACKEND.saturation_pressure(cond.T_evap_K)
    suction_h = DEFAULT_BACKEND.state("T", cond.T_evap_K, "Q", 1.0).h_J_per_kg
    hg_mid = DEFAULT_BACKEND.state("P", P_MID_NOMINAL, "Q", 1.0).h_J_per_kg

    def _proof(motive, p_mid, hg, wet=False):
        return _infeasibility_proof_reason(
            ej_spec.model,
            motive.h_J_per_kg,
            motive.P_Pa,
            suction_h,
            p_evap,
            p_mid,
            hg,
            FULL_PARAMS,
            wet_converged=wet,
        )

    motive_ok = DEFAULT_BACKEND.state("T", PARAMS["T_gen_K"], "Q", 1.0)
    # Cas faisable nominal : les bornes encadrent une racine sèche,
    # la preuve retourne None (l'échec réseau resterait not_converged).
    assert _proof(motive_ok, P_MID_NOMINAL, hg_mid) is None
    # Générateur trop froid : P_out(1e-3) <= P_mid, preuve borne basse.
    motive_cold = DEFAULT_BACKEND.state("T", 30.0 + C_TO_K, "Q", 1.0)
    cold_reason = _proof(motive_cold, P_MID_NOMINAL, hg_mid)
    assert cold_reason is not None and "already at or below" in cold_reason
    # Borne haute : pression cible artificielle sous P_out(10), la
    # preuve retourne la branche « encore au-dessus à w = 10 ».
    high_reason = _proof(motive_ok, 800.0, hg_mid)
    assert high_reason is not None and "still above" in high_reason

    # Cellule humide extrême : les deux enthalpies aux bornes sont
    # sous hg(P_mid), toute racine serait humide.
    cond350 = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=350.0, q_evap_w=1000.0)
    p_mid350 = _p_mid(5.0, 350.0, 2.0 / 3.0)
    motive350 = DEFAULT_BACKEND.state("T", 350.0 + C_TO_K, "Q", 1.0)
    hg350 = DEFAULT_BACKEND.state("P", p_mid350, "Q", 1.0).h_J_per_kg
    assert (
        _infeasibility_proof_reason(
            ej_spec.model,
            motive350.h_J_per_kg,
            motive350.P_Pa,
            suction_h,
            p_evap,
            p_mid350,
            hg350,
            FULL_PARAMS,
            wet_converged=False,
        )
        == WET_REASON
    )
    # Route « convergée humide encadrée » isolée : seuil hg artificiel
    # entre les deux enthalpies aux bornes — sans convergence humide
    # signalée, aucune preuve ; avec, la racine unique encadrée est
    # nécessairement la racine humide convergée.
    assert _proof(motive_ok, P_MID_NOMINAL, 2_650_000.0, wet=False) is None
    assert _proof(motive_ok, P_MID_NOMINAL, 2_650_000.0, wet=True) == WET_REASON


def _fake_failure(reason: str):
    def _fake(conditions, params):
        return TespyEjectorBoostResult(
            status="not_converged",
            reason=reason,
            cop=None,
            thermal_input_power_W=None,
            electric_power_W=None,
            compressor_power_W=None,
            pump_power_W=None,
            condenser_duty_W=None,
            m_motive_kg_per_s=None,
            m_suction_kg_per_s=None,
            m_compressor_kg_per_s=None,
            w_entrainment_ratio=None,
            state_points=(),
            ejector_point=None,
        )

    return _fake


def test_not_converged_never_mapped_to_infeasible_without_proof(monkeypatch) -> None:
    """Échec réseau sans preuve aux bornes : not_converged, jamais infeasible.

    Le spike est remplacé par un échec sec sur des paramètres
    faisables : les évaluations directes aux bornes ne prouvent rien
    au nominal, l'enveloppe doit donc retourner ``not_converged`` avec
    la raison du réseau, sans aucun nombre.
    """
    monkeypatch.setattr(
        "r718_cycles.cycles.ejector_boost_tespy.run_ejector_boost_tespy",
        _fake_failure("TESPy solver did not converge (simulated)"),
    )
    registered = TOPOLOGIES["ejector_boost"].run(_nominal_cond(), FULL_PARAMS)
    assert registered.status == "not_converged"
    assert registered.reason == "TESPy solver did not converge (simulated)"
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}


def test_converged_wet_inlet_proven_infeasible_when_bracketed(monkeypatch) -> None:
    """Solution convergée humide encadrée aux bornes : infeasible prouvé.

    Le spike simulé rapporte une garde d'entrée humide sur des
    paramètres faisables par ailleurs : les bornes encadrent une
    racine unique (P_out décroît), qui est donc nécessairement la
    racine humide convergée — la preuve autorise ``infeasible`` avec
    la raison maison, sans aucun nombre.
    """
    monkeypatch.setattr(
        "r718_cycles.cycles.ejector_boost_tespy.run_ejector_boost_tespy",
        _fake_failure(
            "TESPy solution rejected: compressor inlet at point 5 is not "
            f"vapour (x=0.5); {WET_COMPRESSION_REASON}"
        ),
    )
    registered = TOPOLOGIES["ejector_boost"].run(_nominal_cond(), FULL_PARAMS)
    assert registered.status == "infeasible"
    assert registered.reason == WET_REASON
    assert registered.cop is None
    assert registered.state_points == ()
    assert registered.diagnostics == {}
