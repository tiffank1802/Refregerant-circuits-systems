"""Tests for the water saturation HTTP route and its direct function."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.errors import install_error_handlers
from api.routes_water import router
from api.settings import Settings
from api.water import saturation_curve
from r718_cycles.props import DEFAULT_BACKEND

BASE_URL = "/api/v1/water/saturation"
ARRAY_FIELDS = (
    "T_K",
    "P_Pa",
    "hf_J_per_kg",
    "hg_J_per_kg",
    "sf_J_per_kgK",
    "sg_J_per_kgK",
    "vf_m3_per_kg",
    "vg_m3_per_kg",
)


@pytest.fixture()
def client() -> TestClient:
    """Minimal app wired to the default settings."""
    app = FastAPI()
    app.state.settings = Settings()
    install_error_handlers(app)
    app.include_router(router, prefix="/api/v1")
    return TestClient(app)


def test_saturation_endpoint_returns_curve(client: TestClient) -> None:
    response = client.get(BASE_URL, params={"T_min_K": 278.15, "T_max_K": 373.15, "n": 20})
    assert response.status_code == 200
    data = response.json()
    assert data["contract_version"] == "1.0"
    assert data["T_triple_K"] == pytest.approx(273.16)
    for name in ARRAY_FIELDS:
        assert len(data[name]) == 20, name
    assert data["T_K"][0] == 278.15
    assert data["T_K"][-1] == 373.15
    pressures = data["P_Pa"]
    assert all(a < b for a, b in zip(pressures, pressures[1:]))
    for i in range(20):
        assert data["hg_J_per_kg"][i] > data["hf_J_per_kg"][i]
        assert data["sg_J_per_kgK"][i] > data["sf_J_per_kgK"][i]
        assert data["vg_m3_per_kg"][i] > data["vf_m3_per_kg"][i]


def test_first_pressure_matches_backend_reference(client: TestClient) -> None:
    response = client.get(BASE_URL, params={"T_min_K": 278.15, "T_max_K": 373.15, "n": 20})
    assert response.status_code == 200
    data = response.json()
    expected = DEFAULT_BACKEND.saturation_pressure(278.15)
    assert data["P_Pa"][0] == pytest.approx(expected, rel=1e-12)


def test_last_pressure_is_steam_table_sanity_band(client: TestClient) -> None:
    # Sanity band (not a reference): the well-known steam-table saturation
    # pressure at 373.15 K is 101325 Pa, checked within 5 %.
    response = client.get(BASE_URL, params={"T_min_K": 278.15, "T_max_K": 373.15, "n": 20})
    assert response.status_code == 200
    p_last = response.json()["P_Pa"][-1]
    assert abs(p_last - 101325.0) / 101325.0 <= 0.05


@pytest.mark.parametrize(
    ("params", "code", "field"),
    [
        ({"T_min_K": 200.0, "T_max_K": 373.15, "n": 20}, "out_of_bounds", "T_min_K"),
        ({"T_min_K": 278.15, "T_max_K": 700.0, "n": 20}, "out_of_bounds", "T_max_K"),
        ({"T_min_K": 350.0, "T_max_K": 300.0, "n": 20}, "out_of_bounds", "T_min_K"),
        ({"T_min_K": 278.15, "T_max_K": 373.15, "n": 1}, "out_of_bounds", "n"),
        ({"T_min_K": 278.15, "T_max_K": 373.15, "n": 501}, "out_of_bounds", "n"),
    ],
)
def test_saturation_endpoint_validation_errors(
    client: TestClient, params: dict[str, object], code: str, field: str | None
) -> None:
    response = client.get(BASE_URL, params=params)
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"error"}
    err = body["error"]
    assert set(err) == {"code", "message", "field"}
    assert err["code"] == code
    assert isinstance(err["message"], str) and err["message"]
    assert err["field"] == field


def test_missing_T_max_K_is_validation_error(client: TestClient) -> None:
    response = client.get(BASE_URL, params={"T_min_K": 278.15, "n": 20})
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "validation_error"


def test_non_numeric_T_min_K_is_validation_error(client: TestClient) -> None:
    response = client.get(BASE_URL, params={"T_min_K": "abc", "T_max_K": 373.15, "n": 20})
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "validation_error"


def test_saturation_curve_direct_call_returns_requested_points() -> None:
    result = saturation_curve(278.15, 300.0, 2, 500)
    assert len(result.T_K) == 2
    assert result.T_K[0] == 278.15
    assert result.T_K[1] == 300.0
