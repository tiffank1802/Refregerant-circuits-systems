"""Cycle à jet de vapeur mono-éjecteur servi par un réseau TESPy — enveloppe du registre.

Enveloppe ``run_steam_jet_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy (``cycles_tespy/steam_jet_ref.py`` :
générateur, évaporateur, éjecteur HEM à pression constante,
condenseur, division du condensat entre pompe de retour et
détendeur) dans le registre ``TOPOLOGIES`` pour la topologie
``steam_jet_single``, avec le même contrat ``Result`` que le cycle
maison (``cycles/steam_jet.py``), conservé comme implémentation de
référence pour les comparaisons de parité.

Statuts : un échec de résolution TESPy ne vaut jamais
``infeasible`` par défaut. Le statut ``infeasible`` n'est retourné que
sur preuve physique explicite — gardes de paramètres et de conditions
identiques à la maison, pression générateur au plus égale à la
pression de condenseur, ou évaluations directes du modèle d'éjecteur
aux bornes de recherche de la maison (``P_out(1e-4) <= P_cond`` :
aucune décharge possible ; ``P_out(10) > P_cond`` : racine hors
intervalle) — ou sur les contrôles physiques de la maison relus sur
la solution convergée (effet frigorifique, chaleur générateur,
dimensionnement des sections). Tout autre échec du réseau vaut
``not_converged``, raison rapportée sans nombre. Aucune valeur du
solveur maison n'est utilisée pour produire le résultat : les seules
évaluations modèle admises sur le chemin d'échec sont les deux
évaluations directes bornes ci-dessus, qui ne résolvent rien.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.ejector import HEM_WARNING
from r718_cycles.components.ejector_models import resolve_ejector_model
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    model_inactive_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.cycles.steam_jet import NO_ROOT_REASON
from r718_cycles.cycles_tespy.steam_jet_ref import run_steam_jet_tespy
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "steam_jet_single"
TESPY_STEAM_JET_WARNING = (
    "steam_jet_single solved by a TESPy network (reference mass flow "
    "scaled linearly to Q_evap); house solver retained as reference implementation"
)

# Bornes de recherche documentées de la fermeture maison (E17), relues
# pour la preuve explicite d'infaisabilité : teneur identique à
# cycles/steam_jet.py (_W_MIN, _W_MAX), qui ne sont pas réexportées.
_W_MIN = 1e-4
_W_MAX = 10.0


def _infeasibility_proof_reason(
    ej_model,
    h_motive_J_per_kg: float,
    p_gen_Pa: float,
    h_suction_J_per_kg: float,
    p_evap_Pa: float,
    p_cond_Pa: float,
    params: Mapping[str, float],
) -> str | None:
    """Preuve explicite d'absence de racine, ou ``None`` si non prouvée.

    Évalue directement le modèle d'éjecteur aux deux bornes de la
    recherche maison : en dessous de ``P_cond`` à ``w = 1e-4`` (décharge
    maximale), ou encore au-dessus de ``P_cond`` à ``w = 10`` alors que
    ``P_out(w)`` décroît avec ``w``, aucune racine n'existe dans
    l'intervalle — mêmes seuils et mêmes raisons que la maison. Toute
    autre situation (point du modèle non ``ok`` à une borne, domaine
    de propriétés dépassé) ne prouve rien et rend ``None``.
    """

    def _p_out(w: float) -> float | None:
        try:
            point = ej_model.evaluate_point(
                DEFAULT_BACKEND,
                h_motive_J_per_kg,
                p_gen_Pa,
                h_suction_J_per_kg,
                p_evap_Pa,
                w,
                params,
            )
        except Exception:  # aucune preuve ne se déduit d'une évaluation en échec
            return None
        if point.status != "ok" or point.P_out_Pa is None:
            return None
        return point.P_out_Pa

    p_lo = _p_out(_W_MIN)
    if p_lo is not None and p_lo <= p_cond_Pa:
        return NO_ROOT_REASON
    p_hi = _p_out(_W_MAX)
    if p_hi is not None and p_hi > p_cond_Pa:
        return (
            f"no entrainment-ratio root in (1e-4, {_W_MAX}]: P_out({_W_MAX}) "
            f"is still above P_cond (P_cond={p_cond_Pa!r} Pa)"
        )
    return None


def run_steam_jet_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute ``steam_jet_single`` avec le réseau TESPy.

    Rôle :
        Point d'entrée canonique du registre ``TOPOLOGIES`` et de
        l'API HTTP pour ``steam_jet_single`` : valide les paramètres
        avec la même politique que le cycle maison (rendements
        éjecteur et pompe requis, surchauffe motrice optionnelle),
        résout le réseau TESPy (``cycles_tespy/steam_jet_ref.py``),
        puis convertit son résultat en ``Result`` uniforme (points
        d'état 1..8 contigus, mêmes rôles et libellés que le contrat
        historique). En cas d'échec du réseau, seule une preuve
        explicite par évaluations directes du modèle d'éjecteur aux
        bornes de recherche autorise le statut ``infeasible`` ;
        sinon le statut ``not_converged`` est retourné tel quel.

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : ``T_gen_K`` (K, requis),
        ``eta_nozzle``, ``eta_mix``, ``eta_diffuser``, ``eta_pump``
        (1, requis, sans défaut), ``motive_superheat_K`` (K,
        optionnel, défaut 0), ``ejector_model`` (1, défaut 0 ; seul
        le modèle HEM est enregistré côté maison).

    Sorties (unités) :
        ``Result`` (SI) : COP thermique (1), ``Q_gen`` (W), puissance
        pompe (W), ``Q_cond`` (W), débits moteur/aspiré/condenseur
        (kg/s), 8 points d'état ; diagnostics : taux d'entraînement,
        vitesses de tuyère et de mélange, pression de décharge,
        sections éjecteur. Les diagnostics de recherche de racine de
        la maison (``w_solver_iterations``) n'ont pas d'équivalent
        réseau et sont absents. Hors ``ok``, tous les champs
        numériques sont ``None`` et ``diagnostics`` est vide
        (règle n°5).

    Équations :
        Celles du réseau TESPy : bilans masse/énergie des échangeurs,
        de l'éjecteur (résidu de pression du modèle HEM (E1)-(E12)),
        pompe et détendeur isenthalpiques, propriétés par TESPy
        (CoolProp en interne) ; fermeture ``P_out(w) = P_cond``
        portée par le nœud de sortie éjecteur (condenseur à ``pr=1``) ;
        résolution au débit de référence de 1 kg/s sur l'aspiration
        puis échelle linéaire vers ``Q_evap_W``. Les points internes
        2 et 4 sont ceux du point éjecteur réévalué à la solution
        convergée ; les sections sont dimensionnées après résolution,
        comme chez la maison.

    Hypothèses :
        Celles du cycle maison (sorties saturées aux échangeurs,
        aucune perte de pression hors éjecteur, pompe incompressible
        à rendement constant côté TESPy) ; conversion des états
        convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
        titres saturés restaurés sur les rôles saturés (générateur si
        moteur saturé, évaporateur, condenseur) ; le solveur maison
        demeure l'implémentation de référence de parité et n'intervient
        jamais dans ce chemin.

    Limites :
        Rendements constants sans carte ; l'échelle linéaire cesse
        d'être exacte dès qu'un composant dimensionné entre dans le
        réseau ; le backend de propriétés personnalisé du cycle
        maison n'est pas applicable (TESPy impose son fluide eau).
        Gardes post-résolution (spike) : aspiration ou moteur non
        vapeur, ou modèle désavouant la solution convergée, rejettent
        la solution en ``not_converged`` sans nombre ; aucun repli sur
        le solveur maison.

    Statuts :
        ``ok``, ``infeasible`` (paramètre ou condition infaisable,
        ``P_gen <= P_cond``, absence de racine prouvée par évaluations
        directes du modèle aux bornes, effet frigorifique ou chaleur
        générateur non positifs, dimensionnement en échec),
        ``out_of_domain`` (sous le point triple ou propriété hors
        domaine), ``not_converged`` (échec ou non-convergence du
        solveur TESPy sans preuve explicite d'infaisabilité, aspiration
        hors garde ; raison rapportée sans nombre) ; ``TypeError``
        pour un type de paramètre invalide (erreur de programme).

    Références :
        ``cycles_tespy/steam_jet_ref.py`` (réseau) ;
        ``cycles/steam_jet.py`` (référence maison de parité) ;
        ``docs/RECOMMANDATION_TESPY.md``.
    """

    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    ej_spec, ej_model_reason = resolve_ejector_model(params)
    if ej_model_reason is not None or ej_spec is None:
        return fail("infeasible", ej_model_reason or "invalid ejector_model")
    if (ej_param_reason := ej_spec.model.validate_params(params)) is not None:
        return fail("infeasible", ej_param_reason)
    for name in ("T_gen_K", "eta_pump"):
        if name not in params or params[name] is None:
            return fail("infeasible", f"missing required parameter: {name}")
    eta_pump = float(params["eta_pump"])
    if not math.isfinite(eta_pump) or not (0.0 < eta_pump <= 1.0):
        return fail(
            "infeasible", f"eta_pump must lie in (0, 1], got {eta_pump!r}"
        )
    superheat_raw = params.get("motive_superheat_K", 0.0)
    superheat = float(superheat_raw) if superheat_raw is not None else 0.0
    if not math.isfinite(superheat) or superheat < 0.0:
        return fail(
            "infeasible",
            f"motive_superheat_K must be finite and >= 0, got {superheat!r}",
        )
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    t_gen = float(params["T_gen_K"])
    if not math.isfinite(t_gen):
        return fail("infeasible", f"T_gen_K must be finite, got {t_gen!r}")
    if conditions.T_evap_K < 273.16 or t_gen < 273.16:
        bad = "T_evap_K" if conditions.T_evap_K < 273.16 else "T_gen_K"
        value = conditions.T_evap_K if bad == "T_evap_K" else t_gen
        return fail(
            "out_of_domain",
            f"{bad}={value!r} is below the water triple point (273.16 K)",
        )
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    try:
        p_gen = DEFAULT_BACKEND.saturation_pressure(t_gen)
        p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
        if p_gen <= p_cond:
            return fail(
                "infeasible",
                "generator pressure must exceed condensing pressure "
                f"(got P_gen={p_gen!r} <= P_cond={p_cond!r}); raise T_gen or lower T_cond",
            )
        motive = (
            DEFAULT_BACKEND.state("T", t_gen, "Q", 1.0)
            if superheat == 0.0
            else DEFAULT_BACKEND.state("P", p_gen, "T", t_gen + superheat)
        )
        evap_out = DEFAULT_BACKEND.state("T", conditions.T_evap_K, "Q", 1.0)
        # Point condenseur construit pour la garde de domaine, comme la maison.
        DEFAULT_BACKEND.state("T", conditions.T_cond_K, "Q", 0.0)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    spike_params: dict[str, float] = {
        "T_gen_K": t_gen,
        "eta_nozzle": float(params["eta_nozzle"]),
        "eta_mix": float(params["eta_mix"]),
        "eta_diffuser": float(params["eta_diffuser"]),
        "eta_pump": eta_pump,
        "motive_superheat_K": superheat,
    }
    res = run_steam_jet_tespy(conditions, spike_params)
    if res.status == "not_converged":
        # Jamais d'infaisabilité par défaut : seules les évaluations
        # directes du modèle aux bornes de recherche peuvent la prouver.
        proof = _infeasibility_proof_reason(
            ej_spec.model,
            motive.h_J_per_kg,
            p_gen,
            evap_out.h_J_per_kg,
            p_evap,
            p_cond,
            params,
        )
        if proof is not None:
            return fail("infeasible", proof)
        return fail("not_converged", res.reason or "TESPy solver did not converge")
    if res.status != "ok":
        return fail(res.status, res.reason or "TESPy steam_jet_single failed")

    assert res.cop is not None and res.ejector_point is not None
    assert res.thermal_input_power_W is not None and res.electric_power_W is not None
    assert res.condenser_duty_W is not None and res.m_motive_kg_per_s is not None
    assert res.m_suction_kg_per_s is not None and res.w_entrainment_ratio is not None
    ejector_point = res.ejector_point

    # Titres saturés restaurés sur les rôles saturés (la paire (P,H)
    # est ambiguë au bord du dôme, comme pour simple_stage) ; les
    # points internes 2 et 4 sont les états du modèle réévalué.
    labels = {
        1: "generator outlet / motive nozzle inlet",
        2: "motive nozzle exit",
        3: "evaporator outlet / ejector suction",
        4: "mixing section (constant-pressure mixing)",
        5: "ejector outlet / condenser inlet",
        6: "condenser outlet (splits to pump and valve)",
        7: "pump outlet / generator inlet",
        8: "expansion outlet / evaporator inlet",
    }
    x_restore = {
        "generator_outlet": 1.0 if superheat == 0.0 else None,
        "evap_outlet": 1.0,
        "cond_outlet": 0.0,
    }
    converted = {}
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
        restore = x_restore.get(sp.role)
        if restore is not None:
            state = type(state)(state.T_K, state.P_Pa, state.h_J_per_kg,
                                state.s_J_per_kgK, state.rho_kg_per_m3, restore)
        converted[sp.id] = to_state_point(sp.id, labels[sp.id], state, sp.role)

    assert ejector_point.nozzle_exit_state is not None
    assert ejector_point.mixed_state is not None
    assert ejector_point.outlet_state is not None
    converted[2] = to_state_point(
        2, labels[2], ejector_point.nozzle_exit_state, "nozzle_exit"
    )
    converted[4] = to_state_point(
        4, labels[4], ejector_point.mixed_state, "mixing_section"
    )
    points = tuple(converted[k] for k in range(1, 9))

    # Bilans de la maison, mêmes contrôles et mêmes messages, dans le
    # même ordre : effet frigorifique, dimensionnement des sections,
    # puis chaleur générateur.
    refrigerating_effect = converted[3].h_J_per_kg - converted[6].h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail(
            "infeasible",
            f"non-positive refrigerating effect = {refrigerating_effect!r} J/kg",
        )
    sections = ej_spec.model.size_sections(
        DEFAULT_BACKEND, ejector_point, res.m_motive_kg_per_s, params
    )
    if sections.status != "ok":
        return fail(
            sections.status, f"ejector sizing failed: {sections.reason}"
        )
    q_gen = res.thermal_input_power_W
    if q_gen <= 0.0:
        return fail(
            "infeasible", f"non-positive generator duty Q_gen = {q_gen!r} W"
        )

    diagnostics: dict[str, float] = {
        "w_entrainment_ratio": res.w_entrainment_ratio,
        "nozzle_exit_velocity_m_per_s": ejector_point.u_motive_m_per_s or 0.0,
        "mixing_velocity_m_per_s": ejector_point.u_mix_m_per_s or 0.0,
        "ejector_discharge_pressure_Pa": ejector_point.P_out_Pa,
        "throat_area_m2": sections.throat_area_m2 or 0.0,
        "nozzle_exit_area_m2": sections.nozzle_exit_area_m2 or 0.0,
        "mixing_area_m2": sections.mixing_area_m2 or 0.0,
        "nozzle_exit_to_throat_area_ratio": sections.nozzle_exit_to_throat_ratio or 0.0,
        "mixing_to_throat_area_ratio": sections.mixing_to_throat_ratio or 0.0,
    }
    if ejector_point.x_nozzle_exit is not None:
        diagnostics["nozzle_exit_quality"] = ejector_point.x_nozzle_exit

    warnings: tuple[str, ...] = (
        TESPY_STEAM_JET_WARNING,
        *(ejector_point.warnings or (HEM_WARNING,)),
        *model_inactive_warnings(params, has_ejector=True),
    )

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=res.cop,
        cop_basis="thermal",
        electric_power_W=res.electric_power_W,
        thermal_input_power_W=q_gen,
        mass_flow_kg_per_s=res.m_suction_kg_per_s,
        condenser_duty_W=res.condenser_duty_W,
        suction_volume_flow_m3_per_s=res.m_suction_kg_per_s / converted[3].rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=ejector_point.outlet_state.T_K,
        state_points=points,
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=(),
        stage_discharge_temperatures_K=(),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={
            "motive": res.m_motive_kg_per_s,
            "suction": res.m_suction_kg_per_s,
            "condenser": res.m_motive_kg_per_s + res.m_suction_kg_per_s,
        },
        diagnostics=diagnostics,
    )


__all__ = [
    "TESPY_STEAM_JET_WARNING",
    "TOPOLOGY_ID",
    "run_steam_jet_tespy_cycle",
]
