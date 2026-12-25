"""Cycle hybride compresseur + éjecteur en surpression en réseau TESPy.

La vapeur motrice du générateur entraîne la vapeur de l'évaporateur
dans l'éjecteur HEM à pression constante, qui refoule à la pression
intermédiaire ``P_mid`` ; un compresseur porte alors le mélange
mélangé de ``P_mid`` à ``P_cond`` et le condensat se divise entre la
pompe vers le générateur et le détendeur vers l'évaporateur, le tout
fermé par un CycleCloser TESPy. Toute la résolution (bilans par
composant, équation du modèle d'éjecteur, solveur non linéaire) est
assurée par TESPy ; ce module ne fait que construire le réseau,
imposer les spécifications aux conditions d'entrée et traduire le
verdict du solveur en statuts explicites — aucun nombre n'est calculé
par un solveur de cycle maison ici.

Boucle : générateur -> éjecteur (in1) ; évaporateur -> éjecteur (in2)
-> compresseur -> condenseur -> division : pompe -> générateur, et
détendeur -> CycleCloser -> évaporateur.

Points d'état du réseau (sous-ensemble du contrat 1..9 de la maison,
mêmes rôles et identifiants) : 1 evap_outlet (vapeur aspirée),
2 gen_outlet (vapeur motrice), 5 ejector_outlet (sortie éjecteur, à
``P_mid``), 6 comp_discharge (refoulement compresseur), 7 cond_outlet
(condensat, point de division), 8 pump_outlet, 9 evap_inlet (sortie du
détendeur). Les points internes à l'éjecteur 3 (nozzle_exit) et 4
(mixing_section) ne sont pas des connexions du réseau : ils sont lus
sur le point éjecteur réévalué à la solution convergée
(``model_at_solution`` du composant), comme dans les enveloppes
``ejector_expansion`` et ``steam_jet_single``.

Paramètres requis : ``eta_is``, ``eta_nozzle``, ``eta_mix``,
``eta_diffuser``, ``eta_pump``, ``T_gen_K`` (K), ``P_mid_Pa`` (Pa)
(sans défaut) ; optionnel : ``motive_superheat_K`` (K, défaut 0 =
vapeur motrice saturée).

Résolution : le réseau est résolu à un débit de référence de 1 kg/s
sur l'aspiration (imposé en sortie d'évaporateur), puis les débits et
les puissances sont mis à l'échelle linéaire vers la capacité
demandée ``Q_evap_W`` (réseau sans géométrie dimensionnée, équations
intensives) ; le taux d'entraînement ``w`` sort des bilans résolus,
sans imposition. La fermeture réseau est exactement la fermeture
maison (E18) relue par le solveur : la pression de sortie de
l'éjecteur doit égaler ``P_mid``, portée par la spécification de
pression imposée sur la connexion de sortie de l'éjecteur (entrée du
compresseur) ; la pression de refoulement du compresseur est celle du
condenseur (sortie saturée à ``T_cond``, ``pr = 1``).
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping
from dataclasses import dataclass

from tespy.components import Compressor, CycleCloser, Pump, SimpleHeatExchanger, Splitter, Valve
from tespy.connections import Connection
from tespy.networks import Network

from r718_cycles.components.ejector import EjectorPoint
from r718_cycles.components.ejector_tespy.base import EjectorModelDomainError
from r718_cycles.components.ejector_tespy.hem_constant_pressure import (
    HemConstantPressureEjector,
)
from r718_cycles.cycles_tespy.fd_steps import set_mass_flow_fd_step
from r718_cycles.cycles_tespy.intercooler_common import (
    VAPOUR_X_TOLERANCE,
    liquid_compressor_inlet,
)
from r718_cycles.cycles_tespy.simple_stage_ref import TespyStatePoint
from r718_cycles.props import PropertyDomainError, backend_for_fluid
from r718_cycles.types import Conditions, Status

TOPOLOGY_ID = "ejector_boost_tespy_ref"

# Température du point triple de l'eau [K] ; en dessous, pas de liquide.
TRIPLE_POINT_K = 273.16

# Débit de référence imposé sur l'aspiration avant mise à l'échelle [kg/s].
DEBIT_REFERENCE_KG_PER_S = 1.0

# Marqueur de raison de la garde d'entrée compresseur humide : la
# phrase est celle de la raison maison (``WET_REASON`` de
# ``cycles/ejector_boost.py``) ; l'enveloppe la reconnaît pour tenter
# la preuve explicite d'infaisabilité correspondante.
WET_COMPRESSION_REASON = "wet compression not modeled"

_REQUIRED = ("eta_is", "eta_nozzle", "eta_mix", "eta_diffuser",
             "eta_pump", "T_gen_K", "P_mid_Pa")


@dataclass(frozen=True)
class TespyEjectorBoostResult:
    """Résultat du réseau TESPy hybride : nombres seulement si ok.

    ``state_points`` ne contient que les points du réseau (1, 2, 5, 6,
    7, 8, 9) ; ``ejector_point`` est le point éjecteur réévalué à la
    solution (états internes 3 et 4, vitesses, pression de décharge du
    modèle) — il est ``None`` hors ``ok``. Le COP porté ici est le COP
    électrique seul (la chaleur du générateur est rapportée à part,
    comme chez la maison).
    """

    status: Status
    reason: str | None
    cop: float | None
    thermal_input_power_W: float | None
    electric_power_W: float | None
    compressor_power_W: float | None
    pump_power_W: float | None
    condenser_duty_W: float | None
    m_motive_kg_per_s: float | None
    m_suction_kg_per_s: float | None
    m_compressor_kg_per_s: float | None
    w_entrainment_ratio: float | None
    state_points: tuple[TespyStatePoint, ...]
    ejector_point: EjectorPoint | None


def _failure(status: Status, reason: str) -> TespyEjectorBoostResult:
    """Résultat en échec : statut et raison, aucun nombre (règle n°5)."""
    return TespyEjectorBoostResult(
        status=status,
        reason=reason,
        cop=None,
        thermal_input_power_W=None,
        electric_power_W=None,
        compressor_power_W=None,
        pump_power_W=None,
        condenser_duty_W=None,
        m_motive_kg_per_s=None,
        m_suction_kg_per_s=None,
        m_compressor_kg_per_s=None,
        w_entrainment_ratio=None,
        state_points=(),
        ejector_point=None,
    )


def run_ejector_boost_tespy(
    conditions: Conditions,
    params: Mapping[str, float],
    fluid: str = "water",
) -> TespyEjectorBoostResult:
    """Résout le cycle hybride compresseur + éjecteur avec un réseau TESPy.

    Rôle :
        Construire le réseau TESPy (générateur, évaporateur, éjecteur
        HEM à pression constante, compresseur à rendement isentropique
        constant, condenseur, division du condensat entre pompe de
        retour et détendeur, fermé par un CycleCloser), imposer les
        spécifications (vapeur motrice saturée à ``T_gen`` ou
        surchauffée de ``motive_superheat_K``, vapeur aspirée saturée à
        ``T_evap``, pression intermédiaire ``P_mid`` en sortie
        d'éjecteur, liquide saturé en sortie de condenseur, débit de
        référence 1 kg/s sur l'aspiration, rendements), résoudre par le
        solveur TESPy sans aucun calcul de cycle maison, garde
        post-résolution (aspirations vapeur, entrée compresseur sèche),
        réévaluation du modèle d'éjecteur à la solution, puis mise à
        l'échelle linéaire des débits et puissances vers la capacité
        demandée.

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        params : ``eta_is``, ``eta_nozzle``, ``eta_mix``,
        ``eta_diffuser``, ``eta_pump`` (1, requis, dans (0, 1], sans
        défaut), ``T_gen_K`` (K, requis), ``P_mid_Pa`` (Pa, requis,
        fini et strictement entre les pressions de saturation
        d'évaporateur et de condenseur), ``motive_superheat_K`` (K,
        optionnel, défaut 0, fini et >= 0).

    Sorties (unités) :
        TespyEjectorBoostResult (SI) : COP électrique (1),
        ``Q_gen`` (W, chaleur motrice), puissances compresseur et
        pompe séparées (W), chaleur rejetée au condenseur (W,
        positive), débits moteur, aspiré et compresseur (kg/s), taux
        d'entraînement (1) issu des bilans du réseau, points d'état du
        réseau 1, 2, 5, 6, 7, 8, 9 et point éjecteur réévalué à la
        solution. Débits et puissances sont les valeurs de référence
        multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP
        électrique et ``w`` sont intensifs.

    Équations :
        Celles des composants TESPy : bilans masse/énergie des
        échangeurs, de l'éjecteur (masse totale, énergie adiabatique,
        résidu de pression du modèle HEM (E1)-(E12) par le composant
        ``HemConstantPressureEjector``), du compresseur à ``eta_s``
        constant entre ``P_mid`` et la pression condenseur propagée par
        le nœud de sortie, de la pompe et du détendeur isenthalpique ;
        échangeurs à ``pr = 1`` ; propriétés du fluide par TESPy
        (CoolProp en interne). COP électrique =
        ``Q_evap / (W_comp + W_pump)`` (grandeurs TESPy).

    Hypothèses :
        Vapeur motrice saturée à ``T_gen`` (ou surchauffée à pression
        de saturation du générateur), vapeur aspirée saturée à
        ``T_evap``, condensat saturé liquide à ``T_cond``, aucune
        perte de pression hors éjecteur et compresseur (``pr = 1`` sur
        les échangeurs, dont la pression de sortie moteur est celle du
        générateur) ; réseau TESPy en unités SI ; résolutions au débit
        de référence sur l'aspiration puis échelle linéaire (le réseau
        partage le pas de différences finies commun du paquet, imposé
        sur toutes les connexions avant la première résolution) ; la
        phase du port moteur de l'éjecteur suit l'état moteur réel
        imposé (composant de base), ce qui couvre les deux branches
        saturée et surchauffée.

    Limites :
        Construction interne du solveur TESPy : le résultat est
        converti en ``Result`` uniforme par l'enveloppe
        ``cycles/ejector_boost_tespy.py`` enregistrée dans TOPOLOGIES.
        Rendements constants sans carte ; validité de l'échelle
        linéaire limitée à l'absence de composant dimensionné dans le
        réseau (les sections éjecteur sont dimensionnées après
        résolution, côté enveloppe). Ce module ne décide jamais seul
        de l'infaisabilité physique : un échec de résolution y vaut
        ``not_converged`` ; la preuve explicite d'infaisabilité
        (absence de racine aux bornes de recherche, entrée compresseur
        humide sur toute racine possible) relève de l'enveloppe, qui
        seule connaît la politique de statuts du contrat.

    Statuts :
        ``infeasible`` si un paramètre requis manque, si un rendement
        est hors (0, 1], si la surchauffe motrice est négative, si
        ``P_mid`` est hors de l'intervalle strict (P_evap, P_cond), si
        ``P_gen <= P_mid``, si Q_evap <= 0 ou si T_cond <= T_evap ;
        ``out_of_domain`` si T_evap ou T_gen est sous le point triple
        ou si une pression de saturation est hors domaine backend ;
        ``not_converged`` si le solveur TESPy échoue ou ne converge
        pas, si une aspiration ou le port moteur n'est pas de la vapeur
        après résolution, si l'entrée compresseur (point 5) est
        humide — raison portant la phrase ``wet compression not
        modeled``, que l'enveloppe traduit en ``infeasible`` seulement
        sur preuve aux bornes —, si le modèle réévaluant la solution
        répond autre chose que ``ok``, ou si les grandeurs extraites
        sont non finies. Les types faux des paramètres lèvent
        TypeError.

    Références :
        ``cycles/ejector_boost.py`` (même physique, référence de
        parité, fermeture (E18)) ; ``cycles_tespy/steam_jet_ref.py``
        (construction voisine sans compresseur) ;
        ``cycles_tespy/simple_stage_ref.py`` (compresseur) ;
        ``docs/RECOMMANDATION_TESPY.md``.
    """
    for key, value in params.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(
                f"parameter {key!r} must be a real number, got {type(value).__name__}"
            )
    for name in _REQUIRED:
        if name not in params or params[name] is None:
            return _failure("infeasible", f"missing required parameter: {name}")
    eta_values: dict[str, float] = {}
    for name in ("eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "eta_pump"):
        eta = float(params[name])
        if not math.isfinite(eta) or not (0.0 < eta <= 1.0):
            return _failure("infeasible", f"{name} must lie in (0, 1], got {eta!r}")
        eta_values[name] = eta
    t_gen = float(params["T_gen_K"])
    p_mid = float(params["P_mid_Pa"])
    if not math.isfinite(t_gen) or not math.isfinite(p_mid):
        return _failure(
            "infeasible",
            f"T_gen_K and P_mid_Pa must be finite (got {t_gen!r}, {p_mid!r})",
        )
    if p_mid <= 0.0:
        return _failure(
            "infeasible", f"P_mid_Pa must be positive, got {p_mid!r}"
        )
    superheat_raw = params.get("motive_superheat_K", 0.0)
    superheat = float(superheat_raw) if superheat_raw is not None else 0.0
    if not math.isfinite(superheat) or superheat < 0.0:
        return _failure(
            "infeasible",
            f"motive_superheat_K must be finite and >= 0, got {superheat!r}",
        )
    if conditions.Q_evap_W <= 0.0:
        return _failure(
            "infeasible", f"Q_evap_W must be positive, got {conditions.Q_evap_W!r}"
        )
    if conditions.T_cond_K <= conditions.T_evap_K:
        return _failure(
            "infeasible",
            "T_cond_K must exceed T_evap_K "
            f"(got T_cond_K={conditions.T_cond_K!r}, T_evap_K={conditions.T_evap_K!r})",
        )
    try:
        backend = backend_for_fluid(fluid)
    except PropertyDomainError as exc:
        return _failure("out_of_domain", f"unknown fluid {fluid!r}: {exc}")
    triple_k = backend.triple_point_temperature()
    if conditions.T_evap_K < triple_k or t_gen < triple_k:
        bad, value = ("T_evap_K", conditions.T_evap_K) if conditions.T_evap_K < triple_k else ("T_gen_K", t_gen)
        reason = f"{bad}={value!r} is below the {backend.fluid} triple point ({triple_k} K)"
        return _failure("out_of_domain", reason)
    try:
        p_evap = backend.saturation_pressure(conditions.T_evap_K)
        p_cond = backend.saturation_pressure(conditions.T_cond_K)
        p_gen = backend.saturation_pressure(t_gen)
    except PropertyDomainError as exc:
        return _failure("out_of_domain", str(exc))
    if not (p_evap < p_mid < p_cond):
        return _failure(
            "infeasible",
            "P_mid_Pa must lie strictly between P_evap and P_cond "
            f"(got P_mid_Pa={p_mid!r}, P_evap={p_evap!r}, P_cond={p_cond!r})",
        )
    if p_gen <= p_mid:
        return _failure(
            "infeasible",
            "generator pressure must exceed P_mid "
            f"(got P_gen={p_gen!r} <= P_mid_Pa={p_mid!r}); raise T_gen or lower P_mid",
        )

    network = Network()
    network.units.set_defaults(
        temperature="K",
        pressure="Pa",
        enthalpy="J/kg",
        power="W",
        heat="W",
        mass_flow="kg/s",
    )
    network.iterinfo = False  # pas de journal du solveur dans les logs appelants
    closer = CycleCloser("cycle closer")
    generator = SimpleHeatExchanger("generator")
    evaporator = SimpleHeatExchanger("evaporator")
    condenser = SimpleHeatExchanger("condenser")
    ejector = HemConstantPressureEjector("ejector")
    compressor = Compressor("compressor")
    splitter = Splitter("condensate splitter", num_out=2)
    return_pump = Pump("return pump")
    valve = Valve("evaporator expansion valve")

    ev_inlet = Connection(closer, "out1", evaporator, "in1", label="9b")
    suction = Connection(evaporator, "out1", ejector, "in2", label="1")
    motive = Connection(generator, "out1", ejector, "in1", label="2")
    ej_outlet = Connection(ejector, "out1", compressor, "in1", label="5")
    comp_outlet = Connection(compressor, "out1", condenser, "in1", label="6")
    cond_outlet = Connection(condenser, "out1", splitter, "in1", label="7")
    pump_inlet = Connection(splitter, "out1", return_pump, "in1", label="7b")
    pump_outlet = Connection(return_pump, "out1", generator, "in1", label="8")
    valve_inlet = Connection(splitter, "out2", valve, "in1", label="7c")
    evap_inlet = Connection(valve, "out1", closer, "in1", label="9")
    network.add_conns(ev_inlet, suction, motive, ej_outlet, comp_outlet, cond_outlet,
                      pump_inlet, pump_outlet, valve_inlet, evap_inlet)
    # Pas de différences finies commun à toutes les constructions du dépôt,
    # imposé sur toutes les connexions avant la première résolution.
    set_mass_flow_fd_step(network)

    if superheat == 0.0:
        motive.set_attr(T=t_gen, x=1.0, fluid={backend.fluid: 1.0})
    else:
        motive.set_attr(p=p_gen, T=t_gen + superheat, fluid={backend.fluid: 1.0})
    suction.set_attr(T=conditions.T_evap_K, x=1.0)
    # Fermeture (E18) : la pression de sortie de l'éjecteur est imposée
    # à P_mid sur la connexion d'entrée du compresseur ; le résidu de
    # pression du modèle HEM doit s'y égaler, ce qui détermine w.
    ej_outlet.set_attr(p=p_mid)
    cond_outlet.set_attr(T=conditions.T_cond_K, x=0.0)
    # Résolution au débit de référence sur l'aspiration : le débit
    # moteur (donc w) sort des bilans du réseau, sans imposition.
    suction.set_attr(m=DEBIT_REFERENCE_KG_PER_S)
    ejector.set_attr(
        eta_nozzle=eta_values["eta_nozzle"],
        eta_mix=eta_values["eta_mix"],
        eta_diffuser=eta_values["eta_diffuser"],
    )
    compressor.set_attr(eta_s=eta_values["eta_is"])
    return_pump.set_attr(eta_s=eta_values["eta_pump"])
    # pr=1 : aucune perte de pression (même hypothèse que le cycle maison).
    generator.set_attr(pr=1.0)
    evaporator.set_attr(pr=1.0)
    condenser.set_attr(pr=1.0)

    try:
        network.solve(mode="design")
    except Exception as exc:  # tout échec TESPy devient un statut, jamais un nombre
        return _failure("not_converged", f"TESPy solve failed: {exc}")
    if not network.converged:
        return _failure("not_converged", "TESPy solver did not converge")

    def _point(point_id: int, role: str, conn: Connection) -> TespyStatePoint:
        x_raw = conn.x.val
        x_val = (
            float(x_raw)
            if (x_raw is not None and math.isfinite(float(x_raw)))
            else None
        )
        return TespyStatePoint(
            id=point_id,
            role=role,
            T_K=float(conn.T.val),
            P_Pa=float(conn.p.val),
            h_J_per_kg=float(conn.h.val),
            s_J_per_kgK=float(conn.s.val),
            x=x_val,
        )

    # Points du réseau dans l'ordre du contrat (1, 2, 5, 6, 7, 8, 9).
    points = (
        _point(1, "evap_outlet", suction),
        _point(2, "gen_outlet", motive),
        _point(5, "ejector_outlet", ej_outlet),
        _point(6, "comp_discharge", comp_outlet),
        _point(7, "cond_outlet", cond_outlet),
        _point(8, "pump_outlet", pump_outlet),
        _point(9, "evap_inlet", evap_inlet),
    )

    # Gardes post-résolution (helper commun) : l'aspiration et le port
    # moteur doivent être de la vapeur, et l'entrée compresseur (point
    # 5, sortie d'éjecteur) doit être sèche — toute violation rejette
    # la solution entière, sans nombre. Même garde sur le port moteur :
    # un titre moteur hors vapeur contredirait la spécification
    # imposée au générateur. L'entrée humide est signalée par la
    # phrase de la raison maison ; l'enveloppe décide du statut.
    bad_suction = liquid_compressor_inlet(points, frozenset({"evap_outlet"}))
    if bad_suction is not None:
        return _failure(
            "not_converged",
            f"TESPy solution rejected: ejector suction at point {bad_suction.id} "
            f"is not vapour (x={bad_suction.x!r}); liquid suction after solve",
        )
    motive_point = points[1]
    if motive_point.x is not None and motive_point.x < 1.0 - VAPOUR_X_TOLERANCE:
        return _failure(
            "not_converged",
            "TESPy solution rejected: motive inlet at point 2 is not vapour "
            f"(x={motive_point.x!r}); liquid motive after solve",
        )
    wet_inlet = liquid_compressor_inlet(points, frozenset({"ejector_outlet"}))
    if wet_inlet is not None:
        return _failure(
            "not_converged",
            f"TESPy solution rejected: compressor inlet at point {wet_inlet.id} "
            f"is not vapour (x={wet_inlet.x!r}); {WET_COMPRESSION_REASON}",
        )

    # Le modèle réévalue la solution convergée : réponse autre que ok,
    # ou états internes absents, la solution réseau n'est pas présentée
    # comme valide (même discipline que les enveloppes voisines).
    try:
        ejector_point = ejector.model_at_solution()
    except EjectorModelDomainError as exc:
        return _failure(
            "not_converged", f"ejector model rejected converged solution: {exc}"
        )
    if (
        ejector_point.status != "ok"
        or ejector_point.nozzle_exit_state is None
        or ejector_point.mixed_state is None
        or ejector_point.outlet_state is None
    ):
        return _failure(
            "not_converged",
            "ejector model rejected converged solution: "
            f"status={ejector_point.status!r}, reason={ejector_point.reason!r}",
        )

    # Échelle linéaire : le réseau a été résolu au débit de référence
    # de l'aspiration, débits et puissances sont proportionnels à la
    # capacité demandée. Les signes des bilans (effet frigorifique,
    # chaleur générateur, puissance électrique) relèvent des contrôles
    # physiques de l'enveloppe, qui applique la même politique que la
    # maison.
    q_evap_ref = float(evaporator.Q.val)
    q_gen_ref = float(generator.Q.val)
    q_cond_ref = float(condenser.Q.val)
    compressor_power_ref = float(compressor.P.val)
    pump_power_ref = float(return_pump.P.val)
    m_suction_ref = float(suction.m.val)
    m_motive_ref = float(motive.m.val)
    _extracted = (q_evap_ref, q_gen_ref, q_cond_ref, compressor_power_ref,
                  pump_power_ref, m_suction_ref, m_motive_ref)
    if not all(math.isfinite(v) for v in _extracted):
        return _failure("not_converged", "non-finite duty, power or flow in extracted solution")
    if q_evap_ref <= 0.0 or m_suction_ref <= 0.0 or m_motive_ref <= 0.0:
        return _failure(
            "not_converged", "non-positive evaporator duty or mass flow in solution"
        )
    electric_power_ref = compressor_power_ref + pump_power_ref
    if electric_power_ref == 0.0:
        return _failure(
            "not_converged", "null electric power in extracted solution"
        )
    capacity_scale = conditions.Q_evap_W / q_evap_ref
    return TespyEjectorBoostResult(
        status="ok",
        reason=None,
        cop=q_evap_ref / electric_power_ref,
        thermal_input_power_W=q_gen_ref * capacity_scale,
        electric_power_W=electric_power_ref * capacity_scale,
        compressor_power_W=compressor_power_ref * capacity_scale,
        pump_power_W=pump_power_ref * capacity_scale,
        condenser_duty_W=abs(q_cond_ref) * capacity_scale,
        m_motive_kg_per_s=m_motive_ref * capacity_scale,
        m_suction_kg_per_s=m_suction_ref * capacity_scale,
        m_compressor_kg_per_s=(m_motive_ref + m_suction_ref) * capacity_scale,
        w_entrainment_ratio=m_suction_ref / m_motive_ref,
        state_points=points,
        ejector_point=ejector_point,
    )


__all__ = [
    "DEBIT_REFERENCE_KG_PER_S",
    "TOPOLOGY_ID",
    "WET_COMPRESSION_REASON",
    "TespyEjectorBoostResult",
    "run_ejector_boost_tespy",
]
