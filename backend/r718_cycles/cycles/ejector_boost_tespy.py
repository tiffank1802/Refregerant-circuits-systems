"""Cycle hybride compresseur + éjecteur servi par un réseau TESPy — enveloppe du registre.

Enveloppe ``run_ejector_boost_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy (``cycles_tespy/ejector_boost_ref.py`` :
générateur, évaporateur, éjecteur HEM à pression constante,
compresseur, condenseur, division du condensat entre pompe de retour
et détendeur) dans le registre ``TOPOLOGIES`` pour la topologie
``ejector_boost``, avec le même contrat ``Result`` que le cycle
maison (``cycles/ejector_boost.py``), conservé comme implémentation
de référence pour les comparaisons de parité.

Statuts : un échec de résolution TESPy ne vaut jamais
``infeasible`` par défaut. Le statut ``infeasible`` n'est retourné que
sur preuve physique explicite — gardes de paramètres et de conditions
identiques à la maison, ``P_mid`` hors de l'intervalle strict
(P_evap, P_cond), ``P_gen <= P_mid``, ou évaluations directes du
modèle d'éjecteur aux bornes de la recherche maison
(``w = 1e-3`` et ``w = 10``, les bornes par défaut du balayage
partagé de ``cycles/_roots``) : ``P_out`` déjà au plus ``P_mid`` à la
borne basse ou encore au-dessus à la borne haute prouve l'absence de
racine (``P_out`` décroît avec ``w``, fermeture E18) ; les deux
enthalpies de sortie aux bornes sous ``hg(P_mid)`` prouvent que toute
racine serait humide, et une solution convergée humide bornée par un
encadrement des deux bornes prouve que l'unique racine est humide —
ou sur les contrôles physiques de la maison relus sur la solution
convergée (effet frigorifique, puissances, chaleur générateur,
dimensionnement des sections). Tout autre échec du réseau vaut
``not_converged``, raison rapportée sans nombre. Aucune valeur du
solveur maison n'est utilisée pour produire le résultat : les seules
évaluations modèle admises sur le chemin d'échec sont les deux
évaluations directes aux bornes ci-dessus, qui ne résolvent rien et
ne comptent aucune racine — ``n_roots`` n'est donc jamais synthétisé
et reste absent des diagnostics.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.components.ejector import HEM_WARNING
from r718_cycles.components.ejector_models import resolve_ejector_model
from r718_cycles.cycles.common import (
    check_param_types, conditions_problem, failure_result, model_inactive_warnings,
    parameters_used_dict, to_state_point, triple_point_problem,
)
from r718_cycles.cycles.ejector_boost import HYBRID_COP_WARNING, WET_REASON
from r718_cycles.cycles.two_stage_intercooler import SATURATION_TOL_K
from r718_cycles.cycles_tespy.ejector_boost_ref import WET_COMPRESSION_REASON, run_ejector_boost_tespy
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "ejector_boost"
TESPY_EJECTOR_BOOST_WARNING = (
    "ejector_boost solved by a TESPy network (reference mass flow "
    "scaled linearly to Q_evap); house solver retained as reference implementation"
)

# Bornes de recherche documentées de la fermeture maison (E18) :
# valeurs par défaut du balayage partagé (cycles/_roots.py,
# find_log_roots), relues pour la preuve explicite d'infaisabilité
# sans jamais compter ni rapporter de racine.
_W_MIN = 1e-3
_W_MAX = 10.0


def _infeasibility_proof_reason(
    ej_model,
    h_motive_J_per_kg: float,
    p_gen_Pa: float,
    h_suction_J_per_kg: float,
    p_evap_Pa: float,
    p_mid_Pa: float,
    hg_mid_J_per_kg: float,
    params: Mapping[str, float],
    *,
    wet_converged: bool,
) -> str | None:
    """Preuve explicite d'infaisabilité aux bornes, ou ``None``.

    Évalue directement le modèle d'éjecteur aux deux bornes de la
    recherche maison et n'en déduit que des preuves fermées par la
    monotonie documentée de la fermeture (E18 : ``P_out`` décroît avec
    ``w`` ; l'enthalpie de sortie, moyenne pondérée des enthalpies
    d'entrée, reste entre ses valeurs aux bornes) :

    - absence de racine : ``P_out(1e-3) <= P_mid`` (décharge déjà
      insuffisante à l'entraînement minimal) ou ``P_out(10) > P_mid``
      (racine au-delà de la borne haute) ;
    - entrée compresseur humide sur toute racine possible : les deux
      enthalpies de sortie aux bornes sont sous le seuil maison
      ``hg(P_mid) - SATURATION_TOL_K`` ; ou solution réseau convergée
      humide (``wet_converged``) encadrée par les deux bornes, qui
      prouvent alors l'existence et l'unicité de la racine convergée.

    Toute autre situation (point du modèle non ``ok`` à une borne,
    domaine de propriétés dépassé) ne prouve rien et rend ``None``.
    L'absence de racine est jugée avant l'humidité, comme la maison
    (balayage d'abord, racines humides ensuite).
    """

    def _bound(w: float) -> tuple[float, float] | None:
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
        if (
            point.status != "ok"
            or point.P_out_Pa is None
            or point.outlet_state is None
        ):
            return None
        return point.P_out_Pa, point.outlet_state.h_J_per_kg

    lo = _bound(_W_MIN)
    if lo is not None and lo[0] <= p_mid_Pa:
        return (
            f"no entrainment-ratio root in ({_W_MIN}, {_W_MAX}] satisfying "
            f"P_out(w) = P_mid: P_out({_W_MIN})={lo[0]!r} Pa is already at or "
            f"below P_mid={p_mid_Pa!r} Pa"
        )
    hi = _bound(_W_MAX)
    if hi is not None and hi[0] > p_mid_Pa:
        return (
            f"no entrainment-ratio root in ({_W_MIN}, {_W_MAX}]: P_out({_W_MAX})"
            f"={hi[0]!r} Pa is still above P_mid={p_mid_Pa!r} Pa"
        )
    wet_threshold = hg_mid_J_per_kg - SATURATION_TOL_K
    if lo is not None and hi is not None and lo[1] < wet_threshold and hi[1] < wet_threshold:
        return WET_REASON
    if (
        wet_converged
        and lo is not None
        and hi is not None
        and lo[0] > p_mid_Pa
        and hi[0] <= p_mid_Pa
    ):
        return WET_REASON
    return None


def run_ejector_boost_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute ``ejector_boost`` avec le réseau TESPy.

    Rôle :
        Point d'entrée canonique du registre ``TOPOLOGIES`` et de
        l'API HTTP pour ``ejector_boost`` : valide les paramètres
        avec la même politique que le cycle maison (rendements
        compresseur, éjecteur et pompe requis, pression intermédiaire
        requise, surchauffe motrice optionnelle), résout le réseau
        TESPy (``cycles_tespy/ejector_boost_ref.py``), puis convertit
        son résultat en ``Result`` uniforme (points d'état 1..9
        contigus, mêmes rôles et libellés que le contrat historique).
        En cas d'échec du réseau, seule une preuve explicite par
        évaluations directes du modèle d'éjecteur aux bornes de
        recherche autorise le statut ``infeasible`` ; sinon le statut
        ``not_converged`` est retourné tel quel.

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : ``eta_is``, ``eta_nozzle``,
        ``eta_mix``, ``eta_diffuser``, ``eta_pump`` (1, requis, sans
        défaut), ``T_gen_K`` (K, requis), ``P_mid_Pa`` (Pa, requis),
        ``motive_superheat_K`` (K, optionnel, défaut 0),
        ``compressor_model`` / ``ejector_model`` (1, défaut 0 ; seul le
        modèle HEM est enregistré côté maison pour l'éjecteur).

    Sorties (unités) :
        ``Result`` (SI) : COP électrique (1, ``cop_basis="hybrid"``),
        ``Q_gen`` (W), puissances compresseur et pompe (W),
        ``Q_cond`` (W), débits moteur/aspiré/compresseur/condenseur
        (kg/s), 9 points d'état ; diagnostics : taux d'entraînement,
        vitesses de tuyère et de mélange, pression de décharge,
        sections éjecteur, surchauffe d'entrée compresseur,
        puissances séparées. Les comptages de recherche de racine de
        la maison (``w_solver_iterations``, ``n_roots``) n'ont pas
        d'équivalent réseau et sont absents, sans valeur de
        remplacement synthétisée. Hors ``ok``, tous les champs
        numériques sont ``None`` et ``diagnostics`` est vide
        (règle n°5).

    Équations :
        Celles du réseau TESPy : bilans masse/énergie des échangeurs,
        de l'éjecteur (résidu de pression du modèle HEM (E1)-(E12)),
        compresseur à rendement isentropique constant, pompe et
        détendeur isenthalpiques, propriétés par TESPy (CoolProp en
        interne) ; fermeture ``P_out(w) = P_mid`` portée par la
        spécification de pression de la connexion de sortie de
        l'éjecteur ; pression de refoulement propagée au compresseur
        par le condenseur à ``pr=1`` ; résolution au débit de
        référence de 1 kg/s sur l'aspiration puis échelle linéaire
        vers ``Q_evap_W``. Les points internes 3 et 4 sont ceux du
        point éjecteur réévalué à la solution convergée ; les sections
        sont dimensionnées après résolution, comme chez la maison.

    Hypothèses :
        Celles du cycle maison (sorties saturées aux échangeurs,
        aucune perte de pression hors éjecteur et compresseur, pompe
        incompressible à rendement constant côté TESPy) ; conversion
        des états convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)``
        avec titres saturés restaurés sur les rôles saturés
        (générateur si moteur saturé, évaporateur, condenseur) ; le
        solveur maison demeure l'implémentation de référence de
        parité et n'intervient jamais dans ce chemin.

    Limites :
        Rendements constants sans carte ; l'échelle linéaire cesse
        d'être exacte dès qu'un composant dimensionné entre dans le
        réseau ; le backend de propriétés personnalisé du cycle
        maison n'est pas applicable (TESPy impose son fluide eau).
        Le réseau ne dénombre pas les racines de la fermeture et ne
        sélectionne pas par COP électrique maximal comme le
        balayage maison : il converge vers une racine de la même
        fermeture (E18) ; sur le domaine de parité mesuré par les
        tests, la recherche maison ne trouve qu'une racine, sèche.
        Gardes post-résolution (spike) : aspiration ou moteur non
        vapeur, entrée compresseur humide, ou modèle désavouant la
        solution convergée, rejettent la solution sans nombre ;
        aucun repli sur le solveur maison.

    Statuts :
        ``ok``, ``infeasible`` (paramètre ou condition infaisable,
        ``P_mid`` hors intervalle, ``P_gen <= P_mid``, absence de
        racine ou racine humide prouvées par évaluations directes du
        modèle aux bornes, effet frigorifique / puissance électrique
        / chaleur générateur non positifs, dimensionnement en
        échec), ``out_of_domain`` (sous le point triple ou propriété
        hors domaine), ``not_converged`` (échec ou non-convergence du
        solveur TESPy sans preuve explicite d'infaisabilité,
        aspiration hors garde ; raison rapportée sans nombre) ;
        ``TypeError`` pour un type de paramètre invalide (erreur de
        programme).

    Références :
        ``cycles_tespy/ejector_boost_ref.py`` (réseau) ;
        ``cycles/ejector_boost.py`` (référence maison de parité) ;
        ``docs/RECOMMANDATION_TESPY.md``.
    """

    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    comp_spec, comp_model_reason = resolve_compressor_model(params)
    if comp_model_reason is not None or comp_spec is None:
        return fail("infeasible", comp_model_reason or "invalid compressor_model")
    ej_spec, ej_model_reason = resolve_ejector_model(params)
    if ej_model_reason is not None or ej_spec is None:
        return fail("infeasible", ej_model_reason or "invalid ejector_model")
    if (reason := comp_spec.model.validate_params(params) or ej_spec.model.validate_params(params)) is not None:
        return fail("infeasible", reason)
    for name in ("eta_pump", "T_gen_K", "P_mid_Pa"):
        if name not in params or params[name] is None:
            return fail("infeasible", f"missing required parameter: {name}")
    eta_pump = float(params["eta_pump"])
    if not math.isfinite(eta_pump) or not (0.0 < eta_pump <= 1.0):
        return fail("infeasible", f"eta_pump must lie in (0, 1], got {eta_pump!r}")
    superheat_raw = params.get("motive_superheat_K", 0.0)
    superheat = float(superheat_raw) if superheat_raw is not None else 0.0
    if not math.isfinite(superheat) or superheat < 0.0:
        return fail("infeasible", f"motive_superheat_K must be finite and >= 0, got {superheat!r}")
    t_gen = float(params["T_gen_K"])
    p_mid = float(params["P_mid_Pa"])
    if not math.isfinite(t_gen) or not math.isfinite(p_mid):
        return fail("infeasible", f"T_gen_K and P_mid_Pa must be finite (got {t_gen!r}, {p_mid!r})")
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    if conditions.T_evap_K < 273.16 or t_gen < 273.16:
        bad, value = ("T_evap_K", conditions.T_evap_K) if conditions.T_evap_K < 273.16 else ("T_gen_K", t_gen)
        return fail("out_of_domain", f"{bad}={value!r} is below the water triple point (273.16 K)")
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    try:
        p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
        p_gen = DEFAULT_BACKEND.saturation_pressure(t_gen)
        if not (p_evap < p_mid < p_cond):
            return fail("infeasible", "P_mid_Pa must lie strictly between P_evap and P_cond "
                                     f"(got P_mid_Pa={p_mid!r}, P_evap={p_evap!r}, P_cond={p_cond!r})")
        if p_gen <= p_mid:
            return fail("infeasible", "generator pressure must exceed P_mid "
                                     f"(got P_gen={p_gen!r} <= P_mid_Pa={p_mid!r}); raise T_gen or lower P_mid")
        motive = (DEFAULT_BACKEND.state("T", t_gen, "Q", 1.0) if superheat == 0.0
                  else DEFAULT_BACKEND.state("P", p_gen, "T", t_gen + superheat))
        evap_out = DEFAULT_BACKEND.state("T", conditions.T_evap_K, "Q", 1.0)
        # Point condenseur construit pour la garde de domaine, comme la maison.
        DEFAULT_BACKEND.state("T", conditions.T_cond_K, "Q", 0.0)
        hg_mid = DEFAULT_BACKEND.state("P", p_mid, "Q", 1.0).h_J_per_kg
        t_sat_mid = DEFAULT_BACKEND.saturation_temperature(p_mid)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    spike_params: dict[str, float] = {
        "eta_is": float(params["eta_is"]),
        "eta_nozzle": float(params["eta_nozzle"]),
        "eta_mix": float(params["eta_mix"]),
        "eta_diffuser": float(params["eta_diffuser"]),
        "eta_pump": eta_pump,
        "T_gen_K": t_gen,
        "P_mid_Pa": p_mid,
        "motive_superheat_K": superheat,
    }
    res = run_ejector_boost_tespy(conditions, spike_params)
    if res.status == "not_converged":
        # Jamais d'infaisabilité par défaut : seules les évaluations
        # directes du modèle aux bornes de recherche peuvent la prouver
        # (absence de racine, ou racine nécessairement humide).
        proof = _infeasibility_proof_reason(
            ej_spec.model,
            motive.h_J_per_kg,
            p_gen,
            evap_out.h_J_per_kg,
            p_evap,
            p_mid,
            hg_mid,
            params,
            wet_converged=WET_COMPRESSION_REASON in (res.reason or ""),
        )
        if proof is not None:
            return fail("infeasible", proof)
        return fail("not_converged", res.reason or "TESPy solver did not converge")
    if res.status != "ok":
        return fail(res.status, res.reason or "TESPy ejector_boost failed")

    assert res.cop is not None and res.ejector_point is not None
    assert res.thermal_input_power_W is not None and res.electric_power_W is not None
    assert res.compressor_power_W is not None and res.pump_power_W is not None
    assert res.condenser_duty_W is not None and res.m_motive_kg_per_s is not None
    assert res.m_suction_kg_per_s is not None and res.m_compressor_kg_per_s is not None
    assert res.w_entrainment_ratio is not None
    ejector_point = res.ejector_point

    # Titres saturés restaurés sur les rôles saturés (la paire (P,H)
    # est ambiguë au bord du dôme, comme pour simple_stage) ; les
    # points internes 3 et 4 sont les états du modèle réévalué.
    labels = {
        1: "evaporator outlet / ejector suction", 2: "generator outlet / motive nozzle inlet",
        3: "motive nozzle exit", 4: "mixing section (constant-pressure mixing)",
        5: "ejector outlet / compressor inlet", 6: "compressor discharge / condenser inlet",
        7: "condenser outlet (splits to pump and valve)", 8: "pump outlet / generator inlet",
        9: "expansion outlet / evaporator inlet",
    }
    x_restore = {
        "gen_outlet": 1.0 if superheat == 0.0 else None,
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
    converted[3] = to_state_point(
        3, labels[3], ejector_point.nozzle_exit_state, "nozzle_exit"
    )
    converted[4] = to_state_point(
        4, labels[4], ejector_point.mixed_state, "mixing_section"
    )
    points = tuple(converted[k] for k in range(1, 10))

    # Bilans de la maison, mêmes contrôles et mêmes messages, dans le
    # même ordre : effet frigorifique, puissance électrique, chaleur
    # générateur, puis dimensionnement des sections.
    refrigerating_effect = converted[1].h_J_per_kg - converted[7].h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail(
            "infeasible",
            f"non-positive refrigerating effect = {refrigerating_effect!r} J/kg",
        )
    electric_power = res.electric_power_W
    if electric_power <= 0.0:
        return fail(
            "infeasible", f"non-positive electric power = {electric_power!r} W"
        )
    q_gen = res.thermal_input_power_W
    if q_gen <= 0.0:
        return fail(
            "infeasible", f"non-positive generator duty Q_gen = {q_gen!r} W"
        )
    sections = ej_spec.model.size_sections(
        DEFAULT_BACKEND, ejector_point, res.m_motive_kg_per_s, params
    )
    if sections.status != "ok":
        return fail(
            sections.status, f"ejector sizing failed: {sections.reason}"
        )

    compressor_suction_volume = res.m_compressor_kg_per_s / converted[5].rho_kg_per_m3
    diagnostics: dict[str, float] = {
        "w_entrainment_ratio": res.w_entrainment_ratio,
        "nozzle_exit_velocity_m_per_s": ejector_point.u_motive_m_per_s or 0.0,
        "mixing_velocity_m_per_s": ejector_point.u_mix_m_per_s or 0.0,
        "ejector_discharge_pressure_Pa": p_mid,
        "throat_area_m2": sections.throat_area_m2 or 0.0,
        "nozzle_exit_area_m2": sections.nozzle_exit_area_m2 or 0.0,
        "mixing_area_m2": sections.mixing_area_m2 or 0.0,
        "nozzle_exit_to_throat_area_ratio": sections.nozzle_exit_to_throat_ratio or 0.0,
        "mixing_to_throat_area_ratio": sections.mixing_to_throat_ratio or 0.0,
        "discharge_to_evap_pressure_ratio": p_mid / p_evap,
        "pressure_lift_Pa": p_mid - p_evap,
        "ejector_suction_volume_flow_m3_per_s": res.m_suction_kg_per_s
        / converted[1].rho_kg_per_m3,
        "cop_thermal": conditions.Q_evap_W / q_gen,
        "heat_per_kW_cold": q_gen / conditions.Q_evap_W,
        "compressor_inlet_temperature_K": converted[5].T_K,
        "compressor_inlet_superheat_K": converted[5].T_K - t_sat_mid,
        "compressor_power_W": res.compressor_power_W,
        "pump_power_W": res.pump_power_W,
        "compressor_specific_work_J_per_kg": converted[6].h_J_per_kg
        - converted[5].h_J_per_kg,
    }
    if ejector_point.x_nozzle_exit is not None:
        diagnostics["nozzle_exit_quality"] = ejector_point.x_nozzle_exit

    warnings: tuple[str, ...] = (
        TESPY_EJECTOR_BOOST_WARNING,
        *(ejector_point.warnings or (HEM_WARNING,)),
        HYBRID_COP_WARNING,
        *model_inactive_warnings(params, has_compressor=True, has_ejector=True),
    )

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=res.cop,
        cop_basis="hybrid",
        electric_power_W=electric_power,
        thermal_input_power_W=q_gen,
        mass_flow_kg_per_s=res.m_suction_kg_per_s,
        condenser_duty_W=res.condenser_duty_W,
        suction_volume_flow_m3_per_s=compressor_suction_volume,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=converted[6].T_K,
        state_points=points,
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=(p_cond / p_mid,),
        stage_discharge_temperatures_K=(converted[6].T_K,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"motive": res.m_motive_kg_per_s, "suction": res.m_suction_kg_per_s,
                             "compressor": res.m_compressor_kg_per_s, "condenser": res.m_compressor_kg_per_s},
        stage_suction_volume_flows_m3_per_s=(compressor_suction_volume,),
        stage_intercooler_duties_W=(),
        diagnostics=diagnostics,
    )


__all__ = [
    "TESPY_EJECTOR_BOOST_WARNING",
    "TOPOLOGY_ID",
    "run_ejector_boost_tespy_cycle",
]
