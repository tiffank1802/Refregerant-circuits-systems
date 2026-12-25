"""Cycle de référence simple reconstruit en réseau TESPy (spike P1).

Le fluide (eau, R718) suit la même boucle que cycles/simple_stage.py :
évaporateur, compresseur, condenseur, valve de détente, fermée par un
CycleCloser TESPy. Toute la résolution (bilans par composant, équations
de fluide, solveur non linéaire) est assurée par TESPy ; ce module ne
fait que construire le réseau, imposer les spécifications aux conditions
d'entrée et traduire le verdict du solveur en statuts explicites.

Boucle : 1 -> compresseur -> 2 -> condenseur -> 3 -> valve -> 4 ->
évaporateur -> 1.

Points d'état (contigus 1..4, mêmes rôles que le contrat) :
    1 evap_outlet (sortie évaporateur, connexion ev->cp) ;
    2 comp1_discharge (sortie compresseur, connexion cp->co) ;
    3 cond_outlet (sortie condenseur, connexion co->va) ;
    4 evap_inlet (sortie valve, connexion va->closer).

Paramètres requis : eta_is (1, sans défaut), comme le cycle maison.
Conditions : T_evap_K, T_cond_K (K), Q_evap_W (W), en unités SI ;
le réseau TESPy est configuré dans les mêmes unités SI
(Network.units.set_defaults en K, Pa, J/kg, W, kg/s).

Résolution : le réseau est résolu à un débit de référence de 1 kg/s
(imposé en entrée de cycle), puis les débits et les puissances sont
mis à l'échelle linéaire vers la capacité demandée Q_evap_W. Cette
linéarité n'est valable que parce qu'aucun composant du réseau n'est
dépendant de la taille (aucune géométrie dimensionnée : ni diamètre
de perte de charge, ni surface d'échange imposée) ; les équations
TESPy étant intensives, COP et points d'état ne dépendent pas du débit
absolu. Voir aussi ``r718_cycles.cycles_tespy.fd_steps`` (pas de
différences finies commun).
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping
from dataclasses import dataclass

from tespy.components import Compressor, CycleCloser, SimpleHeatExchanger, Valve
from tespy.connections import Connection
from tespy.networks import Network

from r718_cycles.cycles_tespy.fd_steps import set_mass_flow_fd_step
from r718_cycles.props import PropertyDomainError, backend_for_fluid
from r718_cycles.types import Conditions, Status

TOPOLOGY_ID = "simple_stage_tespy_ref"

# Température du point triple de l'eau [K] ; en dessous, pas de liquide.
TRIPLE_POINT_K = 273.16

# Débit de référence imposé en entrée de cycle avant mise à l'échelle [kg/s].
DEBIT_REFERENCE_KG_PER_S = 1.0


@dataclass(frozen=True)
class TespyStatePoint:
    """Point d'état renvoyé par la résolution TESPy (SI, jamais inventé)."""

    id: int
    role: str
    T_K: float
    P_Pa: float
    h_J_per_kg: float
    s_J_per_kgK: float
    x: float | None


@dataclass(frozen=True)
class TespyReferenceResult:
    """Résultat du spike TESPy : nombres seulement si status == "ok"."""

    status: Status
    reason: str | None
    cop: float | None
    electric_power_W: float | None
    condenser_duty_W: float | None
    mass_flow_kg_per_s: float | None
    state_points: tuple[TespyStatePoint, ...]


def _failure(status: Status, reason: str) -> TespyReferenceResult:
    """Résultat en échec : statut et raison, aucun nombre (règle n°5)."""
    return TespyReferenceResult(
        status=status,
        reason=reason,
        cop=None,
        electric_power_W=None,
        condenser_duty_W=None,
        mass_flow_kg_per_s=None,
        state_points=(),
    )


def run_simple_stage_tespy(
    conditions: Conditions, params: Mapping[str, float], fluid: str = "water"
) -> TespyReferenceResult:
    """Résout le cycle simple de référence avec un réseau TESPy.

    Rôle :
        Construire le Network TESPy du cycle à un étage, imposer les
        spécifications (vapeur saturée en sortie d'évaporateur, liquide
        saturé en sortie de condenseur, débit de référence en entrée
        de cycle, rendement isentropique du compresseur), résoudre par
        le solveur TESPy sans aucun calcul de cycle maison, puis mettre
        débits et puissances à l'échelle linéaire de la capacité
        demandée.

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        params : eta_is (1, requis, dans (0, 1], sans défaut).

    Sorties (unités) :
        TespyReferenceResult (SI) : COP électrique, puissance du
        compresseur (W), chaleur rejetée au condenseur (W, négative
        côté composant TESPy, rendue positive ici), débit massique
        (kg/s), quatre points d'état (K, Pa, J/kg, J/kg/K, titre).
        Débits et puissances sont les valeurs de référence multipliées
        par le facteur ``Q_evap_W / Q_ref`` (linéaire en capacité) ;
        le COP, lui, est intensif.

    Équations :
        Celles des composants TESPy : bilans masse/énergie de chaque
        composant, valve isenthalpique, compresseur à eta_s constant,
        propriétés du fluide par TESPy (CoolProp en interne).
        COP = Q_evaporateur / P_compresseur (grandeurs TESPy).

    Hypothèses :
        Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
        condenseur en liquide saturé (T_cond, x=0) ; rapports de
        pression des échangeurs pr=1 (aucune perte de pression) ;
        réseau TESPy en unités SI ; énergies cinétique/potentielle
        négligées (composants TESPy standards) ; résolution au débit
        de référence de 1 kg/s puis mise à l'échelle linéaire des
        débits et puissances vers Q_evap_W (le réseau partage le pas
        de différences finies commun du paquet).

    Limites :
        Construction interne du solveur TESPy : le résultat est converti
        en ``Result`` uniforme par l'enveloppe
        ``cycles/simple_stage_tespy.py`` enregistrée dans TOPOLOGIES.
        Un seul étage, rendement constant, sans carte.
        Validité de l'échelle linéaire : elle repose sur l'absence de
        composant dépendant de la taille dans le réseau — aucune
        géométrie n'est dimensionnée (ni diamètre de perte de charge,
        ni surface d'échange imposée) et les équations TESPy sont
        intensives, donc COP et points d'état sont indépendants du
        débit absolu. Dès qu'un composant dimensionné serait ajouté,
        la mise à l'échelle linéaire des débits et puissances cesserait
        d'être exacte et devrait être revue.

    Statuts :
        infeasible si eta_is manque ou hors (0, 1], si Q_evap <= 0 ou
        si T_cond <= T_evap ; out_of_domain si T_evap est sous le point
        triple ; not_converged si le solveur TESPy échoue ou ne
        converge pas (raison = message TESPy, aucun nombre).
        Les types faux des paramètres lèvent TypeError.

    Références :
        docs/RECOMMANDATION_TESPY.md, première phase (critère COP 7,38 à
        10/35 °C, eta_is 0,75) ; cycles/simple_stage.py (même physique).
    """
    for key, value in params.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(
                f"parameter {key!r} must be a real number, got {type(value).__name__}"
            )
    if "eta_is" not in params:
        return _failure("infeasible", "missing required parameter: eta_is")
    eta_is = float(params["eta_is"])
    if not math.isfinite(eta_is) or not (0.0 < eta_is <= 1.0):
        return _failure("infeasible", f"eta_is must lie in (0, 1], got {eta_is!r}")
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
    if conditions.T_evap_K < triple_k:
        return _failure(
            "out_of_domain",
            f"T_evap_K={conditions.T_evap_K!r} is below the {backend.fluid} triple point "
            f"({triple_k} K); liquid-vapour properties are undefined there",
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
    evaporator = SimpleHeatExchanger("evaporator")
    compressor = Compressor("compressor")
    condenser = SimpleHeatExchanger("condenser")
    valve = Valve("expansion valve")

    ev_inlet = Connection(closer, "out1", evaporator, "in1", label="4")
    ev_outlet = Connection(evaporator, "out1", compressor, "in1", label="1")
    comp_outlet = Connection(compressor, "out1", condenser, "in1", label="2")
    cond_outlet = Connection(condenser, "out1", valve, "in1", label="3")
    after_valve = Connection(valve, "out1", closer, "in1", label="4b")
    network.add_conns(ev_inlet, ev_outlet, comp_outlet, cond_outlet, after_valve)
    # Pas de différences finies commun à toutes les constructions du dépôt.
    set_mass_flow_fd_step(network)

    ev_outlet.set_attr(T=conditions.T_evap_K, x=1.0, fluid={backend.fluid: 1.0})
    cond_outlet.set_attr(T=conditions.T_cond_K, x=0.0)
    compressor.set_attr(eta_s=eta_is)
    # Résolution au débit de référence : la capacité demandée n'est
    # atteinte qu'après coup, par échelle linéaire des débits/puissances.
    ev_inlet.set_attr(m=DEBIT_REFERENCE_KG_PER_S)
    # pr=1 : aucune perte de pression (même hypothèse que le cycle maison) ;
    # sans ce réglage, un niveau de pression reste libre (sous-déterminé).
    evaporator.set_attr(pr=1.0)
    condenser.set_attr(pr=1.0)

    try:
        network.solve(mode="design")
    except Exception as exc:  # tout échec TESPy devient un statut, jamais un nombre
        return _failure("not_converged", f"TESPy solve failed: {exc}")
    if not network.converged:
        return _failure("not_converged", "TESPy solver did not converge")

    def _point(point_id: int, role: str, conn: Connection) -> TespyStatePoint:
        return TespyStatePoint(
            id=point_id,
            role=role,
            T_K=float(conn.T.val),
            P_Pa=float(conn.p.val),
            h_J_per_kg=float(conn.h.val),
            s_J_per_kgK=float(conn.s.val),
            x=float(conn.x.val) if conn.x.val is not None else None,
        )

    # Échelle linéaire : le réseau a été résolu au débit de référence,
    # débits et puissances sont proportionnels à la capacité demandée.
    q_ref = float(evaporator.Q.val)
    if not math.isfinite(q_ref) or q_ref <= 0.0:
        return _failure(
            "not_converged", "reference evaporator duty is not a positive finite number"
        )
    capacity_scale = conditions.Q_evap_W / q_ref
    power = float(compressor.P.val) * capacity_scale
    return TespyReferenceResult(
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / power,
        electric_power_W=power,
        condenser_duty_W=abs(float(condenser.Q.val)) * capacity_scale,
        mass_flow_kg_per_s=float(ev_outlet.m.val) * capacity_scale,
        state_points=(
            _point(1, "evap_outlet", ev_outlet),
            _point(2, "comp1_discharge", comp_outlet),
            _point(3, "cond_outlet", cond_outlet),
            _point(4, "evap_inlet", after_valve),
        ),
    )
