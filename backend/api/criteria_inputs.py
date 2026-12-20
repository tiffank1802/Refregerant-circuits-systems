"""Résolution des entrées de critères d'une requête : explicites ou preset.

Une requête donne soit ``criteria_params`` (nombres explicites du client),
soit ``preset`` (preset illustratif nommé + un de ses scénarios de chaleur),
soit ni l'un ni l'autre (aucun critère évalué). Avec un preset, la
température de référence suit sa règle ``T0_K = T_cond_K - pinch``.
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
    """Résout les paramètres de critères et leur provenance.

Rôle :
    À utiliser avant une simulation pour obtenir les paramètres de
    critères effectifs et leur provenance (explicites du client ou
    preset illustratif nommé). Les deux sources à la fois sont
    refusées, et aucune valeur par défaut du serveur n'est jamais
    substituée.
Entrées (unités) :
    ``conditions`` (K, W) ; ``criteria_params`` (modèle de requête ou
    None) ; ``preset`` (référence preset+scénario ou None). Les deux
    à la fois sont refusés.

Sorties (unités) :
    (CriteriaParams ou None, provenance ou None) : explicites tels quels,
    ou construits depuis le preset (T0 = T_cond - pinch du preset,
    facteur de chaleur du scénario choisi).

Équations :
    Preset : T0_K = T_cond_K - condenser_pinch_K ; les autres nombres
    viennent du preset illustratif (jamais de défaut du serveur).

Hypothèses :
    Les valeurs explicites du client ont une provenance illustrative
    inconnue (None) : le serveur ne peut pas les certifier sourcées.

Limites :
    Ne lit que le preset nommé ; ne touche jamais au cœur physique.

Statuts :
    ``ApiError`` 422 si les deux sources sont données ou si les nombres
    explicites sont hors domaine ; 404 si preset/scénario inconnus.

Références :
    TODO: à compléter après vérification des sources.
"""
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
        # Valeurs fournies par le client : le serveur ne peut pas dire si elles sont sourcées.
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
