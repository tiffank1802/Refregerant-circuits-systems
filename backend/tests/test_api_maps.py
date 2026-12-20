"""Tests for the precomputed selection-maps API (read-only store)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.errors import ApiError, install_error_handlers
from api.maps_store import load_map
from api.routes_maps import router
from api.settings import Settings


def _make_app(maps_dir: Path) -> FastAPI:
    """Build a minimal app wired to *maps_dir*."""
    app = FastAPI()
    app.state.settings = Settings(maps_dir=maps_dir)
    install_error_handlers(app)
    app.include_router(router, prefix="/api/v1")
    return app


def _write_map(maps_dir: Path, name: str, payload: dict[str, object]) -> None:
    (maps_dir / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")


def _seed_maps(maps_dir: Path) -> dict[str, dict[str, object]]:
    """Write two valid maps plus index.json and a broken JSON file."""
    valid_a: dict[str, object] = {
        "T_evap_C": [5.0],
        "T_cond_C": [35.0],
        "winner": [["simple_stage"]],
        "provenance": {
            "illustrative": True,
            "criterion": "exergy_efficiency",
            "scenario": "boiler",
            "constraint_set": {"name": "none"},
            "parsimony_tol": None,
        },
    }
    valid_b: dict[str, object] = {
        "T_evap_C": [5.0],
        "T_cond_C": [35.0],
        "winner": [["simple_stage"]],
        "provenance": {
            "illustrative": True,
            "criterion": "primary_cop",
            "scenario": "waste",
            "constraint_set": {"name": "illustrative"},
            "parsimony_tol": 0.02,
        },
    }
    _write_map(maps_dir, "alpha_map", valid_a)
    _write_map(maps_dir, "zulu_map", valid_b)
    (maps_dir / "index.json").write_text(json.dumps({"maps": []}), encoding="utf-8")
    (maps_dir / "broken.json").write_text("{not valid json", encoding="utf-8")
    return {"alpha_map": valid_a, "zulu_map": valid_b}


def test_list_maps_returns_valid_entries(tmp_path: Path) -> None:
    _seed_maps(tmp_path)
    client = TestClient(_make_app(tmp_path))

    response = client.get("/api/v1/maps")

    assert response.status_code == 200
    body = response.json()
    assert body["contract_version"] == "1.1"
    assert body["maps_dir_exists"] is True
    assert [entry["name"] for entry in body["maps"]] == ["alpha_map", "zulu_map"]

    alpha = body["maps"][0]
    assert alpha["criterion"] == "exergy_efficiency"
    assert alpha["scenario"] == "boiler"
    assert alpha["constraint_set"] == "none"
    assert alpha["parsimonious"] is False
    assert alpha["illustrative"] is True

    zulu = body["maps"][1]
    assert zulu["criterion"] == "primary_cop"
    assert zulu["scenario"] == "waste"
    assert zulu["constraint_set"] == "illustrative"
    assert zulu["parsimonious"] is True
    assert zulu["illustrative"] is True


def test_get_map_returns_payload(tmp_path: Path) -> None:
    seeded = _seed_maps(tmp_path)
    client = TestClient(_make_app(tmp_path))

    response = client.get("/api/v1/maps/alpha_map")

    assert response.status_code == 200
    assert response.json() == seeded["alpha_map"]


def test_get_map_unknown_returns_404(tmp_path: Path) -> None:
    _seed_maps(tmp_path)
    client = TestClient(_make_app(tmp_path))

    response = client.get("/api/v1/maps/does_not_exist")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "unknown_map", "message": "unknown map 'does_not_exist'", "field": "name"}
    }


def test_get_map_index_and_broken_are_unknown(tmp_path: Path) -> None:
    _seed_maps(tmp_path)
    client = TestClient(_make_app(tmp_path))

    index_response = client.get("/api/v1/maps/index")
    broken_response = client.get("/api/v1/maps/broken")

    assert index_response.status_code == 404
    assert index_response.json()["error"]["code"] == "unknown_map"
    assert broken_response.status_code == 404
    assert broken_response.json()["error"]["code"] == "unknown_map"


def test_load_map_rejects_path_traversal(tmp_path: Path) -> None:
    _seed_maps(tmp_path)

    with pytest.raises(ApiError) as exc_info:
        load_map(tmp_path, "../secret")

    assert exc_info.value.status_code == 404
    assert exc_info.value.code == "unknown_map"
    assert exc_info.value.field == "name"


def test_list_maps_missing_dir(tmp_path: Path) -> None:
    missing = tmp_path / "no_such_dir"
    client = TestClient(_make_app(missing))

    response = client.get("/api/v1/maps")

    assert response.status_code == 200
    assert response.json() == {
        "contract_version": "1.1",
        "maps_dir_exists": False,
        "maps": [],
    }
