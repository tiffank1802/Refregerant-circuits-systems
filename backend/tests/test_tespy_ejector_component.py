"""Composant éjecteur TESPy (P2b) : parité modèle, inverse, domaine, monotonie.

Critères d'acceptation encodés ici (validation P2b) :
1. Monotonie : P_out(w) du modèle HEM est strictement décroissante en
   w sur la plage du projet (vérifiée en grille fine avant écriture du
   composant ; testée ici sur un sous-échantillon dense).
2. Inverse : dans un réseau composant seul, imposer p_out et laisser
   le débit secondaire libre retrouve le w ayant servi à calculer ce
   p_out, depuis une solution précédente éloignée (w=1,0 pour w*=0,1).
   Tolérance énoncée : erreur relative <= 1e-3 après le solve inverse
   et un solve de polissage (TESPy 0.12.4 réutilise la solution
   précédente comme valeurs initiales).
3. Mauvais départs : TESPy 0.12.4 ne récupère PAS quand le résidu lève
   ``EjectorModelDomainError`` pendant les itérations (départ à froid :
   les itérés génériques rendent le débit secondaire négatif) :
   l'exception se propage hors de ``solve()`` après journalisation et
   réessaies internes. Ce comportement réel est asserté, pas supposé.
4. Réévaluation : après convergence, ``model_at_solution()`` ne
   retourne un point que si le modèle répond ``ok`` à la solution.
"""

from __future__ import annotations

import pytest
from tespy.components import Sink, Source
from tespy.connections import Connection
from tespy.networks import Network
from tespy.tools.helpers import TESPyComponentError

from r718_cycles.components.ejector_models import HemConstantPressureEjector
from r718_cycles.components.ejector_tespy import EjectorModelDomainError
from r718_cycles.components.ejector_tespy import HemConstantPressureEjector as TespyEjector
from r718_cycles.props import DEFAULT_BACKEND as props

# Fixtures existantes des tests éjecteur — TODO: verify source.
ETAS = {"eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9}
T_EVAP_K = 283.15  # 10 °C
T_COND_K = 308.15  # 35 °C
M_PRIMARY = 0.001  # kg/s


def _direct_point(w: float, t_evap_k: float = T_EVAP_K, t_cond_k: float = T_COND_K):
    """Point direct du modèle maison aux entrées saturées du réseau de test."""
    primary = props.state("T", t_cond_k, "Q", 0.0)
    secondary = props.state("T", t_evap_k, "Q", 1.0)
    return HemConstantPressureEjector().evaluate_point(
        props,
        primary.h_J_per_kg,
        primary.P_Pa,
        secondary.h_J_per_kg,
        secondary.P_Pa,
        w,
        ETAS,
    )


def _build_network(m_secondary: float | None, *, with_etas: bool = True):
    """Réseau minimal composant seul : deux sources, un puits, unités SI."""
    network = Network(iterinfo=False)
    network.units.set_defaults(
        temperature="K",
        pressure="Pa",
        enthalpy="J/kg",
        power="W",
        heat="W",
        mass_flow="kg/s",
    )
    ejector = TespyEjector("ejector")
    if with_etas:
        ejector.set_attr(**ETAS)
    primary_conn = Connection(Source("primary"), "out1", ejector, "in1", label="pri")
    secondary_conn = Connection(Source("secondary"), "out1", ejector, "in2", label="sec")
    outlet_conn = Connection(ejector, "out1", Sink("outlet"), "in1", label="out")
    network.add_conns(primary_conn, secondary_conn, outlet_conn)
    primary_conn.set_attr(T=T_COND_K, x=0.0, fluid={"water": 1.0}, m=M_PRIMARY)
    secondary_conn.set_attr(T=T_EVAP_K, x=1.0, m=m_secondary)
    return network, ejector, primary_conn, secondary_conn, outlet_conn


def test_pout_monotonic_decreasing_over_project_range() -> None:
    """P_out(w) strictement décroissante : le solve inverse est bien posé."""
    import math

    ws = [10 ** (-3 + i * math.log10(2000) / 14) for i in range(15)]
    for t_evap_c, t_cond_c in ((5.0, 25.0), (10.0, 35.0), (15.0, 45.0)):
        pressures = []
        for w in ws:
            point = _direct_point(w, t_evap_c + 273.15, t_cond_c + 273.15)
            assert point.status == "ok"
            pressures.append(point.P_out_Pa)
        assert all(a > b for a, b in zip(pressures, pressures[1:], strict=False))


def test_forward_solve_matches_direct_model_and_validates_at_solution() -> None:
    """Solve direct : parité exacte avec le modèle, réévaluation ``ok``."""
    network, ejector, _c_pri, _c_sec, c_out = _build_network(0.1 * M_PRIMARY)
    network.solve("design")
    assert network.converged
    direct = _direct_point(0.1)
    assert c_out.p.val_SI == pytest.approx(direct.P_out_Pa, rel=1e-9)
    assert c_out.h.val_SI == pytest.approx(direct.outlet_state.h_J_per_kg, rel=1e-9)
    assert c_out.m.val_SI == pytest.approx(M_PRIMARY * 1.1, rel=1e-12)
    assert ejector.w.val_SI == pytest.approx(0.1, rel=1e-9)
    # Critère 4 : la réévaluation à la solution répond ok et cohérente.
    point = ejector.model_at_solution()
    assert point.status == "ok"
    assert point.P_out_Pa == pytest.approx(c_out.p.val_SI, rel=1e-9)


def test_inverse_solve_recovers_w_from_distant_warm_guess() -> None:
    """Inverse : p_out imposée, débit secondaire libre, tolérance rel. 1e-3."""
    network, _ej, c_pri, c_sec, c_out = _build_network(M_PRIMARY)  # guess w = 1.0
    network.solve("design")
    assert network.converged
    target_w = 0.1
    c_sec.set_attr(m=None)
    c_out.set_attr(p=_direct_point(target_w).P_out_Pa)
    network.solve("design")
    network.solve("design")  # polissage depuis la solution précédente
    assert network.converged
    recovered_w = c_sec.m.val_SI / c_pri.m.val_SI
    assert recovered_w == pytest.approx(target_w, rel=1e-3)


def test_inverse_from_cold_start_raises_and_does_not_recover() -> None:
    """Critère 3 : départ à froid -> le résidu lève, TESPy propage (pas de reprise)."""
    network, ejector, _c_pri, _c_sec, c_out = _build_network(None)
    c_out.set_attr(p=_direct_point(0.1).P_out_Pa)
    with pytest.raises(EjectorModelDomainError):
        network.solve("design")
    # Critère 4 (faces négative) : aux valeurs courantes désastreuses,
    # la réévaluation ne retourne pas un point « ok » fabriqué.
    with pytest.raises(EjectorModelDomainError):
        ejector.model_at_solution()


def test_missing_eta_raises_component_error() -> None:
    """Sans les rendements requis, le pré-traitement refuse de résoudre."""
    network, _ej, _c_pri, _c_sec, _c_out = _build_network(0.0001, with_etas=False)
    with pytest.raises(TESPyComponentError):
        network.solve("design")
