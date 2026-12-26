"""Propriétés fluide (tout fluide pur CoolProp) : backend unique, seul import de CoolProp.

Toutes les propriétés d'un fluide passent par le protocole
``PropertyBackend`` défini ici, pour qu'un backend IF97 ou tabulé puisse
remplacer CoolProp (port futur navigateur/Rust) sans toucher au code
physique. Aucun autre module de ``r718_cycles`` n'importe CoolProp.

Unités SI partout : T [K], P [Pa], h [J/kg], s [J/(kg K)],
rho [kg/m3], titre x [1].

Convention de titre (vérifiée sur CoolProp 8.1.0 par sondage) : CoolProp
renvoie le sentinel ``Q = -1.0`` pour tout état monophasique (vapeur
surchauffée comme liquide sous-refroidi). Le titre n'a de sens que dans
le dôme : toute valeur hors [0, 1], sentinel inclus, devient ``None``.
Les états saturés demandés via une paire ``TX``/``PX`` conservent leur
0.0 / 1.0 exact.

Chaque échec CoolProp (hors domaine, non-convergence, résultat non fini)
est enveloppé dans ``PropertyDomainError`` avec les entrées fautives,
pour être traduit en statut de résultat plutôt qu'en exception.

Attention : ``saturation_pressure`` extrapole silencieusement sous le
point triple (vérifié : ~95 Pa à 250 K, enthalpies négatives) au lieu de
lever une erreur ; les cycles protègent explicitement le point triple.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import CoolProp.CoolProp as cp


class PropertyDomainError(ValueError):
    """Évaluation de propriété hors du domaine valide du backend.

Rôle :
    À utiliser implicitement : toute méthode des backends la lève
    quand une propriété est demandée hors domaine. Elle conserve la
    description des entrées fautives pour que l'appelant traduise
    l'échec en statut out_of_domain avec une raison exploitable,
    sans jamais substituer une valeur par défaut.
Entrées (unités) :
    ``message`` (str) et ``inputs`` (str, description des entrées).

Sorties (unités) :
    Exception ``ValueError`` ; attribut ``inputs`` (str).

Équations :
    Aucune.

Hypothèses :
    Aucune sur les valeurs : toute entrée peut être signalée.

Limites :
    Ne porte pas la valeur fautive normalisée, seulement sa description.

Statuts :
    Levée par toutes les méthodes du backend hors domaine ; jamais
    convertie en valeur par défaut.

Références :
    TODO: à compléter après vérification des sources.
"""

    def __init__(self, message: str, inputs: str = "") -> None:
        self.inputs = inputs
        super().__init__(f"{message} [inputs: {inputs}]" if inputs else message)


@dataclass(frozen=True)
class FluidState:
    """État thermodynamique complet de l'eau (liquide ou vapeur) en un point.

Rôle :
    Conteneur immuable des propriétés d'un état ponctuel d'un cycle.

Entrées (champs, unités) :
    ``T_K`` (K), ``P_Pa`` (Pa), ``h_J_per_kg`` (J/kg),
    ``s_J_per_kgK`` (J/(kg K)), ``rho_kg_per_m3`` (kg/m3),
    ``x`` (1, ou None hors du dôme).

Sorties (unités) :
    Même objet immuable (dataclass frozen) en SI.

Équations :
    Aucune : valeurs lues par le backend.

Hypothèses :
    État d'équilibre homogène défini par deux propriétés indépendantes.

Limites :
    ``x`` est None en monophasique (surchauffe ou liquide sous-refroidi).

Statuts :
    Aucun : simple conteneur, la validité est établie par le backend.

Références :
    TODO: à compléter après vérification des sources.
"""

    T_K: float
    P_Pa: float
    h_J_per_kg: float
    s_J_per_kgK: float
    rho_kg_per_m3: float
    x: float | None  # vapour quality; None for single-phase states


def _quality_or_none(raw: float) -> float | None:
    """Traduit un titre brut CoolProp en [0, 1] ou None (monophasique)."""
    if math.isfinite(raw) and 0.0 <= raw <= 1.0:
        # -0.0 et les excursions numériques aux bords du dôme sont ramenés dans [0, 1].
        return min(1.0, max(0.0, raw))
    return None


@lru_cache(maxsize=8192)
def _props_si_cached(
    output: str, key1: str, value1: float, key2: str, value2: float, fluid: str
) -> float:
    """Appel CoolProp mis en cache (par sortie, paire d'entrées et fluide)."""
    return float(cp.PropsSI(output, key1, value1, key2, value2, fluid))


class PropertyBackend(Protocol):
    """Interface que tout backend de fluide doit fournir (règle de portabilité).

Rôle :
    Contrat unique d'accès aux propriétés, indépendant du backend
    (CoolProp aujourd'hui ; IF97 ou tabulé plus tard).

Entrées (unités) :
    Méthodes par paire : deux clés CoolProp (par exemple ``"P"``/``"T"``,
    ``"P"``/``"H"``, ``"P"``/``"S"``, ``"P"``/``"Q"``, ``"T"``/``"Q"``) et
    leurs valeurs dans les unités du contrat (K, Pa, J/kg, J/(kg K), 1).

Sorties (unités) :
    Voir chaque méthode : état complet (SI), h (J/kg), s (J/(kg K)),
    p (Pa), T (K), rho (kg/m3), qualité (1 ou None), pressions et
    températures de saturation (Pa, K), vitesse du son (m/s),
    températures du point triple et critique (K).

Équations :
    Aucune dans le protocole : chaque méthode délègue au backend sur une
    paire valide.

Hypothèses :
    Toute implémentation respecte les mêmes conventions d'unités et la
    convention de titre (None hors du dôme).

Limites :
    Les domaines valides dépendent du backend (par exemple l'extrapolation
    CoolProp sous le point triple n'est pas du contrat). La vitesse du son
    n'est définie qu'en phase gazeuse (``PropertyDomainError`` sinon, y
    compris en diphasique). La garde du point triple (températures
    >= 273,16 K) est appliquée par les cycles, pas par le backend :
    ``saturation_pressure`` peut extrapoler en dessous du point triple.

Statuts :
    Les implémentations lèvent ``PropertyDomainError`` hors domaine ou
    pour une entrée non numérique/non finie ; jamais de valeur inventée.

Références :
    TODO: à compléter après vérification des sources.
"""

    def state(self, key1: str, value1: float, key2: str, value2: float) -> FluidState:
        """État complet depuis une paire valide..

Rôle :
    À utiliser pour obtenir l'état complet en une seule notion
    d'état : c'est la lecture de référence des cycles, qui en
    déduisent toutes les autres propriétés si besoin. La paire
    d'entrée choisie doit être physiquement complète pour l'état
    visé.
Entrées (unités) :
    ``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).

Sorties (unités) :
    ``FluidState`` complet (K, Pa, J/kg, J/(kg K), kg/m3, titre 1 ou None).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def h(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Enthalpie massique depuis une paire valide..

Rôle :
    À utiliser quand seule l'enthalpie est nécessaire (par exemple
    une détente isentropique ou un bilan) : un seul appel au backend
    plutôt qu'un état complet. La paire choisie doit définir l'état
    de façon univoque.
Entrées (unités) :
    ``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).

Sorties (unités) :
    Enthalpie massique (J/kg).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def s(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Entropie massique depuis une paire valide..

Rôle :
    À utiliser quand seule l'entropie est nécessaire, notamment dans
    les recherches de racine sur s(P, h) où un appel mono-sortie
    suffit. La paire choisie doit définir l'état de façon univoque.
Entrées (unités) :
    ``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).

Sorties (unités) :
    Entropie massique (J/(kg K)).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def p(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Pression depuis une paire valide..

Rôle :
    À utiliser quand seule la pression est nécessaire, par exemple
    pour inverser une saturation. La paire choisie doit définir
    l'état de façon univoque.
Entrées (unités) :
    ``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).

Sorties (unités) :
    Pression (Pa).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def T(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Température depuis une paire valide..

Rôle :
    À utiliser quand seule la température est nécessaire, par
    exemple pour convertir un état (P, h) en température affichable.
    La paire choisie doit définir l'état de façon univoque.
Entrées (unités) :
    ``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).

Sorties (unités) :
    Température (K).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def rho(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Masse volumique depuis une paire valide..

Rôle :
    À utiliser quand seule la densité est nécessaire, notamment pour
    les sections d'écoulement et les débits volumiques. La paire
    choisie doit définir l'état de façon univoque.
Entrées (unités) :
    ``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).

Sorties (unités) :
    Masse volumique (kg/m3).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def quality(self, key1: str, value1: float, key2: str, value2: float) -> float | None:
        """Titre de vapeur depuis une paire valide..

Rôle :
    À utiliser pour savoir si un état est dans le dôme et à quel
    titre : le résultat None signale un état monophasique
    (surchauffé ou liquide), jamais un nombre inventé. La paire
    choisie doit définir l'état de façon univoque.
Entrées (unités) :
    ``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).

Sorties (unités) :
    Titre (1 dans le dôme, None en monophasique).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def saturation_pressure(self, T_K: float) -> float:
        """Pression de saturation à température donnée..

Rôle :
    À utiliser pour passer d'une température de saturation à sa
    pression, par exemple pour fixer les pressions d'évaporateur et
    de condenseur d'un cycle. Attention : ce backend extrapole sous
    le point triple au lieu d'échouer.
Entrées (unités) :
    ``T_K`` (K).

Sorties (unités) :
    Pression de saturation (Pa).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def saturation_temperature(self, P_Pa: float) -> float:
        """Température de saturation à pression donnée..

Rôle :
    À utiliser pour passer d'une pression de saturation à sa
    température, par exemple pour contrôler une température
    d'aspiration ou lever une ambiguïté de phase. Attention :
    extrapolation possible sous le point triple côté CoolProp.
Entrées (unités) :
    ``P_Pa`` (Pa).

Sorties (unités) :
    Température de saturation (K).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def sound_speed(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Vitesse du son depuis une paire valide..

Rôle :
    À utiliser uniquement pour un nombre de Mach en entrée
    monophasique d'un compresseur : les états diphasiques sont
    refusés parce que le son y dépend de la répartition des phases.
    Pour une vapeur saturée, appeler avec (P, Q=1) plutôt que (P, T)
    au bord du dôme.
Entrées (unités) :
    ``key1``/``value1`` et ``key2``/``value2`` : paire (P, T), (P, Q), (P, H) ou (P, S) et ses valeurs.

Sorties (unités) :
    Vitesse du son (m/s), monophasique seulement (PT : phase gaz vérifiée).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def triple_point_temperature(self) -> float:
        """Température du point triple de l'eau..

Rôle :
    À utiliser comme borne basse des propriétés liquide-vapeur : les
    cycles s'en servent pour renvoyer out_of_domain en dessous,
    plutôt que de faire confiance à une extrapolation. La valeur est
    lue dans le backend, jamais recopiée en dur par les appelants.
Entrées (unités) :
    Aucune entrée.

Sorties (unités) :
    Température du point triple (K).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...

    def critical_temperature(self) -> float:
        """Température critique de l'eau..

Rôle :
    À utiliser comme borne haute des courbes de saturation (par
    exemple l'endpoint de la courbe d'eau du frontend). La valeur
    est lue dans le backend, jamais recopiée en dur.
Entrées (unités) :
    Aucune entrée.

Sorties (unités) :
    Température critique (K).

Équations :
    Aucune : lecture directe par le backend via une paire valide.

Hypothèses :
    La paire d'entrée est une paire valide pour le fluide ; les unités
    sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

Limites :
    Domaine de validité propre au backend (par exemple CoolProp près du
    point triple).

Statuts :
    PropertyDomainError si l'entrée est non numérique/non finie ou hors
    domaine ; jamais de valeur par défaut inventée.

Références :
    TODO: à compléter après vérification des sources.
"""
        ...


@lru_cache(maxsize=None)
def _fluid_alias_map() -> dict[str, str]:
    """Carte nom/alias minuscules -> nom canonique de chaque fluide pur."""
    mapping: dict[str, str] = {}
    for name in cp.FluidsList():
        mapping[name.lower()] = name
        try:
            aliases = cp.get_fluid_param_string(name, "aliases")
        except Exception:  # pragma: no cover - CoolProp renvoie toujours les alias
            continue
        for alias in aliases.split(","):
            mapping.setdefault(alias.strip().lower(), name)
    return mapping


def coolprop_fluid_names() -> list[str]:
    """Liste triée des fluides purs CoolProp (noms canoniques, sans alias).

Rôle :
    Énumérer le référentiel fermé des fluides purs reconnus par la
    version installée de CoolProp, pour alimenter le sélecteur de
    fluide du Studio sans qu'aucun autre module n'appelle CoolProp.

Entrées (unités) :
    Aucune.

Sorties (unités) :
    Noms canoniques des fluides purs (chaînes), triés par ordre
    alphabétique croissant.

Équations :
    Aucune : lecture directe de la table des fluides de CoolProp.

Hypothèses :
    Les noms renvoyés sont ceux que ``PropsSI`` et ``AbstractState``
    acceptent tels quels pour ce fluide.

Limites :
    Les mélanges pré-mélangés de CoolProp (pseudo-fluides) n'y figurent
    pas : seuls les fluides purs y sont listés, ce qui borne le domaine
    du sélecteur aux états à un seul constituant.

Statuts :
    Aucun statut physique : la fonction retourne toujours la liste,
    jamais de valeur inventée.

Références :
    Documentation CoolProp, ``FluidsList`` (liste des fluides purs).
"""
    return sorted(cp.FluidsList())


def _canonical_fluid_name(name: str) -> str | None:
    """Nom canonique CoolProp d'un nom ou alias, ou None s'il est inconnu."""
    return _fluid_alias_map().get(name.strip().lower())


def backend_for_fluid(name: str) -> CoolPropBackend:
    """Backend CoolProp sur le fluide ``name`` (nom ou alias accepté).

Rôle :
    Construire le backend de propriétés du fluide demandé à partir de
    son nom ou de l'un de ses alias CoolProp, en canonisant le nom vers
    la forme officielle utilisée dans tous les appels ultérieurs.

Entrées (unités) :
    ``name`` (chaîne) : nom canonique ou alias CoolProp du fluide pur
    (par exemple « R290 » pour le propane, « water » pour l'eau).

Sorties (unités) :
    ``CoolPropBackend`` prêt à l'emploi, dont l'attribut ``fluid``
    porte le nom canonique résolu.

Équations :
    Aucune en propre : la résolution d'alias interroge la table des
    alias de CoolProp et le backend délègue ensuite à ``PropsSI``.

Hypothèses :
    Le fluide demandé est un fluide pur présent dans la table CoolProp
    de la version installée.

Limites :
    Tout nom inconnu ou vide lève ``PropertyDomainError``
    immédiatement : aucun fluide de repli n'est jamais substitué
    silencieusement à celui demandé.

Statuts :
    ``PropertyDomainError`` si le nom est invalide ou inconnu de
    CoolProp ; jamais de backend sur un autre fluide que celui nommé.

Références :
    Documentation CoolProp, ``get_fluid_param_string`` (alias) et
    ``FluidsList`` (noms canoniques).
"""
    if not isinstance(name, str) or not name.strip():
        raise PropertyDomainError(f"invalid fluid name {name!r}", "backend_for_fluid")
    canonical = _canonical_fluid_name(name)
    if canonical is None:
        raise PropertyDomainError(f"unknown CoolProp fluid {name!r}", "backend_for_fluid")
    return CoolPropBackend(canonical)


class CoolPropBackend:
    """Backend CoolProp (corrélation interne de l'eau de CoolProp).

Rôle :
    Implémente ``PropertyBackend`` via ``PropsSI`` avec cache par sortie ;
    seul module du paquet à importer CoolProp.

Entrées (unités) :
    Celles du protocole (paires valides en unités SI).

Sorties (unités) :
    Celles du protocole (SI).

Équations :
    Aucune en propre : les corrélations sont celles de CoolProp ; les
    appels mono-sortie évitent de recalculer les autres propriétés.

Hypothèses :
    Celles du protocole, plus les domaines de validité de CoolProp.

Limites :
    Extrapolation silencieuse sous le point triple pour les saturations
    (les cycles protègent ce point) ; vitesse du son refusée en diphasique.

Statuts :
    ``PropertyDomainError`` sur toute entrée non numérique/non finie, tout
    échec CoolProp et tout résultat non fini.

Références :
    TODO: à compléter après vérification des sources.
"""

    def __init__(self, fluid: str = "Water") -> None:
        """Backend sur un fluide pur CoolProp explicite ou alias reconnu.

        Le nom est canonisé (forme longue officielle, ex. « R290 » devient
        « Propane ») via la liste des alias CoolProp ; un fluide inconnu
        lève immédiatement ``PropertyDomainError`` plutôt qu'un échec
        tardif au premier calcul. L'instanciation sans argument reste
        l'eau (``DEFAULT_BACKEND``) pour la compatibilité des cycles
        historiques ; le code éjecteur n'utilise jamais ce défaut : il
        lit le fluide aux entrées et construit le backend correspondant.
        """
        if not isinstance(fluid, str) or not fluid.strip():
            raise PropertyDomainError(f"invalid fluid name {fluid!r}", "CoolPropBackend")
        canonical = _canonical_fluid_name(fluid)
        if canonical is None:
            raise PropertyDomainError(f"unknown CoolProp fluid {fluid!r}", "CoolPropBackend")
        self.fluid = canonical

    def _eval(self, output: str, key1: str, value1: float, key2: str, value2: float) -> float:
        """Évalue une sortie CoolProp, avec contrôles et cache."""
        inputs = f"{output}, {key1}={value1!r}, {key2}={value2!r}, {self.fluid}"
        for key, value in ((key1, value1), (key2, value2)):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise PropertyDomainError(f"non-numeric value for pair key {key!r}", inputs)
            if not math.isfinite(float(value)):
                raise PropertyDomainError(f"non-finite value for pair key {key!r}", inputs)
        try:
            result = _props_si_cached(output, key1, float(value1), key2, float(value2), self.fluid)
        except Exception as exc:  # CoolProp raises ValueError and others
            raise PropertyDomainError(str(exc) or type(exc).__name__, inputs) from exc
        if not math.isfinite(result):
            raise PropertyDomainError("non-finite property result", inputs)
        return result

    def state(self, key1: str, value1: float, key2: str, value2: float) -> FluidState:
        """État complet via les appels mono-sortie (voir le protocole)."""
        return FluidState(
            T_K=self.T(key1, value1, key2, value2),
            P_Pa=self.p(key1, value1, key2, value2),
            h_J_per_kg=self.h(key1, value1, key2, value2),
            s_J_per_kgK=self.s(key1, value1, key2, value2),
            rho_kg_per_m3=self.rho(key1, value1, key2, value2),
            x=self.quality(key1, value1, key2, value2),
        )

    def h(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Enthalpie massique (voir le protocole)."""
        return self._eval("H", key1, value1, key2, value2)

    def s(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Entropie massique (voir le protocole)."""
        return self._eval("S", key1, value1, key2, value2)

    def p(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Pression (voir le protocole)."""
        return self._eval("P", key1, value1, key2, value2)

    def T(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Température (voir le protocole)."""
        return self._eval("T", key1, value1, key2, value2)

    def rho(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Masse volumique (voir le protocole)."""
        return self._eval("D", key1, value1, key2, value2)

    def quality(self, key1: str, value1: float, key2: str, value2: float) -> float | None:
        """Titre converti (voir le protocole et la convention du module)."""
        return _quality_or_none(self._eval("Q", key1, value1, key2, value2))

    def saturation_pressure(self, T_K: float) -> float:
        """Pression de saturation via (T, Q=0) — voir la limite point triple du module."""
        return self._eval("P", "T", float(T_K), "Q", 0.0)

    def saturation_temperature(self, P_Pa: float) -> float:
        """Température de saturation via (P, Q=0)."""
        return self._eval("T", "P", float(P_Pa), "Q", 0.0)

    def sound_speed(self, key1: str, value1: float, key2: str, value2: float) -> float:
        """Vitesse du son par AbstractState ; PT refuse toute phase non gazeuse."""
        inputs = f"speed_sound, {key1}={value1!r}, {key2}={value2!r}, {self.fluid}"
        pair = {key1, key2}
        values = {key1: value1, key2: value2}
        if pair == {"P", "T"}:
            input_type, args = cp.PT_INPUTS, (values["P"], values["T"])
        elif pair == {"P", "Q"}:
            input_type, args = cp.PQ_INPUTS, (values["P"], values["Q"])
        elif pair == {"P", "H"}:
            input_type, args = cp.PH_INPUTS, (values["P"], values["H"])
        elif pair == {"P", "S"}:
            input_type, args = cp.PS_INPUTS, (values["P"], values["S"])
        else:
            raise PropertyDomainError(f"unsupported pair for speed of sound: {key1!r}/{key2!r}", inputs)
        for key, value in values.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise PropertyDomainError(f"non-numeric value for pair key {key!r}", inputs)
            if not math.isfinite(float(value)):
                raise PropertyDomainError(f"non-finite value for pair key {key!r}", inputs)
        state = cp.AbstractState("HEOS", self.fluid)
        try:
            state.update(input_type, float(args[0]), float(args[1]))
            if pair == {"P", "T"} and int(state.phase()) != int(cp.iphase_gas):
                raise PropertyDomainError(
                    f"PT state is not gas (phase={state.phase()!r}); refusing speed of sound", inputs
                )
            result = float(state.speed_sound())
        except PropertyDomainError:
            raise
        except Exception as exc:
            raise PropertyDomainError(str(exc) or type(exc).__name__, inputs) from exc
        if not math.isfinite(result) or result <= 0.0:
            raise PropertyDomainError("non-finite or non-positive speed of sound", inputs)
        return result

    def triple_point_temperature(self) -> float:
        """Température du point triple lue dans CoolProp (Ttriple)."""
        try:
            result = float(cp.PropsSI("Ttriple", self.fluid))
        except Exception as exc:
            raise PropertyDomainError(
                str(exc) or type(exc).__name__, f"Ttriple, {self.fluid}"
            ) from exc
        if not math.isfinite(result):
            raise PropertyDomainError(
                "non-finite triple-point temperature", f"Ttriple, {self.fluid}"
            )
        return result

    def critical_temperature(self) -> float:
        """Température critique lue dans CoolProp (Tcrit)."""
        try:
            result = float(cp.PropsSI("Tcrit", self.fluid))
        except Exception as exc:
            raise PropertyDomainError(
                str(exc) or type(exc).__name__, f"Tcrit, {self.fluid}"
            ) from exc
        if not math.isfinite(result):
            raise PropertyDomainError(
                "non-finite critical temperature", f"Tcrit, {self.fluid}"
            )
        return result


# Instance partagée par défaut (sans état hormis son cache).
DEFAULT_BACKEND: PropertyBackend = CoolPropBackend()

#: Clés des propriétés d'état dérivées rapportées par connexion fluide.
CONNECTION_PROPERTY_KEYS = ("rho", "u", "cp", "cv", "mu", "k", "a", "Pr", "phase")

#: Noms de phase lisibles associés aux indices CoolProp (``Phase``).
_PHASE_NAMES = {
    0: "liquid",
    1: "supercritical",
    2: "supercritical gas",
    3: "supercritical liquid",
    4: "critical point",
    5: "gas",
    6: "two-phase",
}

#: Sorties CoolProp numériques couvrant les clés de ``CONNECTION_PROPERTY_KEYS``.
_CONNECTION_OUTPUTS = {
    "rho": "D",
    "u": "U",
    "cp": "C",
    "cv": "CVMASS",
    "mu": "V",
    "k": "L",
    "a": "A",
    "Pr": "PRANDTL",
}


def _finite_number(value: object) -> float | None:
    """Valeur numérique finie, ou ``None`` (jamais d'invention)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def connection_properties(
    fluid: object, T_K: object, p_Pa: object, h_J_per_kg: object = None
) -> dict[str, float | str | None]:
    """Propriétés dérivées d'un point d'état de connexion fluide.

Rôle :
    Pour l'affichage Studio, calculer depuis ``(T, p)`` — qui fixent
    l'état d'un fluide pur — les propriétés que TESPy ne rapporte pas
    directement : masse volumique, énergie interne, chaleurs
    spécifiques, viscosité, conductivité, vitesse du son, nombre de
    Prandtl et phase. Chaque propriété est isolée : un échec CoolProp
    ou un résultat non fini donne ``None`` pour cette clé seule.

Entrées (unités) :
    ``fluid`` : nom d'un fluide pur CoolProp (ou alias), ou
    composition à un seul constituant ``{nom: fraction}`` ;
    ``T_K`` (K) et ``p_Pa`` (Pa) : température et pression du point ;
    ``h_J_per_kg`` (J/kg, optionnel) : enthalpie du point, qui fixe
    l'état diphasique quand ``(T, p)`` seul est indéterminé.

Sorties (unités) :
    Dictionnaire des clés ``CONNECTION_PROPERTY_KEYS`` : ``rho``
    (kg/m3), ``u`` (J/kg), ``cp`` et ``cv`` (J/(kg K)), ``mu``
    (Pa s), ``k`` (W/(m K)), ``a`` (m/s), ``Pr`` (sans unité),
    ``phase`` (chaîne lisible) ; ``None`` quand la propriété n'est
    pas définie en ce point.

Équations :
    Aucune en propre : chaque valeur est la sortie CoolProp
    correspondante évaluée sur le fluide, mise en cache par
    ``_props_si_cached`` ; la paire essayée est ``(P, H)`` quand
    l'enthalpie est fournie (elle fixe aussi le diphasique), sinon
    ``(T, P)`` — repli sur l'autre paire en cas d'échec ; la phase
    traduit l'indice CoolProp ``Phase`` via ``_PHASE_NAMES``
    (indices inconnus : ``None``).

Hypothèses :
    Le point provient d'une résolution convergée ; pour un fluide
    pur, ``(p, h)`` suffit à fixer l'état, y compris en diphasique.

Limites :
    Les mélanges (plusieurs constituants) ne sont pas évalués :
    toutes les clés valent ``None`` plutôt qu'une valeur approchée.
    La vitesse du son peut être indéfinie en diphasique selon le
    backend ; chaque clé dégradée indépendamment.

Statuts :
    Aucun statut physique : la fonction retourne toujours le
    dictionnaire complet, jamais de valeur inventée ; les composantes
    non définies valent ``None``.

Références :
    Documentation CoolProp, sorties ``D``, ``U``, ``C``, ``CVMASS``,
    ``V``, ``L``, ``A``, ``PRANDTL`` et indice ``Phase``.
    """
    result: dict[str, float | str | None] = {
        key: None for key in CONNECTION_PROPERTY_KEYS
    }
    name: str | None = None
    if isinstance(fluid, str) and fluid.strip():
        name = fluid.strip()
    elif isinstance(fluid, dict) and len(fluid) == 1:
        only = next(iter(fluid))
        if isinstance(only, str) and only.strip():
            name = only.strip()
    if name is None:
        return result
    temperature = _finite_number(T_K)
    pressure = _finite_number(p_Pa)
    enthalpy = _finite_number(h_J_per_kg)
    pairs: list[tuple[str, float, str, float]] = []
    if pressure is not None and enthalpy is not None:
        pairs.append(("P", pressure, "H", enthalpy))
    if temperature is not None and pressure is not None:
        pairs.append(("T", temperature, "P", pressure))
    if not pairs:
        return result

    def evaluate(output: str) -> float | None:
        for key1, value1, key2, value2 in pairs:
            try:
                value = _props_si_cached(output, key1, value1, key2, value2, name)
            except Exception:
                continue
            if math.isfinite(value):
                return float(value)
        return None

    for key, output in _CONNECTION_OUTPUTS.items():
        result[key] = evaluate(output)
    phase_raw = evaluate("Phase")
    if phase_raw is not None:
        result["phase"] = _PHASE_NAMES.get(int(round(phase_raw)))
    return result
