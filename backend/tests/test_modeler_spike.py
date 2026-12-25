"""Spike modélisateur graphique TESPy : catalogue, JSON, diagnostics, export.

Preuves mesurées à la construction (TESPy 0.12.4 épinglé) :

- catalogue introspectif : 51 composants (49 TESPy + les éjecteurs
  maison ``HemConstantPressureEjector`` et ``Elbel0DEjector``
  découverts comme sous-classes de ``EjectorBase``), ports fluide et
  puissance, paramètres avec quantité, unité SI et bornes
  (``eta_s`` : [0, 1] mesuré) ; seule la classe abstraite
  ``Subsystem`` n'y est pas instanciable aux valeurs par défaut,
  erreur rapportée dans son entrée ;
- les trois modèles JSON des cas (``simple_stage``, ``c1_ejector``,
  ``simple_stage_power``) se résolvent et reproduisent les réseaux
  codés en dur existants à la précision du solveur (C1 : ``w`` et
  rapport de pression identiques aux chiffres imprimés) ; la
  connexion de puissance explicite ``PowerSource -> Compressor``
  donne ``E`` exactement égal à la puissance compresseur ;
- les équations utilisateur sont rejetées sans évaluation depuis
  l'API minimale (aucun analyseur à liste blanche encore) ;
- sous-spécification (débit retiré) : ``TESPyNetworkError``
  comptable (« 2 required, 1 supplied »), analyse structurelle
  structurée ``underdetermined`` et journal de pré-solution ;
  sur-spécification (trois propriétés d'état sur une connexion) :
  erreur explicite « overdetermines the state of the fluid » ;
- export/import natif TESPy : la classe personnalisée de l'éjecteur
  est conservée avec son module complet quand elle est importable,
  les deux réseaux convergent et l'écart maximal mesuré sur les
  débits est de 1,3e-15 (réseau C1).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from r718_cycles.cycles_tespy.c1_precompression import run_c1_valve_tespy
from r718_cycles.cycles_tespy.simple_stage_ref import run_simple_stage_tespy
from r718_cycles.modeler.catalog import discover_component_classes, generate_catalog
from r718_cycles.modeler.json_model import (
    case_model,
    export_import_probe,
    solve_json_model,
    specification_diagnostics,
)
from r718_cycles.types import Conditions

C1_CONDITIONS = Conditions.from_celsius(t_evap_c=10.0, t_cond_c=35.0, q_evap_w=1000.0)
C1_PARAMS: dict[str, float] = {
    "eta_is": 0.7,  # fixture — TODO: verify source
    "eta_nozzle": 0.9,  # fixture — TODO: verify source
    "eta_mix": 0.95,  # fixture — TODO: verify source
    "eta_diffuser": 0.9,  # fixture — TODO: verify source
    "pump_pr": 1.05,  # fixture C1 — TODO: verify source
    "pump_eta_s": 0.7,  # fixture — TODO: verify source
}
SIMPLE_CONDITIONS = Conditions.from_celsius(
    t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0
)


def test_catalog_discovers_tespy_and_house_ejectors() -> None:
    registry = discover_component_classes()
    assert "HemConstantPressureEjector" in registry
    assert "Elbel0DEjector" in registry
    assert "Compressor" in registry and "PowerSource" in registry
    assert len(registry) >= 50


def test_catalog_ports_parameters_units_bounds() -> None:
    catalog = generate_catalog()
    assert catalog["tespy_version"] == "0.12.4"
    assert catalog["component_count"] >= 50
    hem = catalog["components"]["HemConstantPressureEjector"]
    assert hem["fluid_inlets"] == ["in1", "in2"]
    assert hem["fluid_outlets"] == ["out1"]
    assert hem["module"].startswith("r718_cycles.components.ejector_tespy")
    eta_nozzle = hem["parameters"]["eta_nozzle"]
    assert eta_nozzle["quantity"] == "efficiency"
    assert eta_nozzle["si_unit"] == "1"
    assert (eta_nozzle["min"], eta_nozzle["max"]) == (0.0, 1.0)
    elbel = catalog["components"]["Elbel0DEjector"]
    assert elbel["fluid_inlets"] == ["in1", "in2"]
    assert "eta" in elbel["parameters"]
    compressor = catalog["components"]["Compressor"]
    assert compressor["power_inlets"] == ["power"]
    assert compressor["power_outlets"] == []
    assert catalog["components"]["PowerSource"]["power_outlets"] == ["power"]
    assert (compressor["parameters"]["eta_s"]["min"],
            compressor["parameters"]["eta_s"]["max"]) == (0.0, 1.0)
    # Arguments de construction : noms issus des paramètres d'instance.
    splitter_args = catalog["components"]["Splitter"]["constructor_arguments"]
    assert [a["name"] for a in splitter_args] == ["num_out"]
    compressor_args = {a["name"] for a in compressor["constructor_arguments"]}
    assert "eta_s" in compressor_args
    hem_args = {a["name"] for a in hem["constructor_arguments"]}
    assert "eta_nozzle" in hem_args
    fluid_props = catalog["connections"]["Connection"]["specifiable_properties"]
    for name in ("T", "p", "h", "m", "x"):
        assert name in fluid_props
    assert fluid_props["T"]["si_unit"] == "kelvin"
    power_props = catalog["connections"]["PowerConnection"]["specifiable_properties"]
    assert "E" in power_props
    assert fluid_props["fluid"]["value_kind"] == "composition"
    assert fluid_props["T"]["value_kind"] == "number"
    state_props = catalog["connections"]["Connection"]["state_properties"]
    for name in ("T", "p", "x"):
        assert name in state_props
    # Seule la classe abstraite Subsystem peut ne pas s'instancier.
    errors = {
        name for name, entry in catalog["components"].items()
        if entry["instantiation_error"] is not None
    }
    assert errors <= {"Subsystem"}


def test_committed_catalog_snapshot_is_fresh() -> None:
    """Le catalogue commité est régénéré par le code, jamais édité à la main."""
    snapshot = Path(__file__).resolve().parents[1] / (
        "r718_cycles/modeler/catalog.json"
    )
    committed = json.loads(snapshot.read_text(encoding="utf-8"))
    assert committed == generate_catalog()


def test_json_simple_stage_matches_reference_network() -> None:
    reference = run_simple_stage_tespy(SIMPLE_CONDITIONS, {"eta_is": 0.7})
    assert reference.status == "ok"
    result = solve_json_model(case_model("simple_stage"))
    assert result["status"] == "ok", result["reason"]
    assert result["positions"]["compressor"] == {"x": 3.0, "y": 2.0}
    cop = (
        result["components"]["evaporator"]["Q"]
        / result["components"]["compressor"]["P"]
    )
    assert cop == pytest.approx(reference.cop, rel=1e-9)
    outlet = result["connections"]["evap_outlet"]
    point1 = reference.state_points[0]
    assert outlet["T"] == pytest.approx(point1.T_K, abs=1e-9)
    assert outlet["p"] == pytest.approx(point1.P_Pa, rel=1e-9)
    assert outlet["h"] == pytest.approx(point1.h_J_per_kg, rel=1e-9)


def test_json_c1_with_ejector_matches_reference_network() -> None:
    reference = run_c1_valve_tespy(C1_CONDITIONS, C1_PARAMS)
    assert reference.status == "ok"
    result = solve_json_model(case_model("c1_ejector"))
    assert result["status"] == "ok", result["reason"]
    w_from_flows = (
        result["connections"]["ev_out"]["m"]
        / result["connections"]["pump_out"]["m"]
    )
    assert w_from_flows == pytest.approx(reference.entrainment_ratio, rel=1e-9)
    assert result["components"]["ejector"]["w"] == pytest.approx(
        reference.entrainment_ratio, rel=1e-9
    )
    ratio = (
        result["connections"]["ej_out"]["p"] / result["connections"]["ev_out"]["p"]
    )
    assert ratio == pytest.approx(
        reference.discharge_to_evap_pressure_ratio, rel=1e-9
    )
    electric = (
        result["components"]["compressor"]["P"]
        + result["components"]["pump"]["P"]
    )
    cop = result["components"]["evaporator"]["Q"] / electric
    assert cop == pytest.approx(reference.cop, rel=1e-9)


def test_json_power_connection_carries_compressor_power() -> None:
    plain = solve_json_model(case_model("simple_stage"))
    powered = solve_json_model(case_model("simple_stage_power"))
    assert plain["status"] == powered["status"] == "ok"
    assert powered["connections"]["elec"]["E"] == pytest.approx(
        powered["components"]["compressor"]["P"], rel=1e-12
    )
    assert powered["components"]["compressor"]["P"] == pytest.approx(
        plain["components"]["compressor"]["P"], rel=1e-12
    )


def test_user_equations_rejected_without_evaluation() -> None:
    """Aucun analyseur à liste blanche : rejet explicite, expression jamais évaluée."""
    marker = Path("/tmp/modeler_pwned_marker")
    marker.unlink(missing_ok=True)
    model = copy.deepcopy(case_model("simple_stage"))
    model["equations"] = [
        {
            "label": "evil",
            "expression": (
                "__import__('pathlib').Path('/tmp/modeler_pwned_marker')"
                ".write_text('pwned')"
            ),
            "variables": {"ref_m": {"connection": "ev_inlet", "variable": "m"}},
        }
    ]
    result = solve_json_model(model)
    assert result["status"] == "build_error"
    assert result["errors"][0]["kind"] == "user_equations_not_supported"
    assert result["components"] == {}
    assert result["connections"] == {}
    assert not marker.exists()


def test_under_specified_model_diagnostics() -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    for conn in model["connections"]:
        if conn["id"] == "ev_inlet":
            conn.pop("specifications", None)
    diag = specification_diagnostics(model)
    assert diag["status"] == "not_converged"
    assert diag["converged"] is False
    assert diag["error_type"] == "TESPyNetworkError"
    assert "not provided enough parameters" in (diag["reason"] or "")
    structural = diag["diagnostics"]["structural_analysis"]
    assert isinstance(structural, list) and structural
    assert any(
        isinstance(block, dict) and block.get("kind") == "underdetermined"
        for block in structural
    )
    presolve = diag["diagnostics"]["presolve_log"]
    assert isinstance(presolve, list) and presolve


def test_over_specified_model_diagnostics() -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    for conn in model["connections"]:
        if conn["id"] == "cond_outlet":
            conn["specifications"]["p"] = 20000.0
    diag = specification_diagnostics(model)
    assert diag["status"] == "not_converged"
    assert diag["converged"] is False
    assert "overdetermines the state of the fluid" in (diag["reason"] or "")


def test_build_error_on_unknown_component_type() -> None:
    model = copy.deepcopy(case_model("simple_stage"))
    model["components"][0]["type"] = "NoSuchComponent"
    result = solve_json_model(model)
    assert result["status"] == "build_error"
    assert "unknown component type" in (result["reason"] or "")
    assert result["connections"] == {}


def test_export_import_keeps_custom_ejector() -> None:
    report = export_import_probe(case_model("c1_ejector"))
    assert report["status"] == "ok", report["reason"]
    assert report["converged_before"] is True
    assert report["converged_after"] is True
    assert report["custom_preserved"] is True
    ejector = report["components"]["ejector"]
    assert ejector["custom"] is True
    assert ejector["class"].endswith(
        "ejector_tespy.hem_constant_pressure.HemConstantPressureEjector"
    )
    assert report["max_abs_difference"] is not None
    assert report["max_abs_difference"] < 1e-9
