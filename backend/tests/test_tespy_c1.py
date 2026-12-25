"""C1a : parité du réseau TESPy V1 (retour par détente) avec l'EERC maison.

Critère d'étape : à 10/35 °C et mêmes rendements, le réseau V1
(``run_c1_valve_tespy``) retrouve le taux d'entraînement, le rapport de
pression d'éjecteur et le COP du cycle d'expansion à éjecteur maison
(``run_ejector_expansion``), qui fait foi. Les écarts mesurés à la
construction sont rappelés dans chaque test ; aucune valeur n'est
ajustée pour faire passer un test (règle AGENTS n°9 et décision C1e :
on relève les écarts, on ne retouche pas).
"""

from __future__ import annotations

import pytest

from r718_cycles.cycles.ejector_expansion import run_ejector_expansion
from r718_cycles.cycles_tespy.c1_precompression import run_c1_valve_tespy
from r718_cycles.types import Conditions

# Conditions du test de parité (fixture, comme test_ejector_expansion.py).
C1_CONDITIONS = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)

# Rendements de la maison (fixtures du dépôt, test_ejector_expansion.py).
HOUSE_PARAMS: dict[str, float] = {
    "eta_is": 0.7,  # fixture — TODO: verify source
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
}
# La pompe primaire n'existe pas dans l'EERC maison : pump_pr/pump_eta_s
# sont des fixtures C1 — TODO: verify source (décision D3 : pr=1,05 exposé).
C1_PARAMS: dict[str, float] = {
    **HOUSE_PARAMS,
    "pump_pr": 1.05,
    "pump_eta_s": 0.7,
}


def test_v1_matches_house_eerc_10_35() -> None:
    """Parité C1a : w, p_d/p_evap et COP de V1 identiques à la maison.

    Tolérance 1e-6 (convention de fermeture du dépôt). Écarts mesurés
    à la construction avec pump_pr=1,05 (la maison n'a pas de pompe, son
    primaire est à p_cond) : w -1,4e-7, ratio +8,5e-7, COP -7,3e-7 ;
    avec pump_pr=1+1e-6 l'écart retombe à ~1e-10 (mesuré). Le résidu
    provient du montage primaire, pas du modèle.
    """
    house = run_ejector_expansion(C1_CONDITIONS, HOUSE_PARAMS)
    assert house.status == "ok"
    v1 = run_c1_valve_tespy(C1_CONDITIONS, C1_PARAMS)
    assert v1.status == "ok"
    assert v1.reason is None
    house_w = house.diagnostics["w_entrainment_ratio"]
    house_ratio = house.diagnostics["discharge_to_evap_pressure_ratio"]
    assert v1.entrainment_ratio == pytest.approx(house_w, rel=1e-6)
    assert v1.discharge_to_evap_pressure_ratio == pytest.approx(
        house_ratio, abs=1e-6
    )
    assert v1.cop == pytest.approx(house.cop, rel=1e-6)


def test_v1_energy_balance_closes() -> None:
    """Bilan global : Q_evap + P_compresseur + P_pompe = Q_condenseur (1e-6)."""
    v1 = run_c1_valve_tespy(C1_CONDITIONS, C1_PARAMS)
    assert v1.status == "ok"
    residual = (
        v1.evaporator_duty_W
        + v1.compressor_power_W
        + v1.motive_pump_power_W
        - v1.condenser_duty_W
    )
    assert residual == pytest.approx(0.0, abs=v1.evaporator_duty_W * 1e-6)


def test_missing_pump_pr_returns_status_without_numbers() -> None:
    """Paramètre requis absent : statut infeasible, aucun nombre (règle n°5)."""
    incomplete = {key: value for key, value in C1_PARAMS.items() if key != "pump_pr"}
    v1 = run_c1_valve_tespy(C1_CONDITIONS, incomplete)
    assert v1.status == "infeasible"
    assert v1.reason is not None
    assert "pump_pr" in v1.reason
    assert v1.entrainment_ratio is None
    assert v1.discharge_to_evap_pressure_ratio is None
    assert v1.cop is None
    assert v1.evaporator_duty_W is None
    assert v1.compressor_power_W is None
    assert v1.motive_pump_power_W is None
    assert v1.condenser_duty_W is None
