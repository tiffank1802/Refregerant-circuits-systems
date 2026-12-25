"""HTTP API v1: endpoints, statuses, error envelope, cache, CORS, timeout."""

from __future__ import annotations

import json
import logging
import time

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from api.settings import Settings
from conftest import SIMPLE_REQUEST
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.types import Conditions

V1 = "/api/v1"


def _error(response, status: int, code: str, field: str | None) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"error"} and set(body["error"]) == {"code", "message", "field"}
    assert body["error"]["code"] == code and body["error"]["field"] == field
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def test_health_topologies_presets(api_client: TestClient) -> None:
    health = api_client.get(f"{V1}/health").json()
    assert health["status"] == "ok" and health["contract_version"] == "1.1"
    assert health["api_version"] == "v1" and health["coolprop_version"]
    listing = api_client.get(f"{V1}/topologies").json()
    assert [t["id"] for t in listing["topologies"]] == list(TOPOLOGIES)
    one = api_client.get(f"{V1}/topologies/ejector_boost").json()
    assert one["family"] == "hybrid" and one["contract_version"] == "1.1"
    _error(api_client.get(f"{V1}/topologies/nope"), 404, "unknown_topology", "topology_id")
    presets = api_client.get(f"{V1}/presets").json()["presets"]
    assert [p["id"] for p in presets] == ["illustrative_v1"] and presets[0]["illustrative"]
    _error(api_client.get(f"{V1}/nothing-here"), 404, "not_found", None)


def test_graph_endpoint(api_client: TestClient) -> None:
    body = {"topology_id": "n_stage_flash_cascade", "params": {"eta_is": 0.7, "n_stages": 3}}
    graph = api_client.post(f"{V1}/graph", json=body).json()
    assert len(graph["nodes"]) == 13 and len(graph["edges"]) == 17
    assert all(edge["mass_flow_kg_per_s"] is None for edge in graph["edges"])
    body["params"]["n_stages"] = 2.5
    _error(api_client.post(f"{V1}/graph", json=body), 422, "validation_error", "params.n_stages")
    _error(
        api_client.post(f"{V1}/graph", json={"topology_id": "simple_stage", "params": {}}),
        422, "missing_parameter", "params.eta_is",
    )


def test_simulate_matches_direct_computation_and_caches(
    api_client: TestClient, contract_conditions: Conditions
) -> None:
    first = api_client.post(f"{V1}/simulate", json=SIMPLE_REQUEST)
    assert first.status_code == 200 and first.headers["X-Cache"] == "miss"
    body = first.json()
    direct = TOPOLOGIES["simple_stage"].run(contract_conditions, {"eta_is": 0.7})
    assert body["result"]["COP"] == pytest.approx(direct.cop, rel=1e-12)
    assert body["result"]["flows"]["W_comp_1_W"] == pytest.approx(
        direct.electric_power_W, rel=1e-12
    )
    assert body["criteria"] is None and body["criteria_provenance"] is None
    assert body["graph"]["topology_id"] == "simple_stage"
    assert all(
        e["mass_flow_kg_per_s"] is not None
        for e in body["graph"]["edges"] if e["kind"] == "refrigerant"
    )
    second = api_client.post(f"{V1}/simulate", json=SIMPLE_REQUEST)
    assert second.headers["X-Cache"] == "hit" and second.json() == body
    json.dumps(body, allow_nan=False)


def test_simulate_criteria_from_preset_or_explicit(api_client: TestClient) -> None:
    preset = {"preset_id": "illustrative_v1", "scenario": "boiler"}
    body = api_client.post(f"{V1}/simulate", json={**SIMPLE_REQUEST, "preset": preset}).json()
    assert body["criteria_provenance"] == {
        "preset_id": "illustrative_v1", "scenario": "boiler",
        "illustrative": True, "T0_K": pytest.approx(308.15),
    }
    assert body["criteria"]["values"]["n_wheels"] == 10.0  # as in the Step 4a hand check
    explicit = {
        "T0_K": 308.15, "primary_energy_per_electric": 2.5, "primary_energy_per_heat": 1.11,
        "tip_speed_m_per_s": 350.0, "work_coefficient": 0.5,
    }
    other = api_client.post(
        f"{V1}/simulate", json={**SIMPLE_REQUEST, "criteria_params": explicit}
    ).json()
    assert other["criteria"]["values"] == body["criteria"]["values"]
    assert other["criteria_provenance"]["illustrative"] is None
    both = {**SIMPLE_REQUEST, "criteria_params": explicit, "preset": preset}
    _error(api_client.post(f"{V1}/simulate", json=both), 422, "validation_error", "preset")
    bad = {**SIMPLE_REQUEST, "preset": {"preset_id": "nope", "scenario": "boiler"}}
    _error(api_client.post(f"{V1}/simulate", json=bad), 404, "unknown_preset", "preset.preset_id")
    bad = {**SIMPLE_REQUEST, "preset": {"preset_id": "illustrative_v1", "scenario": "x"}}
    _error(api_client.post(f"{V1}/simulate", json=bad), 404, "unknown_scenario", "preset.scenario")
    bad = {**SIMPLE_REQUEST, "criteria_params": {**explicit, "work_coefficient": 2.0}}
    _error(api_client.post(f"{V1}/simulate", json=bad), 422, "out_of_bounds", "criteria_params")


@pytest.mark.parametrize(
    ("conditions", "status"),
    [
        ({"T_evap_K": 318.15, "T_cond_K": 278.15, "Q_evap_W": 1000.0}, "infeasible"),
        ({"T_evap_K": 278.15, "T_cond_K": 318.15, "Q_evap_W": 0.0}, "infeasible"),
        ({"T_evap_K": 250.0, "T_cond_K": 318.15, "Q_evap_W": 1000.0}, "out_of_domain"),
    ],
)
def test_physics_statuses_are_http_200(
    api_client: TestClient, conditions: dict, status: str
) -> None:
    response = api_client.post(f"{V1}/simulate", json={**SIMPLE_REQUEST, "conditions": conditions})
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["status"] == status and result["reason"]
    assert result["COP"] is None and result["state_points"] == []
    json.dumps(response.json(), allow_nan=False)


def test_request_errors_use_the_envelope(api_client: TestClient) -> None:
    def post(payload: dict):
        return api_client.post(f"{V1}/simulate", json=payload)

    bad = {**SIMPLE_REQUEST, "conditions": {**SIMPLE_REQUEST["conditions"], "T_evap_K": "278"}}
    _error(post(bad), 422, "validation_error", "body.conditions.T_evap_K")
    bad = {**SIMPLE_REQUEST, "conditions": {"T_evap_K": 278.15, "T_cond_K": 318.15}}
    _error(post(bad), 422, "validation_error", "body.conditions.Q_evap_W")
    _error(post({**SIMPLE_REQUEST, "params": {"eta_is": 1.5}}), 422, "out_of_bounds", "params.eta_is")
    _error(post({**SIMPLE_REQUEST, "params": {"eta_is": True}}), 422, "validation_error", "body.params.eta_is")
    _error(post({**SIMPLE_REQUEST, "params": {"eta_is": 0.7, "zz": 1.0}}), 422, "unknown_parameter", "params.zz")
    _error(post({**SIMPLE_REQUEST, "topology_id": "nope"}), 404, "unknown_topology", "topology_id")
    raw = json.dumps(SIMPLE_REQUEST).replace("1000.0", "NaN")
    response = api_client.post(
        f"{V1}/simulate", content=raw, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422 and response.json()["error"]["code"] == "validation_error"


def test_compare(api_client: TestClient) -> None:
    conditions = SIMPLE_REQUEST["conditions"]
    items = [
        {"topology_id": "simple_stage", "params": {"eta_is": 0.7}},
        {"label": "flash N=3", "topology_id": "n_stage_flash_cascade",
         "params": {"eta_is": 0.7, "n_stages": 3}},
        {"topology_id": "steam_jet_single", "params": {
            "T_gen_K": 393.15, "eta_nozzle": 0.9, "eta_mix": 0.95,
            "eta_diffuser": 0.9, "eta_pump": 0.7}},
    ]
    body = api_client.post(f"{V1}/compare", json={"conditions": conditions, "items": items}).json()
    assert [i["label"] for i in body["items"]] == ["simple_stage", "flash N=3", "steam_jet_single"]
    assert [i["result"]["cop_basis"] for i in body["items"]] == ["electric", "electric", "thermal"]
    assert set(body) == {"contract_version", "items", "criteria_provenance"}  # no ranking
    assert all(set(i) == {"label", "topology_id", "result", "criteria"} for i in body["items"])
    nine = {"conditions": conditions, "items": [items[0]] * 9}
    _error(api_client.post(f"{V1}/compare", json=nine), 422, "too_many_items", "items")
    eight = {"conditions": conditions, "items": [items[0]] * 8}
    assert api_client.post(f"{V1}/compare", json=eight).status_code == 200
    _error(
        api_client.post(f"{V1}/compare", json={"conditions": conditions, "items": []}),
        422, "validation_error", "items",
    )
    bad = {"conditions": conditions, "items": [items[0], {"topology_id": "simple_stage", "params": {"eta_is": 2.0}}]}
    _error(api_client.post(f"{V1}/compare", json=bad), 422, "out_of_bounds", "items.1.params.eta_is")


def test_cors_allows_localhost_only(api_client: TestClient) -> None:
    ok = api_client.get(f"{V1}/health", headers={"Origin": "http://localhost:5173"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"
    ok = api_client.get(f"{V1}/health", headers={"Origin": "http://127.0.0.1:3000"})
    assert ok.headers["access-control-allow-origin"] == "http://127.0.0.1:3000"
    other = api_client.get(f"{V1}/health", headers={"Origin": "http://example.com"})
    assert "access-control-allow-origin" not in other.headers
    e2b = api_client.get(
        f"{V1}/health", headers={"Origin": "https://5173-abc123.e2b.app"}
    )
    assert "access-control-allow-origin" not in e2b.headers
    preflight = api_client.options(
        f"{V1}/simulate",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_e2b_app_only_when_explicitly_enabled(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert Settings().cors_allow_e2b_app is False
    monkeypatch.delenv("R718_API_CORS_ALLOW_E2B_APP", raising=False)
    assert Settings.from_env().cors_allow_e2b_app is False
    monkeypatch.setenv("R718_API_CORS_ALLOW_E2B_APP", "0")
    assert Settings.from_env().cors_allow_e2b_app is False
    monkeypatch.setenv("R718_API_CORS_ALLOW_E2B_APP", "1")
    assert Settings.from_env().cors_allow_e2b_app is True

    app = create_app(Settings(maps_dir=tmp_path, cors_allow_e2b_app=True))
    client = TestClient(app)
    ok = client.get(
        f"{V1}/health", headers={"Origin": "https://5173-abc123.e2b.app"}
    )
    assert ok.headers["access-control-allow-origin"] == "https://5173-abc123.e2b.app"
    local = client.get(f"{V1}/health", headers={"Origin": "http://localhost:5173"})
    assert local.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.get(f"{V1}/health", headers={"Origin": "http://example.com"})
    assert "access-control-allow-origin" not in other.headers


def test_timeout_is_504(tmp_path) -> None:
    app = create_app(Settings(maps_dir=tmp_path, request_timeout_s=0.05))
    original = app.state.service.simulate

    def slow(*args, **kwargs):
        time.sleep(0.4)
        return original(*args, **kwargs)

    app.state.service.simulate = slow
    _error(TestClient(app).post(f"{V1}/simulate", json=SIMPLE_REQUEST), 504, "timeout", None)


def test_request_log_carries_the_physics_status(
    api_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="r718.api")
    api_client.post(f"{V1}/simulate", json=SIMPLE_REQUEST)
    records = [json.loads(r.getMessage()) for r in caplog.records if r.name == "r718.api"]
    assert len(records) == 1
    assert records[0]["path"] == f"{V1}/simulate" and records[0]["status"] == 200
    assert records[0]["topology_id"] == "simple_stage"
    assert records[0]["result_status"] == "ok" and records[0]["cache"] == "miss"


def test_maps_endpoints_with_empty_directory(api_client: TestClient) -> None:
    index = api_client.get(f"{V1}/maps").json()
    assert index["maps_dir_exists"] is False and index["maps"] == []
    _error(api_client.get(f"{V1}/maps/anything"), 404, "unknown_map", "name")
