"""Composant éjecteur TESPy 0D « Elbel » (C1b) : résidu produit, seconde loi.

Critères d'acceptation (C1b, plan accepté) :
1. Forme produit : le résidu ``eta*(h_m - h(p_d,s_m)) - w*(h(p_d,s_s)
   - h_s)`` est vérifié par un calcul indépendant (PropertyBackend dans
   le test) à 10/35 °C, dans les deux sens direct et inverse.
2. Matrice d'inversion chaude et froide : p_out imposée, débit
   secondaire libre, w cible dans {0.001, 0.1, 1} sur les coins du
   projet. La pression cible de chaque cellule vient d'une bissection
   indépendante de l'équation Elbel à eta = 0,5 (fixture), ce qui garde
   le rendement dans [0, 1] (avertissement TESPy absent) et fournit le
   contrôle direct. Tolérance relative 1e-6 ; aucun xfail attendu — le
   résidu est linéaire en w à p_out fixée ; tout échec mesuré sera
   reporté.
3. Seconde loi : après convergence, ``(1+w)*s_out >= s_m + w*s_s`` ;
   sinon ``model_at_solution()`` retourne un ``EjectorPoint``
   ``infeasible`` sans aucun nombre (règle n°14). Deux constats
   mesurés à 10/35 °C : le point w=0,1 à p_d=1,3×p_evap (eta main
   1,15 > 1) converge mais est refusé par la garde (excédent mesuré
   -1,38 J/(kg K)) — cas naturel ci-dessous ; le point w=0,001 (eta
   0,0115) passe (excédent >= +11). Sur les solutions saturées saines
   à eta <= 1 de la grille, l'excédent mesuré est toujours >= 2e-4.
4. Rendement équivalent : les fixtures HEM (0,9/0,95/0,9) à 10/35 °C,
   au point EERC de parité, correspondent à eta Elbel mesuré — valeur
   enregistrée ci-dessous, recalculée par la formule dans le test.
"""

from __future__ import annotations

import pytest
from tespy.components import Sink, Source
from tespy.connections import Connection
from tespy.networks import Network
from tespy.tools.helpers import TESPyComponentError

from r718_cycles.components.ejector_tespy import EjectorModelDomainError
from r718_cycles.components.ejector_tespy import Elbel0DEjector
from r718_cycles.cycles.ejector_expansion import run_ejector_expansion
from r718_cycles.cycles_tespy.fd_steps import set_mass_flow_fd_step
from r718_cycles.props import DEFAULT_BACKEND as props
from r718_cycles.types import Conditions

T_EVAP_K = 283.15  # 10 °C
T_COND_K = 308.15  # 35 °C
M_PRIMARY = 0.001  # kg/s

# Coins de la grille projet : (évaporation, condensation) en °C.
_GRID_CORNERS = ((5.0, 25.0), (5.0, 45.0), (15.0, 25.0), (15.0, 45.0))
# W cibles de la matrice d'inversion.
_TARGET_WS = (0.001, 0.1, 1.0)
# Rendement de la matrice (fixture C1 — TODO: verify source), borné [0, 1].
_MATRIX_ETA = 0.5
# Rapport de pression des tests 10/35 (fixture C1, 1,3).
_TARGET_PD_RATIO = 1.3

# Rendement équivalent des fixtures HEM au point EERC 10/35 °C
# (mesuré par la formule sur l'état maison ; recalculé dans le test).
HEM_EQUIVALENT_ELBEL_ETA_10_35 = 0.3636848537479341


def _saturated_states(t_evap_k: float, t_cond_k: float):
    """États saturés du réseau de test : primaire liquide, secondaire vapeur."""
    motive = props.state("T", t_cond_k, "Q", 0.0)
    suction = props.state("T", t_evap_k, "Q", 1.0)
    return motive, suction


def _elbel_terms(w: float, t_evap_k: float, t_cond_k: float, p_d: float):
    """Terme de gauche et de droite du résidu, calculés sans le composant."""
    motive, suction = _saturated_states(t_evap_k, t_cond_k)
    s_m = props.s("P", motive.P_Pa, "H", motive.h_J_per_kg)
    s_s = props.s("P", suction.P_Pa, "H", suction.h_J_per_kg)
    left = w * (props.h("P", p_d, "S", s_s) - suction.h_J_per_kg)
    right = motive.h_J_per_kg - props.h("P", p_d, "S", s_m)
    return left, right, s_m, s_s, motive, suction


def _eta_hand(w: float, t_evap_k: float, t_cond_k: float, p_d: float) -> float:
    """Rendement Elbel calculé à la main (PropertyBackend, sans le composant)."""
    left, right, _s_m, _s_s, _motive, _suction = _elbel_terms(
        w, t_evap_k, t_cond_k, p_d
    )
    return left / right


def _p_d_for_eta(eta: float, w: float, t_evap_k: float, t_cond_k: float) -> float:
    """Bisection indépendante de p_d : équation Elbel à eta et w imposés.

    Bracket (p_sat_evap+, p_cond) : le résidu est positif en bas
    (secondaire déjà à saturation, terme de droite > 0) et négatif en
    haut (primaire déjà à sa pression, terme de gauche > 0) — croisement
    unique garanti par la monotonie de h(p, s) (dh = v dp à s fixé).
    """
    motive, suction = _saturated_states(t_evap_k, t_cond_k)
    s_m = props.s("P", motive.P_Pa, "H", motive.h_J_per_kg)
    s_s = props.s("P", suction.P_Pa, "H", suction.h_J_per_kg)
    h_m = motive.h_J_per_kg
    h_s = suction.h_J_per_kg

    def residual(p: float) -> float:
        return eta * (h_m - props.h("P", p, "S", s_m)) - w * (
            props.h("P", p, "S", s_s) - h_s
        )

    lo = suction.P_Pa * (1.0 + 1e-9)
    hi = motive.P_Pa
    f_lo = residual(lo)
    f_hi = residual(hi)
    assert f_lo > 0.0 > f_hi, f"bracket absent: f(lo)={f_lo!r}, f(hi)={f_hi!r}"
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        f_mid = residual(mid)
        if f_lo * f_mid <= 0.0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
        if hi - lo <= 1e-12 * hi:
            break
    return 0.5 * (lo + hi)


def _target_pd(t_evap_k: float) -> float:
    """Pression de sortie cible : 1,3 × pression saturée d'évaporation."""
    suction = props.state("T", t_evap_k, "Q", 1.0)
    return _TARGET_PD_RATIO * suction.P_Pa


def _build_network(
    m_secondary: float | None,
    eta: float,
    *,
    t_evap_k: float = T_EVAP_K,
    t_cond_k: float = T_COND_K,
):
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
    ejector = Elbel0DEjector("ejector")
    ejector.set_attr(eta=eta)
    primary_conn = Connection(Source("primary"), "out1", ejector, "in1", label="pri")
    secondary_conn = Connection(Source("secondary"), "out1", ejector, "in2", label="sec")
    outlet_conn = Connection(ejector, "out1", Sink("outlet"), "in1", label="out")
    network.add_conns(primary_conn, secondary_conn, outlet_conn)
    # Pas de différences finies commun à toutes les constructions du dépôt.
    set_mass_flow_fd_step(network)
    primary_conn.set_attr(T=t_cond_k, x=0.0, fluid={"water": 1.0}, m=M_PRIMARY)
    secondary_conn.set_attr(T=t_evap_k, x=1.0, m=m_secondary)
    return network, ejector, primary_conn, secondary_conn, outlet_conn


def test_forward_solve_matches_hand_calculation_10_35() -> None:
    """Direct 10/35 °C : p_out résolue = cible du calcul indépendant (critère 1).

    w = 0,001 à p_d = 1,3×p_evap : eta main 0,0115 (dans [0, 1]), la
    seconde loi passe (excédent mesuré >= +11 J/(kg K)).
    """
    target_w = 0.001
    p_d = _target_pd(T_EVAP_K)
    eta = _eta_hand(target_w, T_EVAP_K, T_COND_K, p_d)
    network, ejector, c_pri, c_sec, c_out = _build_network(
        target_w * M_PRIMARY, eta
    )
    network.solve("design")
    assert network.converged
    # Cible atteinte : le solveur inversé par le résidu retrouve p_d.
    assert c_out.p.val_SI == pytest.approx(p_d, rel=1e-9)
    # Contrôle indépendant du résidu aux valeurs convergées.
    w = c_sec.m.val_SI / c_pri.m.val_SI
    left, right, _s_m, _s_s, _motive, _suction = _elbel_terms(
        w, T_EVAP_K, T_COND_K, c_out.p.val_SI
    )
    assert eta * right == pytest.approx(left, rel=1e-9)
    assert w == pytest.approx(target_w, rel=1e-9)
    assert ejector.w.val_SI == pytest.approx(target_w, rel=1e-9)
    point = ejector.model_at_solution()
    assert point.status == "ok"
    assert point.P_out_Pa == pytest.approx(c_out.p.val_SI, rel=1e-9)


def test_second_law_guard_rejects_converged_point_10_35() -> None:
    """Seconde loi : convergence saine mais violation naturelle → infeasible (critère 3).

    Mesure à 10/35 °C : le point w = 0,1 à p_d = 1,3×p_evap a eta main
    1,15 (au-dessus des bornes [0, 1], signalé par TESPy) et un excédent
    de seconde loi mesuré à -1,38 J/(kg K) : le solveur converge, la
    garde refuse. Aucun nombre n'accompagne le refus (règle n°14).
    """
    target_w = 0.1
    p_d = _target_pd(T_EVAP_K)
    eta = _eta_hand(target_w, T_EVAP_K, T_COND_K, p_d)
    network, ejector, c_pri, c_sec, c_out = _build_network(
        target_w * M_PRIMARY, eta
    )
    network.solve("design")
    assert network.converged
    assert c_out.p.val_SI == pytest.approx(p_d, rel=1e-9)
    assert c_sec.m.val_SI / c_pri.m.val_SI == pytest.approx(target_w, rel=1e-9)
    point = ejector.model_at_solution()
    assert point.status == "infeasible"
    assert point.reason is not None
    assert "second law" in point.reason
    assert point.P_out_Pa is None
    assert point.w is None
    assert point.h_motive_J_per_kg is None
    assert point.h_suction_J_per_kg is None
    assert point.s_motive_J_per_kgK is None


@pytest.mark.parametrize("t_evap_c,t_cond_c", _GRID_CORNERS)
@pytest.mark.parametrize("target_w", _TARGET_WS)
def test_inverse_warm_matrix(
    t_evap_c: float, t_cond_c: float, target_w: float
) -> None:
    """Matrice chaude : forward w=1 puis inversion, tolérance rel. 1e-6 (critère 2)."""
    t_evap_k, t_cond_k = t_evap_c + 273.15, t_cond_c + 273.15
    p_d = _p_d_for_eta(_MATRIX_ETA, target_w, t_evap_k, t_cond_k)
    network, _ej, c_pri, c_sec, c_out = _build_network(
        M_PRIMARY, _MATRIX_ETA, t_evap_k=t_evap_k, t_cond_k=t_cond_k
    )
    network.solve("design")
    assert network.converged
    c_sec.set_attr(m=None)
    c_out.set_attr(p=p_d)
    network.solve("design")
    network.solve("design")  # polissage depuis la solution précédente
    assert network.converged
    recovered_w = c_sec.m.val_SI / c_pri.m.val_SI
    assert recovered_w == pytest.approx(target_w, rel=1e-6)


@pytest.mark.parametrize("t_evap_c,t_cond_c", _GRID_CORNERS)
@pytest.mark.parametrize("target_w", _TARGET_WS)
def test_inverse_cold_matrix(
    t_evap_c: float, t_cond_c: float, target_w: float
) -> None:
    """Matrice froide : réseau neuf, débit libre dès la première résolution."""
    t_evap_k, t_cond_k = t_evap_c + 273.15, t_cond_c + 273.15
    p_d = _p_d_for_eta(_MATRIX_ETA, target_w, t_evap_k, t_cond_k)
    network, _ej, c_pri, c_sec, c_out = _build_network(
        None, _MATRIX_ETA, t_evap_k=t_evap_k, t_cond_k=t_cond_k
    )
    c_out.set_attr(p=p_d)
    network.solve("design")
    assert network.converged
    recovered_w = c_sec.m.val_SI / c_pri.m.val_SI
    assert recovered_w == pytest.approx(target_w, rel=1e-6)


def test_hem_fixtures_equivalent_elbel_eta_10_35() -> None:
    """Rendement Elbel équivalent des fixtures HEM au point EERC 10/35 °C.

    Le point de référence est celui de la parité C1a (maison
    ``run_ejector_expansion`` : w et p_d/p_evap mesurés). La formule
    est recalculée ici par PropertyBackend et comparée à la valeur
    enregistrée (mesure, pas une valeur de littérature).
    """
    house = run_ejector_expansion(
        Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0),
        {"eta_is": 0.7, "eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9},
    )
    assert house.status == "ok"
    w = house.diagnostics["w_entrainment_ratio"]
    p_d = house.diagnostics["discharge_to_evap_pressure_ratio"] * props.state(
        "T", T_EVAP_K, "Q", 1.0
    ).P_Pa
    eta_equivalent = _eta_hand(w, T_EVAP_K, T_COND_K, p_d)
    assert eta_equivalent == pytest.approx(HEM_EQUIVALENT_ELBEL_ETA_10_35, rel=1e-9)
    # Le point EERC est bien dans le domaine de la seconde loi (excédent > 0).
    motive, suction = _saturated_states(T_EVAP_K, T_COND_K)
    s_m = props.s("P", motive.P_Pa, "H", motive.h_J_per_kg)
    s_s = props.s("P", suction.P_Pa, "H", suction.h_J_per_kg)
    h_mix = (motive.h_J_per_kg + w * suction.h_J_per_kg) / (1.0 + w)
    s_out = props.s("P", p_d, "H", h_mix)
    assert (1.0 + w) * s_out >= s_m + w * s_s


def test_missing_eta_raises_component_error() -> None:
    """Sans le rendement requis, le pré-traitement refuse de résoudre."""
    network = Network(iterinfo=False)
    network.units.set_defaults(
        temperature="K",
        pressure="Pa",
        enthalpy="J/kg",
        power="W",
        heat="W",
        mass_flow="kg/s",
    )
    ejector = Elbel0DEjector("ejector")
    primary = Connection(Source("primary"), "out1", ejector, "in1", label="pri")
    secondary = Connection(Source("secondary"), "out1", ejector, "in2", label="sec")
    outlet = Connection(ejector, "out1", Sink("outlet"), "in1", label="out")
    network.add_conns(primary, secondary, outlet)
    set_mass_flow_fd_step(network)
    primary.set_attr(T=T_COND_K, x=0.0, fluid={"water": 1.0}, m=M_PRIMARY)
    secondary.set_attr(T=T_EVAP_K, x=1.0, m=0.1 * M_PRIMARY)
    with pytest.raises(TESPyComponentError):
        network.solve("design")


def test_domain_error_on_negative_flow_at_solution() -> None:
    """Débit secondaire négatif imposé : le résidu lève, jamais de valeur fabriquée."""
    target_w = 0.1
    p_d = _target_pd(T_EVAP_K)
    eta = _eta_hand(target_w, T_EVAP_K, T_COND_K, p_d)
    network, ejector, _c_pri, c_sec, _c_out = _build_network(
        target_w * M_PRIMARY, eta
    )
    network.solve("design")
    assert network.converged
    c_sec.m.val_SI = -abs(c_sec.m.val_SI)
    with pytest.raises(EjectorModelDomainError):
        ejector.model_at_solution()
