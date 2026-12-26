"""Balayage d'une condition opératoire (adaptateur appliqué par point).

Une condition déclarée du template (T_evap_K, T_cond_K, Q_evap_W)
peut être l'entrée variée : chaque point est le modèle adapté par
l'adaptateur unique aux conditions du point — la chaleur évaporateur
résolue égale donc la consigne Q_evap à chaque point, même quand
T_evap varie. Varier directement une spécification owned par
l'adaptateur est rejeté avec redirection explicite vers la condition.
"""

from __future__ import annotations

import copy
import time

import pytest
from fastapi.testclient import TestClient

from r718_cycles.modeler.json_model import case_model
from r718_cycles.modeler.sweep import SweepSpecError, run_sweep, validate_sweep_spec

BASE_CONDITIONS = {"T_evap_K": 283.15, "T_cond_K": 318.15, "Q_evap_W": 1e6}


class TestConditionSweep:
    def test_q_evap_constant_across_tevap_sweep(self) -> None:
        base = case_model("simple_stage")
        snapshot = copy.deepcopy(base)
        result = run_sweep(
            base,
            {"kind": "condition", "name": "T_evap_K"},
            [275.15, 283.15, 288.15],
            conditions=BASE_CONDITIONS,
        )
        assert base == snapshot  # jamais muté
        assert result["status"] == "ok"
        for point in result["points"]:
            assert point["status"] == "ok", point
            assert point["components"]["evaporator"]["Q"] == pytest.approx(1e6, rel=1e-9)
            assert point["performance"]["COP"] > 0.0

    def test_sweep_q_condition_matches_requested_duty(self) -> None:
        result = run_sweep(
            case_model("simple_stage"),
            {"kind": "condition", "name": "Q_evap_W"},
            [1e5, 1e6, 1e7],
            conditions=BASE_CONDITIONS,
        )
        duties = [point["components"]["evaporator"]["Q"] for point in result["points"]]
        assert duties == pytest.approx([1e5, 1e6, 1e7], rel=1e-9)
        cops = [point["performance"]["COP"] for point in result["points"]]
        assert cops[0] == pytest.approx(cops[1], rel=1e-12)  # invariante d'échelle
        assert cops[1] == pytest.approx(cops[2], rel=1e-12)

    def test_condition_sweep_requires_base_conditions(self) -> None:
        with pytest.raises(SweepSpecError, match="base 'conditions'"):
            validate_sweep_spec(
                case_model("simple_stage"),
                {"kind": "condition", "name": "T_evap_K"},
                [283.15],
            )

    def test_unknown_condition_rejected(self) -> None:
        with pytest.raises(SweepSpecError, match="unknown condition"):
            validate_sweep_spec(
                case_model("simple_stage"),
                {"kind": "condition", "name": "T_source_K"},
                [300.0],
                BASE_CONDITIONS,
            )

    def test_guard_breaking_value_rejected_with_value_named(self) -> None:
        with pytest.raises(SweepSpecError, match="318.15"):
            validate_sweep_spec(
                case_model("simple_stage"),
                {"kind": "condition", "name": "T_evap_K"},
                [283.15, 318.15],  # T_evap == T_cond : garde violée
                BASE_CONDITIONS,
            )


class TestOwnedSpecBlocking:
    def test_owned_spec_sweep_redirected_to_condition(self) -> None:
        with pytest.raises(SweepSpecError, match="owned by the conditions adapter"):
            validate_sweep_spec(
                case_model("simple_stage"),
                {"kind": "connection_specification", "connection": "evap_outlet", "property": "T"},
                [283.15, 288.15],
                BASE_CONDITIONS,
            )

    def test_owned_mass_flow_blocked_without_conditions_too(self) -> None:
        with pytest.raises(SweepSpecError, match="sweep a condition instead"):
            validate_sweep_spec(
                case_model("simple_stage"),
                {"kind": "connection_specification", "connection": "ev_inlet", "property": "m"},
                [0.5, 1.0],
            )

    def test_non_owned_spec_remains_sweepable(self) -> None:
        model = case_model("simple_stage")
        for connection in model["connections"]:
            if connection["id"] == "comp_discharge":
                connection["specifications"] = {"p": 900000.0}
        validate_sweep_spec(
            model,
            {"kind": "connection_specification", "connection": "comp_discharge", "property": "p"},
            [800000.0, 900000.0],
            BASE_CONDITIONS,
        )  # aucune erreur


class TestConditionSweepApi:
    def test_conditions_declaration_endpoint(self, api_client: TestClient) -> None:
        body = api_client.get("/api/v1/model/conditions").json()
        declaration = body["templates"]["simple_stage"]
        keys = [field["key"] for field in declaration["fields"]]
        assert keys == ["T_evap_K", "T_cond_K", "Q_evap_W"]
        assert {"connection": "ev_inlet", "property": "m"} in declaration["owned"]
        assert declaration["parameters"] == [{"name": "eta_is", "default": 0.7}]

    def test_condition_sweep_job_completes(self, api_client: TestClient) -> None:
        started = api_client.post(
            "/api/v1/model/sweep",
            json={
                "model": case_model("simple_stage"),
                "vary": {"kind": "condition", "name": "T_evap_K"},
                "values": [278.15, 283.15],
                "conditions": BASE_CONDITIONS,
            },
        ).json()
        deadline = time.monotonic() + 60.0
        snapshot = started
        while snapshot["status"] == "running" and time.monotonic() < deadline:
            time.sleep(0.2)
            snapshot = api_client.get(f"/api/v1/model/sweep/{started['sweep_id']}").json()
        assert snapshot["status"] == "completed"
        for point in snapshot["points"]:
            assert point["components"]["evaporator"]["Q"] == pytest.approx(1e6, rel=1e-9)

    def test_owned_spec_sweep_rejected_by_api(self, api_client: TestClient) -> None:
        refused = api_client.post(
            "/api/v1/model/sweep",
            json={
                "model": case_model("simple_stage"),
                "vary": {
                    "kind": "connection_specification",
                    "connection": "evap_outlet",
                    "property": "T",
                },
                "values": [283.15],
                "conditions": BASE_CONDITIONS,
            },
        )
        assert refused.status_code == 422
        assert refused.json()["error"]["code"] == "invalid_sweep"
        assert "condition" in refused.json()["error"]["message"]
