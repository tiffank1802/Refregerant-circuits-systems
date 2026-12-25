"""Cascade N-étages à échangeurs fermés servie par un réseau TESPy — enveloppe du registre.

Enveloppe ``run_n_stage_intercooler_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy (``cycles_tespy/n_stage_intercooler_ref.py`` :
évaporateur, N compresseurs entrecoupés de N−1 échangeurs fermés,
condenseur, détendeur, fermé par un CycleCloser) dans le registre
``TOPOLOGIES`` pour la topologie ``n_stage_intercooler``, avec le
même contrat ``Result`` que le cycle maison
(``cycles/n_stage_intercooler.py``), conservé comme implémentation
de référence pour les comparaisons de parité.

Boucle (points d'état contigus 1..2N+2, règle n°11) :
    1 évap_outlet -> compresseur 1 -> échangeur 1 -> compresseur 2 ->
    … -> compresseur N -> condenseur -> détendeur -> évaporateur ->
    1. ``n_stages``, ``T_int_out_K`` (température commune à tous les
    échangeurs) et les pressions intermédiaires (suite géométrique
    par défaut ou jeu complet ``P_int_1_Pa`` … ``P_int_{N-1}_Pa``)
    restent imposés par l'appelant, comme chez la maison ; pour
    N = 1 on retrouve le cycle simple (``T_int_out_K`` requis mais
    ignoré), pour N = 2 le deux-étages à échangeur.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    intermediate_pressures,
    model_inactive_warnings,
    parameters_used_dict,
    parse_n_stages,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.cycles.two_stage_intercooler import (
    SATURATION_TOL_K,
    SINK_WARNING,
    ZERO_DUTY_TOL_K,
)
from r718_cycles.cycles_tespy.intercooler_common import intercooler_outlet_saturated
from r718_cycles.cycles_tespy.n_stage_intercooler_ref import (
    run_n_stage_intercooler_tespy,
)
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import Conditions, Result

TOPOLOGY_ID = "n_stage_intercooler"
TESPY_N_STAGE_WARNING = (
    "n_stage_intercooler solved by a TESPy network (reference mass flow "
    "scaled linearly to Q_evap); house solver retained as reference implementation"
)


def _labels(n: int) -> dict[int, str]:
    """Libellés des points d'état, identiques au cycle maison."""
    labels: dict[int, str] = {1: "evaporator outlet / compressor-1 suction"}
    for k in range(1, n + 1):
        labels[2 * k] = f"compressor-{k} discharge / " + (
            "condenser inlet" if k == n else f"intercooler-{k} inlet"
        )
        if k < n:
            labels[2 * k + 1] = f"intercooler-{k} outlet / compressor-{k + 1} suction"
    labels[2 * n + 1] = "condenser outlet / expansion inlet"
    labels[2 * n + 2] = "expansion outlet / evaporator inlet"
    return labels


def run_n_stage_intercooler_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute ``n_stage_intercooler`` avec le réseau TESPy.

    Rôle :
        Point d'entrée canonique du registre ``TOPOLOGIES`` et de
        l'API HTTP pour ``n_stage_intercooler`` : valide les
        paramètres avec la même politique que le cycle maison
        (pressions intermédiaires géométriques par défaut ou jeu
        complet imposé, bornes de saturation et de refroidissement
        nul par étage incluses), résout le réseau TESPy
        (``cycles_tespy/n_stage_intercooler_ref.py``), puis convertit
        son résultat en ``Result`` uniforme (points d'état 1..2N+2
        contigus, mêmes rôles et libellés que le contrat historique).

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
        sans défaut), ``n_stages`` (entier >= 1, requis),
        ``T_int_out_K`` (K, requis, température commune à tous les
        échangeurs, entre chaque ``Tsat(P_k)`` et chaque température
        de refoulement ; ignorée si N = 1), ``P_int_1_Pa`` …
        ``P_int_{N-1}_Pa`` (Pa, optionnels en jeu complet, strictement
        croissants entre les saturations), ``T_sink_K`` (K, optionnel,
        puits externe), ``compressor_model`` (1, défaut 0).

    Sorties (unités) :
        ``Result`` (SI) : COP électrique (1), puissance totale des
        compresseurs (W), chaleur condenseur (W), duties
        d'échangeur par étage et total (W ; total ``None`` et tuple
        vide si N = 1), débit massique unique (kg/s, ``m1``..``mN``
        égaux), débits volumiques aspirés par étage (m3/s), 2N+2
        points d'état ; hors ``ok``, tous les champs numériques sont
        ``None`` et ``diagnostics`` est vide (règle n°5).

    Équations :
        Celles du réseau TESPy : bilans par composant, compresseurs
        à ``eta_s`` constant, échangeurs à ``pr`` = 1 avec sortie à
        ``T_int_out_K`` commune imposée et chaleur rejetée hors
        boucle, détendeur isenthalpique, propriétés par TESPy
        (CoolProp en interne) ; pressions ``P_k`` imposées en sortie
        des compresseurs k < N ; résolution au débit de référence de
        1 kg/s puis échelle linéaire des débits et puissances vers
        ``Q_evap_W`` ; ``Q_cond = Q_evap + W - somme(Q_int_k)``.

    Hypothèses :
        Celles du cycle maison (sorties saturées aux échangeurs,
        aucune perte de pression, température de sortie commune
        imposée) ; les contrôles de bornes dépendant d'états
        (températures de refoulement par étage pour les limites de
        saturation et de refroidissement nul) sont répliqués à
        l'identique de la maison avant la résolution réseau ;
        conversion des états convergés par
        ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec titres saturés
        restaurés sur les rôles saturés (évaporateur, condenseur, et
        toute sortie d'échangeur dans la bande de saturation de la
        maison, hors refroidissement nul) ; le solveur maison demeure
        l'implémentation de référence de parité.

    Limites :
        Rendement constant sans carte ; l'échelle linéaire cesse
        d'être exacte dès qu'un composant dimensionné entre dans le
        réseau ; le backend de propriétés personnalisé du cycle
        maison n'est pas applicable (TESPy impose son fluide eau).
        Bande de saturation : dans la tolérance maison autour de
        chaque ``Tsat(P_k)``, la sortie d'échangeur correspondante est
        imposée au réseau en vapeur saturée (x=1) plutôt qu'en
        température — traitement commun du module
        ``cycles_tespy/intercooler_common.py`` (la spécification en
        température y fait échouer le solveur TESPy, mesuré, et juste
        sous Tsat décrirait un liquide aspiré là où la maison construit
        une vapeur saturée) ; la garde d'aspiration du même module
        rejette en outre toute solution convergée à aspiration non
        vapeur, sans nombre ; aucun repli sur le solveur maison.

    Statuts :
        ``ok``, ``infeasible`` (paramètre ou condition infaisable,
        pressions intermédiaires ou ``T_int_out_K`` violant les gardes
        d'étage de la maison), ``out_of_domain`` (sous le point triple
        ou propriété hors domaine), ``not_converged`` (échec ou
        non-convergence du solveur TESPy, ou aspiration non vapeur
        après résolution ; raison rapportée sans nombre) ;
        ``TypeError`` pour un type de paramètre invalide (erreur de
        programme).

    Références :
        ``cycles_tespy/n_stage_intercooler_ref.py`` (réseau) ;
        ``cycles/n_stage_intercooler.py`` (référence maison de
        parité) ; ``cycles/two_stage_intercooler_tespy.py`` (enveloppe
        du cas N = 2) ; ``docs/RECOMMANDATION_TESPY.md``.
    """
    def fail(status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params, allow_none=frozenset({"T_sink_K"}))
    comp_spec, comp_reason = resolve_compressor_model(params)
    if comp_reason is not None or comp_spec is None:
        return fail("infeasible", comp_reason or "invalid compressor_model")
    if (reason := comp_spec.model.validate_params(params) or conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    n_stages, reason = parse_n_stages(params)
    if reason is not None or n_stages is None:
        return fail("infeasible", reason or "invalid n_stages")
    if "T_int_out_K" not in params or params["T_int_out_K"] is None:
        return fail("infeasible", "missing required parameter: T_int_out_K")
    t_int_out = float(params["T_int_out_K"])
    t_sink_raw = params.get("T_sink_K")
    t_sink = float(t_sink_raw) if t_sink_raw is not None else None
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)
    n = n_stages

    # Bornes de faisabilité dépendant d'états : mêmes contrôles et
    # mêmes messages que le cycle maison, étage par étage (validation
    # uniquement ; la résolution est celle du réseau TESPy).
    discharge_temps: dict[int, float] = {}
    try:
        p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
        pressures, reason = intermediate_pressures(n, params, p_evap, p_cond)
        if reason is not None or pressures is None:
            return fail("infeasible", reason or "invalid pressures")
        suction = DEFAULT_BACKEND.state("T", conditions.T_evap_K, "Q", 1.0)
        for k in range(1, n + 1):
            discharge = comp_spec.model.compress(DEFAULT_BACKEND, suction, pressures[k], params)
            discharge_temps[k] = discharge.T_K
            if k < n:
                t_sat_k = DEFAULT_BACKEND.saturation_temperature(pressures[k])
                if t_int_out < t_sat_k - SATURATION_TOL_K:
                    return fail(
                        "infeasible",
                        f"T_int_out_K must be >= Tsat(P_{k}) (compressor-{k + 1} suction "
                        f"would be liquid otherwise; got T_int_out_K={t_int_out!r}, "
                        f"Tsat(P_{k})={t_sat_k!r})",
                    )
                if t_int_out > discharge.T_K + ZERO_DUTY_TOL_K:
                    return fail(
                        "infeasible",
                        f"T_int_out_K must not exceed the stage-{k} discharge temperature "
                        f"(intercooler only cools; got T_int_out_K={t_int_out!r}, "
                        f"T_discharge,{k}={discharge.T_K!r})",
                    )
                if abs(t_int_out - discharge.T_K) <= ZERO_DUTY_TOL_K:
                    suction = discharge
                elif intercooler_outlet_saturated(t_int_out, pressures[k], SATURATION_TOL_K):
                    suction = DEFAULT_BACKEND.state("P", pressures[k], "Q", 1.0)
                else:
                    suction = DEFAULT_BACKEND.state("P", pressures[k], "T", t_int_out)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    spike_params: dict[str, float] = {
        "eta_is": float(params["eta_is"]),
        "n_stages": float(n),
        "T_int_out_K": t_int_out,
    }
    for k in range(1, n):
        spike_params[f"P_int_{k}_Pa"] = pressures[k]
    res = run_n_stage_intercooler_tespy(
        conditions, spike_params, saturation_tol_K=SATURATION_TOL_K
    )
    if res.status != "ok":
        return fail(res.status, res.reason or "TESPy n_stage_intercooler failed")

    assert res.cop is not None and res.electric_power_W is not None
    assert res.condenser_duty_W is not None and res.mass_flow_kg_per_s is not None

    # Titres saturés restaurés sur les rôles saturés (la paire (P,H)
    # est ambiguë au bord du dôme, comme pour simple_stage) ; les
    # sorties d'échangeur ne le sont que dans la bande de saturation
    # que la maison traite en vapeur saturée, refroidissement nul
    # prioritaire comme chez la maison.
    labels = _labels(n)
    x_restore: dict[int, float] = {1: 1.0, 2 * n + 1: 0.0}
    for k in range(1, n):
        if intercooler_outlet_saturated(t_int_out, pressures[k], SATURATION_TOL_K) and (
            abs(t_int_out - discharge_temps[k]) > ZERO_DUTY_TOL_K
        ):
            x_restore[2 * k + 1] = 1.0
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
        points.append(to_state_point(sp.id, labels[sp.id], state, sp.role))

    refrigerating_effect = points[0].h_J_per_kg - points[-1].h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail(
            "infeasible",
            f"non-positive refrigerating effect h1-h{2 * n + 2} = {refrigerating_effect!r} J/kg",
        )
    if res.electric_power_W <= 0.0:
        return fail(
            "infeasible",
            f"non-positive total compressor power W = {res.electric_power_W!r} W",
        )

    mdot = res.mass_flow_kg_per_s
    duties = tuple(
        mdot * (points[2 * k - 1].h_J_per_kg - points[2 * k].h_J_per_kg)
        for k in range(1, n)
    )
    warnings: tuple[str, ...] = model_inactive_warnings(params, has_compressor=True)
    warnings = (TESPY_N_STAGE_WARNING, *warnings)
    if n > 1 and t_sink is not None and t_int_out < t_sink:
        warnings = (SINK_WARNING, *warnings)

    def suction_index(k: int) -> int:
        # Point d'aspiration du compresseur k (indice 0-based) :
        # évaporateur pour k=1, sortie d'échangeur k-1 sinon.
        return 0 if k == 1 else 2 * k - 2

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
        pressure_ratio=points[2 * n - 1].P_Pa / points[0].P_Pa,
        discharge_temperature_K=points[2 * n - 1].T_K,
        state_points=tuple(points),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=tuple(
            points[2 * k - 1].P_Pa / points[suction_index(k)].P_Pa
            for k in range(1, n + 1)
        ),
        stage_discharge_temperatures_K=tuple(
            points[2 * k - 1].T_K for k in range(1, n + 1)
        ),
        stage_suction_volume_flows_m3_per_s=tuple(
            mdot / points[suction_index(k)].rho_kg_per_m3 for k in range(1, n + 1)
        ),
        stage_intercooler_duties_W=duties,
        intercooler_duty_W=sum(duties) if duties else None,
        mass_flows_kg_per_s={f"m{k}": mdot for k in range(1, n + 1)},
    )


__all__ = [
    "TESPY_N_STAGE_WARNING",
    "TOPOLOGY_ID",
    "run_n_stage_intercooler_tespy_cycle",
]
