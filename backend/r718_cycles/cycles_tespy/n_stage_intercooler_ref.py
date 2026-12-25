"""Cascade N-étages à échangeurs fermés en réseau TESPy.

Le fluide (eau, R718) suit la même boucle que
``cycles/n_stage_intercooler.py`` : évaporateur, compresseur 1,
échangeur intermédiaire fermé rejetant sa chaleur hors boucle,
compresseur 2, …, compresseur N, condenseur, valve de détente,
fermée par un CycleCloser TESPy. Toute la résolution (bilans par
composant, équations de fluide, solveur non linéaire) est assurée par
TESPy ; ce module ne fait que construire le réseau, imposer les
spécifications aux conditions d'entrée et traduire le verdict du
solveur en statuts explicites.

Boucle : 1 -> compresseur 1 -> échangeur 1 -> compresseur 2 -> … ->
compresseur N -> condenseur -> valve -> évaporateur -> 1.

Points d'état (contigus 1..2N+2, mêmes rôles que le contrat) :
    1 evap_outlet (sortie évaporateur) ;
    par étage k : comp{k}_discharge (sortie compresseur k, à P_k
    imposée si k < N) et, si k < N, intercooler{k}_outlet (sortie
    échangeur k, à T_int_out imposée ou en vapeur saturée dans la
    bande) ;
    avant-dernier cond_outlet (sortie condenseur) ;
    dernier evap_inlet (sortie valve).

Paramètres requis : eta_is (1, sans défaut), n_stages (entier >= 1),
T_int_out_K (K, requis mais ignoré si N = 1, comme le cycle maison),
et — si N >= 2 — les pressions intermédiaires explicites
P_int_1_Pa … P_int_{N-1}_Pa (Pa, strictement croissantes). La suite
géométrique par défaut relève de l'enveloppe, qui applique la même
politique que la maison.

Résolution : le réseau est résolu à un débit de référence de 1 kg/s
(imposé en entrée de cycle), puis les débits et les puissances sont
mis à l'échelle linéaire vers la capacité demandée Q_evap_W (réseau
sans géométrie dimensionnée, équations intensives — même protocole
que ``simple_stage_ref`` et ``two_stage_intercooler_ref``).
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

TOPOLOGY_ID = "n_stage_intercooler_tespy_ref"

# Température du point triple de l'eau [K] ; en dessous, pas de liquide.
TRIPLE_POINT_K = 273.16

# Débit de référence imposé en entrée de cycle avant mise à l'échelle [kg/s].
DEBIT_REFERENCE_KG_PER_S = 1.0


@dataclass(frozen=True)
class TespyNStageResult:
    """Résultat du réseau TESPy N-étages : nombres seulement si ok."""

    status: Status
    reason: str | None
    cop: float | None
    electric_power_W: float | None
    condenser_duty_W: float | None
    intercooler_duties_W: tuple[float, ...] | None
    mass_flow_kg_per_s: float | None
    state_points: tuple[TespyStatePoint, ...]


def _failure(status: Status, reason: str) -> TespyNStageResult:
    """Résultat en échec : statut et raison, aucun nombre (règle n°5)."""
    return TespyNStageResult(
        status=status,
        reason=reason,
        cop=None,
        electric_power_W=None,
        condenser_duty_W=None,
        intercooler_duties_W=None,
        mass_flow_kg_per_s=None,
        state_points=(),
    )


def run_n_stage_intercooler_tespy(
    conditions: Conditions,
    params: Mapping[str, float],
    *,
    saturation_tol_K: float | None = None,
) -> TespyNStageResult:
    """Résout la cascade N-étages à échangeurs fermés avec un réseau TESPy.

    Rôle :
        Construire le Network TESPy de la cascade (évaporateur,
        N compresseurs entrecoupés de N−1 échangeurs fermés,
        condenseur, valve, fermée par un CycleCloser), imposer les
        spécifications (vapeur saturée en sortie d'évaporateur,
        pressions intermédiaires P_k en sortie des compresseurs
        k < N, température commune T_int_out en sortie de chaque
        échangeur ou vapeur saturée dans la bande, liquide saturé en
        sortie de condenseur, débit de référence en entrée de cycle,
        rendement isentropique commun des compresseurs), résoudre
        par le solveur TESPy sans aucun calcul de cycle maison, garde
        d'aspiration vapeur post-résolution, puis mettre débits et
        puissances à l'échelle linéaire de la capacité demandée.

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        params : eta_is (1, requis, dans (0, 1], sans défaut),
        n_stages (entier >= 1, requis), T_int_out_K (K, requis, fini ;
        ignoré si N = 1), P_int_1_Pa … P_int_{N-1}_Pa (Pa, requis si
        N >= 2, interdits si N = 1, finis strictement positifs et
        strictement croissants) ; ``saturation_tol_K`` (K, défaut
        None) : demi-largeur de la bande de saturation autour de
        chaque ``Tsat(P_k)`` traitée par le helper commun
        ``intercooler_common`` (vapeur saturée imposée dans la bande) ;
        ``None`` impose la température telle quelle (spécification
        pure, branche limite mesurée du solveur).

    Sorties (unités) :
        TespyNStageResult (SI) : COP électrique, puissance totale des
        compresseurs (W), chaleur rejetée au condenseur (W,
        positive), duties d'échangeur par étage (W, tuple de N−1
        valeurs, positives quand ils refroidissent ; tuple vide si
        N = 1), débit massique unique (kg/s), 2N+2 points d'état.
        Débits et puissances sont les valeurs de référence
        multipliées par le facteur ``Q_evap_W / Q_ref`` ; le COP,
        lui, est intensif.

    Équations :
        Celles des composants TESPy : bilans masse/énergie de chaque
        composant, valve isenthalpique, compresseurs à eta_s
        constant, échangeurs à pr=1, propriétés du fluide par TESPy
        (CoolProp en interne). COP = Q_evaporateur / somme des
        puissances compresseur (grandeurs TESPy).

    Hypothèses :
        Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
        condenseur en liquide saturé (T_cond, x=0) ; pressions
        intermédiaires imposées (aucune perte dans les échangeurs,
        pr=1) ; sortie de chaque échangeur imposée à la température
        commune T_int_out_K, chaleur rejetée hors boucle ; réseau
        TESPy en unités SI ; énergies cinétique/potentielle
        négligées ; résolution au débit de référence de 1 kg/s puis
        échelle linéaire (le réseau partage le pas de différences
        finies commun du paquet).

    Limites :
        Construction interne du solveur TESPy : le résultat est
        converti en ``Result`` uniforme par l'enveloppe
        ``cycles/n_stage_intercooler_tespy.py`` enregistrée dans
        TOPOLOGIES. Rendement constant sans carte ; validité de
        l'échelle linéaire limitée à l'absence de composant
        dimensionné dans le réseau (même remarque que les autres
        constructions du paquet). Aucune borne haute sur N ici (la
        maison n'en impose pas ; la couche API borne les ressources).
        Les bornes fines de faisabilité (pressions strictement entre
        les saturations, T_int_out entre chaque Tsat(P_k) et chaque
        température de refoulement) relèvent de l'enveloppe, qui
        applique la même politique que la maison.

    Statuts :
        infeasible si un paramètre requis manque, si eta_is est hors
        (0, 1], si n_stages n'est pas un entier >= 1, si
        T_int_out_K est non finie, si les pressions intermédiaires
        sont incomplètes, interdites (N = 1), non finies,
        non positives ou non croissantes, si Q_evap <= 0 ou si
        T_cond <= T_evap ; out_of_domain si T_evap est sous le point
        triple ; not_converged si le solveur TESPy échoue ou ne
        converge pas, ou si une aspiration de compresseur n'est pas
        de la vapeur après résolution (garde commune du module
        ``intercooler_common`` ; raison explicite, aucun nombre).
        Les types faux des paramètres lèvent TypeError.

    Références :
        ``cycles/n_stage_intercooler.py`` (même physique, référence
        de parité) ; ``cycles_tespy/two_stage_intercooler_ref.py``
        (protocole commun, cas N = 2) ;
        ``cycles_tespy/simple_stage_ref.py`` (cas N = 1) ;
        ``docs/RECOMMANDATION_TESPY.md``.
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
    if "n_stages" not in params:
        return _failure("infeasible", "missing required parameter: n_stages")
    n_raw = float(params["n_stages"])
    if not math.isfinite(n_raw) or not n_raw.is_integer() or n_raw < 1:
        return _failure(
            "infeasible", f"n_stages must be an integer >= 1, got {params['n_stages']!r}"
        )
    n = int(n_raw)
    if "T_int_out_K" not in params:
        return _failure("infeasible", "missing required parameter: T_int_out_K")
    t_int_out = float(params["T_int_out_K"])
    if not math.isfinite(t_int_out):
        return _failure("infeasible", f"T_int_out_K must be finite, got {t_int_out!r}")
    pressures: list[float] = []
    for k in range(1, n):
        key = f"P_int_{k}_Pa"
        if key not in params:
            return _failure("infeasible", f"missing required parameter: {key}")
        p_k = float(params[key])
        if not math.isfinite(p_k) or p_k <= 0.0:
            return _failure(
                "infeasible", f"{key} must be finite and positive, got {p_k!r}"
            )
        pressures.append(p_k)
    if n == 1 and any(
        key.startswith("P_int_") and key.endswith("_Pa") for key in params
    ):
        return _failure(
            "infeasible", "intermediate-pressure parameters are not allowed for n_stages=1"
        )
    if any(not (a < b) for a, b in zip(pressures, pressures[1:], strict=False)):
        return _failure(
            "infeasible",
            f"intermediate pressures must be strictly increasing (got {pressures!r})",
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
    compressors = [Compressor(f"compressor {k}") for k in range(1, n + 1)]
    intercoolers = [SimpleHeatExchanger(f"intercooler {k}") for k in range(1, n)]
    condenser = SimpleHeatExchanger("condenser")
    valve = Valve("expansion valve")

    n_points = 2 * n + 2
    ev_inlet = Connection(
        closer, "out1", evaporator, "in1", label=f"{n_points}b"
    )
    ev_outlet = Connection(evaporator, "out1", compressors[0], "in1", label="1")
    comp_outlets: list[Connection] = []
    ico_outlets: list[Connection] = []
    for k in range(1, n + 1):
        comp_out = Connection(
            compressors[k - 1],
            "out1",
            intercoolers[k - 1] if k < n else condenser,
            "in1",
            label=str(2 * k),
        )
        comp_outlets.append(comp_out)
        if k < n:
            ico_out = Connection(
                intercoolers[k - 1], "out1", compressors[k], "in1", label=str(2 * k + 1)
            )
            ico_outlets.append(ico_out)
    cond_outlet = Connection(condenser, "out1", valve, "in1", label=str(2 * n + 1))
    after_valve = Connection(valve, "out1", closer, "in1", label=str(n_points))
    network.add_conns(
        ev_inlet,
        ev_outlet,
        *comp_outlets,
        *ico_outlets,
        cond_outlet,
        after_valve,
    )
    # Pas de différences finies commun à toutes les constructions du dépôt.
    set_mass_flow_fd_step(network)

    ev_outlet.set_attr(T=conditions.T_evap_K, x=1.0, fluid={"water": 1.0})
    cond_outlet.set_attr(T=conditions.T_cond_K, x=0.0)
    # Pressions intermédiaires imposées en sortie des compresseurs
    # k < N et sorties d'échangeur imposées (température commune ou
    # vapeur saturée dans la bande — helper commun des échangeurs
    # fermés) ; la pression du dernier étage vient de la saturation
    # condenseur par pr=1, comme chez la maison.
    for k in range(1, n):
        comp_outlets[k - 1].set_attr(p=pressures[k - 1])
        if saturation_tol_K is None:
            ico_outlets[k - 1].set_attr(T=t_int_out)
        else:
            set_intercooler_outlet_spec(
                ico_outlets[k - 1],
                t_out_K=t_int_out,
                p_int_Pa=pressures[k - 1],
                tol_K=saturation_tol_K,
            )
    for comp in compressors:
        comp.set_attr(eta_s=eta_is)
    # Résolution au débit de référence : la capacité demandée n'est
    # atteinte qu'après coup, par échelle linéaire des débits/puissances.
    ev_inlet.set_attr(m=DEBIT_REFERENCE_KG_PER_S)
    # pr=1 : aucune perte de pression (même hypothèse que le cycle maison).
    evaporator.set_attr(pr=1.0)
    for ico in intercoolers:
        ico.set_attr(pr=1.0)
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
    comp_powers = tuple(float(c.P.val) for c in compressors)
    ico_heat = tuple(float(ic.Q.val) for ic in intercoolers)
    cond_heat = float(condenser.Q.val)
    if (
        not math.isfinite(q_ref)
        or q_ref <= 0.0
        or not all(math.isfinite(v) for v in comp_powers)
        or not all(math.isfinite(v) for v in ico_heat)
        or not math.isfinite(cond_heat)
    ):
        return _failure(
            "not_converged", "non-finite or non-positive duty in extracted solution"
        )
    capacity_scale = conditions.Q_evap_W / q_ref
    power = sum(comp_powers) * capacity_scale
    if power <= 0.0:
        return _failure("not_converged", "non-positive compressor power in solution")

    ordered: list[TespyStatePoint] = [_point(1, "evap_outlet", ev_outlet)]
    roles_by_id: dict[int, str] = {1: "evap_outlet"}
    for k in range(1, n + 1):
        ordered.append(_point(2 * k, f"comp{k}_discharge", comp_outlets[k - 1]))
        roles_by_id[2 * k] = f"comp{k}_discharge"
        if k < n:
            ordered.append(_point(2 * k + 1, f"intercooler{k}_outlet", ico_outlets[k - 1]))
            roles_by_id[2 * k + 1] = f"intercooler{k}_outlet"
    ordered.append(_point(2 * n + 1, "cond_outlet", cond_outlet))
    ordered.append(_point(n_points, "evap_inlet", after_valve))
    points = tuple(ordered)

    # Garde post-résolution (helper commun) : une aspiration de
    # compresseur liquide — branche fautive mesurée quand une sortie
    # d'échangeur est spécifiée en température juste sous Tsat —
    # rejette la solution entière, sans nombre.
    inlet_roles = frozenset({"evap_outlet", *(f"intercooler{k}_outlet" for k in range(1, n))})
    bad_inlet = liquid_compressor_inlet(points, inlet_roles)
    if bad_inlet is not None:
        comp_no = 1 if bad_inlet.role == "evap_outlet" else int(bad_inlet.role.removeprefix("intercooler").removesuffix("_outlet")) + 1
        return _failure(
            "not_converged",
            f"TESPy solution rejected: compressor-{comp_no} inlet at point "
            f"{bad_inlet.id} is not vapour (x={bad_inlet.x!r}); "
            "liquid suction after solve",
        )
    return TespyNStageResult(
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / power,
        electric_power_W=power,
        condenser_duty_W=abs(cond_heat) * capacity_scale,
        intercooler_duties_W=tuple(-q * capacity_scale for q in ico_heat),
        mass_flow_kg_per_s=float(ev_outlet.m.val) * capacity_scale,
        state_points=points,
    )
