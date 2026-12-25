"""Fluides généraux : liste CoolProp, backend par fluide, éjecteurs multi-fluide.

Contrats vérifiés ici (partie B) :
- la liste des fluides purs CoolProp est exposée sans appel CoolProp hors
  ``props.py`` (les valeurs sont comparées à CoolProp directement) ;
- ``backend_for_fluid`` canonise les alias et rejette l'inconnu (aucun
  repli silencieux) ; les valeurs eau sont inchangées ;
- l'éjecteur TESPy lit le fluide aux entrées, rejette l'absence et le
  désaccord des fluides d'entrée, et résout HEM et Elbel en réseau avec
  R134a et R290 (bilans de masse/énergie, seconde loi) ;
- ``simple_stage`` (référence TESPy) sur eau, R134a, R290 et R744 suit
  le calcul CoolProp direct à tolérance serrée, sous conditions adaptées.
"""

from __future__ import annotations

import pytest

cp = pytest.importorskip("CoolProp.CoolProp")

from fastapi.testclient import TestClient

from r718_cycles.components.ejector_tespy.base import (
    EjectorModelDomainError,
)
from r718_cycles.cycles_tespy.c1_precompression import (
    build_c1_valve_network,
    run_c1_valve_tespy,
)
from r718_cycles.cycles_tespy.ejector_boost_ref import run_ejector_boost_tespy
from r718_cycles.cycles_tespy.simple_stage_ref import run_simple_stage_tespy
from r718_cycles.props import (
    CoolPropBackend,
    PropertyDomainError,
    backend_for_fluid,
    coolprop_fluid_names,
)
from r718_cycles.types import Conditions

pytestmark = pytest.mark.integration


def _hem_params() -> dict[str, float]:
    return {
        "eta_nozzle": 0.9,
        "eta_mix": 0.95,
        "eta_diffuser": 0.9,
        "eta_is": 0.7,
        "pump_pr": 2.0,
        "pump_eta_s": 0.7,
    }


def _conditions(tev: float, tcond: float) -> Conditions:
    return Conditions(T_evap_K=tev, T_cond_K=tcond, Q_evap_W=1000.0)


# ---------------------------------------------------------------- liste


def test_fluid_list_is_canonical_coolprop_names() -> None:
    names = coolprop_fluid_names()
    assert "Water" in names
    assert "R134a" in names
    assert "CarbonDioxide" in names
    assert names == sorted(names)
    assert len(names) >= 100


@pytest.mark.parametrize(
    ("alias", "canonical"),
    [("water", "Water"), ("R290", "n-Propane"), ("R744", "CarbonDioxide"), ("propane", "n-Propane")],
)
def test_backend_for_fluid_canonicalizes_aliases(alias: str, canonical: str) -> None:
    assert backend_for_fluid(alias).fluid == canonical


def test_backend_for_fluid_rejects_unknown() -> None:
    with pytest.raises(PropertyDomainError):
        backend_for_fluid("definitely-not-a-coolprop-fluid")
    with pytest.raises(PropertyDomainError):
        backend_for_fluid("")


def test_backend_values_match_coolprop_direct() -> None:
    for name in ("Water", "R134a", "Propane", "CarbonDioxide"):
        backend = backend_for_fluid(name)
        assert backend.critical_temperature() == pytest.approx(
            cp.PropsSI("Tcrit", name), rel=1e-12
        )
        assert backend.saturation_pressure(280.0) == pytest.approx(
            cp.PropsSI("P", "T", 280.0, "Q", 0.0, name), rel=1e-9
        )


def test_default_backend_is_water_unchanged() -> None:
    backend = CoolPropBackend()
    assert backend.fluid == "Water"
    assert backend.h("P", 1e5, "Q", 0.5) == pytest.approx(
        cp.PropsSI("H", "P", 1e5, "Q", 0.5, "Water"), rel=1e-12
    )


def test_fluids_endpoint_serves_list(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/model/fluids")
    assert response.status_code == 200
    fluids = response.json()["fluids"]
    assert fluids == coolprop_fluid_names()
    assert "Water" in fluids and "R134a" in fluids


# -------------------------------------------------------------- éjecteur


def _build_c1(fluid: str, model: str, params: dict[str, float]):
    cond = _conditions(283.15, 313.15)
    return build_c1_valve_network(
        cond,
        ejector_model=model,
        ejector_params=params,
        eta_is=0.7,
        pump_pr=2.0,
        pump_eta_s=0.7,
        fluid=fluid,
    )


@pytest.mark.parametrize("fluid", ["R134a", "R290"])
@pytest.mark.parametrize("model", ["hem_constant_pressure", "elbel_0d"])
def test_ejector_network_solves_on_refrigerants(fluid: str, model: str) -> None:
    params = (
        {"eta": 0.3}
        if model == "elbel_0d"
        else {"eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9}
    )
    built = _build_c1(fluid, model, params)
    built.network.solve(mode="design")
    assert built.network.converged
    point = built.ejector.model_at_solution()
    assert point.status == "ok"
    mp, ms, mo = built.ejector.inl[0], built.ejector.inl[1], built.ejector.outl[0]
    assert mp.m.val_SI + ms.m.val_SI == pytest.approx(mo.m.val_SI, rel=1e-9)
    energy_residual = (
        mp.m.val_SI * mp.h.val_SI
        + ms.m.val_SI * ms.h.val_SI
        - mo.m.val_SI * mo.h.val_SI
    )
    assert abs(energy_residual) < 1e-6
    backend = backend_for_fluid(fluid)
    s_m = backend.s("P", mp.p.val_SI, "H", mp.h.val_SI)
    s_s = backend.s("P", ms.p.val_SI, "H", ms.h.val_SI)
    s_o = backend.s("P", mo.p.val_SI, "H", mo.h.val_SI)
    assert (1.0 + point.w) * s_o >= s_m + point.w * s_s - 1e-9


def test_ejector_rejects_mismatched_inlet_fluids() -> None:
    built = _build_c1("water", "hem_constant_pressure", {"eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9})
    built.network.solve(mode="design")
    assert built.network.converged
    secondary = built.ejector.inl[1]
    original = dict(secondary.fluid.val)
    secondary.fluid.val = {"R134a": 1.0}
    with pytest.raises(EjectorModelDomainError, match="mismatch"):
        built.ejector.model_at_solution()
    secondary.fluid.val = original


def test_ejector_rejects_missing_inlet_fluid() -> None:
    built = _build_c1("water", "hem_constant_pressure", {"eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9})
    built.network.solve(mode="design")
    assert built.network.converged
    secondary = built.ejector.inl[1]
    original = dict(secondary.fluid.val)
    secondary.fluid.val = {}
    with pytest.raises(EjectorModelDomainError, match="exactly one pure fluid"):
        built.ejector.model_at_solution()
    secondary.fluid.val = original


def test_c1_runner_refrigerant_and_unknown_fluid() -> None:
    params = _hem_params()
    result = run_c1_valve_tespy(_conditions(283.15, 313.15), params, fluid="R134a")
    assert result.status == "ok"
    assert result.cop is not None and result.cop > 0.0
    unknown = run_c1_valve_tespy(_conditions(283.15, 313.15), params, fluid="bogus-fluid")
    assert unknown.status == "out_of_domain"


def test_ejector_boost_runner_refrigerant() -> None:
    backend = backend_for_fluid("R134a")
    p_mid = backend.saturation_pressure(283.15) + 0.5 * (
        backend.saturation_pressure(313.15) - backend.saturation_pressure(283.15)
    )
    params = {
        "eta_is": 0.7,
        "eta_nozzle": 0.9,
        "eta_mix": 0.95,
        "eta_diffuser": 0.9,
        "eta_pump": 0.7,
        "T_gen_K": 343.15,
        "P_mid_Pa": p_mid,
    }
    result = run_ejector_boost_tespy(_conditions(283.15, 313.15), params, fluid="R134a")
    assert result.status == "ok"
    unknown = run_ejector_boost_tespy(_conditions(283.15, 313.15), params, fluid="bogus-fluid")
    assert unknown.status == "out_of_domain"


# ------------------------------------------------------------ simple_stage


def _direct_cop(name: str, tev: float, tcond: float, eta_is: float = 0.7) -> float:
    p_cd = cp.PropsSI("P", "T", tcond, "Q", 0.0, name)
    h1 = cp.PropsSI("H", "T", tev, "Q", 1.0, name)
    h3 = cp.PropsSI("H", "T", tcond, "Q", 0.0, name)
    s1 = cp.PropsSI("S", "T", tev, "Q", 1.0, name)
    hs2 = cp.PropsSI("H", "P", p_cd, "S", s1, name)
    h2 = h1 + (hs2 - h1) / eta_is
    return (h1 - h3) / (h2 - h1)


@pytest.mark.parametrize(
    ("fluid", "coolprop_name", "tev", "tcond"),
    [
        ("water", "Water", 283.15, 308.15),
        ("R134a", "R134a", 283.15, 313.15),
        ("R290", "Propane", 283.15, 313.15),
        ("R744", "CarbonDioxide", 263.15, 293.15),
    ],
)
def test_simple_stage_matches_coolprop_direct(
    fluid: str, coolprop_name: str, tev: float, tcond: float
) -> None:
    result = run_simple_stage_tespy(_conditions(tev, tcond), {"eta_is": 0.7}, fluid=fluid)
    assert result.status == "ok", result.reason
    assert result.cop == pytest.approx(_direct_cop(coolprop_name, tev, tcond), rel=1e-6)


def test_simple_stage_unknown_fluid_is_out_of_domain() -> None:
    result = run_simple_stage_tespy(
        _conditions(283.15, 308.15), {"eta_is": 0.7}, fluid="bogus-fluid"
    )
    assert result.status == "out_of_domain"
    assert result.cop is None
