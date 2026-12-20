"""Presets illustratifs nommés (couche api seulement — le cœur physique ne les lit jamais).

Chaque valeur numérique est emballée dans ``IllustrativeValue`` avec
``illustrative=True`` et ``source=None`` : aucune n'est une valeur de la
littérature (règle 12).
"""

from __future__ import annotations

from api.schemas import IllustrativeValue, PresetCriteriaOut, PresetOut


def _iv(value: float) -> IllustrativeValue:
    return IllustrativeValue(value=value, illustrative=True, source=None)


ILLUSTRATIVE_V1 = PresetOut(
    id="illustrative_v1",
    illustrative=True,
    criteria_params=PresetCriteriaOut(
        T0_rule="T_cond - condenser_pinch",
        condenser_pinch_K=_iv(10.0),
        work_coefficient=_iv(0.5),
        tip_speed_m_per_s=_iv(350.0),
        primary_energy_per_electric=_iv(2.5),
        primary_energy_per_heat_scenarios={
            "waste": _iv(0.0),
            "boiler": _iv(1.11),
        },
    ),
    efficiencies={
        "eta_is": _iv(0.7),
        "eta_nozzle": _iv(0.9),
        "eta_mix": _iv(0.95),
        "eta_diffuser": _iv(0.9),
        "eta_pump": _iv(0.7),
    },
)

PRESETS: dict[str, PresetOut] = {ILLUSTRATIVE_V1.id: ILLUSTRATIVE_V1}

__all__ = ["ILLUSTRATIVE_V1", "PRESETS"]
