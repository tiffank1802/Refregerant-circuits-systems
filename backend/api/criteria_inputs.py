"""Resolve the criteria inputs of a request: explicit parameters or a preset.

A request gives either ``criteria_params`` (explicit numbers supplied by the
client) or ``preset`` (a named illustrative preset and one of its heat
scenarios), or neither (no criteria are evaluated). With a preset, the
reference temperature follows the preset's rule
``T0_K = T_cond_K - condenser_pinch_K``.
"""

from __future__ import annotations

from r718_cycles.criteria import CriteriaParams
from r718_cycles.types import Conditions

from api.errors import ApiError
from api.presets import PRESETS
from api.schemas_http import CriteriaParamsIn, CriteriaProvenanceOut, PresetRef


def resolve_criteria(
    conditions: Conditions,
    criteria_params: CriteriaParamsIn | None,
    preset: PresetRef | None,
) -> tuple[CriteriaParams | None, CriteriaProvenanceOut | None]:
    """Return the criteria parameters to use and where they come from."""
    if criteria_params is not None and preset is not None:
        raise ApiError(
            422, "validation_error",
            "give either criteria_params or preset, not both", field="preset",
        )
    if criteria_params is not None:
        try:
            params = CriteriaParams(
                T0_K=criteria_params.T0_K,
                primary_energy_per_electric=criteria_params.primary_energy_per_electric,
                primary_energy_per_heat=criteria_params.primary_energy_per_heat,
                tip_speed_m_per_s=criteria_params.tip_speed_m_per_s,
                work_coefficient=criteria_params.work_coefficient,
                heat_source_temperature_K=criteria_params.heat_source_temperature_K,
            )
        except (TypeError, ValueError) as exc:
            raise ApiError(422, "out_of_bounds", str(exc), field="criteria_params") from exc
        # Client-supplied values: the server cannot tell whether they are sourced.
        return params, CriteriaProvenanceOut(illustrative=None, T0_K=params.T0_K)
    if preset is None:
        return None, None

    spec = PRESETS.get(preset.preset_id)
    if spec is None:
        raise ApiError(
            404, "unknown_preset", f"unknown preset {preset.preset_id!r}",
            field="preset.preset_id",
        )
    criteria = spec.criteria_params
    scenario = criteria.primary_energy_per_heat_scenarios.get(preset.scenario)
    if scenario is None:
        known = ", ".join(sorted(criteria.primary_energy_per_heat_scenarios))
        raise ApiError(
            404, "unknown_scenario",
            f"unknown scenario {preset.scenario!r} for preset {preset.preset_id!r} "
            f"(known: {known})",
            field="preset.scenario",
        )
    t0_K = conditions.T_cond_K - criteria.condenser_pinch_K.value
    try:
        params = CriteriaParams(
            T0_K=t0_K,
            primary_energy_per_electric=criteria.primary_energy_per_electric.value,
            primary_energy_per_heat=scenario.value,
            tip_speed_m_per_s=criteria.tip_speed_m_per_s.value,
            work_coefficient=criteria.work_coefficient.value,
        )
    except (TypeError, ValueError) as exc:
        raise ApiError(422, "out_of_bounds", str(exc), field="conditions.T_cond_K") from exc
    return params, CriteriaProvenanceOut(
        preset_id=spec.id, scenario=preset.scenario,
        illustrative=spec.illustrative, T0_K=t0_K,
    )


__all__ = ["resolve_criteria"]
