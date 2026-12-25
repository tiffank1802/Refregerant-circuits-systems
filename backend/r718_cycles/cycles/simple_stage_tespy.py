"""Cycle simple servi par un réseau TESPy — enveloppe canonique du registre.

Enveloppe ``run_simple_stage_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy de référence (``cycles_tespy/simple_stage_ref.py``,
évaporateur, compresseur, condenseur, détendeur, fermé par un CycleCloser)
dans le registre ``TOPOLOGIES`` pour la topologie ``simple_stage``, avec le
même contrat ``Result`` que le cycle maison
(``cycles/simple_stage.py``), conservé comme implémentation de référence
pour les comparaisons de parité.

Boucle (points d'état contigus 1..4, règle n°11) :
    1 évap_outlet -> compresseur -> 2 comp1_discharge -> condenseur ->
    3 cond_outlet -> détendeur -> 4 evap_inlet -> évaporateur -> 1.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    model_inactive_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.cycles_tespy.simple_stage_ref import run_simple_stage_tespy
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import Conditions, Result

TOPOLOGY_ID = "simple_stage"
TESPY_SIMPLE_STAGE_WARNING = (
    "simple_stage solved by a TESPy network (reference mass flow scaled "
    "linearly to Q_evap); house solver retained as reference implementation"
)

# Libellés des points d'état, identiques au cycle maison (contrat inchangé).
_LABELS: dict[int, str] = {
    1: "compressor suction / evaporator outlet",
    2: "compressor discharge / condenser inlet",
    3: "condenser outlet / expansion inlet",
    4: "expansion outlet / evaporator inlet",
}


def run_simple_stage_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute ``simple_stage`` avec le réseau TESPy de référence.

    Rôle :
        Point d'entrée canonique du registre ``TOPOLOGIES`` et de l'API
        HTTP pour ``simple_stage`` : valide les paramètres avec la même
        politique que le cycle maison, résout le réseau TESPy
        (``cycles_tespy/simple_stage_ref.py``), puis convertit son
        résultat en ``Result`` uniforme (points d'état 1..4 contigus,
        mêmes rôles et libellés que le contrat historique).

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
        sans défaut), ``compressor_model`` (1, défaut 0 = rendement
        isentropique constant).

    Sorties (unités) :
        ``Result`` (SI) : COP électrique (1), puissance compresseur (W),
        chaleur condenseur (W), débit massique (kg/s), débit volumique
        aspiré (m3/s), rapport de pression (1), température de
        refoulement (K), 4 points d'état ; hors ``ok``, tous les champs
        numériques sont ``None`` et ``diagnostics`` est vide (règle n°5).

    Équations :
        Celles du réseau TESPy : bilans par composant, détendeur
        isenthalpique, compresseur à ``eta_s`` constant, propriétés par
        TESPy (CoolProp en interne) ; résolution au débit de référence
        de 1 kg/s puis échelle linéaire des débits et puissances vers
        ``Q_evap_W`` (réseau sans géométrie dimensionnée, équations
        intensives) ; ``Q_cond = Q_evap + W``.

    Hypothèses :
        Sorties évaporateur/condenseur saturées (titres restaurés sur les
        rôles évap_outlet/cond_outlet, la paire (P,H) étant ambiguë au
        bord de saturation), aucune perte de pression
        (``pr`` = 1 sur les échangeurs) ; conversion des états convergés
        par ``DEFAULT_BACKEND.state("P", p, "H", h)`` afin de restaurer la
        sémantique du contrat pour le titre (``None`` hors saturation, par
        exemple au refoulement surchauffé) et pour la densité ; le
        solveur maison demeure l'implémentation de référence de parité.

    Limites :
        Un seul étage, rendement constant sans carte ; l'échelle linéaire
        cesse d'être exacte dès qu'un composant dimensionné entre dans le
        réseau ; le backend de propriétés personnalisé du cycle maison
        n'est pas applicable (TESPy impose son fluide eau).

    Statuts :
        ``ok``, ``infeasible`` (paramètre ou condition infaisable),
        ``out_of_domain`` (sous le point triple ou propriété hors domaine),
        ``not_converged`` (échec ou non-convergence du solveur TESPy,
        raison rapportée sans nombre) ; ``TypeError`` pour un type de
        paramètre invalide (erreur de programme).

    Références :
        ``cycles_tespy/simple_stage_ref.py`` (réseau) ;
        ``cycles/simple_stage.py`` (référence maison de parité) ;
        ``docs/RECOMMANDATION_TESPY.md``.
    """
    def fail(status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    comp_spec, comp_reason = resolve_compressor_model(params)
    if comp_reason is not None or comp_spec is None:
        return fail("infeasible", comp_reason or "invalid compressor_model")
    if (reason := comp_spec.model.validate_params(params)) is not None:
        return fail("infeasible", reason)
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    res = run_simple_stage_tespy(conditions, params)
    if res.status != "ok":
        return fail(res.status, res.reason or "TESPy simple_stage failed")

    assert res.cop is not None and res.electric_power_W is not None
    assert res.condenser_duty_W is not None and res.mass_flow_kg_per_s is not None

    points = []
    for sp in res.state_points:
        if not (math.isfinite(sp.P_Pa) and math.isfinite(sp.h_J_per_kg)):
            return fail(
                "out_of_domain",
                f"non-finite converged state at point {sp.id} from TESPy network",
            )
        try:
            state = DEFAULT_BACKEND.state("P", sp.P_Pa, "H", sp.h_J_per_kg)
        except PropertyDomainError as exc:
            return fail(
                "out_of_domain",
                f"property domain error converting TESPy point {sp.id}: {exc}",
            )
        if sp.role == "evap_outlet":
            state = type(state)(state.T_K, state.P_Pa, state.h_J_per_kg,
                                state.s_J_per_kgK, state.rho_kg_per_m3, 1.0)
        elif sp.role == "cond_outlet":
            state = type(state)(state.T_K, state.P_Pa, state.h_J_per_kg,
                                state.s_J_per_kgK, state.rho_kg_per_m3, 0.0)
        points.append(to_state_point(sp.id, _LABELS[sp.id], state, sp.role))

    pressure_ratio = points[1].P_Pa / points[0].P_Pa
    suction_volume = res.mass_flow_kg_per_s / points[0].rho_kg_per_m3
    warnings = (
        TESPY_SIMPLE_STAGE_WARNING,
        *model_inactive_warnings(params, has_compressor=True),
    )
    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=res.cop,
        cop_basis="electric",
        electric_power_W=res.electric_power_W,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=res.mass_flow_kg_per_s,
        condenser_duty_W=res.condenser_duty_W,
        suction_volume_flow_m3_per_s=suction_volume,
        pressure_ratio=pressure_ratio,
        discharge_temperature_K=points[1].T_K,
        state_points=tuple(points),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=(pressure_ratio,),
        stage_discharge_temperatures_K=(points[1].T_K,),
        stage_suction_volume_flows_m3_per_s=(suction_volume,),
        mass_flows_kg_per_s={
            "evaporator": res.mass_flow_kg_per_s,
            "condenser": res.mass_flow_kg_per_s,
        },
    )


__all__ = [
    "TESPY_SIMPLE_STAGE_WARNING",
    "TOPOLOGY_ID",
    "run_simple_stage_tespy_cycle",
]
