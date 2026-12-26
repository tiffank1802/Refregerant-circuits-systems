"""Parité de l'adaptateur conditions (modèle adapté vs cycle de référence).

L'adaptateur backend traduit (T_evap, T_cond, Q_evap) en
spécifications du modèle JSON ; le modèle résolu doit reproduire le
runner TESPy de référence ``run_simple_stage_tespy_cycle`` au
machine-epsilon près (même réseau, mêmes specs) sur une grille
incluant les bords (∆T minimal, T_cond haute, Q minuscule et énorme).

Les tolérances sont relatives et volontairement sans marge occluse :
tout écart au-delà signifierait un adaptateur qui n'écrit pas les
mêmes spécifications que le réseau de référence.
"""

from __future__ import annotations

import copy

import pytest

from r718_cycles.cycles.simple_stage_tespy import run_simple_stage_tespy_cycle
from r718_cycles.modeler.conditions import ConditionsError, apply_conditions
from r718_cycles.modeler.json_model import case_model, solve_json_model
from r718_cycles.types import Conditions

# Rôle du point d'état référence -> connexion du modèle qui le porte.
ROLE2CONN = {
    "evap_outlet": "evap_outlet",
    "comp1_discharge": "comp_discharge",
    "cond_outlet": "cond_outlet",
    "evap_inlet": "evap_inlet",
}


def _spec(model: dict, connection: str) -> dict:
    for conn in model["connections"]:
        if conn["id"] == connection:
            return conn["specifications"]
    raise AssertionError(connection)


class TestConditionsAdapter:
    def test_writes_reference_specs(self) -> None:
        applied = apply_conditions(
            case_model("simple_stage"),
            {"T_evap_K": 283.15, "T_cond_K": 318.15, "Q_evap_W": 1e6},
        )
        model = applied["model"]
        assert _spec(model, "evap_outlet")["T"] == 283.15
        assert _spec(model, "evap_outlet")["x"] == 1.0
        assert _spec(model, "evap_outlet")["fluid"] == {"Water": 1.0}
        assert _spec(model, "cond_outlet")["T"] == 318.15
        assert _spec(model, "cond_outlet")["x"] == 0.0
        assert _spec(model, "ev_inlet")["m"] > 0.0
        assert applied["owned"] == [
            {"connection": "evap_outlet", "property": "T"},
            {"connection": "evap_outlet", "property": "x"},
            {"connection": "evap_outlet", "property": "fluid"},
            {"connection": "cond_outlet", "property": "T"},
            {"connection": "cond_outlet", "property": "x"},
            {"connection": "ev_inlet", "property": "m"},
        ]

    def test_input_model_never_mutated(self) -> None:
        base = case_model("simple_stage")
        snapshot = copy.deepcopy(base)
        apply_conditions(base, {"T_evap_K": 278.15, "T_cond_K": 318.15, "Q_evap_W": 1e6})
        assert base == snapshot

    @pytest.mark.parametrize(
        "conditions",
        [
            {"T_evap_K": 0.0, "T_cond_K": 318.15, "Q_evap_W": 1e6},  # T ≤ 0 K
            {"T_evap_K": 283.15, "T_cond_K": 318.15, "Q_evap_W": 0.0},  # Q nulle
            {"T_evap_K": 283.15, "T_cond_K": 318.15, "Q_evap_W": -1.0},  # Q négative
            {"T_evap_K": 318.15, "T_cond_K": 283.15, "Q_evap_W": 1e6},  # T_cond < T_evap
            {"T_evap_K": 283.15, "T_cond_K": 283.15, "Q_evap_W": 1e6},  # ∆T nul
        ],
    )
    def test_rejects_invalid_conditions(self, conditions: dict) -> None:
        with pytest.raises(ConditionsError):
            apply_conditions(case_model("simple_stage"), conditions)

    def test_rejects_unknown_template(self) -> None:
        with pytest.raises(ConditionsError):
            apply_conditions(
                case_model("c1_ejector"),
                {"T_evap_K": 283.15, "T_cond_K": 318.15, "Q_evap_W": 1e6},
            )


class TestConditionsParity:
    """Grille de parité — le modèle adapté résout comme le runner.

    Grille (T_evap_K, T_cond_K, Q_evap_W) : cas nominal, bords
    (∆T = 5 K, puissance minuscule/énorme, T_cond haute) et valeurs
    extrêmes de la plage utile de l'eau. « Échecsalignés » : quand le
    runner échoue, le modèle adapté doit aussi ne pas converger —
    jamais un succès silencieux d'un côté sans l'autre.
    """

    GRID = [
        (283.15, 318.15, 1e6),
        (278.15, 318.15, 1e6),
        (275.15, 308.15, 1e5),
        (288.15, 338.15, 5e5),
        (278.15, 283.15, 1e5),
        (278.15, 353.15, 1e6),
        (283.15, 318.15, 1.0),
        (283.15, 318.15, 1e7),
    ]

    @pytest.mark.parametrize(("t_evap", "t_cond", "q_evap"), GRID)
    def test_matches_runner(self, t_evap: float, t_cond: float, q_evap: float) -> None:
        adapted = apply_conditions(
            case_model("simple_stage"),
            {"T_evap_K": t_evap, "T_cond_K": t_cond, "Q_evap_W": q_evap},
        )["model"]
        solved = solve_json_model(adapted)
        runner = run_simple_stage_tespy_cycle(
            Conditions(T_evap_K=t_evap, T_cond_K=t_cond, Q_evap_W=q_evap),
            {"eta_is": 0.7},
        )
        assert (solved["status"] == "ok") == (runner.status == "ok"), (
            f"status mismatch at {(t_evap, t_cond, q_evap)}: "
            f"model={solved['status']} runner={runner.status} {runner.reason}"
        )
        if runner.status != "ok":
            return
        assert solved["performance"]["COP"] == pytest.approx(runner.cop, rel=1e-9)
        assert solved["components"]["evaporator"]["Q"] == pytest.approx(q_evap, rel=1e-9)
        assert solved["connections"]["evap_outlet"]["m"] == pytest.approx(
            runner.mass_flow_kg_per_s, rel=1e-9
        )
        for point in runner.state_points:
            values = solved["connections"][ROLE2CONN[point.role]]
            for key, reference in (
                ("T", point.T_K),
                ("p", point.P_Pa),
                ("h", point.h_J_per_kg),
            ):
                assert values[key] == pytest.approx(reference, rel=1e-9), (
                    f"{point.role}.{key} at {(t_evap, t_cond, q_evap)}"
                )
