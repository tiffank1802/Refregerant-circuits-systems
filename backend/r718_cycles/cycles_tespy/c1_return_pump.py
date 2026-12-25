"""Cycle C1 en pré-compression, variante «repompage vers le condenseur» (V2).

Le réseau assemble le cycle en pré-compression à éjecteur de
``docs/RECOMMANDATION_TESPY.md`` avec retour du liquide séparé par
repompage vers le condenseur (V2) : l'éjecteur aspire la vapeur
d'évaporateur, refoule à la pression imposée ``p_d`` dans un séparateur
à l'équilibre ; la vapeur séparée est comprimée jusqu'au condenseur et
le liquide séparé est repompé jusqu'au condenseur où les deux flux se
réunissent et sortent en liquide saturé à ``T_cond``. Le débit condensé
est ensuite partagé entre la pompe motrice de l'éjecteur et
l'alimentation détendue de l'évaporateur.

Boucle (ordre des connexions, identifiants anglais) :
    ev_in -> evaporator -> ev_out (aspiration de l'éjecteur) ;
    pump_out (primaire) + ev_out -> ejector -> ej_out -> separator ;
    sep_vapor -> compressor -> comp_out -> condenser merge ;
    sep_liquid -> return pump -> ret_pump_out -> condenser merge ;
    cond_in -> condenser -> cond_out -> splitter ;
    motive_in -> motive pump -> pump_out ;
    evap_feed -> cycle closer -> closer_out -> evap feed valve -> ev_in.

Le modèle d'éjecteur est un paramètre explicite du constructeur de
réseau (``build_c1_return_pump_network``), résolu dans le registre
``TESPY_EJECTOR_COMPONENTS`` (par exemple ``elbel_0d`` ou
``hem_constant_pressure``). En V2, la pression de décharge ``p_d`` est
imposée par l'appelant (strictement entre ``p_evap`` et ``p_cond``) et
l'équation du modèle d'éjecteur ferme le degré de liberté restant (taux
d'entraînement ``w``). La variante V1 (``c1_precompression.py``,
retour par détente, ``p_d`` résultat) reste la référence de parité.

Résolution : valeurs initiales TESPy simples par défaut (pas d'amorce
dédiée à ce stade), pas de différences finies commun
(``fd_steps.set_mass_flow_fd_step``), résolution au débit secondaire de
référence de 1 kg/s puis échelle linéaire des débits et puissances vers
``Q_evap_W`` (réseau intensif, aucun composant dimensionné).

« C1 » désigne ici la pré-compression de la RECOMMANDATION ; c'est une
autre chose que la ligne « C1 » des chutes de pression de
``docs/ROADMAP.md``.
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping
from dataclasses import dataclass, field

from tespy.components import (
    Compressor,
    CycleCloser,
    EquilibriumSeparator,
    Merge,
    Pump,
    SimpleHeatExchanger,
    Splitter,
    Valve,
)
from tespy.connections import Connection
from tespy.networks import Network

from r718_cycles.components.ejector_tespy import (
    EjectorBase,
    EjectorModelDomainError,
    Elbel0DEjector,
    get_tespy_ejector_component,
)
from r718_cycles.cycles_tespy.c1_precompression import (
    DEBIT_REFERENCE_KG_PER_S,
    TRIPLE_POINT_K,
)
from r718_cycles.cycles_tespy.c1_states import build_c1_v2_state_points
from r718_cycles.cycles_tespy.fd_steps import set_mass_flow_fd_step
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import Conditions, StatePoint, Status

# Tolérance relative de la garde de seconde loi au niveau du cycle V2.
_SECOND_LAW_REL_TOL = 1e-9
_SCALAR_PARAMS = (
    "eta_is",
    "pump_pr",
    "pump_eta_s",
    "return_pump_eta_s",
    "discharge_to_evap_pressure_ratio",
)


@dataclass(frozen=True)
class C1ReturnPumpNetwork:
    """Réseau TESPy V2 assemblé (non résolu) et références typées des objets."""

    network: Network
    ejector: EjectorBase
    evaporator: SimpleHeatExchanger
    compressor: Compressor
    condenser: SimpleHeatExchanger
    motive_pump: Pump
    return_pump: Pump
    conns: dict[str, Connection]


@dataclass(frozen=True)
class C1ReturnPumpResult:
    """Résultat C1-V2 : aucun nombre tant que status != "ok" (règle n°5)."""

    status: Status
    reason: str | None
    warnings: tuple[str, ...] = ()
    ejector_model: str | None = None
    entrainment_ratio: float | None = None
    discharge_pressure_Pa: float | None = None
    discharge_to_evap_pressure_ratio: float | None = None
    cop: float | None = None
    evaporator_duty_W: float | None = None
    compressor_power_W: float | None = None
    motive_pump_power_W: float | None = None
    return_pump_power_W: float | None = None
    condenser_duty_W: float | None = None
    diagnostics: dict[str, float] = field(default_factory=dict)
    state_points: tuple[StatePoint, ...] = ()
    mass_flows_kg_per_s: dict[str, float] = field(default_factory=dict)


def _failure(status: Status, reason: str) -> C1ReturnPumpResult:
    """Résultat en échec : statut et raison explicites, aucun nombre (règle n°5)."""
    return C1ReturnPumpResult(status=status, reason=reason)


def _real_float(name: str, value: object) -> float:
    """Convertit en float fini ; lève TypeError pour bool/non-réel, ValueError si non fini."""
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
    raise TypeError(f"ejector_model must be a str or EjectorBase subclass, got {type(ejector_model).__name__}")


def _validate_ejector_params(ejector_cls: type[EjectorBase], params: Mapping[str, object]) -> dict[str, float]:
    """Vérifie la présence et les bornes des paramètres requis du modèle d'éjecteur."""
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


def _validate_conditions(conditions: Conditions) -> tuple[float, float, float]:
    """Valide que T_evap_K, T_cond_K et Q_evap_W sont des réels finis."""
    return (
        _real_float("T_evap_K", conditions.T_evap_K),
        _real_float("T_cond_K", conditions.T_cond_K),
        _real_float("Q_evap_W", conditions.Q_evap_W),
    )


def _validate_conditions_and_scalars(
    conditions: Conditions, scalars: Mapping[str, object]
) -> tuple[dict[str, float], float]:
    """Valide conditions, rendements et ratios ; retourne (scalaires normalisés, p_d)."""
    t_evap_k, t_cond_k, _ = _validate_conditions(conditions)
    vals = {name: _real_float(name, scalars[name]) for name in _SCALAR_PARAMS}
    for name in ("eta_is", "pump_eta_s", "return_pump_eta_s"):
        if not (0.0 < vals[name] <= 1.0):
            raise ValueError(f"{name} must lie in (0, 1], got {vals[name]!r}")
    if vals["pump_pr"] <= 1.0:
        raise ValueError(f"pump_pr must be strictly greater than 1, got {vals['pump_pr']!r}")
    if vals["discharge_to_evap_pressure_ratio"] <= 1.0:
        raise ValueError("discharge_to_evap_pressure_ratio must be strictly greater than 1")
    if t_cond_k <= t_evap_k:
        raise ValueError(f"T_cond_K ({t_cond_k!r}) must exceed T_evap_K ({t_evap_k!r})")
    if t_evap_k < TRIPLE_POINT_K:
        raise ValueError(f"T_evap_K={t_evap_k!r} is below the water triple point")
    p_evap, p_cond = DEFAULT_BACKEND.saturation_pressure(t_evap_k), DEFAULT_BACKEND.saturation_pressure(t_cond_k)
    p_d = vals["discharge_to_evap_pressure_ratio"] * p_evap
    if not math.isfinite(p_d) or p_d <= p_evap or p_d >= p_cond:
        raise ValueError(
            f"imposed ejector discharge pressure p_d={p_d!r} Pa must lie strictly "
            f"between p_evap={p_evap!r} Pa and p_cond={p_cond!r} Pa"
        )
    return vals, p_d


def build_c1_return_pump_network(
    conditions: Conditions,
    *,
    ejector_model: str | type[EjectorBase],
    ejector_params: Mapping[str, float],
    eta_is: float,
    pump_pr: float,
    pump_eta_s: float,
    return_pump_eta_s: float,
    discharge_to_evap_pressure_ratio: float,
) -> C1ReturnPumpNetwork:
    """Construit le réseau TESPy V2 (repompage vers le condenseur) sans résoudre.

    Rôle :
        Assembler le Network TESPy de la variante V2 (séparateur à
        l'équilibre, compresseur, pompe de retour vers le condenseur,
        mélange et partage du débit condensé, détente d'alimentation
        évaporateur) en choisissant librement le modèle d'éjecteur
        enregistré par son identifiant (``TESPY_EJECTOR_COMPONENTS``)
        ou sa sous-classe ``EjectorBase``, puis imposer ``p_d`` et les
        rendements requis. Les références typées des composants et
        connexions sont conservées dans l'objet retourné (le Network
        TESPy n'expose pas de tables d'objets directes).

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K, T_cond_K > T_evap_K,
        T_evap_K >= point triple) ;
        ejector_model (str enregistré dans ``TESPY_EJECTOR_COMPONENTS``
        — par ex. ``elbel_0d`` ou ``hem_constant_pressure`` — ou
        sous-classe concrète de ``EjectorBase``) ;
        ejector_params (Mapping[str, float], 1 : paramètres requis du
        modèle choisi — ``eta`` dans [0, 1] pour Elbel ;
        ``eta_nozzle``, ``eta_mix``, ``eta_diffuser`` dans (0, 1] pour
        HEM) ;
        eta_is (1, compresseur, dans (0, 1]) ;
        pump_pr (1, pompe primaire motrice, fini strictement > 1) ;
        pump_eta_s (1, pompe primaire motrice, dans (0, 1]) ;
        return_pump_eta_s (1, pompe de retour du liquide séparé vers
        le condenseur, dans (0, 1]) ;
        discharge_to_evap_pressure_ratio (1, rapport ``p_d / p_evap``
        imposé, fini strictement > 1 et tel que ``p_d < p_cond``).

    Sorties (unités) :
        C1ReturnPumpNetwork : ``network`` (unités SI : K, Pa, J/kg, W,
        kg/s), composants TESPy typés et dictionnaire ``conns`` des 13
        connexions (étiquettes uniques en anglais).

    Équations :
        Celles des composants TESPy : bilans de masse et d'énergie de
        chaque composant ; modèle d'éjecteur choisi (résidu de pression
        ou corrélation Elbel 0D en forme produit) qui ferme ``w`` à
        ``p_d`` imposée ; séparateur à l'équilibre ; compresseur à
        ``eta_s`` ; pompe motrice à ``pr`` et ``eta_s`` ; pompe de
        retour à ``eta_s`` refoulant à ``p_cond`` (l'égalité de
        pression du mélange et du condenseur ferme ``p_ret_out =
        p_cond`` sans surdéterminer) ; détendeur isenthalpique ;
        échangeurs à ``pr=1``.

    Hypothèses :
        Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
        condenseur en liquide saturé (T_cond, x=0) ; pr=1 sur les
        échangeurs ; fluide eau pur (R718) ; énergies cinétique et
        potentielle négligées (composants TESPy standards) ; résolution
        au débit secondaire de référence 1 kg/s puis échelle linéaire
        (réseau intensif, aucun composant dimensionné).

    Limites :
        Variante V2 uniquement (V1 reste dans ``c1_precompression.py``
        comme référence de parité) ; valeurs initiales TESPy simples
        sans amorçage dédié ; en V2 ``p_d`` doit rester strictement
        compris entre ``p_evap`` et ``p_cond`` pour que le compresseur
        et la pompe de retour travaillent dans le sens physique.

    Statuts :
        Lève ``TypeError`` pour un type faux, ``KeyError`` pour un
        identifiant ``ejector_model`` inconnu, ``ValueError`` pour des
        températures hors domaine ou des paramètres hors bornes. Les
        fonctions de niveau cycle traduisent ces erreurs en statuts.

    Références :
        docs/RECOMMANDATION_TESPY.md (pré-compression, retour du liquide
        séparé) ; Elbel & Hrnjak (2008), ``# TODO: verify source`` ;
        cycles_tespy/c1_precompression.py (variante V1 de parité).
    """
    ejector_cls = _resolve_ejector_class(ejector_model)
    clean_ejector_params = _validate_ejector_params(ejector_cls, ejector_params)
    vals, p_d = _validate_conditions_and_scalars(
        conditions,
        dict(
            eta_is=eta_is, pump_pr=pump_pr, pump_eta_s=pump_eta_s,
            return_pump_eta_s=return_pump_eta_s,
            discharge_to_evap_pressure_ratio=discharge_to_evap_pressure_ratio,
        ),
    )
    network = Network(iterinfo=False)
    network.units.set_defaults(temperature="K", pressure="Pa", enthalpy="J/kg", power="W", heat="W", mass_flow="kg/s")
    closer = CycleCloser("cycle closer")
    evaporator = SimpleHeatExchanger("evaporator")
    ejector = ejector_cls("ejector")
    separator = EquilibriumSeparator("separator")
    evap_valve = Valve("evap feed valve")
    compressor = Compressor("compressor")
    condenser_merge = Merge("condenser inlet merge")
    condenser = SimpleHeatExchanger("condenser")
    condenser_splitter = Splitter("condenser splitter")
    motive_pump, return_pump = Pump("motive pump"), Pump("return pump")
    conns = {
        "ev_in": Connection(evap_valve, "out1", evaporator, "in1", label="ev_in"),
        "ev_out": Connection(evaporator, "out1", ejector, "in2", label="ev_out"),
        "pump_out": Connection(motive_pump, "out1", ejector, "in1", label="pump_out"),
        "ej_out": Connection(ejector, "out1", separator, "in1", label="ej_out"),
        "sep_vapor": Connection(separator, "out2", compressor, "in1", label="sep_vapor"),
        "comp_out": Connection(compressor, "out1", condenser_merge, "in1", label="comp_out"),
        "sep_liquid": Connection(separator, "out1", return_pump, "in1", label="sep_liquid"),
        "ret_pump_out": Connection(return_pump, "out1", condenser_merge, "in2", label="ret_pump_out"),
        "cond_in": Connection(condenser_merge, "out1", condenser, "in1", label="cond_in"),
        "cond_out": Connection(condenser, "out1", condenser_splitter, "in1", label="cond_out"),
        "motive_in": Connection(condenser_splitter, "out1", motive_pump, "in1", label="motive_in"),
        "evap_feed": Connection(condenser_splitter, "out2", closer, "in1", label="evap_feed"),
        "closer_out": Connection(closer, "out1", evap_valve, "in1", label="closer_out"),
    }
    network.add_conns(*conns.values())
    set_mass_flow_fd_step(network)  # pas FD commun à tout le dépôt
    conns["ev_out"].set_attr(T=conditions.T_evap_K, x=1.0, fluid={"water": 1.0})
    conns["cond_out"].set_attr(T=conditions.T_cond_K, x=0.0)
    conns["ev_in"].set_attr(m=DEBIT_REFERENCE_KG_PER_S)
    conns["ej_out"].set_attr(p=p_d)
    evaporator.set_attr(pr=1.0)
    condenser.set_attr(pr=1.0)
    compressor.set_attr(eta_s=vals["eta_is"])
    return_pump.set_attr(eta_s=vals["return_pump_eta_s"])
    motive_pump.set_attr(pr=vals["pump_pr"], eta_s=vals["pump_eta_s"])  # pr>1 : _calc_eta TESPy
    ejector.set_attr(**clean_ejector_params)
    return C1ReturnPumpNetwork(
        network=network, ejector=ejector, evaporator=evaporator, compressor=compressor,
        condenser=condenser, motive_pump=motive_pump, return_pump=return_pump, conns=conns,
    )


def _extract_and_scale(
    built: C1ReturnPumpNetwork, conditions: Conditions, ejector_model: str
) -> C1ReturnPumpResult:
    """Vérifie la solution convergée, applique la garde de seconde loi et met à l'échelle."""
    try:
        point = built.ejector.model_at_solution()
    except EjectorModelDomainError as exc:
        return _failure("not_converged", f"ejector model domain at solution: {exc}")
    if point.status != "ok":
        return _failure(point.status, f"ejector model rejected converged solution: {point.reason}")

    c = built.conns
    m_pri, m_sec = float(c["pump_out"].m.val), float(c["ev_out"].m.val)
    m_vap, m_liq = float(c["sep_vapor"].m.val), float(c["sep_liquid"].m.val)
    if not (all(map(math.isfinite, (m_pri, m_sec, m_vap, m_liq))) and m_pri > 0 and m_sec > 0 and m_vap > 0 and m_liq >= 0):
        return _failure("not_converged", "non-physical mass flow in extracted solution")
    w = m_sec / m_pri
    p_d, p_s, h_s = float(c["ej_out"].p.val), float(c["ev_out"].p.val), float(c["ev_out"].h.val)
    try:
        s_m = DEFAULT_BACKEND.s("P", float(c["pump_out"].p.val), "H", float(c["pump_out"].h.val))
        s_s, s_out = DEFAULT_BACKEND.s("P", p_s, "H", h_s), DEFAULT_BACKEND.s("P", p_d, "H", float(c["ej_out"].h.val))
    except PropertyDomainError as exc:
        return _failure("out_of_domain", str(exc))
    rhs_s = s_m + w * s_s
    entropy_gap = (1.0 + w) * s_out - rhs_s
    if not math.isfinite(entropy_gap) or entropy_gap < -_SECOND_LAW_REL_TOL * abs(rhs_s):
        return _failure("infeasible", "second law violated: (1+w)*s_out < s_m + w*s_s at solution")
    q_evap, q_cond = float(built.evaporator.Q.val), float(built.condenser.Q.val)
    p_comp, p_mp, p_rp = float(built.compressor.P.val), float(built.motive_pump.P.val), float(built.return_pump.P.val)
    if not all(map(math.isfinite, (q_evap, q_cond, p_comp, p_mp, p_rp, p_d, w))):
        return _failure("not_converged", "non-finite value in extracted solution")
    if q_evap <= 0 or q_cond >= 0 or p_comp <= 0 or p_mp < 0 or p_rp < 0 or p_d <= 0:
        return _failure("not_converged", "non-physical duty, power or pressure sign in extracted solution")
    electric_ref = p_comp + p_mp + p_rp
    if electric_ref <= 0:
        return _failure("not_converged", "non-positive total electric power in solution")
    scale = conditions.Q_evap_W / q_evap
    state_points, state_err = build_c1_v2_state_points(built, scale)
    if state_err is not None:
        return _failure("out_of_domain", state_err)
    m_sec_s, m_pri_s, m_vap_s, m_liq_s = m_sec * scale, m_pri * scale, m_vap * scale, m_liq * scale
    return C1ReturnPumpResult(
        status="ok", reason=None, warnings=point.warnings, ejector_model=ejector_model,
        entrainment_ratio=w, discharge_pressure_Pa=p_d, discharge_to_evap_pressure_ratio=p_d / p_s,
        cop=conditions.Q_evap_W / (electric_ref * scale), evaporator_duty_W=conditions.Q_evap_W,
        compressor_power_W=p_comp * scale, motive_pump_power_W=p_mp * scale,
        return_pump_power_W=p_rp * scale, condenser_duty_W=abs(q_cond) * scale,
        diagnostics={
            "mass_flow_secondary_kg_per_s": m_sec_s, "mass_flow_primary_kg_per_s": m_pri_s,
            "mass_flow_compressor_kg_per_s": m_vap_s, "mass_flow_return_liquid_kg_per_s": m_liq_s,
            "second_law_entropy_gap_J_per_kgK": entropy_gap,
        },
        state_points=state_points,
        mass_flows_kg_per_s={
            "suction": m_sec_s, "motive": m_pri_s,
            "compressor": m_vap_s, "return_liquid": m_liq_s, "condenser": m_vap_s + m_liq_s,
        },
    )


def run_c1_return_pump_tespy(
    conditions: Conditions, params: Mapping[str, float | str]
) -> C1ReturnPumpResult:
    """Résout le cycle C1-V2 (pré-compression, repompage vers le condenseur) en TESPy.

    Rôle :
        Valider les conditions et paramètres requis, construire le réseau
        V2 via ``build_c1_return_pump_network`` (modèle d'éjecteur
        choisi par ``params['ejector_model']``), résoudre avec les
        valeurs initiales TESPy simples, vérifier le modèle d'éjecteur
        et la garde de seconde loi à la solution convergée, contrôler la
        positivité physique des débits/puissances, puis appliquer la
        mise à l'échelle linéaire des débits et puissances vers
        ``Q_evap_W``. Le COP électrique est calculé et renvoyé tel quel,
        sans comparaison à un seuil.

    Entrées (unités) :
        conditions (T_evap_K, T_cond_K en K ; Q_evap_W en W) ;
        params (Mapping[str, float | str]), tous requis sans défaut :
        ``ejector_model`` (str enregistré dans
        ``TESPY_EJECTOR_COMPONENTS``, par ex. ``elbel_0d`` ou
        ``hem_constant_pressure``) ; ``eta_is``,
        ``pump_eta_s``, ``return_pump_eta_s`` (1, dans (0, 1]) ;
        ``pump_pr`` (1, fini > 1, fixture C1 1,05 # TODO: verify source) ;
        ``discharge_to_evap_pressure_ratio`` (1, fini > 1, tel que
        ``p_d < p_cond``) ; paramètres requis du modèle d'éjecteur
        (``eta`` dans [0, 1] pour Elbel ; ``eta_nozzle``, ``eta_mix``,
        ``eta_diffuser`` dans (0, 1] pour HEM — fixtures côté tests
        ``# TODO: verify source``).

    Sorties (unités) :
        C1ReturnPumpResult (SI) : statut et raison ; en ``ok`` : modèle
        d'éjecteur, taux d'entraînement ``w`` (1), pression de
        décharge ``p_d`` (Pa), rapport ``p_d / p_evap`` (1), COP
        électrique (compresseur + pompe motrice + pompe de retour, 1),
        puissances compresseur/pompes (W), chaleur évaporateur (W,
        imposée = Q_evap_W) et chaleur condenseur rejetée (W,
        positive), diagnostics (débits massiques en kg/s, excédent
        entropique de seconde loi en J/(kg K)) et avertissements du
        modèle ; hors ``ok``, tous les champs numériques sont ``None``
        et ``diagnostics`` est vide (règle n°5).

    Équations :
        Celles du réseau V2 (voir ``build_c1_return_pump_network``).
        Contrôle post-convergence : ``ejector.model_at_solution()`` plus
        garde de seconde loi ``(1+w)*s_out >= s_m + w*s_s`` (tolérance
        relative 1e-9). Bilan global vérifiable :
        ``Q_evap + P_comp + P_motive_pump + P_return_pump = Q_cond`` ;
        ``COP = Q_evap / (P_comp + P_motive_pump + P_return_pump)``.

    Hypothèses :
        Mêmes hypothèses physiques que ``build_c1_return_pump_network`` ;
        valeurs initiales TESPy simples (sans stratégie d'amorçage
        dédiée) ; aucune comparaison du COP à des seuils externes.

    Limites :
        Spike non enregistré dans TOPOLOGIES ni exposé par l'API. Les
        valeurs initiales simples peuvent échouer à converger près des
        limites de domaine ou à fort rapport ``p_d / p_evap`` (mesuré
        et retourné honnêtement en ``not_converged``, valeurs initiales
        dédiées à traiter ultérieurement).

    Statuts :
        ``infeasible`` si un paramètre manque, si ``ejector_model`` est
        inconnu, si un rendement est hors bornes, si ``pump_pr <= 1``,
        si ``discharge_to_evap_pressure_ratio <= 1`` ou ``p_d >= p_cond``,
        si ``Q_evap_W <= 0``, si ``T_cond_K <= T_evap_K`` ou si le
        modèle d'éjecteur / la seconde loi rejette la solution convergée
        (aucun nombre renvoyé) ; ``out_of_domain`` si ``T_evap_K`` est
        sous le point triple ou si une propriété sort du domaine du
        backend ; ``not_converged`` si le solveur TESPy échoue, ne
        converge pas ou renvoie des grandeurs non finies / de signe non
        physique. Les types faux lèvent ``TypeError``.

    Références :
        docs/RECOMMANDATION_TESPY.md (pré-compression, retour du liquide
        séparé) ; Elbel & Hrnjak (2008), ``# TODO: verify source`` ;
        cycles_tespy/c1_precompression.py (variante V1 de parité).
    """
    for key, value in params.items():
        if key == "ejector_model":
            if not isinstance(value, str):
                raise TypeError(f"parameter 'ejector_model' must be a str, got {type(value).__name__}")
        else:
            _real_float(key, value)
    t_evap_k, t_cond_k, q_evap_w = _validate_conditions(conditions)
    if q_evap_w <= 0.0:
        return _failure("infeasible", f"Q_evap_W must be positive, got {q_evap_w!r}")
    if t_cond_k <= t_evap_k:
        return _failure("infeasible", f"T_cond_K must exceed T_evap_K (got {t_cond_k!r}, {t_evap_k!r})")
    if t_evap_k < TRIPLE_POINT_K:
        return _failure("out_of_domain", f"T_evap_K={t_evap_k!r} is below the water triple point ({TRIPLE_POINT_K} K)")
    if "ejector_model" not in params:
        return _failure("infeasible", "missing required parameter: ejector_model")
    ejector_model = str(params["ejector_model"])
    missing_scalar = [name for name in _SCALAR_PARAMS if name not in params]
    if missing_scalar:
        return _failure("infeasible", f"missing required parameter: {missing_scalar[0]}")
    try:
        ejector_cls = get_tespy_ejector_component(ejector_model)
        ejector_params = _validate_ejector_params(ejector_cls, params)
        built = build_c1_return_pump_network(
            conditions,
            ejector_model=ejector_cls,
            ejector_params=ejector_params,
            eta_is=float(params["eta_is"]),
            pump_pr=float(params["pump_pr"]),
            pump_eta_s=float(params["pump_eta_s"]),
            return_pump_eta_s=float(params["return_pump_eta_s"]),
            discharge_to_evap_pressure_ratio=float(params["discharge_to_evap_pressure_ratio"]),
        )
    except PropertyDomainError as exc:
        return _failure("out_of_domain", str(exc))
    except (KeyError, ValueError) as exc:
        return _failure("infeasible", str(exc))

    try:
        built.network.solve(mode="design")
    except PropertyDomainError as exc:
        return _failure("out_of_domain", f"TESPy solve failed: {exc}")
    except Exception as exc:  # tout échec TESPy devient un statut, jamais un nombre
        return _failure("not_converged", f"TESPy solve failed: {exc}")
    if not built.network.converged:
        return _failure("not_converged", "TESPy solver did not converge")
    return _extract_and_scale(built, conditions, ejector_model)
