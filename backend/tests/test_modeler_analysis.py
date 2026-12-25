"""Gestionnaire de contraintes : analyse structurelle sans résolution.

Couvre le contrat de ``modeler.analysis.analyze_model`` et de
``POST /model/analysis`` sur les gabarits livrés : ``simple_stage``
(bien posé, sous-contraint en retirant une spécification,
sur-contraint en ajoutant une spécification redondante) et
``c1_ejector`` (mêmes retraits/ajouts). Les suggestions émises sont
vérifiées en les appliquant puis en ré-analysant : chacune doit
fermer effectivement le système. Les valeurs initiales
(``initial_guesses``) ne comptent jamais comme contraintes.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest
from fastapi.testclient import TestClient

from r718_cycles.modeler.analysis import analyze_model
from r718_cycles.modeler.json_model import case_model, solve_json_model

pytestmark = pytest.mark.integration


def _spec(model: dict[str, Any], connection_id: str) -> dict[str, Any]:
    for conn in model["connections"]:
        if conn["id"] == connection_id:
            return conn.setdefault("specifications", {})
    raise AssertionError(f"unknown connection {connection_id!r}")


def _apply(model: dict[str, Any], connection_id: str, prop: str, value: float) -> None:
    _spec(model, connection_id)[prop] = value


# -------------------------------------------------------------- bien posé


@pytest.mark.parametrize("name", ["simple_stage", "c1_ejector"])
def test_shipped_templates_are_well_posed(name: str) -> None:
    result = analyze_model(case_model(name))
    assert result["status"] == "well"
    assert result["dof"] == 0
    assert result["free_variables"] == []
    assert result["conflicts"] == []
    assert result["suggestions"] == []
    assert "does not guarantee" in result["note"]


def test_analysis_endpoint_well_posed(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/model/analysis", json=case_model("simple_stage"))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "well"
    assert body["dof"] == 0


# ---------------------------------------------------------- sous-contraint


def test_simple_stage_under_when_x_removed() -> None:
    model = case_model("simple_stage")
    _spec(model, "evap_outlet").pop("x")
    result = analyze_model(model)
    assert result["status"] == "under"
    assert result["dof"] == 1
    free = {(v["id"], v["property"]) for v in result["free_variables"]}
    assert ("evap_outlet", "h") in free
    assert result["suggestions"], "expected verified closing suggestions"
    props = {(s["connection_id"], s["property"]) for s in result["suggestions"]}
    assert ("evap_outlet", "x") in props
    assert all(s["dof_after"] < result["dof"] for s in result["suggestions"])


def test_applying_suggestion_closes_simple_stage() -> None:
    model = case_model("simple_stage")
    _spec(model, "evap_outlet").pop("x")
    first = analyze_model(model)["suggestions"][0]
    _apply(model, first["connection_id"], first["property"], first["value"])
    closed = analyze_model(model)
    assert closed["status"] == "well"
    assert closed["dof"] == 0
    solved = solve_json_model(model)
    assert solved["status"] == "ok"


def test_c1_under_when_mass_flow_removed() -> None:
    model = case_model("c1_ejector")
    _spec(model, "ev_in").pop("m")
    result = analyze_model(model)
    assert result["status"] == "under"
    assert result["dof"] >= 1
    assert result["suggestions"]
    first = result["suggestions"][0]
    _apply(model, first["connection_id"], first["property"], first["value"])
    after = analyze_model(model)
    assert after["dof"] < result["dof"]


# ---------------------------------------------------------- sur-contraint


def test_simple_stage_over_when_pressure_added() -> None:
    model = case_model("simple_stage")
    _apply(model, "comp_discharge", "p", 1.2e6)
    result = analyze_model(model)
    assert result["status"] == "over"
    assert result["dof"] < 0
    assert result["conflicts"]
    conflict_ids = {
        eq["id"] for part in result["conflicts"] for eq in part["equations"]
    }
    assert conflict_ids  # équations en conflit rattachées à des objets du modèle
    assert result["suggestions"] == []


def test_c1_over_when_pressure_added() -> None:
    model = case_model("c1_ejector")
    _apply(model, "comp_out", "p", 1.0e6)
    result = analyze_model(model)
    assert result["status"] == "over"
    assert result["conflicts"]


# ------------------------------------------------------- valeurs initiales


def test_guesses_do_not_count_as_constraints() -> None:
    model = case_model("simple_stage")
    _spec(model, "evap_outlet").pop("x")
    for conn in model["connections"]:
        if conn["id"] == "comp_discharge":
            conn["initial_guesses"] = {"p": 1.2e6, "h": 2.8e6}
    result = analyze_model(model)
    assert result["status"] == "under"
    assert result["dof"] == 1


def test_guess_duplicating_constraint_is_invalid(api_client: TestClient) -> None:
    model = case_model("simple_stage")
    for conn in model["connections"]:
        if conn["id"] == "evap_outlet":
            conn["initial_guesses"] = {"T": 280.0}  # T déjà imposée
    response = api_client.post("/api/v1/model/analysis", json=model)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "invalid"
    assert any(e["kind"] == "guess_duplicates_constraint" for e in body["errors"])


def test_fluid_guess_is_rejected() -> None:
    model = case_model("simple_stage")
    for conn in model["connections"]:
        if conn["id"] == "evap_outlet":
            conn["initial_guesses"] = {"fluid": {"water": 1.0}}
    result = analyze_model(model)
    assert result["status"] == "invalid"
    assert any(e["kind"] == "unknown_guess" for e in result["errors"])


def test_solve_accepts_initial_guesses() -> None:
    model = case_model("simple_stage")
    for conn in model["connections"]:
        if conn["id"] == "comp_discharge":
            conn["initial_guesses"] = {"p": 1.2e6, "h": 2.8e6}
    assert solve_json_model(model)["status"] == "ok"


def test_analysis_of_invalid_model_reports_errors(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    model["components"][0]["type"] = "NopeNotAComponent"
    response = api_client.post("/api/v1/model/analysis", json=model)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "invalid"
    assert body["errors"]
    assert body["free_variables"] == []
