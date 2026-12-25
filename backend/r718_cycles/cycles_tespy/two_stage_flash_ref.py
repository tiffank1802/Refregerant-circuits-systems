"""Cycle deux-étages à bouteille flash ouverte en réseau TESPy.

Le fluide (eau, R718) suit la même boucle que
``cycles/two_stage_flash.py`` : le refoulement du compresseur 1 et le
liquide du condenseur détendu à la pression intermédiaire se
mélangent dans la bouteille (composant ``Merge`` TESPy, bilans masse
et énergie adiabatiques), dont le séparateur d'équilibre TESPy
(``EquilibriumSeparator``) extrait la vapeur saturée vers le
compresseur 2 et le liquide saturé vers l'évaporateur ; le tout est
fermé par un CycleCloser TESPy. Toute la résolution (bilans par
composant, équations de fluide, solveur non linéaire) est assurée par
TESPy ; ce module ne fait que construire le réseau, imposer les
spécifications aux conditions d'entrée et traduire le verdict du
solveur en statuts explicites.

Boucle : 1 -> compresseur 1 -> 2 -> bouteille (avec 4) -> 6 ->
compresseur 2 -> 7 -> condenseur -> 3 -> valve -> 4 -> bouteille ;
et 5 -> valve -> 8 -> évaporateur -> 1.

Points d'état (contigus 1..8, mêmes rôles que le contrat) :
    1 evap_outlet (sortie évaporateur) ;
    2 comp1_discharge (sortie compresseur 1, à P_int imposée) ;
    3 cond_outlet (sortie condenseur) ;
    4 tank1_inlet (sortie de la valve amont, entrée bouteille) ;
    5 tank1_liquid_out (liquide saturé de la bouteille) ;
    6 tank1_vapor_out (vapeur saturée de la bouteille, aspiration
    compresseur 2) ;
    7 comp2_discharge (sortie compresseur 2) ;
    8 evap_inlet (sortie de la valve aval).

Paramètres requis : eta_is (1, sans défaut), P_int_Pa (Pa), comme
le cycle maison.

Résolution : le réseau est résolu à un débit de référence de 1 kg/s
sur la boucle basse (imposé en entrée de cycle), puis les débits et
les puissances sont mis à l'échelle linéaire vers la capacité
demandée Q_evap_W (réseau sans géométrie dimensionnée, équations
intensives — même protocole que ``simple_stage_ref``). La fraction
vapeur de la bouteille n'est imposée nulle part : elle sort des
bilans masse/énergie du mélangeur et du séparateur résolus par le
réseau (débit de la branche haute sur la somme des deux débits de
bouteille).
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping
from dataclasses import dataclass

from tespy.components import (
    Compressor,
    CycleCloser,
    EquilibriumSeparator,
    Merge,
    SimpleHeatExchanger,
    Valve,
)
from tespy.connections import Connection
from tespy.networks import Network

from r718_cycles.cycles_tespy.fd_steps import set_mass_flow_fd_step
from r718_cycles.cycles_tespy.intercooler_common import (
    liquid_compressor_inlet,
    unexpected_flash_outlet,
)
from r718_cycles.cycles_tespy.simple_stage_ref import TespyStatePoint
from r718_cycles.types import Conditions, Status

TOPOLOGY_ID = "two_stage_flash_tespy_ref"

# Température du point triple de l'eau [K] ; en dessous, pas de liquide.
TRIPLE_POINT_K = 273.16

# Débit de référence imposé en entrée de cycle avant mise à l'échelle [kg/s].
DEBIT_REFERENCE_KG_PER_S = 1.0


@dataclass(frozen=True)
class TespyTwoStageFlashResult:
    """Résultat du réseau TESPy à bouteille : nombres seulement si ok."""

    status: Status
    reason: str | None
    cop: float | None
    electric_power_W: float | None
    condenser_duty_W: float | None
    mass_flow_evaporator_kg_per_s: float | None
    mass_flow_condenser_kg_per_s: float | None
    flash_vapour_fraction: float | None
    state_points: tuple[TespyStatePoint, ...]


def _failure(status: Status, reason: str) -> TespyTwoStageFlashResult:
    """Résultat en échec : statut et raison, aucun nombre (règle n°5)."""
    return TespyTwoStageFlashResult(
        status=status,
        reason=reason,
        cop=None,
        electric_power_W=None,
        condenser_duty_W=None,
        mass_flow_evaporator_kg_per_s=None,
        mass_flow_condenser_kg_per_s=None,
        flash_vapour_fraction=None,
        state_points=(),
    )


def run_two_stage_flash_tespy(
    conditions: Conditions,
    params: Mapping[str, float],
) -> TespyTwoStageFlashResult:
    """Résout le deux-étages à bouteille flash ouverte avec un réseau TESPy.

    Rôle :
        Construire le Network TESPy du cycle à bouteille (évaporateur,
        compresseur 1, mélangeur et séparateur d'équilibre formant la
        bouteille à la pression intermédiaire, compresseur 2,
        condenseur, deux valves de détente, fermé par un
        CycleCloser), imposer les spécifications (vapeur saturée en
        sortie d'évaporateur, pression intermédiaire P_int en sortie
        du compresseur 1 — les égalités de pression du mélangeur et
        du séparateur la propagent à toute la bouteille — liquide
        saturé en sortie de condenseur, débit de référence sur la
        boucle basse, rendement isentropique des deux compresseurs),
        résoudre par le solveur TESPy sans aucun calcul de cycle
        maison, gardes post-résolution (aspirations vapeur et phases
        des sorties de bouteille), puis mettre débits et puissances à
        l'échelle linéaire de la capacité demandée.

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        params : eta_is (1, requis, dans (0, 1], sans défaut),
        P_int_Pa (Pa, requis, fini strictement positif).

    Sorties (unités) :
        TespyTwoStageFlashResult (SI) : COP électrique, puissance
        totale des compresseurs (W), chaleur rejetée au condenseur
        (W, positive), débit de la boucle basse m1 (kg/s), débit de
        la boucle haute m3 (kg/s), fraction vapeur de la bouteille
        (1, débit haute boucle sur la somme des débits de bouteille,
        issue des bilans du réseau et non imposée), huit points
        d'état. Débits et puissances sont les valeurs de référence
        multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP et
        la fraction sont intensifs.

    Équations :
        Celles des composants TESPy : bilans masse/énergie du
        mélangeur (adiabatique), du séparateur d'équilibre (sorties
        saturées liquide/vapeur à la pression d'entrée), des autres
        composants ; valves isenthalpiques, compresseurs à eta_s
        constant, échangeurs à pr=1, propriétés du fluide par TESPy
        (CoolProp en interne). COP = Q_evaporateur / (P_comp1 +
        P_comp2) (grandeurs TESPy).

    Hypothèses :
        Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
        condenseur en liquide saturé (T_cond, x=0) ; pression
        intermédiaire imposée à P_int (aucune perte dans la bouteille,
        égalités de pression des composants de nœud) ; bouteille =
        mélange adiabatique suivi d'une séparation d'équilibre
        complète (même hypothèse que le cycle maison) ; réseau TESPy
        en unités SI ; énergies cinétique/potentielle négligées ;
        résolution au débit de référence de 1 kg/s sur la boucle
        basse puis échelle linéaire (le réseau partage le pas de
        différences finies commun du paquet, imposé sur toutes les
        connexions avant la première résolution).

    Limites :
        Construction interne du solveur TESPy : le résultat est
        converti en ``Result`` uniforme par l'enveloppe
        ``cycles/two_stage_flash_tespy.py`` enregistrée dans
        TOPOLOGIES. Rendement constant sans carte ; validité de
        l'échelle linéaire limitée à l'absence de composant
        dimensionné dans le réseau (même remarque que
        ``simple_stage_ref``). Les bornes fines de faisabilité
        (P_int entre les saturations, bilans de bouteille) relèvent
        de l'enveloppe, qui applique la même politique que la maison.

    Statuts :
        infeasible si un paramètre requis manque, si eta_is est hors
        (0, 1], si P_int_Pa est non fini ou non positif, si
        Q_evap <= 0 ou si T_cond <= T_evap ; out_of_domain si T_evap
        est sous le point triple ; not_converged si le solveur TESPy
        échoue ou ne converge pas, ou si une aspiration de compresseur
        n'est pas de la vapeur ou une sortie de bouteille n'est pas
        dans sa phase attendue après résolution (gardes communes du
        module ``intercooler_common`` ; raison explicite, aucun
        nombre). Les types faux des paramètres lèvent TypeError.

    Références :
        ``cycles/two_stage_flash.py`` (même physique, référence de
        parité) ; ``cycles_tespy/simple_stage_ref.py`` (protocole de
        résolution commun) ; ``docs/RECOMMANDATION_TESPY.md``.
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
    if "P_int_Pa" not in params:
        return _failure("infeasible", "missing required parameter: P_int_Pa")
    p_int = float(params["P_int_Pa"])
    if not math.isfinite(p_int) or p_int <= 0.0:
        return _failure(
            "infeasible", f"P_int_Pa must be finite and positive, got {p_int!r}"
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
    comp2 = Compressor("compressor 2")
    mixer = Merge("tank mixer", num_in=2)
    separator = EquilibriumSeparator("flash tank")
    condenser = SimpleHeatExchanger("condenser")
    valve_high = Valve("tank inlet valve")
    valve_low = Valve("evaporator inlet valve")

    ev_inlet = Connection(closer, "out1", evaporator, "in1", label="8b")
    ev_outlet = Connection(evaporator, "out1", comp1, "in1", label="1")
    comp1_outlet = Connection(comp1, "out1", mixer, "in1", label="2")
    cond_outlet = Connection(condenser, "out1", valve_high, "in1", label="3")
    tank_inlet = Connection(valve_high, "out1", mixer, "in2", label="4")
    tank_mixed = Connection(mixer, "out1", separator, "in1", label="4b")
    tank_liquid = Connection(separator, "out1", valve_low, "in1", label="5")
    tank_vapour = Connection(separator, "out2", comp2, "in1", label="6")
    comp2_outlet = Connection(comp2, "out1", condenser, "in1", label="7")
    after_valve_low = Connection(valve_low, "out1", closer, "in1", label="8")
    network.add_conns(
        ev_inlet,
        ev_outlet,
        comp1_outlet,
        cond_outlet,
        tank_inlet,
        tank_mixed,
        tank_liquid,
        tank_vapour,
        comp2_outlet,
        after_valve_low,
    )
    # Pas de différences finies commun à toutes les constructions du dépôt,
    # imposé sur toutes les connexions avant la première résolution.
    set_mass_flow_fd_step(network)

    ev_outlet.set_attr(T=conditions.T_evap_K, x=1.0, fluid={"water": 1.0})
    cond_outlet.set_attr(T=conditions.T_cond_K, x=0.0)
    # Pression intermédiaire imposée en sortie du compresseur 1 : les
    # égalités de pression du mélangeur et du séparateur la propagent
    # à toute la bouteille (points 4, 5, 6) — aucune pression n'est
    # réimposée sur ces connexions (variables liées, mesuré).
    comp1_outlet.set_attr(p=p_int)
    comp1.set_attr(eta_s=eta_is)
    comp2.set_attr(eta_s=eta_is)
    # Résolution au débit de référence sur la boucle basse : le débit
    # de la boucle haute (donc la fraction vapeur de la bouteille)
    # sort des bilans du réseau, sans aucune imposition de répartition.
    ev_inlet.set_attr(m=DEBIT_REFERENCE_KG_PER_S)
    # pr=1 : aucune perte de pression (même hypothèse que le cycle maison).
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

    points = (
        _point(1, "evap_outlet", ev_outlet),
        _point(2, "comp1_discharge", comp1_outlet),
        _point(3, "cond_outlet", cond_outlet),
        _point(4, "tank1_inlet", tank_inlet),
        _point(5, "tank1_liquid_out", tank_liquid),
        _point(6, "tank1_vapor_out", tank_vapour),
        _point(7, "comp2_discharge", comp2_outlet),
        _point(8, "evap_inlet", after_valve_low),
    )

    # Gardes post-résolution (helpers communs) : aspirations de
    # compresseur vapeur et phases des sorties de bouteille — toute
    # violation rejette la solution entière, sans nombre.
    bad_inlet = liquid_compressor_inlet(
        points, frozenset({"evap_outlet", "tank1_vapor_out"})
    )
    if bad_inlet is not None:
        comp_no = 1 if bad_inlet.role == "evap_outlet" else 2
        return _failure(
            "not_converged",
            f"TESPy solution rejected: compressor-{comp_no} inlet at point "
            f"{bad_inlet.id} is not vapour (x={bad_inlet.x!r}); "
            "liquid suction after solve",
        )
    bad_outlet = unexpected_flash_outlet(
        points,
        liquid_roles=frozenset({"tank1_liquid_out"}),
        vapour_roles=frozenset({"tank1_vapor_out"}),
    )
    if bad_outlet is not None:
        phase = "liquid" if bad_outlet.role == "tank1_liquid_out" else "vapour"
        return _failure(
            "not_converged",
            f"TESPy solution rejected: flash-tank {phase} outlet at point "
            f"{bad_outlet.id} has unexpected phase (x={bad_outlet.x!r}); "
            "unexpected flash outlet phase after solve",
        )

    # Échelle linéaire : le réseau a été résolu au débit de référence
    # de la boucle basse, débits et puissances sont proportionnels à
    # la capacité demandée.
    q_ref = float(evaporator.Q.val)
    powers = (
        float(comp1.P.val),
        float(comp2.P.val),
        float(condenser.Q.val),
    )
    m1_ref = float(ev_outlet.m.val)
    m3_ref = float(tank_vapour.m.val)
    if (
        not math.isfinite(q_ref)
        or q_ref <= 0.0
        or not all(math.isfinite(v) for v in powers)
        or not math.isfinite(m1_ref)
        or not math.isfinite(m3_ref)
        or m1_ref + m3_ref <= 0.0
    ):
        return _failure(
            "not_converged", "non-finite or non-positive duty in extracted solution"
        )
    capacity_scale = conditions.Q_evap_W / q_ref
    power = (powers[0] + powers[1]) * capacity_scale
    if power <= 0.0:
        return _failure("not_converged", "non-positive compressor power in solution")
    return TespyTwoStageFlashResult(
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / power,
        electric_power_W=power,
        condenser_duty_W=abs(powers[2]) * capacity_scale,
        mass_flow_evaporator_kg_per_s=m1_ref * capacity_scale,
        mass_flow_condenser_kg_per_s=m3_ref * capacity_scale,
        flash_vapour_fraction=m3_ref / (m1_ref + m3_ref),
        state_points=points,
    )
