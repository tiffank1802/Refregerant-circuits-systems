"""Acceptation éditeur : modèle construit par les actions UI, résolu.

La fixture ``simple_stage_via_editor.json`` est générée par les
actions d'édition du canevas Studio (``frontend/scripts/
build-simple-stage-via-editor.ts`` — régénérer après tout changement
aux actions) : modèle vide, palette, connexions port à port,
spécifications par les setters usuels. Le test la résout et exige
le COP du template livré ; le jumeau vitest
(``editorActions.test.ts``) fige l'égalité structurelle.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from r718_cycles.modeler.catalog import generate_catalog
from r718_cycles.modeler.json_model import case_model, solve_json_model
from r718_cycles.modeler.validation import validate_model

FIXTURE = Path(__file__).parent / "fixtures" / "simple_stage_via_editor.json"


def test_editor_built_simple_stage_solves_to_template_cop() -> None:
    built = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert validate_model(built, generate_catalog()) == []
    solved_built = solve_json_model(built)
    solved_template = solve_json_model(case_model("simple_stage"))
    assert solved_built["status"] == solved_template["status"] == "ok"
    assert solved_built["performance"]["COP"] == pytest.approx(
        solved_template["performance"]["COP"], rel=1e-12
    )
