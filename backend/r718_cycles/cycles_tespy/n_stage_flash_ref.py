"""Cascade N-étages de ballons flash ouverts en réseau TESPy.

Le fluide (eau, R718) suit la même boucle que
``cycles/n_stage_flash.py`` : entre chaque paire de compresseurs, le
refoulement du compresseur k et le liquide venant de l'étage
supérieur détendu à P_k se mélangent dans la bouteille k
(composant ``Merge`` TESPy, bilans masse/énergie adiabatiques), dont
le séparateur d'équilibre TESPy (``EquilibriumSeparator``) extrait
la vapeur saturée vers le compresseur k+1 et le liquide saturé vers
la bouteille k−1 (ou l'évaporateur pour k = 1) ; le tout est fermé
par un CycleCloser TESPy. Toute la résolution (bilans par composant,
équations de fluide, solveur non linéaire) est assurée par TESPy ;
ce module ne fait que construire le réseau, imposer les
spécifications aux conditions d'entrée et traduire le verdict du
solveur en statuts explicites.

Boucle : évaporateur -> compresseur 1 -> bouteille 1 -> compresseur
2 -> … -> bouteille N−1 -> compresseur N -> condenseur -> détente
vers la bouteille N−1 -> … -> bouteille 1 -> détente ->
évaporateur.

Points d'état (contigus 1..4N, mêmes rôles que le contrat, dans
l'ordre de la maison) :
    1 evap_outlet (sortie évaporateur) ;
    2 comp1_discharge (sortie compresseur 1, à P_1 imposée si N > 1) ;
    3 cond_outlet (sortie condenseur) ;
    puis tank{N−1}_inlet (liquide du condenseur détendu à P_{N−1}, ou
    evap_inlet si N = 1) et, pour k = N−1 … 1 : tank{k}_liquid_out,
    tank{k}_vapor_out (aspiration compresseur k+1),
    comp{k+1}_discharge, tank{k−1}_inlet / evap_inlet.

Paramètres requis : eta_is (1, sans défaut), n_stages (entier >= 1),
et — si N >= 2 — les pressions intermédiaires explicites
P_int_1_Pa … P_int_{N-1}_Pa (Pa, strictement croissantes). La suite
géométrique par défaut relève de l'enveloppe, qui applique la même
politique que la maison. Pour N = 1 on retrouve le cycle simple,
pour N = 2 le cycle à bouteille à deux étages.

Résolution : le réseau est résolu à un débit de référence de 1 kg/s
sur la boucle basse m1 (imposé en entrée de cycle), puis les débits
et les puissances sont mis à l'échelle linéaire vers la capacité
demandée Q_evap_W (réseau sans géométrie dimensionnée, équations
intensives — même protocole que ``simple_stage_ref``). Les fractions
vapeur des bouteilles ne sont imposées nulle part : elles sortent des
bilans masse/énergie des mélangeurs et séparateurs résolus par le
réseau (débit vapeur de chaque bouteille sur la somme de ses deux
débits entrants/sortants de boucle).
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

TOPOLOGY_ID = "n_stage_flash_tespy_ref"

# Température du point triple de l'eau [K] ; en dessous, pas de liquide.
TRIPLE_POINT_K = 273.16

# Débit de référence imposé en entrée de cycle avant mise à l'échelle [kg/s].
DEBIT_REFERENCE_KG_PER_S = 1.0


@dataclass(frozen=True)
class TespyNStageFlashResult:
    """Résultat du réseau TESPy en cascade : nombres seulement si ok."""

    status: Status
    reason: str | None
    cop: float | None
    electric_power_W: float | None
    condenser_duty_W: float | None
    mass_flows_kg_per_s: tuple[float, ...] | None
    flash_vapour_fractions: tuple[float, ...] | None
    state_points: tuple[TespyStatePoint, ...]


def _failure(status: Status, reason: str) -> TespyNStageFlashResult:
    """Résultat en échec : statut et raison, aucun nombre (règle n°5)."""
    return TespyNStageFlashResult(
        status=status,
        reason=reason,
        cop=None,
        electric_power_W=None,
        condenser_duty_W=None,
        mass_flows_kg_per_s=None,
        flash_vapour_fractions=None,
        state_points=(),
    )


def run_n_stage_flash_tespy(
    conditions: Conditions,
    params: Mapping[str, float],
) -> TespyNStageFlashResult:
    """Résout la cascade de bouteilles flash à N étages avec un réseau TESPy.

    Rôle :
        Construire le Network TESPy de la cascade (évaporateur,
        N compresseurs entrecoupés de N−1 bouteilles — mélangeur
        adiabatique et séparateur d'équilibre — condenseur, valves de
        détente en cascade vers les bouteilles et l'évaporateur,
        fermé par un CycleCloser), imposer les spécifications
        (vapeur saturée en sortie d'évaporateur, pressions
        intermédiaires P_k en sortie des compresseurs k < N —
        propagées à chaque bouteille par les égalités de pression
        des nœuds — liquide saturé en sortie de condenseur, débit de
        référence 1 kg/s sur la boucle basse, rendement isentropique
        commun), résoudre par le solveur TESPy sans aucun calcul de
        cycle maison, gardes post-résolution (aspirations vapeur et
        phases des sorties de chaque bouteille), puis mettre débits
        et puissances à l'échelle linéaire de la capacité demandée.

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        params : eta_is (1, requis, dans (0, 1], sans défaut),
        n_stages (entier >= 1, requis), P_int_1_Pa …
        P_int_{N-1}_Pa (Pa, requis si N >= 2, interdits si N = 1,
        finis strictement positifs et strictement croissants).

    Sorties (unités) :
        TespyNStageFlashResult (SI) : COP électrique, puissance
        totale des compresseurs (W), chaleur rejetée au condenseur
        (W, positive), débits de boucle m1…mN (kg/s, tuple de N
        valeurs), fractions vapeur des bouteilles (1, tuple de N−1
        valeurs issues des bilans du réseau et non imposées ; tuple
        vide si N = 1), 4N points d'état. Débits et puissances sont
        les valeurs de référence multipliées par le facteur
        ``Q_evap_W / Q_ref`` ; le COP et les fractions sont intensifs.

    Équations :
        Celles des composants TESPy : bilans masse/énergie des
        mélangeurs (adiabatiques) et des séparateurs d'équilibre
        (sorties saturées liquide/vapeur à la pression d'entrée), des
        autres composants ; valves isenthalpiques, compresseurs à
        eta_s constant, échangeurs à pr=1, propriétés du fluide par
        TESPy (CoolProp en interne). COP = Q_evaporateur / somme des
        puissances compresseur (grandeurs TESPy).

    Hypothèses :
        Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
        condenseur en liquide saturé (T_cond, x=0) ; pressions
        intermédiaires imposées (aucune perte dans les bouteilles,
        égalités de pression des composants de nœud) ; bouteilles =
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
        ``cycles/n_stage_flash_tespy.py`` enregistrée dans
        TOPOLOGIES. Rendement constant sans carte ; validité de
        l'échelle linéaire limitée à l'absence de composant
        dimensionné dans le réseau (même remarque que les autres
        constructions du paquet). Aucune borne haute sur N ici (la
        maison n'en impose pas ; la couche API borne les ressources).
        Les bornes fines de faisabilité (pressions strictement entre
        les saturations, bilans de bouteilles, débits positifs)
        relèvent de l'enveloppe, qui applique la même politique que
        la maison.

    Statuts :
        infeasible si un paramètre requis manque, si eta_is est hors
        (0, 1], si n_stages n'est pas un entier >= 1, si les pressions
        intermédiaires sont incomplètes, interdites (N = 1), non
        finies, non positives ou non croissantes, si Q_evap <= 0 ou si
        T_cond <= T_evap ; out_of_domain si T_evap est sous le point
        triple ; not_converged si le solveur TESPy échoue ou ne
        converge pas, ou si une aspiration de compresseur n'est pas
        de la vapeur ou une sortie de bouteille n'est pas dans sa
        phase attendue après résolution (gardes communes du module
        ``intercooler_common`` ; raison explicite, aucun nombre).
        Les types faux des paramètres lèvent TypeError.

    Références :
        ``cycles/n_stage_flash.py`` (même physique, référence de
        parité) ; ``cycles_tespy/two_stage_flash_ref.py`` (cas N = 2) ;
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
    condenser = SimpleHeatExchanger("condenser")
    compressors = [Compressor(f"compressor {k}") for k in range(1, n + 1)]
    mixers = [Merge(f"tank {k} mixer", num_in=2) for k in range(1, n)]
    separators = [EquilibriumSeparator(f"flash tank {k}") for k in range(1, n)]
    # Valves de descente : la valve k reçoit le liquide du séparateur k
    # et le détend vers la bouteille k−1 (closer pour k = 1) ; la valve
    # haute détend le liquide condenseur vers la bouteille N−1 (ou
    # directement vers l'évaporateur si N = 1).
    down_valves = [Valve(f"tank {k} outlet valve") for k in range(1, n)]
    top_valve = Valve("condenser outlet valve")

    n_points = 4 * n
    ev_inlet = Connection(closer, "out1", evaporator, "in1", label=f"{n_points}b")
    ev_outlet = Connection(evaporator, "out1", compressors[0], "in1", label="1")
    cond_outlet = Connection(condenser, "out1", top_valve, "in1", label="3")

    # Connexions indexées par rôle, étiquetées par l'identifiant du
    # point d'état dans l'ordre de la maison (internes : « mix{k} »).
    comp_discharge: dict[int, Connection] = {}
    tank_liquid: dict[int, Connection] = {}
    tank_vapour: dict[int, Connection] = {}
    tank_inlet: dict[int, Connection] = {}
    conns: list[Connection] = [ev_inlet, ev_outlet, cond_outlet]
    if n == 1:
        comp_discharge[1] = Connection(
            compressors[0], "out1", condenser, "in1", label="2"
        )
        evap_inlet_conn = Connection(top_valve, "out1", closer, "in1", label="4")
        conns += [comp_discharge[1], evap_inlet_conn]
    else:
        comp_discharge[1] = Connection(
            compressors[0], "out1", mixers[0], "in1", label="2"
        )
        conns.append(comp_discharge[1])
        for k in range(1, n):
            mixed = Connection(
                mixers[k - 1], "out1", separators[k - 1], "in1", label=f"mix{k}"
            )
            tank_liquid[k] = Connection(
                separators[k - 1], "out1", down_valves[k - 1], "in1", label=f"tank{k}liq"
            )
            tank_vapour[k] = Connection(
                separators[k - 1], "out2", compressors[k], "in1", label=f"tank{k}vap"
            )
            conns += [mixed, tank_liquid[k], tank_vapour[k]]
            if k < n - 1:
                comp_discharge[k + 1] = Connection(
                    compressors[k], "out1", mixers[k], "in1", label=f"comp{k + 1}dis"
                )
            else:
                comp_discharge[n] = Connection(
                    compressors[n - 1], "out1", condenser, "in1", label=f"comp{n}dis"
                )
            conns.append(comp_discharge[k + 1])
        tank_inlet[n - 1] = Connection(
            top_valve, "out1", mixers[n - 2], "in2", label=f"tank{n - 1}in"
        )
        conns.append(tank_inlet[n - 1])
        for k in range(2, n):
            tank_inlet[k - 1] = Connection(
                down_valves[k - 1], "out1", mixers[k - 2], "in2", label=f"tank{k - 1}in"
            )
            conns.append(tank_inlet[k - 1])
        evap_inlet_conn = Connection(
            down_valves[0], "out1", closer, "in1", label="evin"
        )
        conns.append(evap_inlet_conn)
    network.add_conns(*conns)
    # Pas de différences finies commun à toutes les constructions du dépôt,
    # imposé sur toutes les connexions avant la première résolution.
    set_mass_flow_fd_step(network)

    ev_outlet.set_attr(T=conditions.T_evap_K, x=1.0, fluid={"water": 1.0})
    cond_outlet.set_attr(T=conditions.T_cond_K, x=0.0)
    # Pressions intermédiaires imposées en sortie des compresseurs
    # k < N : les égalités de pression des mélangeurs et séparateurs
    # les propagent à chaque bouteille — aucune pression n'est
    # réimposée sur les connexions internes des bouteilles.
    for k in range(1, n):
        comp_discharge[k].set_attr(p=pressures[k - 1])
    for comp in compressors:
        comp.set_attr(eta_s=eta_is)
    # Résolution au débit de référence sur la boucle basse m1 : les
    # débits des boucles supérieures (donc les répartitions des
    # bouteilles) sortent des bilans du réseau, sans imposition.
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

    # Points dans l'ordre de la maison (1..4N).
    ordered: list[TespyStatePoint] = [
        _point(1, "evap_outlet", ev_outlet),
        _point(2, "comp1_discharge", comp_discharge[1]),
        _point(3, "cond_outlet", cond_outlet),
    ]
    if n == 1:
        ordered.append(_point(4, "evap_inlet", evap_inlet_conn))
    else:
        ordered.append(_point(4, f"tank{n - 1}_inlet", tank_inlet[n - 1]))
        next_id = 5
        for k in range(n - 1, 0, -1):
            ordered.append(_point(next_id, f"tank{k}_liquid_out", tank_liquid[k]))
            ordered.append(_point(next_id + 1, f"tank{k}_vapor_out", tank_vapour[k]))
            ordered.append(_point(next_id + 2, f"comp{k + 1}_discharge", comp_discharge[k + 1]))
            if k > 1:
                ordered.append(_point(next_id + 3, f"tank{k - 1}_inlet", tank_inlet[k - 1]))
            else:
                ordered.append(_point(next_id + 3, "evap_inlet", evap_inlet_conn))
            next_id += 4
    points = tuple(ordered)

    # Gardes post-résolution (helpers communs) : aspirations de
    # compresseur vapeur et phases des sorties de chaque bouteille —
    # toute violation rejette la solution entière, sans nombre.
    inlet_roles = frozenset(
        {"evap_outlet", *(f"tank{k}_vapor_out" for k in range(1, n))}
    )
    bad_inlet = liquid_compressor_inlet(points, inlet_roles)
    if bad_inlet is not None:
        if bad_inlet.role == "evap_outlet":
            comp_no = 1
        else:
            comp_no = int(bad_inlet.role.removeprefix("tank").removesuffix("_vapor_out")) + 1
        return _failure(
            "not_converged",
            f"TESPy solution rejected: compressor-{comp_no} inlet at point "
            f"{bad_inlet.id} is not vapour (x={bad_inlet.x!r}); "
            "liquid suction after solve",
        )
    bad_outlet = unexpected_flash_outlet(
        points,
        liquid_roles=frozenset({f"tank{k}_liquid_out" for k in range(1, n)}),
        vapour_roles=frozenset({f"tank{k}_vapor_out" for k in range(1, n)}),
    )
    if bad_outlet is not None:
        tank_no = int(
            bad_outlet.role.removeprefix("tank").split("_")[0]
        )
        phase = "liquid" if bad_outlet.role.endswith("liquid_out") else "vapour"
        return _failure(
            "not_converged",
            f"TESPy solution rejected: flash-tank {tank_no} {phase} outlet at point "
            f"{bad_outlet.id} has unexpected phase (x={bad_outlet.x!r}); "
            "unexpected flash outlet phase after solve",
        )

    # Échelle linéaire : le réseau a été résolu au débit de référence
    # de la boucle basse, débits et puissances sont proportionnels à
    # la capacité demandée.
    q_ref = float(evaporator.Q.val)
    comp_powers = tuple(float(c.P.val) for c in compressors)
    cond_heat = float(condenser.Q.val)
    flows_ref = [float(ev_outlet.m.val)] + [
        float(tank_vapour[k].m.val) for k in range(1, n)
    ]
    if (
        not math.isfinite(q_ref)
        or q_ref <= 0.0
        or not all(math.isfinite(v) for v in comp_powers)
        or not math.isfinite(cond_heat)
        or not all(math.isfinite(v) for v in flows_ref)
        or any(
            flows_ref[k - 1] + flows_ref[k] <= 0.0 for k in range(1, n)
        )
    ):
        return _failure(
            "not_converged", "non-finite or non-positive duty in extracted solution"
        )
    capacity_scale = conditions.Q_evap_W / q_ref
    power = sum(comp_powers) * capacity_scale
    if power <= 0.0:
        return _failure("not_converged", "non-positive compressor power in solution")
    return TespyNStageFlashResult(
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / power,
        electric_power_W=power,
        condenser_duty_W=abs(cond_heat) * capacity_scale,
        mass_flows_kg_per_s=tuple(v * capacity_scale for v in flows_ref),
        flash_vapour_fractions=tuple(
            flows_ref[k] / (flows_ref[k - 1] + flows_ref[k]) for k in range(1, n)
        ),
        state_points=points,
    )
