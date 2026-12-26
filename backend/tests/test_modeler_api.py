"""API minimale du modélisateur (M1) : catalogue, validate, solve, sécurité.

Preuves mesurées (TESPy 0.12.4 épinglé) :

- ``GET /api/v1/model/catalog`` sert le catalogue introspectif
  (51 composants dont les éjecteurs maison, arguments de
  construction du catalogue, bornes ``eta_s`` [0, 1]) ;
- ``validate`` accepte les trois modèles fournis du spike et rejette
  tout le reste par erreurs structurées pointant le composant ou la
  connexion fautif : type inconnu (y compris chemins pointés et
  ``__import__`` — aucun module nommé par l'entrée n'est importé),
  argument de construction inconnu ou non numérique, paramètre
  inconnu, spécification inconnue ou non numérique, identifiants
  dupliqués, composant fantôme, port invalide pour le genre de
  connexion, auto-connexion, modèle trop grand, corps non-objet ;
- les équations utilisateur sont rejetées avant toute évaluation
  (un marqueur fichier prouve qu'aucune expression ne tourne) ;
- ``solve`` reproduit les valeurs du moteur sur les cas fournis et
  ne rapporte aucune valeur hors statut ``ok`` (sous/sur-spécification
  comprises) ; la borne de temps produit un statut ``timeout`` explicite ;
- les endpoints existants et le contrat des cycles restent inchangés.
"""

from __future__ import annotations

import copy
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from r718_cycles.modeler import json_model as engine
from r718_cycles.modeler.json_model import case_model, solve_json_model


def _kinds(errors: list[dict[str, Any]]) -> list[str]:
    return [e["kind"] for e in errors]


def _find_id(model: dict[str, Any], *path: str) -> dict[str, Any]:
    """Retrouve un composant/connexion par identifiant dans un modèle muté."""
    section = path[0]
    wanted = path[1]
    for item in model[section]:
        if item["id"] == wanted:
            return item
    raise AssertionError(f"{section} {wanted!r} not found")


def _assert_close_nested(actual: dict[str, Any], expected: dict[str, Any]) -> None:
    """Égalité des clés et approximation relative feuille par feuille."""
    assert actual.keys() == expected.keys()
    for group, items in expected.items():
        assert actual[group].keys() == items.keys()
        for item, values in items.items():
            assert actual[group][item].keys() == values.keys()
            for key, value in values.items():
                got = actual[group][item][key]
                if value is None:
                    assert got is None
                elif isinstance(value, str):
                    assert got == value
                else:
                    assert got == pytest.approx(value, rel=1e-12)


def _validate(client: TestClient, model: Any) -> dict[str, Any]:
    response = client.post("/api/v1/model/validate", json=model)
    assert response.status_code == 200, response.text
    return response.json()


def _solve(client: TestClient, model: Any) -> dict[str, Any]:
    response = client.post("/api/v1/model/solve", json=model)
    assert response.status_code == 200, response.text
    return response.json()


def test_catalog_endpoint(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/model/catalog")
    assert response.status_code == 200
    catalog = response.json()
    assert catalog["tespy_version"] == "0.12.4"
    assert catalog["component_count"] >= 50
    assert "HemConstantPressureEjector" in catalog["components"]
    assert "Elbel0DEjector" in catalog["components"]
    splitter = catalog["components"]["Splitter"]
    assert [a["name"] for a in splitter["constructor_arguments"]] == ["num_out"]
    eta_s = catalog["components"]["Compressor"]["parameters"]["eta_s"]
    assert (eta_s["min"], eta_s["max"]) == (0.0, 1.0)


@pytest.mark.parametrize(
    "name", [
        "simple_stage", "c1_ejector", "simple_stage_power",
        "two_stage_flash_tank", "two_stage_intercooler",
    ]
)
def test_validate_accepts_shipped_cases(api_client: TestClient, name: str) -> None:
    body = _validate(api_client, case_model(name))
    assert body["valid"] is True
    assert body["errors"] == []
    assert body["limits"]["max_components"] >= 1


@pytest.mark.parametrize(
    "name", [
        "simple_stage", "c1_ejector", "simple_stage_power",
        "two_stage_flash_tank", "two_stage_intercooler",
    ]
)
def test_solve_matches_engine(api_client: TestClient, name: str) -> None:
    model = case_model(name)
    body = _solve(api_client, model)
    expected = solve_json_model(model)
    assert body["status"] == expected["status"] == "ok"
    _assert_close_nested(
        {"components": body["components"], "connections": body["connections"]},
        {
            "components": expected["components"],
            "connections": expected["connections"],
        },
    )


def test_solve_power_connection_carries_compressor_power(
    api_client: TestClient,
) -> None:
    body = _solve(api_client, case_model("simple_stage_power"))
    assert body["status"] == "ok"
    assert body["connections"]["elec"]["E"] == pytest.approx(
        body["components"]["compressor"]["P"], rel=1e-12
    )


def test_unknown_component_type_structured(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    _find_id(model, "components", "compressor")["type"] = "NoSuchComponent"
    body = _validate(api_client, model)
    assert body["valid"] is False
    error = next(
        e for e in body["errors"] if e["kind"] == "unknown_component_type"
    )
    assert error["component_id"] == "compressor"
    solved = _solve(api_client, model)
    assert solved["status"] == "build_error"
    assert solved["components"] == {}
    assert solved["connections"] == {}
    assert solved["positions"] == {}


@pytest.mark.parametrize(
    "evil_type",
    [
        "__import__",
        "os.system",
        "tespy.components.Compressor",
        "r718_cycles.components.ejector_tespy.hem_constant_pressure."
        "HemConstantPressureEjector",
        "",
    ],
)
def test_type_names_never_imported(api_client: TestClient, evil_type: str) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    _find_id(model, "components", "compressor")["type"] = evil_type
    body = _validate(api_client, model)
    assert body["valid"] is False
    assert "unknown_component_type" in _kinds(body["errors"])


def test_constructor_arguments_from_catalog_only(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    _find_id(model, "components", "compressor")["constructor"] = {"evil": 1}
    body = _validate(api_client, model)
    kinds = _kinds(body["errors"])
    assert "unknown_constructor_argument" in kinds
    error = next(e for e in body["errors"] if e["kind"] == "unknown_constructor_argument")
    assert error["component_id"] == "compressor"

    model2 = copy.deepcopy(case_model("simple_stage"))
    _find_id(model2, "components", "compressor")["constructor"] = {
        "eta_s": {"nested": "object"}
    }
    body2 = _validate(api_client, model2)
    assert "invalid_constructor_argument" in _kinds(body2["errors"])

    model3 = copy.deepcopy(case_model("simple_stage"))
    _find_id(model3, "components", "compressor")["constructor"] = {"num_out": 3}
    body3 = _validate(api_client, model3)
    assert "unknown_constructor_argument" in _kinds(body3["errors"])


def test_unknown_parameter_and_specification(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    _find_id(model, "components", "compressor")["parameters"] = {"not_a_param": 1}
    body = _validate(api_client, model)
    error = next(e for e in body["errors"] if e["kind"] == "unknown_parameter")
    assert error["component_id"] == "compressor"

    model2 = copy.deepcopy(case_model("simple_stage"))
    _find_id(model2, "connections", "cond_outlet")["specifications"]["not_a_prop"] = 1
    body2 = _validate(api_client, model2)
    error2 = next(e for e in body2["errors"] if e["kind"] == "unknown_specification")
    assert error2["connection_id"] == "cond_outlet"


def test_invalid_specification_value(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    _find_id(model, "connections", "evap_outlet")["specifications"]["T"] = (
        "278.15; import os"
    )
    body = _validate(api_client, model)
    error = next(
        e for e in body["errors"] if e["kind"] == "invalid_specification_value"
    )
    assert error["connection_id"] == "evap_outlet"
    solved = _solve(api_client, model)
    assert solved["status"] == "build_error"
    assert solved["components"] == {}


def test_user_equations_rejected_never_evaluated(api_client: TestClient) -> None:
    marker = Path("/tmp/modeler_api_pwned_marker")
    marker.unlink(missing_ok=True)
    model = copy.deepcopy(case_model("simple_stage"))
    model["equations"] = [
        {
            "label": "evil",
            "expression": (
                "__import__('pathlib').Path('/tmp/modeler_api_pwned_marker')"
                ".write_text('pwned')"
            ),
            "variables": {"ref_m": {"connection": "ev_inlet", "variable": "m"}},
        }
    ]
    body = _validate(api_client, model)
    assert "user_equations_not_supported" in _kinds(body["errors"])
    solved = _solve(api_client, model)
    assert solved["status"] == "build_error"
    assert solved["components"] == {}
    assert not marker.exists()


def test_duplicate_ids(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    model["components"].append(copy.deepcopy(model["components"][0]))
    body = _validate(api_client, model)
    assert "duplicate_component_id" in _kinds(body["errors"])

    model2 = copy.deepcopy(case_model("simple_stage"))
    model2["connections"].append(copy.deepcopy(model2["connections"][0]))
    body2 = _validate(api_client, model2)
    assert "duplicate_connection_id" in _kinds(body2["errors"])


def test_unknown_component_and_invalid_port(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    _find_id(model, "connections", "ev_inlet")["to"]["component"] = "ghost"
    body = _validate(api_client, model)
    error = next(e for e in body["errors"] if e["kind"] == "unknown_component")
    assert error["connection_id"] == "ev_inlet"
    assert error["component_id"] == "ghost"

    model2 = copy.deepcopy(case_model("simple_stage"))
    _find_id(model2, "connections", "evap_outlet")["to"]["port"] = "in9"
    body2 = _validate(api_client, model2)
    error2 = next(e for e in body2["errors"] if e["kind"] == "invalid_port")
    assert error2["connection_id"] == "evap_outlet"
    assert error2["component_id"] == "compressor"


def test_power_connection_to_fluid_port_rejected(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage_power"))
    _find_id(model, "connections", "elec")["to"]["port"] = "in1"
    body = _validate(api_client, model)
    error = next(e for e in body["errors"] if e["kind"] == "invalid_port")
    assert error["connection_id"] == "elec"


def test_self_connection_rejected(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    conn = _find_id(model, "connections", "evap_inlet")
    conn["from"] = {"component": "valve", "port": "out1"}
    conn["to"] = {"component": "valve", "port": "in1"}
    body = _validate(api_client, model)
    error = next(e for e in body["errors"] if e["kind"] == "self_connection")
    assert error["connection_id"] == "evap_inlet"


def test_oversized_model_rejected(api_client: TestClient) -> None:
    components = [
        {"id": f"c{i}", "type": "Valve"} for i in range(101)
    ]
    model = {
        "components": components,
        "connections": [
            {
                "id": "only",
                "from": {"component": "c0", "port": "out1"},
                "to": {"component": "c1", "port": "in1"},
            }
        ],
    }
    body = _validate(api_client, model)
    assert body["valid"] is False
    error = next(e for e in body["errors"] if e["kind"] == "model_too_large")
    assert error["field"] == "components"
    solved = _solve(api_client, model)
    assert solved["status"] == "build_error"


def test_non_object_body_rejected(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/model/validate", json=[1, 2, 3])
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is False
    assert body["errors"][0]["kind"] == "invalid_model"


def test_oversized_body_rejected_413(api_client: TestClient) -> None:
    model = case_model("simple_stage")
    model["name"] = "x" * 1_100_000
    response = api_client.post("/api/v1/model/solve", json=model)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "model_too_large"


def test_under_specified_solve_has_no_values(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    _find_id(model, "connections", "ev_inlet").pop("specifications", None)
    body = _solve(api_client, model)
    assert body["status"] == "not_converged"
    assert body["components"] == {}
    assert body["connections"] == {}
    assert body["diagnostics"] is not None


def test_over_specified_solve_has_no_values(api_client: TestClient) -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    _find_id(model, "connections", "cond_outlet")["specifications"]["p"] = 20000.0
    body = _solve(api_client, model)
    assert body["status"] == "not_converged"
    assert body["components"] == {}
    assert body["connections"] == {}


def test_solve_timeout_status(monkeypatch: pytest.MonkeyPatch) -> None:
    def slow_solve(model: Any) -> dict[str, Any]:
        time.sleep(2.0)
        return {"status": "ok"}

    monkeypatch.setattr(engine, "_solve_validated", slow_solve)
    result = solve_json_model(case_model("simple_stage"), timeout_s=0.2)
    assert result["status"] == "timeout"
    assert result["components"] == {}
    assert result["connections"] == {}
    assert result["errors"][0]["kind"] == "solve_timeout"


def test_templates_endpoints(api_client: TestClient) -> None:
    listed = api_client.get("/api/v1/model/templates")
    assert listed.status_code == 200
    names = listed.json()["templates"]
    assert names == ["simple_stage", "c1_ejector", "simple_stage_power"]
    for name in names:
        got = api_client.get(f"/api/v1/model/template/{name}")
        assert got.status_code == 200
        assert got.json()["components"]
    for bad in ("nope", "simple_stage.json"):
        missing = api_client.get(f"/api/v1/model/template/{bad}")
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "unknown_template"
    traversal = api_client.get("/api/v1/model/template/..%2Fcatalog")
    assert traversal.status_code == 404


def test_existing_endpoints_unchanged(api_client: TestClient) -> None:
    health = api_client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["api_version"] == "v1"
    topologies = api_client.get("/api/v1/topologies")
    assert topologies.status_code == 200
    assert "simple_stage" in topologies.text
