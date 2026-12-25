"""Tests d'intégration API et contrat du cycle ``c1_return_pump_tespy`` et d'Elbel 0D sur ``ejector_expansion``."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.topology import build_topology_spec
from r718_cycles.components.ejector_models import EJECTOR_MODEL_ORDER
from r718_cycles.components.ejector_tespy import ELBEL_0D_MODEL_ID
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.c1_return_pump_tespy import (
    DEFAULT_EJECTOR_INDEX,
    TESPY_EJECTOR_IDS,
)
from r718_cycles.criteria import CriteriaParams, evaluate_criteria
from r718_cycles.graphs import graph_for
from r718_cycles.types import Conditions

CONDITIONS = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
CRITERIA_PARAMS = CriteriaParams(  # illustrative fixtures — TODO: verify source
    T0_K=308.15, primary_energy_per_electric=2.5, primary_energy_per_heat=1.11,
    tip_speed_m_per_s=350.0, work_coefficient=0.5,
)
C1_ELBEL_PARAMS: dict[str, float] = {  # fixtures — TODO: verify source
    "ejector_model": 1.0,  # index unifié 1 = elbel_0d
    "eta_elbel": 0.65,
    "eta_is": 0.75,
    "pump_pr": 1.05,
    "pump_eta_s": 0.70,
    "return_pump_eta_s": 0.70,
    "discharge_to_evap_pressure_ratio": 1.30,
}
C1_HEM_PARAMS: dict[str, float] = {  # fixtures — TODO: verify source
    "ejector_model": 0.0,  # index unifié 0 = hem_constant_pressure
    "eta_nozzle": 0.90,
    "eta_mix": 0.95,
    "eta_diffuser": 0.90,
    "eta_is": 0.75,
    "pump_pr": 1.05,
    "pump_eta_s": 0.70,
    "return_pump_eta_s": 0.70,
    "discharge_to_evap_pressure_ratio": 1.30,
}


def test_ejector_indices_mean_same_model_in_both_cycles() -> None:
    # Convention unifiée : 0 = hem_constant_pressure, 1 = elbel_0d partout.
    assert EJECTOR_MODEL_ORDER[0] == "hem_constant_pressure"
    assert TESPY_EJECTOR_IDS == ("hem_constant_pressure", ELBEL_0D_MODEL_ID)
    assert DEFAULT_EJECTOR_INDEX == 0
    assert TESPY_EJECTOR_IDS[DEFAULT_EJECTOR_INDEX] == "hem_constant_pressure"
    for topology_id in ("c1_return_pump_tespy", "ejector_expansion"):
        params = {p.name: p for p in TOPOLOGIES[topology_id].parameters}
        selector = params["ejector_model"]
        assert selector.choices is not None and len(selector.choices) == 2
        assert "HEM" in selector.choices[0]
        assert "Elbel" in selector.choices[1]
        assert params["eta_nozzle"].active_values == (0,)
        assert params["eta_elbel"].active_values == (1,)


@pytest.mark.parametrize(
    ("params", "expected_cop"),
    [(C1_ELBEL_PARAMS, 5.587192), (C1_HEM_PARAMS, 5.319977)],
)
def test_c1_return_pump_tespy_balances_states_and_criteria(
    params: dict[str, float], expected_cop: float
) -> None:
    spec = build_topology_spec("c1_return_pump_tespy")
    assert spec.family == "electric"

    res = TOPOLOGIES["c1_return_pump_tespy"].run(CONDITIONS, params)
    assert res.status == "ok", res.reason
    assert res.cop == pytest.approx(expected_cop, rel=1e-4)
    assert len(res.state_points) == 12
    assert [sp.id for sp in res.state_points] == list(range(1, 13))
    assert res.condenser_duty_W == pytest.approx(
        CONDITIONS.Q_evap_W + res.electric_power_W, rel=1e-6
    )
    crit = evaluate_criteria(res, CONDITIONS, CRITERIA_PARAMS)
    assert crit.cop_basis == "electric"
    assert crit.values["n_wheels"] is not None and crit.values["n_wheels"] >= 1.0
    assert crit.values["ejector_throat_area_m2_per_kW"] is None
    assert crit.reasons["ejector_throat_area_m2_per_kW"] is not None


def test_c1_return_pump_tespy_api_simulate_both_ejector_models(api_client: TestClient) -> None:
    for params, expected_cop in [(C1_ELBEL_PARAMS, 5.587192), (C1_HEM_PARAMS, 5.319977)]:
        payload = {
            "topology_id": "c1_return_pump_tespy",
            "conditions": {"T_evap_K": 283.15, "T_cond_K": 308.15, "Q_evap_W": 1000.0},
            "params": params,
            "preset": {"preset_id": "illustrative_v1", "scenario": "boiler"},
        }
        resp = api_client.post("/api/v1/simulate", json=payload)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["result"]["status"] == "ok"
        assert body["result"]["COP"] == pytest.approx(expected_cop, rel=1e-4)
        assert len(body["result"]["state_points"]) == 12
        assert body["result"]["flows"]["W_pump_1_W"] > 0.0
        assert body["result"]["flows"]["W_pump_2_W"] > 0.0
        assert body["result"]["flows"]["W_comp_1_W"] > 0.0
        assert body["result"]["flows"]["W_comp_W"] + body["result"]["flows"]["W_pump_W"] == pytest.approx(
            body["result"]["electric_power_W"], rel=1e-6
        )
        assert len(body["graph"]["nodes"]) == 13
        assert len(body["graph"]["edges"]) == 17


def test_ejector_expansion_api_simulate_elbel_0d(api_client: TestClient) -> None:
    payload = {
        "topology_id": "ejector_expansion",
        "conditions": {"T_evap_K": 283.15, "T_cond_K": 308.15, "Q_evap_W": 1000.0},
        "params": {"ejector_model": 1.0, "eta_is": 0.70, "eta_elbel": 0.65},
        "preset": {"preset_id": "illustrative_v1", "scenario": "boiler"},
    }
    resp = api_client.post("/api/v1/simulate", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["result"]["status"] == "ok"
    assert body["result"]["COP"] == pytest.approx(7.003314, rel=1e-4)
    assert len(body["result"]["state_points"]) == 9
    assert body["criteria"]["values"]["ejector_throat_area_m2_per_kW"] is None
    assert "0D" in body["criteria"]["reasons"]["ejector_throat_area_m2_per_kW"]


def test_c1_return_pump_tespy_infeasible_has_no_numbers() -> None:
    bad = {**C1_ELBEL_PARAMS, "pump_pr": 0.95}
    res = TOPOLOGIES["c1_return_pump_tespy"].run(CONDITIONS, bad)
    assert res.status == "infeasible"
    assert res.reason is not None
    assert res.cop is None
    assert res.electric_power_W is None
    assert res.condenser_duty_W is None
    assert res.state_points == ()
    assert res.diagnostics == {}
    assert res.mass_flows_kg_per_s == {}
    assert len(graph_for("c1_return_pump_tespy", C1_ELBEL_PARAMS).nodes) == 13
