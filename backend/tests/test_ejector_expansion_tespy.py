"""Parité du ``ejector_expansion`` enregistré (réseau TESPy C1 V1) avec la maison.

Le ``ejector_expansion`` du registre est résolu par le réseau TESPy
C1 V1 (``cycles_tespy/c1_precompression.py``) via l'enveloppe
``cycles/ejector_expansion_tespy.py`` ; les branches maison
(``cycles/ejector_expansion.py`` HEM, ``cycles/_ejector_expansion_elbel.py``
Elbel) restent les références de parité, appelées directement ici.

Écarts mesurés à la construction (grille Te 5–20 °C × Tc 35–60 °C,
eta_is = 0,7, Q = 1 kW, rendements fixtures du dépôt) : COP relatif
≤ 1,7e-6 (HEM) et ≤ 6,9e-7 (Elbel), w ≤ 5,2e-7 ; avec la pompe
primaire ramenée à ``pr = 1 + 1e-6`` le résidu tombe à ≤ 1e-9 (HEM) :
l'écart vient du montage primaire imposé par le réseau V1 (pompe
absente chez la maison), pas du modèle d'éjecteur. Aux extrêmes
(Tc 90–100 °C, eta_diffuser bas) l'écart COP atteint ~7e-6, toujours
expliqué par la pompe (part ≤ 2,7e-6 de la puissance électrique).
Tolérance des tests : 1e-5 relatif (marge ~10× sur les points testés).
Aucune valeur n'est ajustée pour faire passer un test.
"""

from __future__ import annotations

import pytest

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.ejector_expansion import run_ejector_expansion as run_house
from r718_cycles.cycles.ejector_expansion_tespy import (
    MOTIVE_PUMP_WARNING,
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
    assert registered.cop == pytest.approx(house.cop, rel=1e-5)
    assert registered.diagnostics["w_entrainment_ratio"] == pytest.approx(
        house.diagnostics["w_entrainment_ratio"], rel=1e-5
    )
    assert registered.diagnostics["ejector_discharge_pressure_Pa"] == pytest.approx(
        house.diagnostics["ejector_discharge_pressure_Pa"], rel=1e-5
    )
    # Contrat : mêmes points contigus, rôles et libellés que la maison.
    assert [sp.id for sp in registered.state_points] == list(range(1, 10))
    assert [(sp.role, sp.label) for sp in registered.state_points] == [
        (sp.role, sp.label) for sp in house.state_points
    ]
    # Bilan avec pompe comptée dans la puissance électrique.
    assert registered.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + registered.electric_power_W, rel=1e-6
    )
    assert MOTIVE_PUMP_WARNING in registered.warnings
    pump_share = (
        registered.diagnostics["motive_pump_power_W"] / registered.electric_power_W
    )
    assert pump_share < 1e-5  # mesuré ~1,2e-6 à ce point


def test_registered_elbel_matches_house_5_45() -> None:
    """Elbel enregistré (TESPy V1) vs branche maison ``brentq`` à 5/45 °C."""
    conditions = Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)
    house = run_house(conditions, ELBEL_PARAMS)
    registered = TOPOLOGIES["ejector_expansion"].run(conditions, ELBEL_PARAMS)
    assert house.status == registered.status == "ok"
    assert registered.cop == pytest.approx(house.cop, rel=1e-5)
    assert registered.diagnostics["w_entrainment_ratio"] == pytest.approx(
        house.diagnostics["w_entrainment_ratio"], rel=1e-5
    )
    assert [sp.id for sp in registered.state_points] == list(range(1, 10))
    assert [(sp.role, sp.label) for sp in registered.state_points] == [
        (sp.role, sp.label) for sp in house.state_points
    ]
    assert registered.condenser_duty_W == pytest.approx(
        conditions.Q_evap_W + registered.electric_power_W, rel=1e-6
    )
    assert any("Elbel0DEjector" in w for w in registered.warnings)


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
