"""Pydantic v2 schemas for contract v1.0 (see docs/contract.md).

Pydantic is confined to ``backend/api/``; the physics core never imports
it. All quantities are SI. Every model carries ``contract_version`` where
it is a top-level response object.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "1.0"


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class ConditionsIn(_Model):
    """SI operating conditions (contract v1.0)."""

    T_evap_K: float
    T_cond_K: float
    Q_evap_W: float
    T_source_K: float | None = None


class ParameterSpecOut(_Model):
    """One topology parameter as described to the UI."""

    name: str
    label: str
    unit: str
    kind: Literal["float", "int"]
    required: bool
    default: float | None = None
    min: float | None = None
    max: float | None = None
    description: str
    illustrative: bool
    source: str | None = None
    group: Literal["compressor", "ejector", "pump", "heat_exchanger", "cycle", "generator"]


class DynamicParameterSpecOut(_Model):
    pattern: str
    index_from: int
    index_to_expr: str
    unit: str
    description: str
    optional: bool = True


class TopologySpecOut(_Model):
    contract_version: Literal["1.0"] = CONTRACT_VERSION
    id: str
    label: str
    description: str
    family: Literal["electric", "thermal", "hybrid"]
    parameters: list[ParameterSpecOut]
    dynamic_parameters: list[DynamicParameterSpecOut] = []
    conditions_used: list[str]


class StatePointOut(_Model):
    index: int
    role: str
    label: str
    T_K: float | None = None
    P_Pa: float | None = None
    h_J_per_kg: float | None = None
    s_J_per_kgK: float | None = None
    rho_kg_per_m3: float | None = None
    x: float | None = None
    mass_flow_kg_per_s: float | None = None


class FlowsOut(_Model):
    """Energy/mass flows of a result [W]. Per-stage keys (W_comp_k_W,
    Q_int_k_W) are additive extras allowed here."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    Q_evap_W: float | None = None
    Q_cond_W: float | None = None
    Q_gen_W: float | None = None
    W_comp_W: float | None = None
    W_pump_W: float | None = None
    Q_int_W: float | None = None


class ResultOut(_Model):
    contract_version: Literal["1.0"] = CONTRACT_VERSION
    topology_id: str
    status: str
    reason: str | None = None
    warnings: list[str] = []
    cop_basis: str
    COP: float | None = Field(default=None, alias="COP")
    electric_power_W: float | None = None
    thermal_input_W: float | None = None
    mass_flows_kg_per_s: dict[str, float] = {}
    state_points: list[StatePointOut] = []
    stage_pressure_ratios: list[float] = []
    stage_discharge_temperatures_K: list[float] = []
    stage_suction_volume_flows_m3_per_s: list[float] = []
    stage_intercooler_duties_W: list[float] = []
    intercooler_duty_W: float | None = None
    suction_volume_flow_m3_per_s: float | None = None
    pressure_ratio: float | None = None
    discharge_temperature_K: float | None = None
    diagnostics: dict[str, float | None] = {}
    parameters: dict[str, float | None] = {}
    flows: FlowsOut = FlowsOut()


class CriteriaResultOut(_Model):
    contract_version: Literal["1.0"] = CONTRACT_VERSION
    values: dict[str, float | None] = {}
    reasons: dict[str, str] = {}
    warnings: list[str] = []
    cop_basis: str


class PositionOut(_Model):
    x: int
    y: int


NodeType = Literal[
    "evaporator", "condenser", "compressor", "flash_tank", "intercooler",
    "expansion_valve", "ejector", "generator", "pump", "separator", "mixer",
    "heat_sink", "heat_source", "power_source", "load",
]


class NodeOut(_Model):
    id: str
    type: NodeType
    label: str
    stage: int | None = None
    editable_params: list[str] = []
    position: PositionOut


class EdgeOut(_Model):
    id: str
    source: str
    target: str
    kind: Literal["refrigerant", "heat", "work"]
    state_role: str | None = None
    flow_key: str | None = None
    mass_flow_kg_per_s: float | None = None
    label: str


class GraphOut(_Model):
    contract_version: Literal["1.0"] = CONTRACT_VERSION
    topology_id: str
    params_echo: dict[str, float] = {}
    nodes: list[NodeOut]
    edges: list[EdgeOut]


class IllustrativeValue(_Model):
    """A numeric input that is NOT a literature value (source stays null)."""

    value: float
    illustrative: bool = True
    source: str | None = None


class PresetCriteriaOut(_Model):
    T0_rule: str
    condenser_pinch_K: IllustrativeValue
    work_coefficient: IllustrativeValue
    tip_speed_m_per_s: IllustrativeValue
    primary_energy_per_electric: IllustrativeValue
    primary_energy_per_heat_scenarios: dict[str, IllustrativeValue]


class PresetOut(_Model):
    contract_version: Literal["1.0"] = CONTRACT_VERSION
    id: str
    illustrative: bool = True
    criteria_params: PresetCriteriaOut
    efficiencies: dict[str, IllustrativeValue]


__all__ = [
    "CONTRACT_VERSION",
    "ConditionsIn",
    "CriteriaResultOut",
    "DynamicParameterSpecOut",
    "EdgeOut",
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
]
