"""Contract v1.0: units in docs/contract.md match the schema metadata.

Every schema field carries its unit in ``json_schema_extra["unit"]``. The
document must have, under one heading per schema model, a table with a
``Unit`` column whose rows are exactly the fields of that model with the
same unit strings. The open dictionaries (criteria, diagnostics, flows) are
checked against ``api/units.py`` and against what the cycles actually emit.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pydantic import BaseModel

from api import schemas
from api.serialization import result_to_json
from api.units import (
    ALLOWED_UNITS,
    CRITERIA_UNITS,
    DIAGNOSTIC_UNITS,
    FLOW_KEY_PATTERN,
    FLOW_UNIT,
    UNIT_BY_SUFFIX,
)
from r718_cycles.criteria import CriteriaParams, evaluate_criteria
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.types import Conditions

DOC = Path(__file__).resolve().parents[2] / "docs" / "contract.md"
# Schema model -> heading text of its table in docs/contract.md.
MODEL_SECTIONS: dict[str, str] = {
    "ConditionsIn": "Conditions",
    "TopologySpecOut": "TopologySpec",
    "ParameterSpecOut": "ParameterSpec",
    "DynamicParameterSpecOut": "DynamicParameterSpec",
    "ResultOut": "Result",
    "StatePointOut": "StatePoint",
    "FlowsOut": "flows",
    "CriteriaResultOut": "CriteriaResult",
    "GraphOut": "Graph",
    "NodeOut": "Node",
    "PositionOut": "Position",
    "EdgeOut": "Edge",
    "PresetOut": "Preset",
    "PresetCriteriaOut": "PresetCriteria",
    "IllustrativeValue": "IllustrativeValue",
}
FLOW_PATTERN_ROWS = {"W_comp_k_W", "Q_int_k_W"}  # documented per-stage key patterns
CRITERIA_PARAMS = CriteriaParams(  # illustrative fixtures — TODO: verify source
    T0_K=308.15, primary_energy_per_electric=2.5, primary_energy_per_heat=1.11,
    tip_speed_m_per_s=350.0, work_coefficient=0.5,
)


def _doc_tables() -> dict[str, dict[str, str]]:
    """{heading: {first-column name: unit}} for every table with a Unit column."""
    tables: dict[str, dict[str, str]] = {}
    heading = ""
    unit_col: int | None = None  # None: not inside a table; -1: table without Unit
    for raw in DOC.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("#"):
            heading, unit_col = line.lstrip("#").strip(), None
            continue
        if not line.startswith("|"):
            unit_col = None
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if unit_col is None:  # header row
            unit_col = cells.index("Unit") if "Unit" in cells else -1
            continue
        if unit_col < 0 or all(set(cell) <= set("-: ") for cell in cells):
            continue  # table without units, or the separator row
        tables.setdefault(heading, {})[cells[0].strip("`")] = cells[unit_col].strip("`")
    return tables


def _models() -> dict[str, type[BaseModel]]:
    found: dict[str, type[BaseModel]] = {}
    for name in schemas.__all__:
        obj = getattr(schemas, name)
        if isinstance(obj, type) and issubclass(obj, BaseModel):
            found[name] = obj
    return found


def _schema_units(model: type[BaseModel]) -> dict[str, str]:
    units: dict[str, str] = {}
    for field_name, info in model.model_fields.items():
        extra = info.json_schema_extra
        assert isinstance(extra, dict) and "unit" in extra, (
            f"{model.__name__}.{field_name} has no unit metadata"
        )
        units[info.alias or field_name] = str(extra["unit"])
    return units


def _suffix_unit(name: str) -> str | None:
    for suffix in sorted(UNIT_BY_SUFFIX, key=len, reverse=True):
        if name.endswith(suffix):
            return UNIT_BY_SUFFIX[suffix]
    return None


def test_every_schema_model_has_a_documented_section() -> None:
    assert set(_models()) == set(MODEL_SECTIONS)
    tables = _doc_tables()
    missing = [s for s in MODEL_SECTIONS.values() if s not in tables]
    assert missing == [], f"sections without a table that has a Unit column: {missing}"


@pytest.mark.parametrize("model_name", sorted(MODEL_SECTIONS))
def test_doc_units_match_schema(model_name: str) -> None:
    expected = _schema_units(_models()[model_name])
    assert set(expected.values()) <= ALLOWED_UNITS
    documented = dict(_doc_tables()[MODEL_SECTIONS[model_name]])
    if model_name == "FlowsOut":
        extra = set(documented) - set(expected)
        assert extra == FLOW_PATTERN_ROWS
        assert all(documented.pop(name) == FLOW_UNIT for name in extra)
    assert documented == expected


def test_units_agree_with_name_suffixes() -> None:
    named: dict[str, str] = {**CRITERIA_UNITS, **DIAGNOSTIC_UNITS}
    for model in _models().values():
        named.update(_schema_units(model))
    wrong = {
        name: unit for name, unit in named.items()
        if (implied := _suffix_unit(name)) is not None and implied != unit
    }
    assert wrong == {}


def test_criteria_units(contract_conditions: Conditions, contract_params: dict) -> None:
    assert set(CRITERIA_UNITS.values()) <= ALLOWED_UNITS
    assert _doc_tables()["Criteria units"] == CRITERIA_UNITS
    result = TOPOLOGIES["simple_stage"].run(contract_conditions, contract_params["simple_stage"])
    emitted = evaluate_criteria(result, contract_conditions, CRITERIA_PARAMS).values
    assert set(emitted) == set(CRITERIA_UNITS)


def test_diagnostics_and_flow_units(
    contract_conditions: Conditions, contract_params: dict
) -> None:
    assert set(DIAGNOSTIC_UNITS.values()) <= ALLOWED_UNITS
    assert _doc_tables()["Diagnostics units"] == DIAGNOSTIC_UNITS
    emitted: set[str] = set()
    for topology_id in sorted(TOPOLOGIES):
        result = TOPOLOGIES[topology_id].run(contract_conditions, contract_params[topology_id])
        assert result.status == "ok", (topology_id, result.reason)
        emitted |= set(result.diagnostics)
        flows = result_to_json(result, contract_conditions).model_dump(mode="json")["flows"]
        bad = [key for key in flows if re.fullmatch(FLOW_KEY_PATTERN, key) is None]
        assert bad == [], (topology_id, bad)
    assert emitted == set(DIAGNOSTIC_UNITS)  # no undocumented and no stale key
