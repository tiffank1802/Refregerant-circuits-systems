"""Request and response models of the HTTP API v1 (see docs/contract.md).

The data objects (Result, Graph, TopologySpec, ...) are in ``api/schemas.py``;
this module adds the HTTP envelopes around them. Every field carries its
unit, as in ``api/schemas.py``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from api.schemas import (
    CONTRACT_VERSION,
    ConditionsIn,
    CriteriaResultOut,
    FiniteNumber,
    GraphOut,
    PresetOut,
    ResultOut,
    TopologySpecOut,
    unit_field,
)


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class ErrorDetail(_Model):
    code: str = unit_field("-")
    message: str = unit_field("-")
    field: str | None = unit_field("-", None)


class ErrorResponse(_Model):
    error: ErrorDetail = unit_field("-")


class HealthOut(_Model):
    contract_version: Literal["1.0"] = unit_field("-", CONTRACT_VERSION)
    status: Literal["ok"] = unit_field("-", "ok")
    api_version: str = unit_field("-")
    package_version: str = unit_field("-")
    coolprop_version: str = unit_field("-")
    git_commit: str | None = unit_field("-", None)


class TopologyListOut(_Model):
    contract_version: Literal["1.0"] = unit_field("-", CONTRACT_VERSION)
    topologies: list[TopologySpecOut] = unit_field("-")


class PresetListOut(_Model):
    contract_version: Literal["1.0"] = unit_field("-", CONTRACT_VERSION)
    presets: list[PresetOut] = unit_field("-")


class GraphRequest(_Model):
    topology_id: str = unit_field("-")
    params: dict[str, FiniteNumber | None] = unit_field("-", {})


class CriteriaParamsIn(_Model):
    """Explicit comparison inputs (all required; none has a default)."""

    T0_K: FiniteNumber = unit_field("K")
    primary_energy_per_electric: FiniteNumber = unit_field("1")
    primary_energy_per_heat: FiniteNumber = unit_field("1")
    tip_speed_m_per_s: FiniteNumber = unit_field("m/s")
    work_coefficient: FiniteNumber = unit_field("1")
    heat_source_temperature_K: FiniteNumber | None = unit_field("K", None)


class PresetRef(_Model):
    preset_id: str = unit_field("-")
    scenario: str = unit_field("-")


class SimulateRequest(_Model):
    topology_id: str = unit_field("-")
    conditions: ConditionsIn = unit_field("-")
    params: dict[str, FiniteNumber | None] = unit_field("-", {})
    criteria_params: CriteriaParamsIn | None = unit_field("-", None)
    preset: PresetRef | None = unit_field("-", None)


class CriteriaProvenanceOut(_Model):
    preset_id: str | None = unit_field("-", None)
    scenario: str | None = unit_field("-", None)
    illustrative: bool | None = unit_field("-", None)
    T0_K: float = unit_field("K")


class SimulateResponse(_Model):
    contract_version: Literal["1.0"] = unit_field("-", CONTRACT_VERSION)
    result: ResultOut = unit_field("-")
    criteria: CriteriaResultOut | None = unit_field("-", None)
    graph: GraphOut = unit_field("-")
    criteria_provenance: CriteriaProvenanceOut | None = unit_field("-", None)


class CompareItemIn(_Model):
    label: str | None = unit_field("-", None)
    topology_id: str = unit_field("-")
    params: dict[str, FiniteNumber | None] = unit_field("-", {})


class CompareRequest(_Model):
    conditions: ConditionsIn = unit_field("-")
    items: list[CompareItemIn] = unit_field("-")
    criteria_params: CriteriaParamsIn | None = unit_field("-", None)
    preset: PresetRef | None = unit_field("-", None)


class CompareItemOut(_Model):
    label: str = unit_field("-")
    topology_id: str = unit_field("-")
    result: ResultOut = unit_field("-")
    criteria: CriteriaResultOut | None = unit_field("-", None)


class CompareResponse(_Model):
    contract_version: Literal["1.0"] = unit_field("-", CONTRACT_VERSION)
    items: list[CompareItemOut] = unit_field("-")
    criteria_provenance: CriteriaProvenanceOut | None = unit_field("-", None)


class SaturationOut(_Model):
    """Saturation curve of water between the triple and the critical point."""

    contract_version: Literal["1.0"] = unit_field("-", CONTRACT_VERSION)
    T_triple_K: float = unit_field("K")
    T_critical_K: float = unit_field("K")
    T_K: list[float] = unit_field("K")
    P_Pa: list[float] = unit_field("Pa")
    hf_J_per_kg: list[float] = unit_field("J/kg")
    hg_J_per_kg: list[float] = unit_field("J/kg")
    sf_J_per_kgK: list[float] = unit_field("J/(kg K)")
    sg_J_per_kgK: list[float] = unit_field("J/(kg K)")
    vf_m3_per_kg: list[float] = unit_field("m3/kg")
    vg_m3_per_kg: list[float] = unit_field("m3/kg")


class MapEntryOut(_Model):
    name: str = unit_field("-")
    criterion: str | None = unit_field("-", None)
    scenario: str | None = unit_field("-", None)
    constraint_set: str | None = unit_field("-", None)
    parsimonious: bool = unit_field("-", False)
    illustrative: bool | None = unit_field("-", None)


class MapIndexOut(_Model):
    contract_version: Literal["1.0"] = unit_field("-", CONTRACT_VERSION)
    maps_dir_exists: bool = unit_field("-")
    maps: list[MapEntryOut] = unit_field("-", [])


__all__ = [
    "CompareItemIn",
    "CompareItemOut",
    "CompareRequest",
    "CompareResponse",
    "CriteriaParamsIn",
    "CriteriaProvenanceOut",
    "ErrorDetail",
    "ErrorResponse",
    "GraphRequest",
    "HealthOut",
    "MapEntryOut",
    "MapIndexOut",
    "PresetListOut",
    "PresetRef",
    "SaturationOut",
    "SimulateRequest",
    "SimulateResponse",
    "TopologyListOut",
]
