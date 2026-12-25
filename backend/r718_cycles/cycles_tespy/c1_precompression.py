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
en entrée de cycle, pr=1 sur les échangeurs, rendement eta_is (compresseur),
éjecteur sélectionnable dans le registre TESPy (HEM à pression constante
par défaut : eta_nozzle/eta_mix/eta_diffuser ; Elbel 0D : eta), pump_pr>1
et pump_eta_s (pompe primaire). Le paquet ``cycles`` sert le cycle
``ejector_expansion`` enregistré par l'enveloppe
``cycles/ejector_expansion_tespy.py`` adossée à ce réseau. La pression de décharge ``p_d`` de l'éjecteur est un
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

from r718_cycles.components.ejector_tespy import (
    DEFAULT_TESPY_EJECTOR_MODEL_ID,
    ELBEL_0D_MODEL_ID as _ELBEL_MODEL_ID,
    EjectorBase,
    Elbel0DEjector,
    get_tespy_ejector_component,
)
from r718_cycles.cycles_tespy.fd_steps import set_mass_flow_fd_step
from r718_cycles.props import PropertyDomainError, backend_for_fluid
from r718_cycles.types import Conditions, Status

# Température du point triple de l'eau [K] ; en dessous, pas de liquide.
TRIPLE_POINT_K = 273.16

# Débit de référence imposé en entrée de cycle avant mise à l'échelle [kg/s].
DEBIT_REFERENCE_KG_PER_S = 1.0

# Rendements (0, 1] : compresseur, éjecteur HEM, pompe primaire.
_ETA_PARAMS = ("eta_is", "eta_nozzle", "eta_mix", "eta_diffuser", "pump_eta_s")


@dataclass(frozen=True)
class C1ValveNetwork:
    """Réseau TESPy V1 assemblé (non résolu) et références typées des objets."""

    network: Network
    ejector: EjectorBase
    evaporator: SimpleHeatExchanger
    compressor: Compressor
    condenser: SimpleHeatExchanger
    pump: Pump
    conns: dict[str, Connection]


def _real_float(name: str, value: object) -> float:
    """Convertit en float fini ; TypeError si bool/non-réel, ValueError si non fini."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite, got {result!r}")
    return result


def _resolve_ejector_class(ejector_model: str | type[EjectorBase]) -> type[EjectorBase]:
    """Résout la classe TESPy d'éjecteur depuis le registre ou une sous-classe."""
    if isinstance(ejector_model, str):
        return get_tespy_ejector_component(ejector_model)
    if isinstance(ejector_model, type) and issubclass(ejector_model, EjectorBase):
        return ejector_model
    raise TypeError(
        f"ejector_model must be a str or EjectorBase subclass, got {type(ejector_model).__name__}"
    )


def _validate_ejector_params(
    ejector_cls: type[EjectorBase], params: Mapping[str, object]
) -> dict[str, float]:
    """Vérifie présence et bornes des paramètres requis du composant éjecteur (miroir V2)."""
    is_elbel = issubclass(ejector_cls, Elbel0DEjector)
    bounds = "[0, 1]" if is_elbel else "(0, 1]"
    validated: dict[str, float] = {}
    for name in ejector_cls._REQUIRED_PARAMS:
        if name not in params:
            raise ValueError(f"missing required ejector parameter: {name}")
        val = _real_float(name, params[name])
        if not ((0.0 <= val) if is_elbel else (0.0 < val)) or val > 1.0:
            raise ValueError(f"ejector parameter {name} must lie in {bounds}, got {val!r}")
        validated[name] = val
    return validated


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


def build_c1_valve_network(
    conditions: Conditions,
    *,
    ejector_model: str | type[EjectorBase] = DEFAULT_TESPY_EJECTOR_MODEL_ID,
    ejector_params: Mapping[str, float],
    eta_is: float,
    pump_pr: float,
    pump_eta_s: float,
    fluid: str = "water",
) -> C1ValveNetwork:
    """Construit le réseau TESPy V1 (retour par détente) sans résoudre.

    Rôle :
        Assembler le Network TESPy de la variante V1 avec le composant
        éjecteur sélectionné dans le registre TESPy (HEM à pression
        constante par défaut, Elbel 0D en option), les états saturés
        imposés aux échangeurs, le débit de référence en entrée de
        cycle et les rendements fournis. La pression de décharge de
        l'éjecteur reste un résultat du réseau résolu.

    Entrées (unités) :
        ``conditions`` (T_evap_K, T_cond_K en K) ; ``ejector_model``
        (identifiant du registre TESPy ou sous-classe ``EjectorBase``) ;
        ``ejector_params`` (paramètres du composant : ``eta_nozzle``,
        ``eta_mix``, ``eta_diffuser`` pour le HEM, ``eta`` pour Elbel) ;
        ``eta_is`` et ``pump_eta_s`` (1, dans (0, 1]) ; ``pump_pr``
        (1, fini strictement supérieur à 1).

    Sorties (unités) :
        ``C1ValveNetwork`` : réseau non résolu, éjecteur et connexions
        typées (clés ``ev_in``, ``ev_out``, ``ej_out``, ``sep_vapor``,
        ``comp_out``, ``cond_out``, ``pump_out``, ``sep_liquid``,
        ``valve_out``).

    Équations :
        Celles des composants TESPy assemblés ; aucune résolution ici.

    Hypothèses :
        Celles du module : sorties saturées aux échangeurs, ``pr`` = 1
        sur les échangeurs, débit de référence de 1 kg/s en ``ev_in``,
        pompe primaire à ``pr`` et ``eta_s`` imposés.

    Limites :
        Construction seule : la convergence, la garde de seconde loi et
        la mise à l'échelle appartiennent aux fonctions de niveau cycle
        (``run_c1_valve_tespy`` et l'enveloppe ``ejector_expansion``).

    Statuts :
        ``TypeError``/``ValueError`` si un paramètre est d'un type faux,
        non fini, hors bornes, ou si le modèle d'éjecteur est inconnu
        du registre ; les fonctions de niveau cycle traduisent ces
        erreurs en statuts.

    Références :
        ``cycles_tespy/c1_return_pump.py`` (patron du constructeur V2) ;
        ``components/ejector_tespy/registry.py``.
    """
    ejector_cls = _resolve_ejector_class(ejector_model)
    clean_ejector_params = _validate_ejector_params(ejector_cls, ejector_params)
    eta_is_val = _real_float("eta_is", eta_is)
    pump_pr_val = _real_float("pump_pr", pump_pr)
    pump_eta_val = _real_float("pump_eta_s", pump_eta_s)
    for name, val in (("eta_is", eta_is_val), ("pump_eta_s", pump_eta_val)):
        if not (0.0 < val <= 1.0):
            raise ValueError(f"{name} must lie in (0, 1], got {val!r}")
    if pump_pr_val <= 1.0:
        raise ValueError(f"pump_pr must be strictly greater than 1, got {pump_pr_val!r}")
    if not (conditions.T_cond_K > conditions.T_evap_K):
        raise ValueError(
            f"T_cond_K ({conditions.T_cond_K!r}) must exceed T_evap_K ({conditions.T_evap_K!r})"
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
    ejector = ejector_cls("ejector")
    separator = EquilibriumSeparator("separator")
    compressor = Compressor("compressor")
    condenser = SimpleHeatExchanger("condenser")
    pump = Pump("motive pump")
    valve = Valve("return valve")

    conns = {
        "ev_in": Connection(closer, "out1", evaporator, "in1", label="ev_in"),
        "ev_out": Connection(evaporator, "out1", ejector, "in2", label="ev_out"),
        "ej_out": Connection(ejector, "out1", separator, "in1", label="ej_out"),
        "sep_vapor": Connection(separator, "out2", compressor, "in1", label="sep_vapor"),
        "comp_out": Connection(compressor, "out1", condenser, "in1", label="comp_out"),
        "cond_out": Connection(condenser, "out1", pump, "in1", label="cond_out"),
        "pump_out": Connection(pump, "out1", ejector, "in1", label="pump_out"),
        "sep_liquid": Connection(separator, "out1", valve, "in1", label="sep_liquid"),
        "valve_out": Connection(valve, "out1", closer, "in1", label="valve_out"),
    }
    network.add_conns(*conns.values())
    # Pas de différences finies commun à toutes les constructions du dépôt.
    set_mass_flow_fd_step(network)

    conns["ev_out"].set_attr(
        T=conditions.T_evap_K, x=1.0, fluid={backend_for_fluid(fluid).fluid: 1.0}
    )
    conns["cond_out"].set_attr(T=conditions.T_cond_K, x=0.0)
    # Résolution au débit de référence : capacité et puissances suivent
    # ensuite par échelle linéaire (voir le docstring du module).
    conns["ev_in"].set_attr(m=DEBIT_REFERENCE_KG_PER_S)
    evaporator.set_attr(pr=1.0)  # aucune perte de pression (hypothèse maison)
    condenser.set_attr(pr=1.0)
    compressor.set_attr(eta_s=eta_is_val)
    ejector.set_attr(**clean_ejector_params)
    # pr>1 exigé : à pr=1 la montée d'enthalpie s'annule et le post-traitement
    # TESPy (Pump._calc_eta) divise par zéro.
    pump.set_attr(pr=pump_pr_val, eta_s=pump_eta_val)

    return C1ValveNetwork(
        network=network, ejector=ejector, evaporator=evaporator,
        compressor=compressor, condenser=condenser, pump=pump, conns=conns,
    )


def run_c1_valve_tespy(
    conditions: Conditions,
    params: Mapping[str, float],
    *,
    ejector_model: str = DEFAULT_TESPY_EJECTOR_MODEL_ID,
    fluid: str = "water",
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
        params, tous requis : eta_is, pump_eta_s (1, dans (0, 1]) ;
        pump_pr (1, réel strictement supérieur à 1 — fixture C1 1,05
        # TODO: verify source ; à pr=1 le post-traitement TESPy divise
        par zéro) ; rendements de l'éjecteur sélectionné : eta_nozzle,
        eta_mix, eta_diffuser (1, dans (0, 1]) pour le modèle par défaut
        ``hem_constant_pressure``, ou ``eta_elbel`` (1, dans [0, 1])
        pour ``elbel_0d`` (argument ``ejector_model``).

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
        Construction interne du solveur TESPy : le cycle enregistré
        ``ejector_expansion`` passe par l'enveloppe
        ``cycles/ejector_expansion_tespy.py`` adossée au constructeur
        public ``build_c1_valve_network``. Variante V1 uniquement —
        ni la variante repompage (V2) ni la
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
    is_elbel = ejector_model == _ELBEL_MODEL_ID
    required_etas = (
        ("eta_is", "pump_eta_s") if is_elbel else _ETA_PARAMS
    )
    for name in required_etas:
        if name not in params:
            return _failure("infeasible", f"missing required parameter: {name}")
        eta = float(params[name])
        if not math.isfinite(eta) or not (0.0 < eta <= 1.0):
            return _failure("infeasible", f"{name} must lie in (0, 1], got {eta!r}")
    if is_elbel:
        if "eta_elbel" not in params:
            return _failure("infeasible", "missing required parameter: eta_elbel")
        eta_elbel = float(params["eta_elbel"])
        if not math.isfinite(eta_elbel) or not (0.0 <= eta_elbel <= 1.0):
            return _failure(
                "infeasible", f"eta_elbel must lie in [0, 1], got {eta_elbel!r}"
            )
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

    ejector_params: dict[str, float] = (
        {"eta": float(params["eta_elbel"])}
        if is_elbel
        else {
            "eta_nozzle": float(params["eta_nozzle"]),
            "eta_mix": float(params["eta_mix"]),
            "eta_diffuser": float(params["eta_diffuser"]),
        }
    )
    built = build_c1_valve_network(
        conditions,
        ejector_model=ejector_model,
        ejector_params=ejector_params,
        eta_is=float(params["eta_is"]),
        pump_pr=pump_pr,
        pump_eta_s=float(params["pump_eta_s"]),
        fluid=backend.fluid,
    )
    network, conns = built.network, built.conns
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
