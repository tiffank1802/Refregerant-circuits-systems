"""Diagrammes p-h/T-s du Studio : familles de courbes par fluide pur.

Vérifie le contrat de ``modeler.diagrams.diagram_data`` et de
``POST /model/diagram`` : les sept familles sont servies pour l'eau et
le R134a sur les deux diagrammes, tous les points sont finis et dans
les plages annoncées, un domaine de zoom resserre les plages, et les
entrées invalides (fluide inconnu, diagramme inconnu) rendent un
statut ``error`` explicite sans nombres fabriqués.
"""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from r718_cycles.modeler.diagrams import FAMILIES, diagram_data

pytestmark = pytest.mark.integration


def _all_points(result: dict) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for family in result["families"].values():
        for line in family["lines"]:
            for segment in line["segments"]:
                points.extend((float(x), float(y)) for x, y in segment)
    return points


@pytest.mark.parametrize("diagram", ["ph", "ts"])
@pytest.mark.parametrize("fluid", ["water", "R134a"])
def test_all_families_served(fluid: str, diagram: str) -> None:
    result = diagram_data(fluid, diagram)
    assert result["status"] == "ok"
    assert set(result["families"]) == set(FAMILIES)
    for name in FAMILIES:
        lines = result["families"][name]["lines"]
        assert lines, name
        assert all(line["label"] for line in lines), name
        assert any(line["segments"] for line in lines), name
    points = _all_points(result)
    assert points
    assert all(math.isfinite(x) and math.isfinite(y) for x, y in points)


@pytest.mark.parametrize("diagram", ["ph", "ts"])
def test_coordinate_ranges_match_diagram(diagram: str) -> None:
    result = diagram_data("water", diagram)
    points = _all_points(result)
    assert result["ranges"]["t_lo_k"] < result["critical_t_k"] < 650.0
    if diagram == "ts":
        temps = [y for _x, y in points]
        assert min(temps) >= result["ranges"]["t_lo_k"] - 40.1
        assert max(temps) <= result["ranges"]["t_hi_k"] + 80.1  # isobares bornées
    else:
        pressures = [x for x, _y in points]
        assert min(pressures) >= result["ranges"]["p_lo_pa"] / 3.0 * 0.999
        assert max(pressures) <= result["ranges"]["p_hi_pa"] * 1.001



def test_family_selection_and_domain_zoom() -> None:
    full = diagram_data("water", "ts")
    zoomed = diagram_data(
        "water", "ts", families=["dome"], domain={"t_lo_k": 300.0, "t_hi_k": 340.0}
    )
    assert set(zoomed["families"]) == {"dome"}
    assert zoomed["ranges"]["t_lo_k"] == 300.0
    assert zoomed["ranges"]["t_hi_k"] == 340.0
    assert zoomed["ranges"]["p_hi_pa"] < full["ranges"]["p_hi_pa"]
    dome_temps = [y for _x, y in _all_points(zoomed)]
    assert min(dome_temps) >= 300.0 - 1e-9
    assert max(dome_temps) <= 340.0 + 1e-9


def test_unknown_fluid_and_diagram_are_errors() -> None:
    bad_fluid = diagram_data("definitely-not-a-fluid", "ph")
    assert bad_fluid["status"] == "error"
    assert bad_fluid["families"] == {}
    bad_diagram = diagram_data("water", "mollier-x")
    assert bad_diagram["status"] == "error"
    assert bad_diagram["families"] == {}


def test_diagram_endpoint(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/model/diagram",
        json={"fluid": "R290", "diagram": "ph", "families": ["dome", "quality"]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["fluid"] == "n-Propane"
    assert set(body["families"]) == {"dome", "quality"}


def test_diagram_endpoint_rejects_unknown_fluid(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/model/diagram", json={"fluid": "bogus-fluid", "diagram": "ts"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "error"
    assert body["reason"]
    assert body["families"] == {}
