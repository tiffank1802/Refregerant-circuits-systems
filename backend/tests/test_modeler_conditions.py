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

    def test_fluid_change_survives_apply_conditions_r134a(self) -> None:
        """Un fluide changé (R134a) survit à « Apply conditions »."""
        conditions = {"T_evap_K": 283.15, "T_cond_K": 318.15, "Q_evap_W": 1e6}
        model = case_model("simple_stage")
        for conn in model["connections"]:
            if conn.get("kind") != "power":
                conn.setdefault("specifications", {})["fluid"] = {"R134a": 1.0}
        applied = apply_conditions(model, conditions)["model"]
        assert _spec(applied, "evap_outlet")["fluid"] == {"R134a": 1.0}
        for conn in applied["connections"]:
            if conn.get("kind") != "power":
                assert conn["specifications"]["fluid"] == {"R134a": 1.0}
        # Sans spec fluide sur la connexion-règle, l'adaptateur lit le
        # fluide du modèle sur les autres connexions (pas le défaut).
        model2 = case_model("simple_stage")
        for conn in model2["connections"]:
            if conn.get("kind") != "power" and conn["id"] != "evap_outlet":
                conn.setdefault("specifications", {})["fluid"] = {"R134a": 1.0}
            elif conn["id"] == "evap_outlet":
                conn["specifications"].pop("fluid", None)
        applied2 = apply_conditions(model2, conditions)["model"]
        assert _spec(applied2, "evap_outlet")["fluid"] == {"R134a": 1.0}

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


# ---------------------------------------------------------------------------
# Étape 2 de la fusion : two_stage_flash_tank / two_stage_intercooler.
# Templates transcrits des réseaux de référence (cycles_tespy/*_ref.py),
# déclarations de conditions comme données, même interpréteur. La parité
# se joue contre les enveloppes du registre (Result uniforme) : COP,
# chaleur évaporateur, débits des deux boucles et points d'état par rôle.
# ---------------------------------------------------------------------------

import math as _math

from r718_cycles.cycles.two_stage_flash_tespy import run_two_stage_flash_tespy_cycle
from r718_cycles.cycles.two_stage_intercooler_tespy import (
    run_two_stage_intercooler_tespy_cycle,
)
from r718_cycles.modeler.conditions import template_declaration
from r718_cycles.props import backend_for_fluid

_BE = backend_for_fluid("water")


def _geo_p(t_low: float, t_high: float) -> float:
    """Pression intermédiaire géométrique entre les saturations (bords inclus)."""
    return _math.sqrt(_BE.saturation_pressure(t_low) * _BE.saturation_pressure(t_high))


def _eta_from_template(name: str) -> float:
    """eta_s des compresseurs du template (doit égaler le défaut déclaré)."""
    etas = {
        comp["parameters"]["eta_s"]
        for comp in case_model(name)["components"]
        if comp["type"] == "Compressor"
    }
    assert len(etas) == 1
    return etas.pop()


def _assert_parity(name, conditions, runner, params, role_map, extra_flow=None):
    """Modèle adapté résolu vs runner : statuts alignés, nombres au machine-epsilon près."""
    adapted = apply_conditions(case_model(name), conditions)["model"]
    solved = solve_json_model(adapted)
    result = runner(
        Conditions(
            T_evap_K=conditions["T_evap_K"],
            T_cond_K=conditions["T_cond_K"],
            Q_evap_W=conditions["Q_evap_W"],
        ),
        params,
    )
    assert (solved["status"] == "ok") == (result.status == "ok"), (
        f"status mismatch for {name} at {conditions}: "
        f"model={solved['status']} runner={result.status} {result.reason}"
    )
    if result.status != "ok":
        return
    assert solved["performance"]["COP"] == pytest.approx(result.cop, rel=1e-9)
    assert solved["components"]["evaporator"]["Q"] == pytest.approx(
        conditions["Q_evap_W"], rel=1e-9
    )
    assert solved["connections"]["evap_outlet"]["m"] == pytest.approx(
        result.mass_flows_kg_per_s["evaporator"], rel=1e-9
    )
    if extra_flow is not None:
        connection, key = extra_flow
        assert solved["connections"][connection]["m"] == pytest.approx(
            result.mass_flows_kg_per_s[key], rel=1e-9
        )
    for point in result.state_points:
        values = solved["connections"][role_map[point.role]]
        for key, reference in (("T", point.T_K), ("p", point.P_Pa), ("h", point.h_J_per_kg)):
            assert values[key] == pytest.approx(reference, rel=1e-9), f"{point.role}.{key}"


class TestTwoStageTemplateInvariants:
    @pytest.mark.parametrize("name", ["two_stage_flash_tank", "two_stage_intercooler"])
    def test_shipped_specs_match_declared_defaults(self, name: str) -> None:
        """Les specs livrées égalent l'adaptateur aux conditions par défaut déclarées."""
        declaration = template_declaration(name)
        assert declaration is not None and declaration["parameters"] == [
            {"name": "eta_is", "default": 0.7}
        ]
        assert _eta_from_template(name) == 0.7
        defaults = {f["key"]: f["default_si"] for f in declaration["fields"]}
        adapted = apply_conditions(case_model(name), defaults)["model"]
        shipped = case_model(name)
        for owned in declaration["owned"]:
            conn_id, prop = owned["connection"], owned["property"]
            spec_shipped = _spec(shipped, conn_id).get(prop, "<absent>")
            spec_adapted = _spec(adapted, conn_id).get(prop, "<absent>")
            assert spec_shipped == spec_adapted, f"{name}:{conn_id}.{prop}"


FLASH_ROLE_MAP = {
    "evap_outlet": "evap_outlet",
    "comp1_discharge": "comp1_discharge",
    "cond_outlet": "cond_outlet",
    "tank1_inlet": "tank1_inlet",
    "tank1_liquid_out": "tank1_liquid_out",
    "tank1_vapor_out": "tank1_vapor_out",
    "comp2_discharge": "comp2_discharge",
    "evap_inlet": "evap_inlet",
}


class TestFlashParity:
    """Grille bouteille flash : nominal, bords P_int (5 % des saturations), ∆T serré, Q extrêmes."""

    def _conditions(self, t_ev, t_cd, p_int, q):
        return {"T_evap_K": t_ev, "T_cond_K": t_cd, "P_int_Pa": p_int, "Q_evap_W": q}

    @pytest.mark.parametrize(
        ("t_ev", "t_cd", "p_int", "q"),
        [
            (283.15, 318.15, _geo_p(283.15, 318.15), 1e6),
            (278.15, 318.15, _BE.saturation_pressure(278.15) * 1.05, 1e5),
            (283.15, 318.15, _BE.saturation_pressure(318.15) * 0.95, 1e6),
            (278.15, 283.15, _geo_p(278.15, 283.15), 1e5),
            (288.15, 338.15, _geo_p(288.15, 338.15), 5e5),
            (283.15, 318.15, _geo_p(283.15, 318.15), 1.0),
            (283.15, 318.15, _geo_p(283.15, 318.15), 1e7),
        ],
    )
    def test_matches_runner(self, t_ev, t_cd, p_int, q) -> None:
        _assert_parity(
            "two_stage_flash_tank",
            self._conditions(t_ev, t_cd, p_int, q),
            run_two_stage_flash_tespy_cycle,
            {"eta_is": _eta_from_template("two_stage_flash_tank"), "P_int_Pa": p_int},
            FLASH_ROLE_MAP,
            extra_flow=("tank1_vapor_out", "condenser"),
        )

    @pytest.mark.parametrize(
        "p_int",
        [_BE.saturation_pressure(283.15) * 0.9, _BE.saturation_pressure(318.15) * 1.1],
    )
    def test_p_int_out_of_bounds_rejected_like_runner(self, p_int: float) -> None:
        """P_int hors saturations : l'adaptateur rejette, le runner dit infeasible."""
        conditions = self._conditions(283.15, 318.15, p_int, 1e6)
        with pytest.raises(ConditionsError):
            apply_conditions(case_model("two_stage_flash_tank"), conditions)
        result = run_two_stage_flash_tespy_cycle(
            Conditions(T_evap_K=283.15, T_cond_K=318.15, Q_evap_W=1e6),
            {"eta_is": 0.7, "P_int_Pa": p_int},
        )
        assert result.status == "infeasible"


INTER_ROLE_MAP = {
    "evap_outlet": "evap_outlet",
    "comp1_discharge": "comp1_discharge",
    "intercooler1_outlet": "intercooler_outlet",
    "comp2_discharge": "comp2_discharge",
    "cond_outlet": "cond_outlet",
    "evap_inlet": "evap_inlet",
}


class TestIntercoolerParity:
    """Grille échangeur intermédiaire : bande (x=1), surchauffe, bord de bande, échecs."""

    def _conditions(self, t_ev, t_cd, p_int, t_int, q):
        return {
            "T_evap_K": t_ev, "T_cond_K": t_cd, "P_int_Pa": p_int,
            "T_int_out_K": t_int, "Q_evap_W": q,
        }

    @pytest.mark.parametrize(
        ("t_ev", "t_cd", "t_int_mode", "q"),
        [
            (283.15, 318.15, "band", 1e6),
            (283.15, 318.15, "band_minus", 1e6),
            (283.15, 318.15, "superheat20", 1e6),
            (275.15, 308.15, "superheat5", 1e5),
            (278.15, 283.15, "band", 1e5),
            (283.15, 318.15, "band", 1.0),
            (283.15, 318.15, "superheat20", 1e7),
        ],
    )
    def test_matches_runner(self, t_ev, t_cd, t_int_mode, q) -> None:
        p_int = _geo_p(t_ev, t_cd)
        t_sat = _BE.saturation_temperature(p_int)
        t_int = {
            "band": t_sat,
            "band_minus": t_sat - 5e-7,
            "superheat20": t_sat + 20.0,
            "superheat5": t_sat + 5.0,
        }[t_int_mode]
        _assert_parity(
            "two_stage_intercooler",
            self._conditions(t_ev, t_cd, p_int, t_int, q),
            run_two_stage_intercooler_tespy_cycle,
            {
                "eta_is": _eta_from_template("two_stage_intercooler"),
                "P_int_Pa": p_int,
                "T_int_out_K": t_int,
            },
            INTER_ROLE_MAP,
        )

    def test_below_band_rejected_like_runner(self) -> None:
        """T_int_out sous Tsat(P_int) hors tolérance : rejet aligné des deux côtés."""
        p_int = _geo_p(283.15, 318.15)
        t_int = _BE.saturation_temperature(p_int) - 2.0
        with pytest.raises(ConditionsError):
            apply_conditions(
                case_model("two_stage_intercooler"),
                self._conditions(283.15, 318.15, p_int, t_int, 1e6),
            )
        result = run_two_stage_intercooler_tespy_cycle(
            Conditions(T_evap_K=283.15, T_cond_K=318.15, Q_evap_W=1e6),
            {"eta_is": 0.7, "P_int_Pa": p_int, "T_int_out_K": t_int},
        )
        assert result.status == "infeasible"
