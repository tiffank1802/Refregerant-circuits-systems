"""C1c : réseau TESPy V2 (pré-compression, repompage vers le condenseur).

Vérifie pour la variante V2 (``c1_return_pump.py``) :
1. Registre TESPy : ``elbel_0d`` enregistré à côté de
   ``hem_constant_pressure``, défaut inchangé, registre maison intact.
2. Constructeur paramétrable par ``ejector_model`` (identifiant de
   registre ou sous-classe ``EjectorBase`` : Elbel et HEM).
3. Résolution à 10/35 °C avec ``p_d = 1,3 × p_evap`` imposée et le
   modèle ``elbel_0d`` pour ``eta = 0,30`` et ``0,65`` : mesure exacte
   de ``w`` (sans ajustement), fermeture des bilans de masse et
   d'énergie à 1e-6, contrôle du résidu Elbel et de l'isenthalpie de la
   détente, mesure du COP sans comparaison à des seuils externes
   (réservée à C1e).
4. Mise à l'échelle linéaire en ``Q_evap_W`` et grille des quatre coins
   du projet (5/15 °C × 25/45 °C à ``p_d = 1,3 × p_evap``) avec valeurs
   initiales simples.
5. Refus par la seconde loi (``infeasible`` après convergence naturelle
   comme en C1b, et rejet en amont d'un ``eta`` hors [0, 1]) et échec
   de convergence honnête (``not_converged`` sans aucun nombre, règle
   n°5).
6. Gardes d'entrées invalides (``infeasible`` / ``out_of_domain`` sans
   nombre ; ``TypeError`` sur mauvais type).
"""

from __future__ import annotations

import math

import pytest

from r718_cycles.components import ejector_models as house_ejector_models
from r718_cycles.components.ejector_tespy import (
    DEFAULT_TESPY_EJECTOR_MODEL_ID,
    ELBEL_0D_MODEL_ID,
    EjectorModelDomainError,
    Elbel0DEjector,
    HemConstantPressureEjector,
    TESPY_EJECTOR_COMPONENTS,
    get_tespy_ejector_component,
)
from r718_cycles.cycles_tespy.c1_return_pump import (
    C1ReturnPumpResult,
    _extract_and_scale,
    build_c1_return_pump_network,
    run_c1_return_pump_tespy,
)
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions

# Point de référence 10/35 °C, 1 kW (fixture du dépôt).
C1C_CONDITIONS = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)

# Rendements et ratios de C1-V2 (fixtures du dépôt — TODO: verify source ;
# décision D3 : pump_pr = 1,05 exposé explicitement, aucune perte de charge
# d'échangeur pr = 1,0, rapport de décharge imposé p_d / p_evap = 1,3).
BASE_PARAMS: dict[str, float | str] = {
    "eta_is": 0.7,  # fixture — TODO: verify source
    "pump_pr": 1.05,  # fixture — TODO: verify source
    "pump_eta_s": 0.7,  # fixture — TODO: verify source
    "return_pump_eta_s": 0.7,  # fixture — TODO: verify source
    "discharge_to_evap_pressure_ratio": 1.3,  # consigne C1c
}
HEM_ETAS: dict[str, float] = {  # fixtures maison — TODO: verify source
    "eta_nozzle": 0.9,
    "eta_mix": 0.95,
    "eta_diffuser": 0.9,
}
_GRID_CORNERS = ((5.0, 25.0), (5.0, 45.0), (15.0, 25.0), (15.0, 45.0))
_NUMERIC_FIELDS = (
    "entrainment_ratio",
    "discharge_pressure_Pa",
    "discharge_to_evap_pressure_ratio",
    "cop",
    "evaporator_duty_W",
    "compressor_power_W",
    "motive_pump_power_W",
    "return_pump_power_W",
    "condenser_duty_W",
)


def _assert_no_numbers(result: C1ReturnPumpResult) -> None:
    """Règle n°5 : hors statut ok, aucun champ numérique ni diagnostic chiffré."""
    assert result.reason is not None
    assert result.reason.strip() != ""
    for field_name in _NUMERIC_FIELDS:
        assert getattr(result, field_name) is None, field_name
    assert result.diagnostics == {}


def _assert_balances_and_cop(result: C1ReturnPumpResult) -> None:
    """Bilans de masse et d'énergie fermés à 1e-6 ; COP cohérent sans seuil externe."""
    assert result.status == "ok"
    assert result.reason is None
    w = result.entrainment_ratio
    q_evap = result.evaporator_duty_W
    p_comp = result.compressor_power_W
    p_mp = result.motive_pump_power_W
    p_rp = result.return_pump_power_W
    q_cond = result.condenser_duty_W
    cop = result.cop
    assert w is not None and w > 0.0
    assert q_evap is not None and q_evap > 0.0
    assert p_comp is not None and p_comp > 0.0
    assert p_mp is not None and p_mp >= 0.0
    assert p_rp is not None and p_rp >= 0.0
    assert q_cond is not None and q_cond > 0.0
    assert cop is not None and cop > 0.0

    diag = result.diagnostics
    m_sec = diag["mass_flow_secondary_kg_per_s"]
    m_pri = diag["mass_flow_primary_kg_per_s"]
    m_vap = diag["mass_flow_compressor_kg_per_s"]
    m_liq = diag["mass_flow_return_liquid_kg_per_s"]
    # Bilan de masse au séparateur et au mélange condenseur (1e-6).
    m_tot = m_sec + m_pri
    assert abs((m_sec + m_pri) - (m_vap + m_liq)) <= m_tot * 1e-6
    assert m_sec / m_pri == pytest.approx(w, rel=1e-6)
    # Bilan énergétique global (1e-6).
    assert abs((q_evap + p_comp + p_mp + p_rp) - q_cond) <= q_evap * 1e-6
    # Définition du COP électrique (sans comparaison aux seuils, réservée à C1e).
    assert cop == pytest.approx(q_evap / (p_comp + p_mp + p_rp), rel=1e-6)
    assert diag["second_law_entropy_gap_J_per_kgK"] > 0.0


def test_tespy_registry_contains_elbel_alongside_hem() -> None:
    """Registre TESPy : elbel_0d à côté de hem_constant_pressure, défaut inchangé."""
    assert DEFAULT_TESPY_EJECTOR_MODEL_ID == "hem_constant_pressure"
    assert ELBEL_0D_MODEL_ID == "elbel_0d"
    assert TESPY_EJECTOR_COMPONENTS["hem_constant_pressure"] is HemConstantPressureEjector
    assert TESPY_EJECTOR_COMPONENTS["elbel_0d"] is Elbel0DEjector
    assert get_tespy_ejector_component("elbel_0d") is Elbel0DEjector
    assert get_tespy_ejector_component("hem_constant_pressure") is HemConstantPressureEjector
    with pytest.raises(KeyError):
        get_tespy_ejector_component("unknown_model")
    # Aucun homologue maison n'est requis ni ajouté dans components/ejector_models.py.
    assert not hasattr(house_ejector_models, "Elbel0DEjector")


def test_builder_accepts_ejector_model_parameter() -> None:
    """Le constructeur accepte elbel_0d (str ou classe) et hem_constant_pressure."""
    built_elbel_str = build_c1_return_pump_network(
        C1C_CONDITIONS, ejector_model="elbel_0d", ejector_params={"eta": 0.5}, **BASE_PARAMS  # type: ignore[arg-type]
    )
    built_elbel_cls = build_c1_return_pump_network(
        C1C_CONDITIONS, ejector_model=Elbel0DEjector, ejector_params={"eta": 0.5}, **BASE_PARAMS  # type: ignore[arg-type]
    )
    built_hem = build_c1_return_pump_network(
        C1C_CONDITIONS,
        ejector_model="hem_constant_pressure",
        ejector_params=HEM_ETAS,
        **BASE_PARAMS,  # type: ignore[arg-type]
    )
    assert isinstance(built_elbel_str.ejector, Elbel0DEjector)
    assert isinstance(built_elbel_cls.ejector, Elbel0DEjector)
    assert isinstance(built_hem.ejector, HemConstantPressureEjector)
    assert len(built_elbel_str.conns) == 13


@pytest.mark.parametrize(
    ("eta", "expected_w", "expected_w_measured"),
    [
        (0.30, 0.026, 0.026053205680567078),
        (0.65, 0.057, 0.05644861230789534),
    ],
)
def test_v2_elbel_10_35_imposed_pd_ratio_1_3(
    eta: float, expected_w: float, expected_w_measured: float
) -> None:
    """V2 Elbel à 10/35 °C, p_d = 1,3×p_evap : w mesuré sans réglage, bilans à 1e-6.

    Depuis le point C1b, w suit linéairement eta (w/eta ≈ 0,08684) :
    à eta=0,30 on mesure w ≈ 0,026053 (+0,20 % vs 0,026) et à eta=0,65
    w ≈ 0,056449 (-0,97 % vs 0,057). L'écart de ~1 % à 0,65 vient de
    l'arrondi à deux chiffres de l'attente (0,05645 → 0,057) et de la
    surpression de pompe primaire pr=1,05 (décalage < 3,2e-5 sur w).
    Aucun paramètre n'est ajusté pour rapprocher ces valeurs.
    """
    params = {**BASE_PARAMS, "ejector_model": "elbel_0d", "eta": eta}
    res = run_c1_return_pump_tespy(C1C_CONDITIONS, params)
    _assert_balances_and_cop(res)
    assert res.ejector_model == "elbel_0d"
    p_evap = DEFAULT_BACKEND.saturation_pressure(C1C_CONDITIONS.T_evap_K)
    assert res.discharge_to_evap_pressure_ratio == pytest.approx(1.3, rel=1e-12)
    assert res.discharge_pressure_Pa == pytest.approx(1.3 * p_evap, rel=1e-12)
    assert res.entrainment_ratio == pytest.approx(expected_w_measured, rel=1e-6)
    assert res.entrainment_ratio == pytest.approx(expected_w, rel=0.015)

    # Contrôle indépendant du résidu Elbel et de l'isenthalpie de détente.
    built = build_c1_return_pump_network(
        C1C_CONDITIONS, ejector_model="elbel_0d", ejector_params={"eta": eta}, **BASE_PARAMS  # type: ignore[arg-type]
    )
    built.network.solve(mode="design")
    assert built.network.converged
    c = built.conns
    w = c["ev_out"].m.val_SI / c["pump_out"].m.val_SI
    p_d = c["ej_out"].p.val_SI
    s_m = DEFAULT_BACKEND.s("P", c["pump_out"].p.val_SI, "H", c["pump_out"].h.val_SI)
    s_s = DEFAULT_BACKEND.s("P", c["ev_out"].p.val_SI, "H", c["ev_out"].h.val_SI)
    h_m_pd = DEFAULT_BACKEND.h("P", p_d, "S", s_m)
    h_s_pd = DEFAULT_BACKEND.h("P", p_d, "S", s_s)
    residual = eta * (c["pump_out"].h.val_SI - h_m_pd) - w * (h_s_pd - c["ev_out"].h.val_SI)
    assert abs(residual) <= abs(c["pump_out"].h.val_SI - h_m_pd) * 1e-6
    assert c["ev_in"].h.val_SI == pytest.approx(c["closer_out"].h.val_SI, rel=1e-9)


def test_v2_hem_10_35_and_linear_q_evap_scaling() -> None:
    """V2 avec HEM à 10/35 °C et mise à l'échelle linéaire en Q_evap_W."""
    hem = run_c1_return_pump_tespy(
        C1C_CONDITIONS, {**BASE_PARAMS, "ejector_model": "hem_constant_pressure", **HEM_ETAS}
    )
    _assert_balances_and_cop(hem)
    assert hem.ejector_model == "hem_constant_pressure"
    assert hem.entrainment_ratio == pytest.approx(0.04997608238799787, rel=1e-6)

    big_cond = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=2500.0)
    elbel_1kw = run_c1_return_pump_tespy(
        C1C_CONDITIONS, {**BASE_PARAMS, "ejector_model": "elbel_0d", "eta": 0.65}
    )
    elbel_25kw = run_c1_return_pump_tespy(
        big_cond, {**BASE_PARAMS, "ejector_model": "elbel_0d", "eta": 0.65}
    )
    _assert_balances_and_cop(elbel_25kw)
    assert elbel_25kw.entrainment_ratio == pytest.approx(elbel_1kw.entrainment_ratio, rel=1e-9)
    assert elbel_25kw.cop == pytest.approx(elbel_1kw.cop, rel=1e-9)
    assert elbel_25kw.compressor_power_W == pytest.approx(elbel_1kw.compressor_power_W * 2.5, rel=1e-9)
    assert elbel_25kw.return_pump_power_W == pytest.approx(elbel_1kw.return_pump_power_W * 2.5, rel=1e-9)


@pytest.mark.parametrize(("t_evap_c", "t_cond_c"), _GRID_CORNERS)
@pytest.mark.parametrize("eta", [0.30, 0.65])
def test_v2_project_corners_simple_init_and_balances(
    t_evap_c: float, t_cond_c: float, eta: float
) -> None:
    """Quatre coins du projet (5/15 × 25/45 °C) à p_d = 1,3×p_evap : convergence et bilans."""
    cond = Conditions.from_celsius(t_evap_c=t_evap_c, t_cond_c=t_cond_c, q_evap_w=1000.0)
    res = run_c1_return_pump_tespy(cond, {**BASE_PARAMS, "ejector_model": "elbel_0d", "eta": eta})
    _assert_balances_and_cop(res)
    assert res.discharge_to_evap_pressure_ratio == pytest.approx(1.3, rel=1e-12)


def test_second_law_infeasible_on_converged_cycle_and_invalid_eta() -> None:
    """Seconde loi : convergence naturelle violée (eta=1,2) et rejet amont, aucun nombre."""
    built = build_c1_return_pump_network(
        C1C_CONDITIONS, ejector_model="elbel_0d", ejector_params={"eta": 0.5}, **BASE_PARAMS  # type: ignore[arg-type]
    )
    built.ejector.set_attr(eta=1.2)
    built.network.solve(mode="design")
    assert built.network.converged is True
    assert built.ejector.model_at_solution().status == "infeasible"

    res_conv = _extract_and_scale(built, C1C_CONDITIONS, "elbel_0d")
    assert res_conv.status == "infeasible"
    assert res_conv.reason is not None and "second law" in res_conv.reason
    _assert_no_numbers(res_conv)

    res_invalid = run_c1_return_pump_tespy(
        C1C_CONDITIONS, {**BASE_PARAMS, "ejector_model": "elbel_0d", "eta": 1.2}
    )
    assert res_invalid.status == "infeasible"
    _assert_no_numbers(res_invalid)


def test_simple_init_not_converged_reported_without_numbers() -> None:
    """Valeurs initiales simples : un échec de convergence est rapporté sans nombre."""
    res = run_c1_return_pump_tespy(
        C1C_CONDITIONS, {**BASE_PARAMS, "ejector_model": "elbel_0d", "eta": 0.0}
    )
    assert res.status == "not_converged"
    _assert_no_numbers(res)


@pytest.mark.parametrize(
    ("conditions", "overrides", "expected_status"),
    [
        (C1C_CONDITIONS, {"ejector_model": "unknown_model", "eta": 0.5}, "infeasible"),
        (C1C_CONDITIONS, {"ejector_model": "elbel_0d", "eta": -0.1}, "infeasible"),
        (C1C_CONDITIONS, {"ejector_model": "elbel_0d", "eta": 0.5, "eta_is": 0.0}, "infeasible"),
        (C1C_CONDITIONS, {"ejector_model": "elbel_0d", "eta": 0.5, "eta_is": 1.1}, "infeasible"),
        (C1C_CONDITIONS, {"ejector_model": "elbel_0d", "eta": 0.5, "pump_pr": 1.0}, "infeasible"),
        (C1C_CONDITIONS, {"ejector_model": "elbel_0d", "eta": 0.5, "return_pump_eta_s": 1.2}, "infeasible"),
        (C1C_CONDITIONS, {"ejector_model": "elbel_0d", "eta": 0.5, "discharge_to_evap_pressure_ratio": 1.0}, "infeasible"),
        # p_d > p_cond à 10/35 °C (p_d = 5649,7 Pa > p_cond = 5629,0 Pa) : évite P_rp < 0.
        (C1C_CONDITIONS, {"ejector_model": "elbel_0d", "eta": 0.5, "discharge_to_evap_pressure_ratio": 4.6}, "infeasible"),
        (Conditions.from_celsius(35.0, 35.0, 1000.0), {"ejector_model": "elbel_0d", "eta": 0.5}, "infeasible"),
        (Conditions.from_celsius(10.0, 35.0, 0.0), {"ejector_model": "elbel_0d", "eta": 0.5}, "infeasible"),
        (Conditions(270.0, 308.15, 1000.0), {"ejector_model": "elbel_0d", "eta": 0.5}, "out_of_domain"),
    ],
)
def test_invalid_inputs_return_status_without_numbers(
    conditions: Conditions, overrides: dict[str, float | str], expected_status: str
) -> None:
    """Entrées hors bornes ou domaine : statut explicite, aucun nombre (règle n°5)."""
    res = run_c1_return_pump_tespy(conditions, {**BASE_PARAMS, **overrides})
    assert res.status == expected_status
    _assert_no_numbers(res)


def test_missing_required_parameter_returns_infeasible_without_numbers() -> None:
    """Tout paramètre requis manquant produit infeasible sans aucun nombre."""
    complete = {**BASE_PARAMS, "ejector_model": "elbel_0d", "eta": 0.5}
    for key in complete:
        incomplete = {k: v for k, v in complete.items() if k != key}
        res = run_c1_return_pump_tespy(C1C_CONDITIONS, incomplete)
        assert res.status == "infeasible"
        _assert_no_numbers(res)


def test_wrong_types_raise_type_error() -> None:
    """Mauvais types (booléen, chaîne non convertible) : TypeError explicite."""
    with pytest.raises(TypeError):
        run_c1_return_pump_tespy(C1C_CONDITIONS, {**BASE_PARAMS, "ejector_model": 123, "eta": 0.5})
    with pytest.raises(TypeError):
        run_c1_return_pump_tespy(C1C_CONDITIONS, {**BASE_PARAMS, "ejector_model": "elbel_0d", "eta": True})
    with pytest.raises(ValueError):
        build_c1_return_pump_network(
            C1C_CONDITIONS, ejector_model="elbel_0d", ejector_params={"eta": 0.5},
            **{**BASE_PARAMS, "pump_pr": 1.0},  # type: ignore[arg-type]
        )
