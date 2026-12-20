"""Variantes nommées de cycles pour les balayages.

Une ``Variant`` associe une topologie à un constructeur de paramètres
``(T_evap_K, T_cond_K) -> mapping`` et aux métadonnées recopiées dans le
DataFrame. Les rendements et fixtures éjecteur/pompe sont des arguments
**requis** de ``default_variants`` — jamais de défauts (règle 12).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend

CELSIUS_OFFSET_K = 273.15


@dataclass(frozen=True)
class Variant:
    """Une variante nommée d'une topologie enregistrée.

Rôle :
    À utiliser dans les balayages pour associer un nom stable, une
    topologie et un constructeur de paramètres dépendant des
    températures de grille. Les métadonnées (T_gen, exposant de
    P_mid, N) sont recopiées dans chaque ligne du DataFrame.
Entrées (unités) :
    ``name``/``topology_id`` (str) ; ``params_builder`` (callable
    (K, K) -> mapping) ; ``t_gen_K`` (K ou None), ``p_mid_exponent``
    (1 ou None), ``n_stages`` (entier ou None).

Sorties (unités) :
    Même objet immuable (dataclass frozen).

Équations :
    Aucune : le constructeur encapsule les formules (par exemple
    P_mid = P_evap*(P_cond/P_evap)^exposant pour le boost).

Hypothèses :
    Les constructeurs sont purs et déterministes (pressions de saturation
    lues via le backend pour les exposants de P_mid).

Limites :
    Les noms sont stables (ils apparaissent dans les cartes exportées) :
    les changer est un changement de schéma pour les lecteurs des cartes.

Statuts :
    Aucun statut propre : la validation des paramètres est faite par
    ``validate_params`` côté API et par les cycles côté physique.

Références :
    TODO: à compléter après vérification des sources.
"""

    name: str
    topology_id: str
    params_builder: Callable[[float, float], Mapping[str, float]]
    t_gen_K: float | None = None
    p_mid_exponent: float | None = None
    n_stages: int | None = None


def default_variants(
    *,
    eta_is: float,
    eta_nozzle: float,
    eta_mix: float,
    eta_diffuser: float,
    eta_pump: float,
    intercooler_sink_K: float,
    intercooler_approach_K: float,
    t_gen_C: Sequence[float],
    boost_p_mid_exponents: Sequence[float] = (1.0 / 3.0, 0.5, 2.0 / 3.0),
    backend: PropertyBackend | None = None,
) -> list[Variant]:
    """Construit l'ensemble de variantes standard des balayages.

Rôle :
    À utiliser pour construire l'ensemble standard en une seule
    fois, avec les mêmes efficacités sur toutes les variantes. Les
    températures de génération basses sont volontaires : leurs
    points infaisables sont de l'information pour les applications à
    chaleur basse température.
Entrées (unités) :
    Tous requis, sans défaut : ``eta_is``, ``eta_nozzle``, ``eta_mix``,
    ``eta_diffuser``, ``eta_pump`` (1) ; ``intercooler_sink_K`` (K) et
    ``intercooler_approach_K`` (K, écart) ; ``t_gen_C`` (liste, °C).
    Optionnel : ``boost_p_mid_exponents`` (1, défaut (1/3, 1/2, 2/3)) et
    ``backend``. Les rendements sont des fixtures ILLUSTRATIVE.

Sorties (unités) :
    Liste de ``Variant`` : simple_stage ; flash N=2..5 ; intercooler
    N=2..4 (T_int_out_K = sink + approach) ; ejector_expansion ;
    steam_jet par T_gen ; ejector_boost par T_gen x exposant.

Équations :
    P_mid(Te, Tc) = Psat(Te) * (Psat(Tc)/Psat(Te))**exposant pour le boost ;
    T_int_out = intercooler_sink_K + intercooler_approach_K (K, écart).

Hypothèses :
    Les températures de génération basses (liste en °C) sont volontaires :
    les points infaisables qui en résultent sont de l'information.

Limites :
    Les noms de variantes font partie du schéma des cartes exportées.

Statuts :
    Aucun statut propre : les valeurs sont validées par les cycles.

Références :
    TODO: à compléter après vérification des sources.
"""
    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    variants: list[Variant] = [
        Variant(
            "simple_stage", "simple_stage",
            lambda _te, _tc: {"eta_is": eta_is},
        )
    ]
    for n in (2, 3, 4, 5):
        variants.append(Variant(
            f"flash_N{n}", "n_stage_flash_cascade",
            lambda _te, _tc, n=n: {"eta_is": eta_is, "n_stages": float(n)},
            n_stages=n,
        ))
    t_int_out_K = intercooler_sink_K + intercooler_approach_K
    for n in (2, 3, 4):
        variants.append(Variant(
            f"intercooler_N{n}", "n_stage_intercooler",
            lambda _te, _tc, n=n: {
                "eta_is": eta_is, "n_stages": float(n),
                "T_int_out_K": t_int_out_K, "T_sink_K": intercooler_sink_K,
            },
            n_stages=n,
        ))
    variants.append(Variant(
        "ejector_expansion", "ejector_expansion",
        lambda _te, _tc: {
            "eta_is": eta_is, "eta_nozzle": eta_nozzle,
            "eta_mix": eta_mix, "eta_diffuser": eta_diffuser,
        },
    ))
    for t_gen_c in t_gen_C:
        t_gen_K = float(t_gen_c) + CELSIUS_OFFSET_K
        variants.append(Variant(
            f"steam_jet_Tgen{float(t_gen_c):g}C", "steam_jet_single",
            lambda _te, _tc, t=t_gen_K: {
                "T_gen_K": t, "eta_nozzle": eta_nozzle, "eta_mix": eta_mix,
                "eta_diffuser": eta_diffuser, "eta_pump": eta_pump,
            },
            t_gen_K=t_gen_K,
        ))
    for t_gen_c in t_gen_C:
        t_gen_K = float(t_gen_c) + CELSIUS_OFFSET_K
        for exponent in boost_p_mid_exponents:
            def _builder(te: float, tc: float, t: float = t_gen_K, e: float = float(exponent)) -> dict[str, float]:
                p_evap = props.saturation_pressure(te)
                p_cond = props.saturation_pressure(tc)
                return {
                    "eta_is": eta_is, "eta_nozzle": eta_nozzle, "eta_mix": eta_mix,
                    "eta_diffuser": eta_diffuser, "eta_pump": eta_pump,
                    "T_gen_K": t, "P_mid_Pa": p_evap * (p_cond / p_evap) ** e,
                }

            variants.append(Variant(
                f"ejector_boost_Tgen{float(t_gen_c):g}C_exp{float(exponent):.2f}",
                "ejector_boost", _builder,
                t_gen_K=t_gen_K, p_mid_exponent=float(exponent),
            ))
    return variants


__all__ = ["Variant", "default_variants"]
