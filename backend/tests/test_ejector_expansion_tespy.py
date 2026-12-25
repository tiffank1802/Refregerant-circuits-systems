"""Parité du ``ejector_expansion`` enregistré (réseau TESPy C1 V1) avec la maison.

Le ``ejector_expansion`` du registre est résolu par le réseau TESPy
C1 V1 (``cycles_tespy/c1_precompression.py``) via l'enveloppe
``cycles/ejector_expansion_tespy.py`` ; les branches maison
(``cycles/ejector_expansion.py`` HEM, ``cycles/_ejector_expansion_elbel.py``
Elbel) restent les références de parité, appelées directement ici.

Pompe primaire : le réseau V1 l'impose (``pump_pr > 1`` exigé par
TESPy), la maison n'en a pas. Pour cette topologie elle est ramenée à
``pump_pr = 1 + 1e-6`` (quasi-no-op numérique ; puissance mesurée
~1e-9 W, non rapportée). Écarts mesurés à la construction avec ce
réglage : COP/w/p_d à ~1e-9 (HEM, 5/45 et 10/35 °C) et COP Elbel à
2,3e-8 (5/45 °C) ; aires de sortie de tuyère et de mélange + vitesses
à ≤ 2,4e-8 relatif. L'aire de col (E13/E14 : flux massique maximal
isentropique depuis l'état moteur) reste à 1,4e-4 (10/35 °C) et
4,2e-4 (5/45 °C) relatif : au bord de saturation du liquide moteur,
le maximum de flux est extrêmement sensible à l'état d'arrêt moteur
(flashing dès la détente), et la perturbation résiduelle de la pompe
(Δh ~1e-5 J/kg) suffit à déplacer G_max de cet ordre — mécanisme
mesuré, non retouché. À ``pump_pr = 1,05`` le même mécanisme déplaçait
l'aire de col d'un facteur ~7 (sous-refroidissement moteur) sans
affecter ni COP ni les autres aires au-delà de ~1e-5. Tolérances des
tests : 1e-6 pour COP/w/p_d et aires hors col, 1e-3 pour l'aire de
col et ses rapports (marge ≥ 2 sur les valeurs mesurées).
"""

from __future__ import annotations

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.ejector_expansion import run_ejector_expansion as run_house
from r718_cycles.cycles.ejector_expansion_tespy import (
    run_ejector_expansion_tespy_cycle,
)
from r718_cycles.types import Conditions

HEM_PARAMS: dict[str, float] = {
    "eta_is": 0.7,  # fixture — TODO: verify source
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
}
ELBEL_PARAMS: dict[str, float] = {
    "eta_is": 0.7,  # fixture — TODO: verify source
    "eta_elbel": 0.65,  # fixture — TODO: verify source
    "ejector_model": 1.0,
}


def test_registry_serves_tespy_wrapper() -> None:
    assert TOPOLOGIES["ejector_expansion"].run is run_ejector_expansion_tespy_cycle


def test_registered_hem_matches_house_10_35() -> None:
    """HEM enregistré (TESPy V1) vs maison à 10/35 °C (point C1a)."""
    conditions = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
    house = run_house(conditions, HEM_PARAMS)
    registered = TOPOLOGIES["ejector_expansion"].run(conditions, HEM_PARAMS)
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-6)
    assert registered.diagnostics["w_entrainment_ratio"] == pytest.approx(
        house.diagnostics["w_entrainment_ratio"], rel=1e-6
    )
    assert registered.diagnostics["ejector_discharge_pressure_Pa"] == pytest.approx(
        house.diagnostics["ejector_discharge_pressure_Pa"], rel=1e-6
    )
    # Contrat : mêmes points contigus, rôles et libellés que la maison.
    assert [sp.id for sp in registered.state_points] == list(range(1, 10))
    assert [(sp.role, sp.label) for sp in registered.state_points] == [
        (sp.role, sp.label) for sp in house.state_points
    ]
    # Bilan d'énergie (la pompe quasi nulle est incluse par le réseau).
    assert registered.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + registered.electric_power_W, rel=1e-6
    )
    # Pompe en quasi-no-op : ni avertissement ni puissance rapportée.
    assert not any("motive pump" in w for w in registered.warnings)
    assert "motive_pump_power_W" not in registered.diagnostics
    assert registered.diagnostics["compressor_power_W"] == pytest.approx(
        registered.electric_power_W, rel=1e-6
    )


def test_registered_hem_areas_match_house_5_45() -> None:
    """Parité des aires HEM à 5/45 °C : ≤2,4e-8 hors col, col à 4,2e-4.

    L'aire de col vient du flux massique maximal isentropique
    (E13/E14) depuis l'état moteur : au bord de saturation, ce
    maximum est amplifié vis-à-vis de la perturbation résiduelle de
    la pompe (voir le docstring du module). Tolérance col : 1e-3.
    """
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    house = run_house(conditions, HEM_PARAMS)
    registered = TOPOLOGIES["ejector_expansion"].run(conditions, HEM_PARAMS)
    assert house.status == registered.status == "ok"
    for key in (
        "nozzle_exit_area_m2",
        "mixing_area_m2",
        "nozzle_exit_velocity_m_per_s",
        "mixing_velocity_m_per_s",
    ):
        assert registered.diagnostics[key] == pytest.approx(
            house.diagnostics[key], rel=1e-6
        ), key
    for key in (
        "throat_area_m2",
        "nozzle_exit_to_throat_area_ratio",
        "mixing_to_throat_area_ratio",
    ):
        assert registered.diagnostics[key] == pytest.approx(
            house.diagnostics[key], rel=1e-3
        ), key


def test_registered_elbel_matches_house_5_45() -> None:
    """Elbel enregistré (TESPy V1) vs branche maison ``brentq`` à 5/45 °C."""
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    house = run_house(conditions, ELBEL_PARAMS)
    registered = TOPOLOGIES["ejector_expansion"].run(conditions, ELBEL_PARAMS)
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-6)
    assert registered.diagnostics["w_entrainment_ratio"] == pytest.approx(
        house.diagnostics["w_entrainment_ratio"], rel=1e-6
    )
    assert [sp.id for sp in registered.state_points] == list(range(1, 10))
    assert [(sp.role, sp.label) for sp in registered.state_points] == [
        (sp.role, sp.label) for sp in house.state_points
    ]
    assert registered.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + registered.electric_power_W, rel=1e-6
    )
    assert any("Elbel0DEjector" in w for w in registered.warnings)
    assert not any("motive pump" in w for w in registered.warnings)


@pytest.mark.parametrize(
    "params",
    [
        {},  # eta_is manquant
        {"eta_is": 0.7},  # rendements HEM manquants (modèle par défaut)
        {"eta_is": 0.7, "eta_elbel": 0.65, "ejector_model": 2.0},  # sélecteur hors plage
        {"eta_is": 0.7, "ejector_model": 1.0},  # eta_elbel manquant
        {"eta_is": 1.5, "eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9},
    ],
)
def test_registered_failures_without_numbers(params: dict[str, float]) -> None:
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    result = TOPOLOGIES["ejector_expansion"].run(conditions, params)
    assert result.status == "infeasible"
    assert result.cop is None
    assert result.state_points == ()
    assert result.diagnostics == {}


def test_registered_below_triple_point() -> None:
    conditions = Conditions(T_evap_K=260.0, T_cond_K=318.15, Q_evap_W=1000.0)
    result = TOPOLOGIES["ejector_expansion"].run(conditions, HEM_PARAMS)
    assert result.status == "out_of_domain"
    assert result.cop is None
    assert result.state_points == ()
