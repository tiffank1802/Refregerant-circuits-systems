"""Cycle C1 en pré-compression, variante «détente vers l'évaporateur» (V1).

Le réseau reconstruit la boucle du cycle d'expansion à éjecteur maison
(``cycles/ejector_expansion.py``, EERC) en la complétant par la pompe
primaire exigée par la section pré-compression de
``docs/RECOMMANDATION_TESPY.md`` :
l'éjecteur est placé en pré-compression à la sortie de l'évaporateur,
un séparateur à l'équilibre après l'éjecteur n'envoie que la vapeur au
compresseur, le primaire liquide est pompé depuis le condenseur et le
liquide séparé retourne à l'évaporateur par détente (c'est l'alimentation
du cycle ; la variante «repompage vers le condenseur» (V2) n'est pas
encore construite ici).

Boucle (ordre des connexions, identifiants anglais) :
    ev_in -> evaporator -> ev_out (sec de l'éjecteur) ;
    ejector -> ej_out -> separator ;
    separator vapour (sep_vapor) -> compressor -> condenser -> cond_out
    -> motive pump -> pump_out (primaire de l'éjecteur) ;
    separator liquid (sep_liquid) -> return valve -> valve_out -> closer.

Spécifications : vapeur saturée en sortie d'évaporateur (T_evap, x=1),
liquide saturé en sortie de condenseur (T_cond, x=0), débit de référence
en entrée de cycle, pr=1 sur les échangeurs, rendements eta_is (compresseur),
eta_nozzle/eta_mix/eta_diffuser (éjecteur P2b), pump_pr>1 et pump_eta_s
(pompe primaire). La pression de décharge ``p_d`` de l'éjecteur est un
résultat : en V1 l'équation du modèle est la cible de fermeture, ``w`` étant
fermé par la cascade flash/compresseur — ce qui fait émerger l'identité
séparateur (E19) sans l'imposer. ``p_d`` ne peut donc pas être spécifié ici
(le réseau deviendrait sur-déterminé) : c'est la variante V2 qui l'impose.

Résolution : même protocole que ``simple_stage_ref`` — débit de référence
de 1 kg/s (``fd_steps.set_mass_flow_fd_step``), puis échelle linéaire des
débits et puissances vers ``Q_evap_W`` (réseau intensif, aucun composant
dimensionné). Parité visée avec la maison : même fluide, mêmes équations
d'état (TESPy/CoolProp), mêmes rendements.

« C1 » désigne ici la pré-compression de la RECOMMANDATION ; c'est une
autre chose que la ligne « C1 » des chutes de pression de ``docs/ROADMAP.md``.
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
    Pump,
    SimpleHeatExchanger,
    Valve,
)
from tespy.connections import Connection
from tespy.networks import Network

from r718_cycles.components.ejector_tespy import HemConstantPressureEjector
from r718_cycles.cycles_tespy.fd_steps import set_mass_flow_fd_step
from r718_cycles.types import Conditions, Status

# Température du point triple de l'eau [K] ; en dessous, pas de liquide.
TRIPLE_POINT_K = 273.16

# Débit de référence imposé en entrée de cycle avant mise à l'échelle [kg/s].
DEBIT_REFERENCE_KG_PER_S = 1.0

# Rendements (0, 1] : compresseur, éjecteur, pompe primaire.
_ETA_PARAMS = ("eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "pump_eta_s")


@dataclass(frozen=True)
class C1ValveResult:
    """Résultat C1-V1 : aucun nombre tant que status != "ok" (règle n°5)."""

    status: Status
    reason: str | None
    entrainment_ratio: float | None
    discharge_to_evap_pressure_ratio: float | None
    cop: float | None
    evaporator_duty_W: float | None
    compressor_power_W: float | None
    motive_pump_power_W: float | None
    condenser_duty_W: float | None


def _failure(status: Status, reason: str) -> C1ValveResult:
    """Résultat en échec : statut et raison explicites, aucun nombre."""
    return C1ValveResult(
        status=status,
        reason=reason,
        entrainment_ratio=None,
        discharge_to_evap_pressure_ratio=None,
        cop=None,
        evaporator_duty_W=None,
        compressor_power_W=None,
        motive_pump_power_W=None,
        condenser_duty_W=None,
    )


def _build_network(
    conditions: Conditions,
    eta_is: float,
    eta_nozzle: float,
    eta_mix: float,
    eta_diffuser: float,
    pump_pr: float,
    pump_eta_s: float,
) -> tuple[Network, dict[str, Connection]]:
    """Construit (sans résoudre) le réseau V1 ; voir run_c1_valve_tespy."""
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
    ejector = HemConstantPressureEjector("ejector")
    separator = EquilibriumSeparator("separator")
    compressor = Compressor("compressor")
    condenser = SimpleHeatExchanger("condenser")
    pump = Pump("motive pump")
    valve = Valve("return valve")

    ev_in = Connection(closer, "out1", evaporator, "in1", label="ev_in")
    ev_out = Connection(evaporator, "out1", ejector, "in2", label="ev_out")
    ej_out = Connection(ejector, "out1", separator, "in1", label="ej_out")
    sep_vapor = Connection(separator, "out2", compressor, "in1", label="sep_vapor")
    comp_out = Connection(compressor, "out1", condenser, "in1", label="comp_out")
    cond_out = Connection(condenser, "out1", pump, "in1", label="cond_out")
    pump_out = Connection(pump, "out1", ejector, "in1", label="pump_out")
    sep_liquid = Connection(separator, "out1", valve, "in1", label="sep_liquid")
    valve_out = Connection(valve, "out1", closer, "in1", label="valve_out")
    network.add_conns(
        ev_in, ev_out, ej_out, sep_vapor, comp_out, cond_out, pump_out, sep_liquid,
        valve_out,
    )
    # Pas de différences finies commun à toutes les constructions du dépôt.
    set_mass_flow_fd_step(network)

    ev_out.set_attr(T=conditions.T_evap_K, x=1.0, fluid={"water": 1.0})
    cond_out.set_attr(T=conditions.T_cond_K, x=0.0)
    # Résolution au débit de référence : capacité et puissances suivent
    # ensuite par échelle linéaire (voir le docstring du module).
    ev_in.set_attr(m=DEBIT_REFERENCE_KG_PER_S)
    evaporator.set_attr(pr=1.0)  # aucune perte de pression (hypothèse maison)
    condenser.set_attr(pr=1.0)
    compressor.set_attr(eta_s=eta_is)
    ejector.set_attr(eta_nozzle=eta_nozzle, eta_mix=eta_mix, eta_diffuser=eta_diffuser)
    # pr>1 exigé : à pr=1 la montée d'enthalpie s'annule et le post-traitement
    # TESPy (Pump._calc_eta) divise par zéro.
    pump.set_attr(pr=pump_pr, eta_s=pump_eta_s)

    conns = {
        "ev_in": ev_in,
        "ev_out": ev_out,
        "ej_out": ej_out,
        "sep_vapor": sep_vapor,
        "comp_out": comp_out,
        "cond_out": cond_out,
        "pump_out": pump_out,
        "sep_liquid": sep_liquid,
        "valve_out": valve_out,
    }
    return network, conns


def run_c1_valve_tespy(
    conditions: Conditions, params: Mapping[str, float]
) -> C1ValveResult:
    """Résout le cycle C1-V1 (pré-compression, retour par détente) en TESPy.

    Rôle :
        Construire le Network TESPy de la variante V1, imposer les
        spécifications (états saturés aux échangeurs, débit de référence,
        rendements, rapports de pression des échangeurs et de la pompe
        primaire), résoudre sans aucun calcul de cycle maison, puis
        mettre débits et puissances à l'échelle linéaire de la capacité
        demandée. Le taux d'entraînement et le rapport de pression
        d'éjecteur livrés sont ceux du réseau résolu (parité visée avec
        ``run_ejector_expansion``, voir le test de parité C1a).

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        params, tous requis : eta_is, eta_nozzle, eta_mix, eta_diffuser,
        pump_eta_s (1, dans (0, 1]) ; pump_pr (1, réel strictement
        supérieur à 1 — fixture C1 1,05 # TODO: verify source ; à pr=1
        le post-traitement TESPy divise par zéro).

    Sorties (unités) :
        C1ValveResult (SI) : taux d'entraînement w = m_sec/m_pri (1) ;
        rapport de pression d'éjecteur p_d/p_evap (1) ; COP électrique
        (compresseur + pompe primaire, intensif) ; puissance compresseur
        et pompe (W) ; chaleur évaporateur (W, imposée = Q_evap_W) et
        chaleur condenseur rejetée (W, positive) — débits et puissances
        extensives mis à l'échelle de Q_evap_W ; statut + raison.

    Équations :
        Celles des composants TESPy : bilans masse/énergie de chaque
        composant ; éjecteur P2b (HEM) avec sa contrainte de pression de
        décharge adossée au modèle maison, éq. (E3)/(E6)/(E10) ; flash
        du séparateur à l'équilibre (états saturés, égalité de pression,
        bilans) ; l'identité (E19) x_sep = 1/(1+w) émerge des bilans et
        de l'équation du modèle, elle n'est pas imposée ; valve
        isenthalpique ; pompe à pr et eta_s ; échangeurs à pr=1 ;
        compresseur à eta_s. COP = Q_evap / (P_compresseur + P_pompe).

    Hypothèses :
        Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
        condenseur en liquide saturé (T_cond, x=0) ; pr=1 sur les
        échangeurs ; fluide eau pur (R718) ; énergies cinétique et
        potentielle négligées (composants TESPy standards) ; primaire
        pompé depuis le condenseur avec pump_pr>1 (montée imposée par
        le paramètre, pas par une courbe de pompe) ; aucune perte entre
        éjecteur et séparateur ; réseau en unités SI ; résolution au
        débit de référence de 1 kg/s puis échelle linéaire (le réseau
        n'a aucun composant dimensionné — même protocole que
        ``simple_stage_ref``).

    Limites :
        Spike : non enregistré dans TOPOLOGIES, pas exposé par l'API.
        Variante V1 uniquement — ni la variante repompage (V2) ni la
        spécification directe de p_d ne sont couvertes ici. En V1, p_d
        est un résultat du réseau : le test de seuils « à rapport de
        pression 1,3 » ne s'applique qu'à V2 (arbitrage C1/D2). Pas de
        valeurs initiales dédiées (à venir) ; les points d'état ne sont
        pas exposés dans le résultat.

    Statuts :
        infeasible si un paramètre requis manque, si un rendement est
        hors (0, 1], si pump_pr <= 1 ou non fini, si Q_evap <= 0 ou si
        T_cond <= T_evap ; out_of_domain si T_evap est sous le point
        triple ; not_converged si le solveur TESPy échoue, ne converge
        pas, ou si la solution extraite est non finie / à débit primaire
        non positif (raison = message, aucun nombre masqué).
        Les types faux des paramètres lèvent TypeError.

    Références :
        docs/RECOMMANDATION_TESPY.md (pré-compression, retour du
        liquide séparé) ; cycles/ejector_expansion.py (EERC maison,
        source de la parité) ; docs/ejector_model.md (E3, E6, E10, E19).
    """
    for key, value in params.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(
                f"parameter {key!r} must be a real number, got {type(value).__name__}"
            )
    for name in _ETA_PARAMS:
        if name not in params:
            return _failure("infeasible", f"missing required parameter: {name}")
        eta = float(params[name])
        if not math.isfinite(eta) or not (0.0 < eta <= 1.0):
            return _failure("infeasible", f"{name} must lie in (0, 1], got {eta!r}")
    if "pump_pr" not in params:
        return _failure("infeasible", "missing required parameter: pump_pr")
    pump_pr = float(params["pump_pr"])
    if not math.isfinite(pump_pr) or pump_pr <= 1.0:
        return _failure(
            "infeasible",
            f"pump_pr must be a finite number greater than 1, got {pump_pr!r}",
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

    network, conns = _build_network(
        conditions,
        eta_is=float(params["eta_is"]),
        eta_nozzle=float(params["eta_nozzle"]),
        eta_mix=float(params["eta_mix"]),
        eta_diffuser=float(params["eta_diffuser"]),
        pump_pr=pump_pr,
        pump_eta_s=float(params["pump_eta_s"]),
    )
    try:
        network.solve(mode="design")
    except Exception as exc:  # tout échec TESPy devient un statut, jamais un nombre
        return _failure("not_converged", f"TESPy solve failed: {exc}")
    if not network.converged:
        return _failure("not_converged", "TESPy solver did not converge")

    def _si(label: str, prop: str) -> float:
        return float(getattr(conns[label], prop).val)

    m_pri = _si("pump_out", "m")  # primaire (motive) de l'éjecteur
    m_sec = _si("ev_out", "m")  # secondaire = débit évaporateur
    if not math.isfinite(m_pri) or m_pri <= 0.0 or not math.isfinite(m_sec):
        return _failure("not_converged", "non-physical mass flow in solution")
    entrainment_ratio = m_sec / m_pri
    discharge_ratio = _si("ej_out", "p") / _si("ev_out", "p")

    # Grandeurs intensives du réseau de référence (1 kg/s), avant échelle.
    evaporator_duty = m_sec * (_si("ev_out", "h") - _si("ev_in", "h"))
    compressor_power = _si("comp_out", "m") * (
        _si("comp_out", "h") - _si("sep_vapor", "h")
    )
    pump_power = m_pri * (_si("pump_out", "h") - _si("cond_out", "h"))
    condenser_duty_signed = _si("cond_out", "m") * (
        _si("cond_out", "h") - _si("comp_out", "h")
    )
    electric_power = compressor_power + pump_power
    scalars = (
        evaporator_duty, compressor_power, pump_power, condenser_duty_signed,
        electric_power, entrainment_ratio, discharge_ratio,
    )
    if not all(math.isfinite(v) for v in scalars):
        return _failure("not_converged", "non-finite value in extracted solution")
    if evaporator_duty <= 0.0 or electric_power <= 0.0:
        return _failure(
            "not_converged",
            "non-physical duty or power sign in extracted solution",
        )

    # Échelle linéaire vers la capacité demandée (protocole simple_stage_ref).
    capacity_scale = conditions.Q_evap_W / evaporator_duty
    return C1ValveResult(
        status="ok",
        reason=None,
        entrainment_ratio=entrainment_ratio,
        discharge_to_evap_pressure_ratio=discharge_ratio,
        cop=conditions.Q_evap_W / (electric_power * capacity_scale),
        evaporator_duty_W=conditions.Q_evap_W,
        compressor_power_W=compressor_power * capacity_scale,
        motive_pump_power_W=pump_power * capacity_scale,
        condenser_duty_W=abs(condenser_duty_signed) * capacity_scale,
    )
