"""Chaînes d'unités du contrat v1.0 (voir docs/contract.md).

Les champs des schémas portent leur unité dans ``json_schema_extra["unit"]``
(``api/schemas.py``). Les clés des dictionnaires ouverts (valeurs de
critères, diagnostics, flux) reçoivent leurs unités ici. Un test vérifie que
ces tables, les métadonnées des schémas et docs/contract.md concordent.

``"1"`` désigne un nombre sans dimension ; ``"-"`` marque un champ qui n'est
pas une grandeur physique (identifiant, texte, drapeau, objet imbriqué).
"""

from __future__ import annotations

ALLOWED_UNITS: frozenset[str] = frozenset({
    "-", "1", "K", "Pa", "J/kg", "J/(kg K)", "kg/m3", "W", "kg/s", "m3/s",
    "m2", "m/s", "m3/s/kW", "m2/kW", "m3/kg",
})

# Unité impliquée par un suffixe de nom ; le suffixe le plus long gagne.
UNIT_BY_SUFFIX: dict[str, str] = {
    "_m3_per_s_per_kW": "m3/s/kW",
    "_m2_per_kW": "m2/kW",
    "_J_per_kgK": "J/(kg K)",
    "_J_per_kg": "J/kg",
    "_kg_per_m3": "kg/m3",
    "_m3_per_kg": "m3/kg",
    "_kg_per_s": "kg/s",
    "_m3_per_s": "m3/s",
    "_m_per_s": "m/s",
    "_m2": "m2",
    "_Pa": "Pa",
    "_K": "K",
    "_W": "W",
}

FLOW_UNIT = "W"
# Clés autorisées dans Result.flows : totaux et clés par étage (W_comp_2_W, Q_int_1_W).
FLOW_KEY_PATTERN = r"(?:Q|W)_[a-z]+(?:_\d+)?_W"

CRITERIA_UNITS: dict[str, str] = {
    "cold_exergy_W": "W",
    "electric_exergy_W": "W",
    "heat_exergy_W": "W",
    "exergy_efficiency": "1",
    "primary_energy_W": "W",
    "primary_cop": "1",
    "carnot_ratio": "1",
    "evaporator_vapor_volume_flow_m3_per_s_per_kW": "m3/s/kW",
    "compressor_suction_volume_flow_m3_per_s_per_kW": "m3/s/kW",
    "compressor_specific_work_total_J_per_kg": "J/kg",
    "n_wheels": "1",
    "n_wheels_continuous": "1",
    "tip_mach_first_wheel": "1",
    "ejector_throat_area_m2_per_kW": "m2/kW",
    "ejector_nozzle_exit_area_m2_per_kW": "m2/kW",
    "ejector_mixing_area_m2_per_kW": "m2/kW",
    "ejector_nozzle_exit_to_throat_ratio": "1",
    "ejector_mixing_to_throat_ratio": "1",
    "discharge_temperature_K": "K",
    "pressure_ratio": "1",
}

DIAGNOSTIC_UNITS: dict[str, str] = {
    "w_entrainment_ratio": "1",
    "nozzle_exit_velocity_m_per_s": "m/s",
    "nozzle_exit_quality": "1",
    "mixing_velocity_m_per_s": "m/s",
    "ejector_discharge_pressure_Pa": "Pa",
    "throat_area_m2": "m2",
    "nozzle_exit_area_m2": "m2",
    "mixing_area_m2": "m2",
    "nozzle_exit_to_throat_area_ratio": "1",
    "mixing_to_throat_area_ratio": "1",
    "w_solver_iterations": "1",
    "n_roots": "1",
    "separator_quality": "1",
    "discharge_to_evap_pressure_ratio": "1",
    "pressure_lift_Pa": "Pa",
    "ejector_suction_volume_flow_m3_per_s": "m3/s",
    "cop_thermal": "1",
    "heat_per_kW_cold": "1",
    "compressor_inlet_temperature_K": "K",
    "compressor_inlet_superheat_K": "K",
    "compressor_power_W": "W",
    "motive_pump_power_W": "W",
    "pump_power_W": "W",
    "cold_pump_power_W": "W",
    "hot_pump_power_W": "W",
    "cop_cycle": "1",
    "cop_machine": "1",
    "compressor_specific_work_J_per_kg": "J/kg",
}

__all__ = [
    "ALLOWED_UNITS",
    "CRITERIA_UNITS",
    "DIAGNOSTIC_UNITS",
    "FLOW_KEY_PATTERN",
    "FLOW_UNIT",
    "UNIT_BY_SUFFIX",
]
