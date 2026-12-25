"""Cycle deux-étages à échangeur intermédiaire fermé en réseau TESPy.

Le fluide (eau, R718) suit la même boucle que
``cycles/two_stage_intercooler.py`` : évaporateur, compresseur 1,
échangeur intermédiaire fermé rejetant sa chaleur hors boucle,
compresseur 2, condenseur, valve de détente, fermée par un
CycleCloser TESPy. Toute la résolution (bilans par composant,
équations de fluide, solveur non linéaire) est assurée par TESPy ;
ce module ne fait que construire le réseau, imposer les
spécifications aux conditions d'entrée et traduire le verdict du
solveur en statuts explicites.

Boucle : 1 -> compresseur 1 -> 2 -> échangeur -> 3 -> compresseur 2
-> 4 -> condenseur -> 5 -> valve -> 6 -> évaporateur -> 1.

Points d'état (contigus 1..6, mêmes rôles que le contrat) :
    1 evap_outlet (sortie évaporateur) ;
    2 comp1_discharge (sortie compresseur 1, à P_int imposée) ;
    3 intercooler1_outlet (sortie échangeur, à T_int_out imposée) ;
    4 comp2_discharge (sortie compresseur 2) ;
    5 cond_outlet (sortie condenseur) ;
    6 evap_inlet (sortie valve).

Paramètres requis : eta_is (1, sans défaut), P_int_Pa (Pa),
T_int_out_K (K), comme le cycle maison.

Résolution : le réseau est résolu à un débit de référence de 1 kg/s
(imposé en entrée de cycle), puis les débits et les puissances sont
mis à l'échelle linéaire vers la capacité demandée Q_evap_W (réseau
sans géométrie dimensionnée, équations intensives — même protocole
que ``simple_stage_ref``).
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
from r718_cycles.cycles_tespy.intercooler_common import (
    liquid_compressor_inlet,
    set_intercooler_outlet_spec,
)
from r718_cycles.cycles_tespy.simple_stage_ref import TespyStatePoint
from r718_cycles.types import Conditions, Status

TOPOLOGY_ID = "two_stage_intercooler_tespy_ref"

# Température du point triple de l'eau [K] ; en dessous, pas de liquide.
TRIPLE_POINT_K = 273.16

# Débit de référence imposé en entrée de cycle avant mise à l'échelle [kg/s].
DEBIT_REFERENCE_KG_PER_S = 1.0


@dataclass(frozen=True)
class TespyTwoStageResult:
    """Résultat du réseau TESPy deux-étages : nombres seulement si ok."""

    status: Status
    reason: str | None
    cop: float | None
    electric_power_W: float | None
    condenser_duty_W: float | None
    intercooler_duty_W: float | None
    mass_flow_kg_per_s: float | None
    state_points: tuple[TespyStatePoint, ...]


def _failure(status: Status, reason: str) -> TespyTwoStageResult:
    """Résultat en échec : statut et raison, aucun nombre (règle n°5)."""
    return TespyTwoStageResult(
        status=status,
        reason=reason,
        cop=None,
        electric_power_W=None,
        condenser_duty_W=None,
        intercooler_duty_W=None,
        mass_flow_kg_per_s=None,
        state_points=(),
    )


def run_two_stage_intercooler_tespy(
    conditions: Conditions,
    params: Mapping[str, float],
    *,
    saturation_tol_K: float | None = None,
) -> TespyTwoStageResult:
    """Résout le deux-étages à échangeur fermé avec un réseau TESPy.

    Rôle :
        Construire le Network TESPy du cycle à deux étages, imposer
        les spécifications (vapeur saturée en sortie d'évaporateur,
        pression intermédiaire P_int en sortie du compresseur 1,
        température T_int_out en sortie d'échangeur, liquide saturé
        en sortie de condenseur, débit de référence en entrée de
        cycle, rendement isentropique des deux compresseurs),
        résoudre par le solveur TESPy sans aucun calcul de cycle
        maison, puis mettre débits et puissances à l'échelle
        linéaire de la capacité demandée.

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        params : eta_is (1, requis, dans (0, 1], sans défaut),
        P_int_Pa (Pa, requis, fini strictement positif),
        T_int_out_K (K, requis, fini) ; ``saturation_tol_K`` (K,
        défaut None) : demi-largeur de la bande de saturation
        autour de ``Tsat(P_int_Pa)`` traitée par le helper commun
        ``intercooler_common`` (vapeur saturée imposée dans la
        bande) ; ``None`` impose la température telle quelle
        (spécification pure, branche limite mesurée du solveur).

    Sorties (unités) :
        TespyTwoStageResult (SI) : COP électrique, puissance totale
        des compresseurs (W), chaleur rejetée au condenseur (W,
        positive), duty de l'échangeur intermédiaire (W, positif
        quand il refroidit), débit massique unique (kg/s), six
        points d'état. Débits et puissances sont les valeurs de
        référence multipliées par le facteur ``Q_evap_W / Q_ref`` ;
        le COP, lui, est intensif.

    Équations :
        Celles des composants TESPy : bilans masse/énergie de chaque
        composant, valve isenthalpique, compresseurs à eta_s
        constant, échangeurs à pr=1, propriétés du fluide par TESPy
        (CoolProp en interne). COP = Q_evaporateur / (P_comp1 +
        P_comp2) (grandeurs TESPy).

    Hypothèses :
        Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
        condenseur en liquide saturé (T_cond, x=0) ; pression
        intermédiaire imposée à P_int (aucune perte dans
        l'échangeur, pr=1) ; sortie d'échangeur imposée à
        T_int_out_K, chaleur rejetée hors boucle ; réseau TESPy en
        unités SI ; énergies cinétique/potentielle négligées ;
        résolution au débit de référence de 1 kg/s puis échelle
        linéaire (le réseau partage le pas de différences finies
        commun du paquet).

    Limites :
        Construction interne du solveur TESPy : le résultat est
        converti en ``Result`` uniforme par l'enveloppe
        ``cycles/two_stage_intercooler_tespy.py`` enregistrée dans
        TOPOLOGIES. Rendement constant sans carte ; validité de
        l'échelle linéaire limitée à l'absence de composant
        dimensionné dans le réseau (même remarque que
        ``simple_stage_ref``). Les bornes fines de faisabilité
        (P_int entre les saturations, T_int_out entre Tsat(P_int)
        et la température de refoulement du 1er étage) relèvent de
        l'enveloppe, qui applique la même politique que la maison.

    Statuts :
        infeasible si un paramètre requis manque, si eta_is est hors
        (0, 1], si P_int_Pa est non fini ou non positif, si
        T_int_out_K est non finie, si Q_evap <= 0 ou si
        T_cond <= T_evap ; out_of_domain si T_evap est sous le point
        triple ; not_converged si le solveur TESPy échoue ou ne
        converge pas, ou si une aspiration de compresseur n'est
        pas de la vapeur après résolution (garde commune du
        module ``intercooler_common`` ; raison explicite, aucun
        nombre).
        Les types faux des paramètres lèvent TypeError.

    Références :
        ``cycles/two_stage_intercooler.py`` (même physique, référence
        de parité) ; ``cycles_tespy/simple_stage_ref.py`` (protocole
        de résolution commun) ; ``docs/RECOMMANDATION_TESPY.md``.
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
    for name in ("P_int_Pa", "T_int_out_K"):
        if name not in params:
            return _failure("infeasible", f"missing required parameter: {name}")
    p_int = float(params["P_int_Pa"])
    if not math.isfinite(p_int) or p_int <= 0.0:
        return _failure(
            "infeasible", f"P_int_Pa must be finite and positive, got {p_int!r}"
        )
    t_int_out = float(params["T_int_out_K"])
    if not math.isfinite(t_int_out):
        return _failure("infeasible", f"T_int_out_K must be finite, got {t_int_out!r}")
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
    if conditions.T_evap_K < TRIPLE_POINT_K:
        return _failure(
            "out_of_domain",
            f"T_evap_K={conditions.T_evap_K!r} is below the water triple point "
            f"({TRIPLE_POINT_K} K); liquid-vapour properties are undefined there",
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
    comp1 = Compressor("compressor 1")
    intercooler = SimpleHeatExchanger("intercooler")
    comp2 = Compressor("compressor 2")
    condenser = SimpleHeatExchanger("condenser")
    valve = Valve("expansion valve")

    ev_inlet = Connection(closer, "out1", evaporator, "in1", label="6b")
    ev_outlet = Connection(evaporator, "out1", comp1, "in1", label="1")
    comp1_outlet = Connection(comp1, "out1", intercooler, "in1", label="2")
    int_outlet = Connection(intercooler, "out1", comp2, "in1", label="3")
    comp2_outlet = Connection(comp2, "out1", condenser, "in1", label="4")
    cond_outlet = Connection(condenser, "out1", valve, "in1", label="5")
    after_valve = Connection(valve, "out1", closer, "in1", label="6")
    network.add_conns(
        ev_inlet, ev_outlet, comp1_outlet, int_outlet, comp2_outlet, cond_outlet,
        after_valve,
    )
    # Pas de différences finies commun à toutes les constructions du dépôt.
    set_mass_flow_fd_step(network)

    ev_outlet.set_attr(T=conditions.T_evap_K, x=1.0, fluid={"water": 1.0})
    cond_outlet.set_attr(T=conditions.T_cond_K, x=0.0)
    # Pression intermédiaire imposée en sortie du compresseur 1 et
    # sortie d'échangeur imposée (paramètres maison). La bande de
    # saturation est traitée par le helper commun des échangeurs
    # fermés : en saturation exacte, la spécification en
    # température fait échouer le solveur TESPy (mesuré, « bad input
    # for other ») ; le helper impose alors x=1, la pression venant
    # de l'amont par pr=1 — l'état que la maison construit en (P, x=1).
    comp1_outlet.set_attr(p=p_int)
    if saturation_tol_K is None:
        int_outlet.set_attr(T=t_int_out)
    else:
        set_intercooler_outlet_spec(
            int_outlet, t_out_K=t_int_out, p_int_Pa=p_int, tol_K=saturation_tol_K
        )
    comp1.set_attr(eta_s=eta_is)
    comp2.set_attr(eta_s=eta_is)
    # Résolution au débit de référence : la capacité demandée n'est
    # atteinte qu'après coup, par échelle linéaire des débits/puissances.
    ev_inlet.set_attr(m=DEBIT_REFERENCE_KG_PER_S)
    # pr=1 : aucune perte de pression (même hypothèse que le cycle maison).
    evaporator.set_attr(pr=1.0)
    intercooler.set_attr(pr=1.0)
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
    powers = (
        float(comp1.P.val),
        float(comp2.P.val),
        float(condenser.Q.val),
        float(intercooler.Q.val),
    )
    if not math.isfinite(q_ref) or q_ref <= 0.0 or not all(
        math.isfinite(v) for v in powers
    ):
        return _failure(
            "not_converged", "non-finite or non-positive duty in extracted solution"
        )
    capacity_scale = conditions.Q_evap_W / q_ref
    power = (powers[0] + powers[1]) * capacity_scale
    if power <= 0.0:
        return _failure("not_converged", "non-positive compressor power in solution")
    points = (
        _point(1, "evap_outlet", ev_outlet),
        _point(2, "comp1_discharge", comp1_outlet),
        _point(3, "intercooler1_outlet", int_outlet),
        _point(4, "comp2_discharge", comp2_outlet),
        _point(5, "cond_outlet", cond_outlet),
        _point(6, "evap_inlet", after_valve),
    )
    # Garde post-résolution (helper commun) : une aspiration de
    # compresseur liquide — branche fautive mesurée quand la sortie
    # d'échangeur est spécifiée en température juste sous Tsat —
    # rejette la solution entière, sans nombre.
    bad_inlet = liquid_compressor_inlet(
        points, frozenset({"evap_outlet", "intercooler1_outlet"})
    )
    if bad_inlet is not None:
        comp_no = 1 if bad_inlet.role == "evap_outlet" else 2
        return _failure(
            "not_converged",
            f"TESPy solution rejected: compressor-{comp_no} inlet at point "
            f"{bad_inlet.id} is not vapour (x={bad_inlet.x!r}); "
            "liquid suction after solve",
        )
    return TespyTwoStageResult(
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / power,
        electric_power_W=power,
        condenser_duty_W=abs(powers[2]) * capacity_scale,
        intercooler_duty_W=-powers[3] * capacity_scale,
        mass_flow_kg_per_s=float(ev_outlet.m.val) * capacity_scale,
        state_points=points,
    )
