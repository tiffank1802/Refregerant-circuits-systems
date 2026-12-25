"""Cycle deux-étages à échangeur fermé servi par un réseau TESPy — enveloppe du registre.

Enveloppe ``run_two_stage_intercooler_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy (``cycles_tespy/two_stage_intercooler_ref.py`` :
évaporateur, compresseur 1, échangeur intermédiaire, compresseur 2,
condenseur, détendeur, fermé par un CycleCloser) dans le registre
``TOPOLOGIES`` pour la topologie ``two_stage_intercooler``, avec le
même contrat ``Result`` que le cycle maison
(``cycles/two_stage_intercooler.py``), conservé comme implémentation
de référence pour les comparaisons de parité.

Boucle (points d'état contigus 1..6, règle n°11) :
    1 évap_outlet -> compresseur 1 -> 2 comp1_discharge -> échangeur ->
    3 intercooler1_outlet -> compresseur 2 -> 4 comp2_discharge ->
    condenseur -> 5 cond_outlet -> détendeur -> 6 evap_inlet ->
    évaporateur -> 1. ``P_int_Pa`` et ``T_int_out_K`` restent imposés
    par l'appelant, comme chez la maison.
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
from r718_cycles.cycles.two_stage_intercooler import (
    SATURATION_TOL_K,
    SINK_WARNING,
    ZERO_DUTY_TOL_K,
)
from r718_cycles.cycles_tespy.intercooler_common import (
    intercooler_outlet_saturated,
)
from r718_cycles.cycles_tespy.two_stage_intercooler_ref import (
    run_two_stage_intercooler_tespy,
)
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import Conditions, Result

TOPOLOGY_ID = "two_stage_intercooler"
TESPY_TWO_STAGE_WARNING = (
    "two_stage_intercooler solved by a TESPy network (reference mass flow "
    "scaled linearly to Q_evap); house solver retained as reference implementation"
)

# Libellés des points d'état, identiques au cycle maison (contrat inchangé).
_LABELS: dict[int, str] = {
    1: "evaporator outlet / compressor-1 suction",
    2: "compressor-1 discharge / intercooler inlet",
    3: "intercooler-1 outlet / compressor-2 suction",
    4: "compressor-2 discharge / condenser inlet",
    5: "condenser outlet / expansion inlet",
    6: "expansion outlet / evaporator inlet",
}


def run_two_stage_intercooler_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute ``two_stage_intercooler`` avec le réseau TESPy.

    Rôle :
        Point d'entrée canonique du registre ``TOPOLOGIES`` et de
        l'API HTTP pour ``two_stage_intercooler`` : valide les
        paramètres avec la même politique que le cycle maison
        (pression intermédiaire et température de sortie
        d'échangeur imposées, bornes de saturation et de
        refroidissement nul incluses), résout le réseau TESPy
        (``cycles_tespy/two_stage_intercooler_ref.py``), puis
        convertit son résultat en ``Result`` uniforme (points
        d'état 1..6 contigus, mêmes rôles et libellés que le
        contrat historique).

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
        sans défaut), ``P_int_Pa`` (Pa, requis, strictement entre
        les saturations), ``T_int_out_K`` (K, requis, entre
        ``Tsat(P_int)`` et la température de refoulement du
        1er étage), ``T_sink_K`` (K, optionnel, puits externe),
        ``compressor_model`` (1, défaut 0).

    Sorties (unités) :
        ``Result`` (SI) : COP électrique (1), puissance totale des
        compresseurs (W), chaleur condenseur (W), duty
        d'échangeur (W, total et par étage unique), débit massique
        unique (kg/s), débits volumiques aspirés par étage (m3/s),
        6 points d'état ; hors ``ok``, tous les champs numériques
        sont ``None`` et ``diagnostics`` est vide (règle n°5).

    Équations :
        Celles du réseau TESPy : bilans par composant, compresseurs
        à ``eta_s`` constant, échangeur à ``pr`` = 1 avec sortie à
        ``T_int_out_K`` imposée et chaleur rejetée hors boucle,
        détendeur isenthalpique, propriétés par TESPy (CoolProp en
        interne) ; ``P_int_Pa`` imposée en sortie du compresseur 1 ;
        résolution au débit de référence de 1 kg/s puis échelle
        linéaire des débits et puissances vers ``Q_evap_W`` ;
        ``Q_cond = Q_evap + W - Q_int``.

    Hypothèses :
        Celles du cycle maison (sorties saturées aux échangeurs,
        aucune perte de pression, échangeur à température de sortie
        imposée) ; les contrôles de bornes dépendant d'un état
        (température de refoulement du 1er étage pour la limite de
        refroidissement nul) sont répliqués à l'identique de la
        maison avant la résolution réseau ; conversion des états
        convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
        titres saturés restaurés sur les rôles saturés (évaporateur,
        condenseur, et sortie d'échangeur dans la bande de saturation
        de la maison) ; le solveur maison demeure l'implémentation de
        référence de parité.

    Limites :
        Rendement constant sans carte ; l'échelle linéaire cesse
        d'être exacte dès qu'un composant dimensionné entre dans le
        réseau ; le backend de propriétés personnalisé du cycle
        maison n'est pas applicable (TESPy impose son fluide eau).
        Bande de saturation : dans la tolérance maison autour de
        ``Tsat(P_int_Pa)``, la sortie d'échangeur est imposée au
        réseau en vapeur saturée (x=1) plutôt qu'en température —
        la spécification en température y fait échouer le solveur
        TESPy (mesuré, « bad input for other », TESPy 0.12.4) et,
        juste sous Tsat, décrirait un liquide aspiré là où la
        maison construit une vapeur saturée ; aucun repli sur le
        solveur maison dans les deux formulations.

    Statuts :
        ``ok``, ``infeasible`` (paramètre ou condition infaisable,
        bornes ``P_int_Pa``/``T_int_out_K`` violées au-delà des
        tolérances maison), ``out_of_domain`` (sous le point triple
        ou propriété hors domaine), ``not_converged`` (échec ou
        non-convergence du solveur TESPy, raison rapportée sans
        nombre) ; ``TypeError`` pour un type de paramètre invalide
        (erreur de programme).

    Références :
        ``cycles_tespy/two_stage_intercooler_ref.py`` (réseau) ;
        ``cycles/two_stage_intercooler.py`` (référence maison de
        parité) ; ``docs/RECOMMANDATION_TESPY.md``.
    """
    def fail(status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params, allow_none=frozenset({"T_sink_K"}))
    comp_spec, comp_reason = resolve_compressor_model(params)
    if comp_reason is not None or comp_spec is None:
        return fail("infeasible", comp_reason or "invalid compressor_model")
    if (reason := comp_spec.model.validate_params(params) or conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    for required in ("P_int_Pa", "T_int_out_K"):
        if required not in params or params[required] is None:
            return fail("infeasible", f"missing required parameter: {required}")
    p_int = float(params["P_int_Pa"])
    t_int_out = float(params["T_int_out_K"])
    t_sink_raw = params.get("T_sink_K")
    t_sink = float(t_sink_raw) if t_sink_raw is not None else None
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    # Bornes de faisabilité dépendant d'états : mêmes contrôles et
    # mêmes messages que le cycle maison (validation uniquement ;
    # la résolution est celle du réseau TESPy).
    try:
        p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
        if not (p_evap < p_int < p_cond):
            return fail(
                "infeasible",
                "P_int_Pa must lie strictly between P_evap and P_cond "
                f"(got P_int_Pa={p_int!r}, P_evap={p_evap!r}, P_cond={p_cond!r})",
            )
        t_sat_int = DEFAULT_BACKEND.saturation_temperature(p_int)
        if t_int_out < t_sat_int - SATURATION_TOL_K:
            return fail(
                "infeasible",
                "T_int_out_K must be >= Tsat(P_int_Pa) (compressor-2 suction "
                f"would be liquid otherwise; got T_int_out_K={t_int_out!r}, "
                f"Tsat(P_int_Pa)={t_sat_int!r})",
            )
        state1 = DEFAULT_BACKEND.state("T", conditions.T_evap_K, "Q", 1.0)
        state2 = comp_spec.model.compress(DEFAULT_BACKEND, state1, p_int, params)
        if t_int_out > state2.T_K + ZERO_DUTY_TOL_K:
            return fail(
                "infeasible",
                "T_int_out_K must not exceed the stage-1 discharge temperature "
                f"T2 (intercooler only cools; got T_int_out_K={t_int_out!r}, "
                f"T2={state2.T_K!r})",
            )
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    res = run_two_stage_intercooler_tespy(
        conditions,
        {
            "eta_is": float(params["eta_is"]),
            "P_int_Pa": p_int,
            "T_int_out_K": t_int_out,
        },
        saturation_tol_K=SATURATION_TOL_K,
    )
    if res.status != "ok":
        return fail(res.status, res.reason or "TESPy two_stage_intercooler failed")

    assert res.cop is not None and res.electric_power_W is not None
    assert res.condenser_duty_W is not None and res.mass_flow_kg_per_s is not None

    # Titres saturés restaurés sur les rôles saturés (la paire (P,H)
    # est ambiguë au bord du dôme, comme pour simple_stage) ; la
    # sortie d'échangeur ne l'est que dans la bande de saturation
    # que la maison traite en vapeur saturée.
    x_restore: dict[int, float] = {1: 1.0, 5: 0.0}
    if intercooler_outlet_saturated(t_int_out, p_int, SATURATION_TOL_K):
        x_restore[3] = 1.0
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
        if sp.id in x_restore:
            state = type(state)(state.T_K, state.P_Pa, state.h_J_per_kg,
                                state.s_J_per_kgK, state.rho_kg_per_m3, x_restore[sp.id])
        points.append(to_state_point(sp.id, _LABELS[sp.id], state, sp.role))

    refrigerating_effect = points[0].h_J_per_kg - points[5].h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail(
            "infeasible",
            f"non-positive refrigerating effect h1-h6 = {refrigerating_effect!r} J/kg",
        )
    if res.electric_power_W <= 0.0:
        return fail(
            "infeasible",
            f"non-positive total compressor power W = {res.electric_power_W!r} W",
        )

    mdot = res.mass_flow_kg_per_s
    intercooler_duty = mdot * (points[1].h_J_per_kg - points[2].h_J_per_kg)
    warnings: tuple[str, ...] = model_inactive_warnings(params, has_compressor=True)
    warnings = (TESPY_TWO_STAGE_WARNING, *warnings)
    if t_sink is not None and t_int_out < t_sink:
        warnings = (SINK_WARNING, *warnings)

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=res.cop,
        cop_basis="electric",
        electric_power_W=res.electric_power_W,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=mdot,
        condenser_duty_W=res.condenser_duty_W,
        suction_volume_flow_m3_per_s=mdot / points[0].rho_kg_per_m3,
        pressure_ratio=points[4].P_Pa / points[0].P_Pa,
        discharge_temperature_K=points[3].T_K,
        state_points=tuple(points),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=(points[1].P_Pa / points[0].P_Pa, points[4].P_Pa / points[1].P_Pa),
        stage_discharge_temperatures_K=(points[1].T_K, points[3].T_K),
        stage_suction_volume_flows_m3_per_s=(
            mdot / points[0].rho_kg_per_m3,
            mdot / points[2].rho_kg_per_m3,
        ),
        stage_intercooler_duties_W=(intercooler_duty,),
        intercooler_duty_W=intercooler_duty,
        mass_flows_kg_per_s={"evaporator": mdot, "condenser": mdot},
    )


__all__ = [
    "TESPY_TWO_STAGE_WARNING",
    "TOPOLOGY_ID",
    "run_two_stage_intercooler_tespy_cycle",
]
