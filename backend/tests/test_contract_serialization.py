"""Contract v1.0 tests: serialization, topology specs, presets, doc check."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest
from pydantic import BaseModel

from api import schemas
from api.presets import PRESETS
from api.serialization import BRANCH_ROLES, criteria_to_json, result_to_json
from api.topology import FAMILY_BY_TOPOLOGY, build_topology_spec
from r718_cycles.criteria import CriteriaParams, evaluate_criteria
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.types import Conditions

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
TOPOLOGY_IDS = sorted(TOPOLOGIES)
RESULT_KEYS = {
    "contract_version", "topology_id", "status", "reason", "warnings", "cop_basis",
    "COP", "electric_power_W", "thermal_input_W", "mass_flows_kg_per_s", "state_points",
    "stage_pressure_ratios", "stage_discharge_temperatures_K",
    "stage_suction_volume_flows_m3_per_s", "stage_intercooler_duties_W",
    "intercooler_duty_W", "suction_volume_flow_m3_per_s", "pressure_ratio",
    "discharge_temperature_K", "diagnostics", "parameters", "flows",
}
CRITERIA_PARAMS = CriteriaParams(  # illustrative fixtures — TODO: verify source
    T0_K=308.15, primary_energy_per_electric=2.5, primary_energy_per_heat=1.11,
    tip_speed_m_per_s=350.0, work_coefficient=0.5,
)


def _dump(model: BaseModel) -> dict:
    return model.model_dump(mode="json", by_alias=True)


@pytest.mark.parametrize("topology_id", TOPOLOGY_IDS)
def test_result_serialization(
    topology_id: str, contract_conditions: Conditions, contract_params: dict
) -> None:
    result = TOPOLOGIES[topology_id].run(contract_conditions, contract_params[topology_id])
    assert result.status == "ok", result.reason
    payload = _dump(result_to_json(result, contract_conditions))
    text = json.dumps(payload, allow_nan=False)  # raises on NaN / Infinity
    assert json.loads(text) == payload
    assert set(payload) == RESULT_KEYS
    assert payload["contract_version"] == "1.1"
    assert payload["COP"] == pytest.approx(result.cop, rel=1e-12)
    assert [sp["index"] for sp in payload["state_points"]] == list(
        range(1, len(result.state_points) + 1)
    )
    # Family in the topology spec equals the cop_basis of the result.
    assert topology_id in FAMILY_BY_TOPOLOGY
    assert build_topology_spec(topology_id).family == result.cop_basis == payload["cop_basis"]
    # State-point mass flow is null exactly at the documented branch roles.
    branch = BRANCH_ROLES.get(topology_id, frozenset())
    for sp in payload["state_points"]:
        if sp["role"] in branch:
            assert sp["mass_flow_kg_per_s"] is None, sp["role"]
        else:
            assert sp["mass_flow_kg_per_s"] is not None, sp["role"]


@pytest.mark.parametrize("topology_id", TOPOLOGY_IDS)
def test_flows(topology_id: str, contract_conditions: Conditions, contract_params: dict) -> None:
    result = TOPOLOGIES[topology_id].run(contract_conditions, contract_params[topology_id])
    flows = _dump(result_to_json(result, contract_conditions))["flows"]
    assert flows["Q_evap_W"] == pytest.approx(contract_conditions.Q_evap_W)
    assert flows["Q_cond_W"] == pytest.approx(result.condenser_duty_W, rel=1e-12)
    stage_keys = sorted(k for k in flows if re.fullmatch(r"W_comp_\d+_W", k))
    if topology_id == "steam_jet_single":
        assert flows["W_comp_W"] is None and stage_keys == []
        assert flows["W_pump_W"] == pytest.approx(result.electric_power_W, rel=1e-12)
    else:
        assert stage_keys, "compressor cycles expose per-stage powers"
        assert sum(flows[k] for k in stage_keys) == pytest.approx(flows["W_comp_W"], rel=1e-9)
    if result.cop_basis == "electric":
        assert flows["Q_gen_W"] is None
        if topology_id in (
            "c1_return_pump_tespy", "ejector_expansion",
            "open_base", "open_ejector_evap", "open_ejector_evap_cond",
            "open_ejector_evap_two_stage", "open_ejector_expansion",
        ):
            assert flows["W_comp_W"] + flows["W_pump_W"] == pytest.approx(
                result.electric_power_W, rel=1e-9
            )
        else:
            assert flows["W_comp_W"] == pytest.approx(result.electric_power_W, rel=1e-12)
    else:
        assert flows["Q_gen_W"] == pytest.approx(result.thermal_input_power_W, rel=1e-12)
    if topology_id == "ejector_boost":
        assert flows["W_comp_W"] + flows["W_pump_W"] == pytest.approx(
            result.electric_power_W, rel=1e-9
        )
    duty_keys = sorted(k for k in flows if re.fullmatch(r"Q_int_\d+_W", k))
    if duty_keys:
        assert sum(flows[k] for k in duty_keys) == pytest.approx(flows["Q_int_W"], rel=1e-9)
    else:
        assert flows["Q_int_W"] is None
    # Overall energy balance from the serialized flows alone (1e-6).
    supplied = sum(flows[k] or 0.0 for k in ("Q_evap_W", "Q_gen_W", "W_comp_W", "W_pump_W"))
    rejected = flows["Q_cond_W"] + (flows["Q_int_W"] or 0.0)
    assert supplied == pytest.approx(rejected, rel=1e-6)


def test_non_ok_result_serializes_with_nulls(contract_conditions: Conditions) -> None:
    result = TOPOLOGIES["simple_stage"].run(contract_conditions, {})  # missing eta_is
    payload = _dump(result_to_json(result, contract_conditions))
    json.dumps(payload, allow_nan=False)
    assert payload["status"] == "infeasible" and payload["reason"]
    assert payload["COP"] is None and payload["state_points"] == []
    assert payload["flows"]["Q_cond_W"] is None


def test_non_finite_values_become_null(contract_conditions: Conditions) -> None:
    from dataclasses import replace

    result = TOPOLOGIES["simple_stage"].run(contract_conditions, {"eta_is": 0.7})
    poisoned = replace(result, cop=math.nan, diagnostics={"bad": math.inf})
    payload = _dump(result_to_json(poisoned, contract_conditions))
    json.dumps(payload, allow_nan=False)
    assert payload["COP"] is None and payload["diagnostics"]["bad"] is None


@pytest.mark.parametrize("topology_id", TOPOLOGY_IDS)
def test_criteria_serialization(
    topology_id: str, contract_conditions: Conditions, contract_params: dict
) -> None:
    result = TOPOLOGIES[topology_id].run(contract_conditions, contract_params[topology_id])
    criteria = evaluate_criteria(result, contract_conditions, CRITERIA_PARAMS)
    payload = _dump(criteria_to_json(criteria))
    json.dumps(payload, allow_nan=False)
    assert payload["contract_version"] == "1.1" and payload["cop_basis"] == result.cop_basis
    nulls = {k for k, v in payload["values"].items() if v is None}
    assert nulls == set(payload["reasons"])


@pytest.mark.parametrize("topology_id", TOPOLOGY_IDS)
def test_topology_spec(topology_id: str) -> None:
    spec = build_topology_spec(topology_id)
    registry = TOPOLOGIES[topology_id]
    assert [p.name for p in spec.parameters] == [p.name for p in registry.parameters]
    for param in spec.parameters:
        assert param.source is None
        if param.name.startswith("eta_"):
            assert param.illustrative and param.default is None and param.required
            assert "TODO: verify source" in param.description
        if param.name == "motive_superheat_K":
            assert param.default == 0.0 and not param.required
        elif param.name in ("compressor_model", "ejector_model"):
            assert param.default == 0.0 and not param.required
            assert param.choices is not None and len(param.choices) >= 1
        elif param.name == "T_sink_K":
            assert param.default is None and not param.required
        else:
            assert param.default is None and param.required, param.name
        expected_kind = (
            "int"
            if param.name in ("n_stages", "compressor_model", "ejector_model")
            else "float"
        )
        assert param.kind == expected_kind
    is_cascade = topology_id.startswith("n_stage_")
    assert [d.pattern for d in spec.dynamic_parameters] == (
        ["P_int_{k}_Pa"] if is_cascade else []
    )
    json.dumps(_dump(spec), allow_nan=False)


def test_presets_are_illustrative() -> None:
    preset = _dump(PRESETS["illustrative_v1"])
    assert preset["illustrative"] is True
    leaves = [*preset["efficiencies"].values()]
    criteria = preset["criteria_params"]
    leaves += [v for k, v in criteria.items() if isinstance(v, dict) and "value" in v]
    leaves += list(criteria["primary_energy_per_heat_scenarios"].values())
    assert len(leaves) >= 11
    assert all(leaf["illustrative"] is True and leaf["source"] is None for leaf in leaves)


def test_every_schema_field_is_documented() -> None:
    doc = (REPO_ROOT / "docs" / "contract.md").read_text(encoding="utf-8")
    assert "version 1.1" in doc and "Versioning policy" in doc
    missing: list[str] = []
    for name in schemas.__all__:
        model = getattr(schemas, name)
        if not (isinstance(model, type) and issubclass(model, BaseModel)):
            continue
        for field_name, info in model.model_fields.items():
            documented = info.alias or field_name
            if f"`{documented}`" not in doc:
                missing.append(f"{name}.{documented}")
    assert missing == []


def test_import_confinement() -> None:
    pattern = re.compile(r"^\s*(?:import|from)\s+(pydantic|fastapi)\b", re.MULTILINE)
    for path in (BACKEND_DIR / "r718_cycles").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert pattern.search(text) is None, path
        assert "presets" not in text, f"physics core must not read presets: {path}"
    # FastAPI (and Starlette) live only in backend/api; pandas never enters it.
    web = re.compile(r"^\s*(?:import|from)\s+(fastapi|starlette)\b", re.MULTILINE)
    for folder in ("r718_cycles", "examples"):
        for path in (BACKEND_DIR / folder).rglob("*.py"):
            assert web.search(path.read_text(encoding="utf-8")) is None, path
    heavy = re.compile(r"^\s*(?:import|from)\s+(pandas|scipy)\b", re.MULTILINE)
    for path in (BACKEND_DIR / "api").rglob("*.py"):
        assert heavy.search(path.read_text(encoding="utf-8")) is None, path
