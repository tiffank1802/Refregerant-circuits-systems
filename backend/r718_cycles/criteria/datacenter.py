"""Critères Datacenter et dimensionnement des échangeurs/enceintes (PUE, WUE, UA, section).

Module pur sur ``Result`` et ``Conditions`` : ne modifie pas ``criteria/core.py``
et n'invente aucune constante de littérature (tous les paramètres d'équipement
sont passés explicitement dans ``DatacenterParams``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result


@dataclass(frozen=True)
class DatacenterParams:
    """Paramètres d'évaluation Datacenter (tous explicites, sans défaut de littérature)."""

    pinch_evap_K: float
    pinch_cond_K: float
    u_evap_W_per_m2K: float
    u_cond_W_per_m2K: float
    vapor_velocity_max_m_per_s: float
    rejection_mode: Literal["dry", "wet"]
    concentration_ratio: float
    auxiliary_power_W: float = 0.0


@dataclass(frozen=True)
class DatacenterCriteria:
    """Indicateurs Datacenter et taille d'évaporateur/condenseur."""

    pue: float | None
    electric_power_W: float | None
    water_consumption_kg_per_s: float | None
    wue_L_per_kWh: float | None
    evaporator_size_label: str
    evaporator_size_value: float | None
    evaporator_size_unit: str
    condenser_size_label: str
    condenser_size_value: float | None
    condenser_size_unit: str


def evaluate_datacenter_criteria(
    result: Result,
    conditions: Conditions,
    params: DatacenterParams,
    backend: PropertyBackend | None = None,
) -> DatacenterCriteria:
    """Calcule PUE, WUE, consommation d'eau et taille évaporateur/condenseur."""
    is_open = result.topology_id.startswith("open_")
    if result.status != "ok" or conditions.Q_evap_W <= 0.0:
        return DatacenterCriteria(
            pue=None,
            electric_power_W=None,
            water_consumption_kg_per_s=None,
            wue_L_per_kWh=None,
            evaporator_size_label="Section ballon évap" if is_open else "Surface évap",
            evaporator_size_value=None,
            evaporator_size_unit="m2",
            condenser_size_label="Section ballon cond" if is_open else "Surface cond",
            condenser_size_value=None,
            condenser_size_unit="m2",
        )

    p_elec = result.electric_power_W + params.auxiliary_power_W
    pue = 1.0 + p_elec / conditions.Q_evap_W

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    water_kg_s = 0.0
    if params.rejection_mode == "wet":
        try:
            liq = props.state("T", conditions.T_cond_K, "Q", 0.0)
            vap = props.state("T", conditions.T_cond_K, "Q", 1.0)
            h_fg = vap.h_J_per_kg - liq.h_J_per_kg
            if h_fg > 0.0:
                m_evap_tower = result.condenser_duty_W / h_fg
                blowdown = (
                    m_evap_tower / (params.concentration_ratio - 1.0)
                    if params.concentration_ratio > 1.0
                    else 0.0
                )
                water_kg_s = m_evap_tower + blowdown
        except PropertyDomainError:
            water_kg_s = 0.0

    wue = (water_kg_s * 3600.0) / (conditions.Q_evap_W / 1000.0)

    if is_open:
        v_evap = result.suction_volume_flow_m3_per_s
        evap_area = v_evap / params.vapor_velocity_max_m_per_s if params.vapor_velocity_max_m_per_s > 0.0 else None
        cond_area = evap_area * (conditions.T_evap_K / conditions.T_cond_K) if evap_area is not None else None
        return DatacenterCriteria(
            pue=pue,
            electric_power_W=p_elec,
            water_consumption_kg_per_s=water_kg_s,
            wue_L_per_kWh=wue,
            evaporator_size_label="Section ballon évap",
            evaporator_size_value=evap_area,
            evaporator_size_unit="m2",
            condenser_size_label="Section ballon cond",
            condenser_size_value=cond_area,
            condenser_size_unit="m2",
        )

    evap_ua = conditions.Q_evap_W / params.pinch_evap_K if params.pinch_evap_K > 0.0 else None
    cond_ua = result.condenser_duty_W / params.pinch_cond_K if params.pinch_cond_K > 0.0 else None
    evap_area = evap_ua / params.u_evap_W_per_m2K if (evap_ua is not None and params.u_evap_W_per_m2K > 0.0) else None
    cond_area = cond_ua / params.u_cond_W_per_m2K if (cond_ua is not None and params.u_cond_W_per_m2K > 0.0) else None
    return DatacenterCriteria(
        pue=pue,
        electric_power_W=p_elec,
        water_consumption_kg_per_s=water_kg_s,
        wue_L_per_kWh=wue,
        evaporator_size_label="Surface évap",
        evaporator_size_value=evap_area,
        evaporator_size_unit="m2",
        condenser_size_label="Surface cond",
        condenser_size_value=cond_area,
        condenser_size_unit="m2",
    )
