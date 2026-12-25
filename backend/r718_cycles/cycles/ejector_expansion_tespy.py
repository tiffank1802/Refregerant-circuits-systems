"""Cycle ``ejector_expansion`` servi par le réseau TESPy C1 V1 — enveloppe du registre.

Enveloppe ``run_ejector_expansion_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy C1 en pré-compression, retour par détente
(``cycles_tespy/c1_precompression.py``, variante V1) dans le registre
``TOPOLOGIES`` pour la topologie ``ejector_expansion``, avec le même
contrat ``Result`` que le cycle maison (``cycles/ejector_expansion.py``
et sa branche Elbel ``cycles/_ejector_expansion_elbel.py``), conservés
comme implémentations de référence pour les comparaisons de parité.

Les deux modèles d'éjecteur sont résolus dans le réseau : HEM à
pression constante (``HemConstantPressureEjector``, défaut,
``ejector_model = 0``) ou Elbel 0D (``Elbel0DEjector``,
``ejector_model = 1``). Aucune recherche de racine externe (ni balayage
en w ni bissection en pression de décharge) n'est appliquée dans ce
chemin : le taux d'entraînement et la pression du séparateur émergent
de la résolution du réseau, fermés par l'équilibre du séparateur.

Pompe primaire : le réseau V1 impose une pompe motrice entre la sortie
du condenseur et l'entrée de l'éjecteur (``pump_pr > 1`` exigé par
TESPy, ``pr = 1`` y divisant par zéro), absente du cycle maison dont le
primaire est le liquide saturé du condenseur à ``P_cond``. Elle est
traitée ici en quasi-no-op numérique : ``pump_pr = 1 + 1e-6`` (cette
topologie uniquement ; le réseau V1 générique conserve son paramètre
``pump_pr``) et ``pump_eta_s = 0,7`` sans effet à cette limite. Sa
puissance (~1e-9 W aux points fixtures) est négligeable, incluse dans
la puissance électrique par bilan exact du réseau, et non rapportée
en ``diagnostics``. Le point d'état 3 reste la sortie du condenseur
(liquide saturé à ``P_cond``) ; l'état d'entrée motrice après la pompe
est interne au réseau et n'a pas de point d'état propre.

Boucle (points d'état contigus 1..9, règle n°11) :
    3 cond_outlet -> pompe -> éjecteur (+1) -> 6 -> séparateur ->
    7 -> compresseur -> 2 -> condenseur -> 3 ; 8 -> détendeur -> 9 ->
    évaporateur -> 1. Les points internes 4 (sortie de tuyère) et 5
    (section de mélange) sont ceux du point éjecteur réévalué à la
    solution convergée (HEM) ou reconstruits aux états de référence
    isentropique/mélangé (Elbel), comme dans les branches maison.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.components.ejector_models import resolve_ejector_model
from r718_cycles.components.ejector_tespy import (
    ELBEL_0D_MODEL_ID,
    EjectorModelDomainError,
)
from r718_cycles.cycles._ejector_expansion_elbel import ELBEL_0D_WARNING
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    inactive_param_warnings,
    model_inactive_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.cycles.ejector_expansion import FLASHING_WARNING
from r718_cycles.cycles_tespy.c1_precompression import build_c1_valve_network
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "ejector_expansion"
# Pompe primaire motrice du réseau V1 ramenée à un quasi-no-op pour
# cette topologie : le cycle maison n'a pas de pompe (primaire = liquide
# saturé du condenseur). pr=1+1e-6 satisfait l'exigence TESPy pr>1 tout
# en laissant l'état moteur inchangé à ~1e-5 J/kg près ; eta_s est sans
# effet à cette limite (valeur conservée des fixtures C1).
PUMP_PR_FIXTURE = 1.0 + 1e-6
PUMP_ETA_S_FIXTURE = 0.7  # TODO: verify source (sans effet à pr -> 1)

_SECOND_LAW_REL_TOL = 1e-9

# Connexions du réseau V1 converties en points d'état du contrat :
# (index, clé de connexion, rôle, libellé, titre restauré ou None).
_CONN_POINTS: tuple[tuple[int, str, str, str, float | None], ...] = (
    (1, "ev_out", "evap_outlet", "evaporator outlet / ejector suction", 1.0),
    (2, "comp_out", "comp_discharge", "compressor discharge / condenser inlet", None),
    (3, "cond_out", "cond_outlet", "condenser outlet / ejector motive inlet", 0.0),
    (6, "ej_out", "ejector_outlet", "ejector outlet (separator inlet)", None),
    (7, "sep_vapor", "sep_vapor_out", "separator vapor outlet / compressor suction", 1.0),
    (8, "sep_liquid", "sep_liquid_out", "separator liquid outlet", 0.0),
    (9, "valve_out", "evap_inlet", "expansion outlet / evaporator inlet", None),
)


def run_ejector_expansion_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute ``ejector_expansion`` avec le réseau TESPy C1 V1.

    Rôle :
        Point d'entrée canonique du registre ``TOPOLOGIES`` et de l'API
        HTTP pour ``ejector_expansion`` : valide les paramètres avec la
        même politique que les branches maison (HEM par défaut, Elbel
        si ``ejector_model = 1``), résout le réseau TESPy C1 V1 avec le
        composant éjecteur sélectionné, puis convertit son résultat en
        ``Result`` uniforme (points d'état 1..9 contigus, mêmes rôles
        et libellés que le contrat historique).

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis),
        ``compressor_model`` (1, défaut 0) ; selon le modèle
        sélectionné, ``eta_nozzle``/``eta_mix``/``eta_diffuser``
        (1, requis) pour ``ejector_model = 0`` ou ``eta_elbel``
        (1 dans [0, 1], requis) pour ``ejector_model = 1``.

    Sorties (unités) :
        ``Result`` (SI) : COP électrique (1, compresseur ; pompe
        primaire quasi nulle à ``pr = 1 + 1e-6``, non rapportée),
        puissance compresseur (W),
        ``Q_cond`` (W), débits motive/aspiré/condenseur (kg/s),
        9 points d'état ; diagnostics : taux d'entraînement (1),
        pression de décharge et élévation (Pa), qualité au séparateur
        (1), vitesses et sections éjecteur (HEM). Hors ``ok``, tous
        les champs numériques sont ``None`` (règle n°5).

    Équations :
        Celles du réseau TESPy V1 : bilans par composant, équation du
        composant éjecteur sélectionné (HEM (E1)-(E12) ou forme
        produit d'Elbel 0D), flash d'équilibre du séparateur dont
        l'identité (E19) ``x_sep = 1/(1+w)`` émerge des bilans, pompe
        primaire à ``pr`` et ``eta_s`` fixtures, détendeur
        isenthalpique, compresseur à ``eta_s`` ; résolution au débit
        de référence de 1 kg/s puis échelle linéaire vers
        ``Q_evap_W`` ; garde de seconde loi
        ``(1+w)*s_out >= s_m + w*s_s`` à la solution convergée.

    Hypothèses :
        Sorties évaporateur/condenseur saturées, séparation complète
        au séparateur, aucune perte de pression (``pr`` = 1 sur les
        pompe primaire en quasi-no-op numérique
        (``pump_pr = 1 + 1e-6``, ``pump_eta_s = 0,7`` sans effet à
        cette limite) alors que le cycle maison n'a pas de pompe —
        l'écart induit est mesuré en parité (COP/w à ~1e-9 près) ; états
        internes 4/5 issus du point éjecteur réévalué à la solution
        (HEM) ou reconstruits aux références isentropique/mélangée
        (Elbel) ; titres saturés restaurés sur les rôles saturés, la
        paire (P,H) étant ambiguë au bord du dôme.

    Limites :
        Un seul point de fonctionnement par résolution, sans carte ni
        géométrie dimensionnée dans le réseau (les sections HEM sont
        dimensionnées après résolution, comme chez la maison ; l'aire
        de col reste sensible à l'état moteur à la saturation : écart
        résiduel mesuré ~4e-4 relatif aux points fixtures, toutes les
        autres aires à ~1e-8) ; pas
        de balayage en w : lorsque la fermeture admet plusieurs
        racines, le réseau retourne celle que son solveur atteint
        depuis ses valeurs initiales génériques, sans sélection au
        COP maximal ; les diagnostics de balayage maison (``n_roots``,
        ``w_solver_iterations``) n'ont pas d'équivalent réseau et sont
        absents ; le backend de propriétés personnalisé des branches
        maison n'est pas applicable (TESPy impose son fluide eau).

    Statuts :
        ``ok``, ``infeasible`` (paramètre ou condition infaisable,
        seconde loi violée à la solution), ``out_of_domain`` (sous le
        point triple ou propriété hors domaine), ``not_converged``
        (échec, non-convergence ou rejet du modèle à la solution,
        raison rapportée sans nombre) ; ``TypeError`` pour un type de
        paramètre invalide (erreur de programme).

    Références :
        ``cycles_tespy/c1_precompression.py`` (réseau V1 et
        constructeur public) ; ``cycles/ejector_expansion.py`` et
        ``cycles/_ejector_expansion_elbel.py`` (références maison de
        parité) ; ``docs/ejector_model.md`` (E1)-(E19) ;
        ``docs/RECOMMANDATION_TESPY.md``.
    """
    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    ej_choice = params.get("ejector_model", 0.0)
    if isinstance(ej_choice, bool) or not isinstance(ej_choice, (int, float)):
        raise TypeError(f"parameter 'ejector_model' must be a real number, got {type(ej_choice).__name__}")
    ej_val = float(ej_choice)
    if not math.isfinite(ej_val) or not ej_val.is_integer() or int(ej_val) not in (0, 1):
        return fail("infeasible", f"ejector_model must be 0 (hem_1d) or 1 (elbel_0d), got {ej_choice!r}")
    is_elbel = int(ej_val) == 1

    comp_spec, comp_reason = resolve_compressor_model(params)
    if comp_reason is not None or comp_spec is None:
        return fail("infeasible", comp_reason or "invalid compressor_model")
    ej_spec = None
    if is_elbel:
        if (reason := comp_spec.model.validate_params(params)) is not None:
            return fail("infeasible", reason)
        if "eta_elbel" not in params or params["eta_elbel"] is None:
            return fail("infeasible", "missing required parameter: eta_elbel")
        eta_elbel = float(params["eta_elbel"])
        if not math.isfinite(eta_elbel) or not (0.0 <= eta_elbel <= 1.0):
            return fail("infeasible", f"eta_elbel must lie in [0, 1], got {eta_elbel!r}")
        ejector_model_id: str = ELBEL_0D_MODEL_ID
        ejector_params: dict[str, float] = {"eta": eta_elbel}
    else:
        ej_spec, ej_reason = resolve_ejector_model(params)
        if ej_reason is not None or ej_spec is None:
            return fail("infeasible", ej_reason or "invalid ejector_model")
        if (reason := comp_spec.model.validate_params(params) or ej_spec.model.validate_params(params)) is not None:
            return fail("infeasible", reason)
        ejector_model_id = "hem_constant_pressure"
        ejector_params = {
            name: float(params[name]) for name in ("eta_nozzle", "eta_mix", "eta_diffuser")
        }
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    built = build_c1_valve_network(
        conditions,
        ejector_model=ejector_model_id,
        ejector_params=ejector_params,
        eta_is=float(params["eta_is"]),
        pump_pr=PUMP_PR_FIXTURE,
        pump_eta_s=PUMP_ETA_S_FIXTURE,
    )
    try:
        built.network.solve(mode="design")
    except Exception as exc:  # tout échec TESPy devient un statut, jamais un nombre
        return fail("not_converged", f"TESPy solve failed: {exc}")
    if not built.network.converged:
        return fail("not_converged", "TESPy solver did not converge")

    try:
        point = built.ejector.model_at_solution()
    except EjectorModelDomainError as exc:
        return fail("not_converged", f"ejector model domain at solution: {exc}")
    if point.status != "ok":
        return fail(point.status, f"ejector model rejected converged solution: {point.reason}")

    conns = built.conns
    def _flow(key: str) -> float:
        return float(conns[key].m.val)

    m_pri, m_sec = _flow("pump_out"), _flow("ev_out")
    m_vap, m_liq = _flow("sep_vapor"), _flow("sep_liquid")
    if not (all(map(math.isfinite, (m_pri, m_sec, m_vap, m_liq)))
            and m_pri > 0.0 and m_sec > 0.0 and m_vap > 0.0 and m_liq >= 0.0):
        return fail("not_converged", "non-physical mass flow in extracted solution")
    w = m_sec / m_pri
    p_d = float(conns["ej_out"].p.val)
    p_s = float(conns["ev_out"].p.val)
    try:
        s_m = DEFAULT_BACKEND.s("P", float(conns["pump_out"].p.val), "H", float(conns["pump_out"].h.val))
        s_s = DEFAULT_BACKEND.s("P", p_s, "H", float(conns["ev_out"].h.val))
        s_out = DEFAULT_BACKEND.s("P", p_d, "H", float(conns["ej_out"].h.val))
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))
    rhs_s = s_m + w * s_s
    entropy_gap = (1.0 + w) * s_out - rhs_s
    if not math.isfinite(entropy_gap) or entropy_gap < -_SECOND_LAW_REL_TOL * abs(rhs_s):
        return fail("infeasible", "second law violated: (1+w)*s_out < s_m + w*s_s at solution")

    q_evap_ref = float(built.evaporator.Q.val)
    q_cond_ref = float(built.condenser.Q.val)
    p_comp_ref = float(built.compressor.P.val)
    p_pump_ref = float(built.pump.P.val)
    if not all(map(math.isfinite, (q_evap_ref, q_cond_ref, p_comp_ref, p_pump_ref, p_d, w))):
        return fail("not_converged", "non-finite value in extracted solution")
    if q_evap_ref <= 0.0 or q_cond_ref >= 0.0 or p_comp_ref <= 0.0 or p_pump_ref < 0.0 or p_d <= 0.0:
        return fail("not_converged", "non-physical duty, power or pressure sign in extracted solution")
    scale = conditions.Q_evap_W / q_evap_ref
    electric_power = (p_comp_ref + p_pump_ref) * scale

    states: dict[int, FluidState] = {}
    labels: dict[int, str] = {}
    roles: dict[int, str] = {}
    for index, conn_key, role, label, x_restore in _CONN_POINTS:
        conn = conns[conn_key]
        p_val, h_val = float(conn.p.val), float(conn.h.val)
        if not (math.isfinite(p_val) and math.isfinite(h_val) and p_val > 0.0):
            return fail("out_of_domain", f"non-finite converged state on connection {conn_key!r}")
        try:
            state = DEFAULT_BACKEND.state("P", p_val, "H", h_val)
        except PropertyDomainError as exc:
            return fail("out_of_domain", f"property domain error at {conn_key!r}: {exc}")
        if x_restore is not None:
            state = type(state)(state.T_K, state.P_Pa, state.h_J_per_kg,
                                state.s_J_per_kgK, state.rho_kg_per_m3, x_restore)
        states[index], labels[index], roles[index] = state, label, role

    if is_elbel:
        try:
            h_mot_is = DEFAULT_BACKEND.h("P", p_d, "S", s_m)
            nozzle_exit_state = DEFAULT_BACKEND.state("P", p_d, "H", h_mot_is)
            mixed_state = DEFAULT_BACKEND.state("P", p_d, "H", float(conns["ej_out"].h.val))
        except PropertyDomainError as exc:
            return fail("out_of_domain", str(exc))
        states[4] = nozzle_exit_state
        labels[4] = "motive nozzle exit (Elbel 0D isentropic reference)"
        roles[4] = "nozzle_exit"
        states[5] = mixed_state
        labels[5] = "mixing section (Elbel 0D mixed state)"
        roles[5] = "mixing_section"
    else:
        if point.nozzle_exit_state is None or point.mixed_state is None:
            return fail("not_converged", "ejector model returned ok without internal states")
        states[4], labels[4], roles[4] = point.nozzle_exit_state, "motive nozzle exit", "nozzle_exit"
        states[5] = point.mixed_state
        labels[5] = "mixing section (constant-pressure mixing)"
        roles[5] = "mixing_section"

    m_motive = m_pri * scale
    m_suction = m_sec * scale
    diagnostics: dict[str, float] = {
        "w_entrainment_ratio": w,
        "ejector_discharge_pressure_Pa": p_d,
        "discharge_to_evap_pressure_ratio": p_d / p_s,
        "pressure_lift_Pa": p_d - p_s,
        "separator_quality": m_vap / (m_vap + m_liq),
        "ejector_suction_volume_flow_m3_per_s": m_suction / states[1].rho_kg_per_m3,
        "compressor_power_W": p_comp_ref * scale,
    }
    if not is_elbel:
        assert ej_spec is not None
        diagnostics["nozzle_exit_velocity_m_per_s"] = point.u_motive_m_per_s or 0.0
        diagnostics["mixing_velocity_m_per_s"] = point.u_mix_m_per_s or 0.0
        sections = ej_spec.model.size_sections(DEFAULT_BACKEND, point, m_motive, params)
        if sections.status != "ok":
            return fail(sections.status, f"ejector sizing failed: {sections.reason}")
        diagnostics.update({
            "throat_area_m2": sections.throat_area_m2 or 0.0,
            "nozzle_exit_area_m2": sections.nozzle_exit_area_m2 or 0.0,
            "mixing_area_m2": sections.mixing_area_m2 or 0.0,
            "nozzle_exit_to_throat_area_ratio": sections.nozzle_exit_to_throat_ratio or 0.0,
            "mixing_to_throat_area_ratio": sections.mixing_to_throat_ratio or 0.0,
        })
        if point.x_nozzle_exit is not None:
            diagnostics["nozzle_exit_quality"] = point.x_nozzle_exit

    if is_elbel:
        hem_inactive = tuple(
            f"parameter {name!r} is inactive for ejector_model=1 (elbel_0d) and was ignored"
            for name in ("eta_nozzle", "eta_mix", "eta_diffuser")
            if name in params and params[name] is not None
        )
        warnings = (
            ELBEL_0D_WARNING,
            *inactive_param_warnings(comp_spec.parameters, params),
            *hem_inactive,
        )
        used = parameters_used_dict(conditions, params)
        used["ejector_model"] = 1.0
    else:
        elbel_inactive = (
            ("parameter 'eta_elbel' is inactive for ejector_model=0 and was ignored",)
            if "eta_elbel" in params and params["eta_elbel"] is not None
            else ()
        )
        warnings = (
            FLASHING_WARNING,
            *model_inactive_warnings(params, has_compressor=True, has_ejector=True),
            *elbel_inactive,
        )
        used = parameters_used_dict(conditions, params)

    p_cond = states[3].P_Pa
    compressor_suction_volume = (m_vap * scale) / states[7].rho_kg_per_m3
    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        cop_basis="electric",
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m_suction,
        condenser_duty_W=abs(q_cond_ref) * scale,
        suction_volume_flow_m3_per_s=compressor_suction_volume,
        pressure_ratio=p_cond / p_s,
        discharge_temperature_K=states[2].T_K,
        state_points=tuple(
            to_state_point(i, labels[i], states[i], roles[i]) for i in range(1, 10)
        ),
        parameters_used=used,
        warnings=warnings,
        stage_pressure_ratios=(p_cond / p_d,),
        stage_discharge_temperatures_K=(states[2].T_K,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={
            "motive": m_motive,
            "suction": m_suction,
            "condenser": m_motive,
        },
        stage_suction_volume_flows_m3_per_s=(compressor_suction_volume,),
        stage_intercooler_duties_W=(),
        diagnostics=diagnostics,
    )


__all__ = [
    "PUMP_ETA_S_FIXTURE",
    "PUMP_PR_FIXTURE",
    "TOPOLOGY_ID",
    "run_ejector_expansion_tespy_cycle",
]
