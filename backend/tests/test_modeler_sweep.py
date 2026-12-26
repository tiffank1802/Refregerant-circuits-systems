"""Études paramétriques du Studio : balayage, démarrage à chaud, COP.

Preuves mesurées (TESPy 0.12.4 épinglé, modèle ``simple_stage``) :

- un balayage sur ``eta_s`` [0.7, 0.01, 0.7] donne [ok, not_converged,
  ok] ; les points 0 et 2 (après l'échec, démarrage à chaud depuis le
  dernier ``ok``) reproduisent les résolutions indépendantes sans
  démarrage à chaud — le démarrage à chaud ne change pas le résultat ;
- le modèle de base n'est jamais muté (copie profonde par point) ;
- bornes : nombre de points, budget de temps total (restes
  ``skipped``), annulation coopérative entre les points ;
- les trois modèles livrés définissent un COP (évaporateur /
  compresseur [+ pompe]) reproduisant le ratio manuel des valeurs
  résolues ; spécification invalide = erreurs structurées, jamais de
  valeur inventée (dénominateur nul ou terme absent -> ``None``).
"""

from __future__ import annotations

import copy
import time
import types
from typing import Any

import pytest
from fastapi.testclient import TestClient

from r718_cycles.modeler import sweep as sweep_module
from r718_cycles.modeler.json_model import case_model, solve_json_model
from r718_cycles.modeler.performance import compute_performance
from r718_cycles.modeler.sweep import MAX_SWEEP_POINTS, SweepSpecError, run_sweep

ETA_VARY = {"kind": "component_parameter", "component": "compressor", "parameter": "eta_s"}


def _with_eta(model: dict[str, Any], eta: float) -> dict[str, Any]:
    """Copie du modèle avec ``eta_s`` du compresseur imposé à ``eta``."""
    copied = copy.deepcopy(model)
    for component in copied["components"]:
        if component["id"] == "compressor":
            component["parameters"]["eta_s"] = eta
    return copied


def _assert_close_nested(actual: Any, expected: Any, rel: float = 1e-6) -> None:
    """Égalité approchée récursive des structures de valeurs résolues."""
    if isinstance(expected, dict):
        assert isinstance(actual, dict)
        assert set(actual.keys()) == set(expected.keys())
        for key in expected:
            _assert_close_nested(actual[key], expected[key], rel)
    elif expected is None:
        assert actual is None
    elif isinstance(expected, str):
        # Feuilles texte (propriété dérivée « phase » de CoolProp).
        assert actual == expected
    else:
        assert actual == pytest.approx(expected, rel=rel, abs=1e-9)


def test_sweep_matches_independent_solves_including_after_failure() -> None:
    """Trois points balayés == trois résolutions indépendantes, échec inclus."""
    base = case_model("simple_stage")
    result = run_sweep(base, ETA_VARY, [0.7, 0.01, 0.7])
    assert result["status"] == "ok"
    points = result["points"]
    assert [point["status"] for point in points] == ["ok", "not_converged", "ok"]
    # Le point en échec ne rapporte aucune valeur (jamais interpolé).
    assert points[1]["connections"] == {}
    assert points[1]["components"] == {}
    assert points[1]["performance"] == {}
    for index in (0, 2):
        independent = solve_json_model(_with_eta(base, 0.7))
        assert independent["status"] == "ok"
        _assert_close_nested(points[index]["connections"], independent["connections"])
        _assert_close_nested(points[index]["components"], independent["components"])
        _assert_close_nested(points[index]["performance"], independent["performance"])
        assert points[index]["performance"]["COP"] == pytest.approx(
            independent["performance"]["COP"], rel=1e-9
        )


def test_sweep_never_mutates_the_base_model() -> None:
    """Copie par point : le modèle d'entrée ressort identique, bits pour bits."""
    base = case_model("simple_stage")
    before = copy.deepcopy(base)
    run_sweep(base, ETA_VARY, [0.7, 0.6])
    assert base == before
    # evap_outlet.T est owned par l'adaptateur de conditions : la variation
    # passe par la condition T_evap_K (adaptateur appliqué par point).
    run_sweep(
        base,
        {"kind": "condition", "name": "T_evap_K"},
        [278.15, 283.15],
        conditions={"T_evap_K": 283.15, "T_cond_K": 318.15, "Q_evap_W": 1e6},
    )
    assert base == before


def test_sweep_connection_specification_variation() -> None:
    """Varier une spécification de connexion scalaire existante (non owned).

    ``c1_ejector`` n'a pas d'adaptateur de conditions : ses specs restent
    variées directement (sur simple_stage, evap_outlet.T est owned —
    voir test_modeler_sweep_conditions).
    """
    base = case_model("c1_ejector")
    vary_t = {"kind": "connection_specification", "connection": "ev_out", "property": "T"}
    result = run_sweep(base, vary_t, [278.15, 283.15])
    assert result["status"] == "ok"
    for point, expected_t in zip(result["points"], [278.15, 283.15], strict=True):
        assert point["status"] == "ok"
        assert point["connections"]["ev_out"]["T"] == pytest.approx(expected_t)
        assert point["performance"]["COP"] > 0


def test_sweep_spec_validation() -> None:
    """Bornes et entrées : toujours ``SweepSpecError``, jamais un solveur."""
    base = case_model("simple_stage")
    with pytest.raises(SweepSpecError, match="at most"):
        run_sweep(base, ETA_VARY, [0.7] * (MAX_SWEEP_POINTS + 1))
    with pytest.raises(SweepSpecError, match="non-empty"):
        run_sweep(base, ETA_VARY, [])
    with pytest.raises(SweepSpecError, match="finite number"):
        run_sweep(base, ETA_VARY, [0.7, float("nan")])  # type: ignore[list-item]
    with pytest.raises(SweepSpecError, match="unknown component"):
        run_sweep(base, {"kind": "component_parameter", "component": "nope", "parameter": "eta_s"}, [0.7])
    with pytest.raises(SweepSpecError, match="not set on component"):
        # ``pr`` n'est pas imposé par le modèle livré : ce n'est pas une entrée.
        run_sweep(base, {"kind": "component_parameter", "component": "compressor", "parameter": "pr"}, [3.0])
    with pytest.raises(SweepSpecError, match="unknown connection"):
        run_sweep(base, {"kind": "connection_specification", "connection": "nope", "property": "T"}, [278.15])
    with pytest.raises(SweepSpecError, match="not set"):
        # comp_discharge ne porte aucune spécification.
        run_sweep(base, {"kind": "connection_specification", "connection": "comp_discharge", "property": "p"}, [1e5])
    with pytest.raises(SweepSpecError, match="not set"):
        # ``fluid`` est un objet imbriqué, pas une entrée scalaire.
        run_sweep(base, {"kind": "connection_specification", "connection": "evap_outlet", "property": "fluid"}, [1.0])
    with pytest.raises(SweepSpecError, match="unknown vary kind"):
        run_sweep(base, {"kind": "expression", "source": "eta_s * 2"}, [0.7])


def test_sweep_cancel_between_points() -> None:
    """Annulation coopérative : le reste est ``skipped``, jamais résolu."""
    base = case_model("simple_stage")
    seen: list[int] = []

    def on_point(point: dict[str, Any]) -> None:
        seen.append(point["index"])

    result = run_sweep(
        base, ETA_VARY, [0.7, 0.65, 0.6],
        should_cancel=lambda: bool(seen), on_point=on_point,
    )
    assert result["status"] == "cancelled"
    assert [point["status"] for point in result["points"]] == ["ok", "skipped", "skipped"]
    assert all("cancelled" in (point["reason"] or "") for point in result["points"][1:])


def test_sweep_time_budget_skips_remaining(monkeypatch: pytest.MonkeyPatch) -> None:
    """Budget total épuisé entre les points : restes ``skipped`` explicites.

    Horloge monotone factice injectée dans le module du balayage
    (départ et premier contrôle à 0, puis 100 s) : déterministe quelle
    que soit la vitesse réelle d'un point chaud.
    """
    base = case_model("simple_stage")
    ticks = iter([0.0, 0.0, 100.0, 100.0, 100.0])
    monkeypatch.setattr(
        sweep_module, "time", types.SimpleNamespace(monotonic=lambda: next(ticks))
    )
    result = run_sweep(base, ETA_VARY, [0.7, 0.65, 0.6], time_budget_s=0.05)
    assert result["status"] == "timeout"
    assert result["points"][0]["status"] == "ok"
    assert [point["status"] for point in result["points"][1:]] == ["skipped", "skipped"]
    assert all("time budget" in (point["reason"] or "") for point in result["points"][1:])


def test_templates_ship_a_cop_matching_manual_ratio() -> None:
    """Chaque modèle livré définit COP = Q_evaporateur / puissances absorbées."""
    for name in ("simple_stage", "simple_stage_power", "c1_ejector"):
        result = solve_json_model(case_model(name))
        assert result["status"] == "ok", name
        components = result["components"]
        manual = components["evaporator"]["Q"] / components["compressor"]["P"]
        if name == "c1_ejector":
            manual = components["evaporator"]["Q"] / (
                components["compressor"]["P"] + components["pump"]["P"]
            )
        assert result["performance"]["COP"] == pytest.approx(manual, rel=1e-12)
        assert result["performance"]["COP"] > 0


def test_performance_spec_errors_are_structured() -> None:
    """Spécification fautive : erreurs de validation, statut build_error."""
    base = case_model("simple_stage")
    bad_component = copy.deepcopy(base)
    bad_component["performance"] = [
        {"id": "COP", "numerator": {"component": "ghost", "quantity": "Q"},
         "denominator": [{"component": "compressor", "quantity": "P"}]}
    ]
    result = solve_json_model(bad_component)
    assert result["status"] == "build_error"
    assert "unknown_performance_component" in [e["kind"] for e in result["errors"]]

    bad_quantity = copy.deepcopy(base)
    bad_quantity["performance"] = [
        {"id": "COP", "numerator": {"component": "evaporator", "quantity": "P"},
         "denominator": [{"component": "compressor", "quantity": "P"}]}
    ]
    result = solve_json_model(bad_quantity)
    assert result["status"] == "build_error"
    assert "unknown_performance_quantity" in [e["kind"] for e in result["errors"]]

    bad_sign = copy.deepcopy(base)
    bad_sign["performance"] = [
        {"id": "COP", "numerator": {"component": "evaporator", "quantity": "Q", "sign": 2},
         "denominator": [{"component": "compressor", "quantity": "P"}]}
    ]
    result = solve_json_model(bad_sign)
    assert result["status"] == "build_error"
    assert "invalid_performance_sign" in [e["kind"] for e in result["errors"]]


def test_performance_none_when_denominator_zero_or_term_missing() -> None:
    """Dénominateur nul ou terme absent : ``None``, jamais un nombre inventé."""
    model = {
        "performance": [
            {"id": "ZERO_DEN", "numerator": {"component": "evap", "quantity": "Q"},
             "denominator": [{"component": "comp", "quantity": "P"}]},
            {"id": "MISSING", "numerator": {"component": "evap", "quantity": "Q"},
             "denominator": [{"component": "comp", "quantity": "absent"}]},
            {"id": "HEAT", "numerator": {"component": "cond", "quantity": "Q", "sign": -1},
             "denominator": [{"component": "comp", "quantity": "P"}]},
        ]
    }
    values = {"evap": {"Q": 10.0}, "comp": {"P": 0.0}, "cond": {"Q": -30.0}}
    computed = compute_performance(model, values)
    assert computed["ZERO_DEN"] is None
    assert computed["MISSING"] is None
    values["comp"]["P"] = 5.0
    assert compute_performance(model, values)["HEAT"] == pytest.approx(6.0)


def _wait_terminal(client: TestClient, sweep_id: str, timeout_s: float = 60.0) -> dict[str, Any]:
    """Interroge la tâche jusqu'à un statut terminal (ou expiration)."""
    deadline = time.monotonic() + timeout_s
    snapshot: dict[str, Any] = {}
    while time.monotonic() < deadline:
        snapshot = client.get(f"/api/v1/model/sweep/{sweep_id}").json()
        if snapshot["status"] != "running":
            return snapshot
        time.sleep(0.05)
    raise AssertionError(f"sweep {sweep_id} still running after {timeout_s}s: {snapshot}")


def test_sweep_endpoint_completes_with_cop(api_client: TestClient) -> None:
    """POST puis GET : tâche completed, points ok avec COP du modèle livré."""
    body = {"model": case_model("simple_stage"), "vary": ETA_VARY, "values": [0.7, 0.6]}
    started = api_client.post("/api/v1/model/sweep", json=body)
    assert started.status_code == 200
    payload = started.json()
    assert payload["status"] == "running"
    snapshot = _wait_terminal(api_client, payload["sweep_id"])
    assert snapshot["status"] == "completed"
    assert [point["status"] for point in snapshot["points"]] == ["ok", "ok"]
    assert all(point["performance"]["COP"] > 0 for point in snapshot["points"])


def test_sweep_endpoint_rejects_invalid_spec(api_client: TestClient) -> None:
    """422 invalid_sweep sur borne dépassée ou entrée absente ; 404 inconnu."""
    model = case_model("simple_stage")
    too_many = api_client.post(
        "/api/v1/model/sweep",
        json={"model": model, "vary": ETA_VARY, "values": [0.7] * (MAX_SWEEP_POINTS + 1)},
    )
    assert too_many.status_code == 422
    assert too_many.json()["error"]["code"] == "invalid_sweep"
    unset = api_client.post(
        "/api/v1/model/sweep",
        json={"model": model, "vary": {"kind": "component_parameter", "component": "compressor", "parameter": "pr"}, "values": [3.0]},
    )
    assert unset.status_code == 422
    unknown = api_client.get("/api/v1/model/sweep/does-not-exist")
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "unknown_sweep"


def test_sweep_endpoint_cancel(api_client: TestClient) -> None:
    """POST cancel : la tâche se termine ``cancelled``, restes ``skipped``."""
    body = {
        "model": case_model("simple_stage"),
        "vary": ETA_VARY,
        "values": [0.7, 0.69, 0.68, 0.67, 0.66, 0.65, 0.64, 0.63],
    }
    sweep_id = api_client.post("/api/v1/model/sweep", json=body).json()["sweep_id"]
    cancelled = api_client.post(f"/api/v1/model/sweep/{sweep_id}/cancel")
    assert cancelled.status_code == 200
    snapshot = _wait_terminal(api_client, sweep_id, timeout_s=30.0)
    assert snapshot["status"] == "cancelled"
    assert len(snapshot["points"]) == len(body["values"])
    statuses = [point["status"] for point in snapshot["points"]]
    first_skipped = statuses.index("skipped") if "skipped" in statuses else len(statuses)
    assert all(status == "ok" for status in statuses[:first_skipped])
    assert all(status == "skipped" for status in statuses[first_skipped:])
