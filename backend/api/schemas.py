"""Pydantic v2 schemas for contract v1.0 (see docs/contract.md).

Pydantic is confined to ``backend/api/``; the physics core never imports
it. All quantities are SI. Every model carries ``contract_version`` where
it is a top-level response object.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

CONTRACT_VERSION = "1.0"
_REQUIRED: Any = ...


def unit_field(unit: str, default: Any = _REQUIRED, **kwargs: Any) -> Any:
    """Field carrying its unit in json_schema_extra (see docs/contract.md)."""
    if default is _REQUIRED:
        return Field(json_schema_extra={"unit": unit}, **kwargs)
    return Field(default, json_schema_extra={"unit": unit}, **kwargs)


_f = unit_field


def _number(value: Any) -> Any:
    """Reject booleans and strings where a JSON number is required."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("must be a number")
    return value


# A finite JSON number in requests (no string or boolean coercion, no NaN/Infinity).
FiniteNumber = Annotated[float, BeforeValidator(_number), Field(allow_inf_nan=False)]

class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class ConditionsIn(_Model):
    """SI operating conditions (contract v1.0)."""

    T_evap_K: FiniteNumber = _f("K")
    T_cond_K: FiniteNumber = _f("K")
    Q_evap_W: FiniteNumber = _f("W")
    T_source_K: FiniteNumber | None = _f("K", None)


class ParameterSpecOut(_Model):
    """One topology parameter as described to the UI."""

    name: str = _f("-")
    label: str = _f("-")
    unit: str = _f("-")
    kind: Literal["float", "int"] = _f("-")
    required: bool = _f("-")
    default: float | None = _f("-", None)
    min: float | None = _f("-", None)
    max: float | None = _f("-", None)
    description: str = _f("-")
    illustrative: bool = _f("-")
    source: str | None = _f("-", None)
    group: Literal["compressor", "ejector", "pump", "heat_exchanger", "cycle", "generator"] = _f("-")


class DynamicParameterSpecOut(_Model):
    pattern: str = _f("-")
    index_from: int = _f("-")
    index_to_expr: str = _f("-")
    unit: str = _f("-")
    description: str = _f("-")
    optional: bool = _f("-", True)


class TopologySpecOut(_Model):
    contract_version: Literal["1.0"] = _f("-", CONTRACT_VERSION)
    id: str = _f("-")
    label: str = _f("-")
    description: str = _f("-")
    family: Literal["electric", "thermal", "hybrid"] = _f("-")
    parameters: list[ParameterSpecOut] = _f("-")
    dynamic_parameters: list[DynamicParameterSpecOut] = _f("-", [])
    conditions_used: list[str] = _f("-")


class StatePointOut(_Model):
    index: int = _f("-")
    role: str = _f("-")
    label: str = _f("-")
    T_K: float | None = _f("K", None)
    P_Pa: float | None = _f("Pa", None)
    h_J_per_kg: float | None = _f("J/kg", None)
    s_J_per_kgK: float | None = _f("J/(kg K)", None)
    rho_kg_per_m3: float | None = _f("kg/m3", None)
    x: float | None = _f("1", None)
    mass_flow_kg_per_s: float | None = _f("kg/s", None)


class FlowsOut(_Model):
    """Energy/mass flows of a result [W]. Per-stage keys (W_comp_k_W,
    Q_int_k_W) are additive extras allowed here."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    Q_evap_W: float | None = _f("W", None)
    Q_cond_W: float | None = _f("W", None)
    Q_gen_W: float | None = _f("W", None)
    W_comp_W: float | None = _f("W", None)
    W_pump_W: float | None = _f("W", None)
    Q_int_W: float | None = _f("W", None)


class ResultOut(_Model):
    contract_version: Literal["1.0"] = _f("-", CONTRACT_VERSION)
    topology_id: str = _f("-")
    status: str = _f("-")
    reason: str | None = _f("-", None)
    warnings: list[str] = _f("-", [])
    cop_basis: str = _f("-")
    COP: float | None = _f("1", None, alias="COP")
    electric_power_W: float | None = _f("W", None)
    thermal_input_W: float | None = _f("W", None)
    mass_flows_kg_per_s: dict[str, float] = _f("kg/s", {})
    state_points: list[StatePointOut] = _f("-", [])
    stage_pressure_ratios: list[float] = _f("1", [])
    stage_discharge_temperatures_K: list[float] = _f("K", [])
    stage_suction_volume_flows_m3_per_s: list[float] = _f("m3/s", [])
    stage_intercooler_duties_W: list[float] = _f("W", [])
    intercooler_duty_W: float | None = _f("W", None)
    suction_volume_flow_m3_per_s: float | None = _f("m3/s", None)
    pressure_ratio: float | None = _f("1", None)
    discharge_temperature_K: float | None = _f("K", None)
    diagnostics: dict[str, float | None] = _f("-", {})
    parameters: dict[str, float | None] = _f("-", {})
    flows: FlowsOut = _f("W", default_factory=FlowsOut)


class CriteriaResultOut(_Model):
    contract_version: Literal["1.0"] = _f("-", CONTRACT_VERSION)
    values: dict[str, float | None] = _f("-", {})
    reasons: dict[str, str] = _f("-", {})
    warnings: list[str] = _f("-", [])
    cop_basis: str = _f("-")


class PositionOut(_Model):
    x: int = _f("-")
    y: int = _f("-")


NodeType = Literal[
    "evaporator", "condenser", "compressor", "flash_tank", "intercooler",
    "expansion_valve", "ejector", "generator", "pump", "separator", "mixer",
    "heat_sink", "heat_source", "power_source", "load",
]


class NodeOut(_Model):
    id: str = _f("-")
    type: NodeType = _f("-")
    label: str = _f("-")
    stage: int | None = _f("-", None)
    editable_params: list[str] = _f("-", [])
    position: PositionOut = _f("-")


class EdgeOut(_Model):
    id: str = _f("-")
    source: str = _f("-")
    target: str = _f("-")
    kind: Literal["refrigerant", "heat", "work"] = _f("-")
    state_role: str | None = _f("-", None)
    flow_key: str | None = _f("-", None)
    mass_flow_kg_per_s: float | None = _f("kg/s", None)
    label: str = _f("-")


class GraphOut(_Model):
    contract_version: Literal["1.0"] = _f("-", CONTRACT_VERSION)
    topology_id: str = _f("-")
    params_echo: dict[str, float] = _f("-", {})
    nodes: list[NodeOut] = _f("-")
    edges: list[EdgeOut] = _f("-")


class IllustrativeValue(_Model):
    """A numeric input that is NOT a literature value (source stays null)."""

    value: float = _f("-")
    illustrative: bool = _f("-", True)
    source: str | None = _f("-", None)


class PresetCriteriaOut(_Model):
    T0_rule: str = _f("-")
    condenser_pinch_K: IllustrativeValue = _f("K")
    work_coefficient: IllustrativeValue = _f("1")
    tip_speed_m_per_s: IllustrativeValue = _f("m/s")
    primary_energy_per_electric: IllustrativeValue = _f("1")
    primary_energy_per_heat_scenarios: dict[str, IllustrativeValue] = _f("1")


class PresetOut(_Model):
    contract_version: Literal["1.0"] = _f("-", CONTRACT_VERSION)
    id: str = _f("-")
    illustrative: bool = _f("-", True)
    criteria_params: PresetCriteriaOut = _f("-")
    efficiencies: dict[str, IllustrativeValue] = _f("-")


__all__ = [
    "CONTRACT_VERSION",
    "ConditionsIn",
    "CriteriaResultOut",
    "DynamicParameterSpecOut",
    "EdgeOut",
    "FiniteNumber",
    "FlowsOut",
    "GraphOut",
    "IllustrativeValue",
    "NodeOut",
    "ParameterSpecOut",
    "PositionOut",
    "PresetCriteriaOut",
    "PresetOut",
    "ResultOut",
    "StatePointOut",
    "TopologySpecOut",
    "unit_field",
]
