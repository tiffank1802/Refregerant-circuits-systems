"""Shared value types: the Conditions/Result contract for every cycle.

Units are SI throughout (Rule #4): temperatures [K], pressures [Pa],
enthalpies [J/kg], entropies [J/(kg*K)], mass flows [kg/s], powers [W].
Field names carry their unit suffixes so the v1.0 JSON contract cannot be
misread.

Validation policy (agreed for contract v1.0):
- ``Conditions`` raises ``TypeError``/``ValueError`` only for programmer
  errors: wrong types (including ``bool``) and non-finite values.
- Physically infeasible but well-typed inputs (``T_cond <= T_evap``,
  ``Q_evap <= 0``) are *not* rejected here; cycles report them as
  ``Result(status="infeasible", ...)`` so parameter sweeps never crash.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass, field
from typing import Literal

Status = Literal["ok", "not_converged", "infeasible", "out_of_domain"]

CELSIUS_OFFSET_K = 273.15


def _check_number(name: str, value: object) -> float:
    """Convertit en float fini ; lève uniquement pour les erreurs de programmation."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite, got {result!r}")
    return result


@dataclass(frozen=True)
class Conditions:
    """Conditions de fonctionnement partagées par tous les cycles.

Rôle :
    Conteneur immuable des conditions communes, entré par l'utilisateur.

Entrées (champs, unités) :
    ``T_evap_K`` (K), ``T_cond_K`` (K), ``Q_evap_W`` (W) : requis ;
    ``T_source_K`` (K ou None) : température de source motrice éventuelle,
    inutilisée par les cycles électriques purs (recopiée en résultats).

Sorties (unités) :
    Même objet immuable (dataclass frozen), champs en float finis (SI).

Équations :
    Aucune ; la faisabilité physique est jugée par chaque cycle.

Hypothèses :
    Les températures sont celles des saturations évaporateur/condenseur ;
    ``Q_evap_W`` est le duty frigorifique requis (> 0 pour un résultat ok).

Limites :
    Ne valide pas la faisabilité physique (voir le module) ; ne convertit
    pas d'unités (``from_celsius`` est un constructeur de confort).

Statuts :
    ``TypeError``/``ValueError`` si un champ est d'un type faux, un
    booléen, ou non fini (erreur de programmation uniquement).

Références :
    TODO: à compléter après vérification des sources.
"""

    T_evap_K: float
    T_cond_K: float
    Q_evap_W: float
    T_source_K: float | None = None

    def __post_init__(self) -> None:
        """Normalise les champs en float finis (erreurs de programmation uniquement)."""
        object.__setattr__(self, "T_evap_K", _check_number("T_evap_K", self.T_evap_K))
        object.__setattr__(self, "T_cond_K", _check_number("T_cond_K", self.T_cond_K))
        object.__setattr__(self, "Q_evap_W", _check_number("Q_evap_W", self.Q_evap_W))
        if self.T_source_K is not None:
            object.__setattr__(
                self, "T_source_K", _check_number("T_source_K", self.T_source_K)
            )

    @classmethod
    def from_celsius(
        cls,
        t_evap_c: float,
        t_cond_c: float,
        q_evap_w: float,
        t_source_c: float | None = None,
    ) -> Conditions:
        """Construit des Conditions depuis des températures en °C.

Rôle :
    Constructeur de confort pour tests et affichages (conversion unique ici).

Entrées (unités) :
    ``t_evap_c``, ``t_cond_c``, ``t_source_c`` (°C, ce dernier optionnel) ;
    ``q_evap_w`` (W).

Sorties (unités) :
    ``Conditions`` en SI (K, W) : °C + 273,15, duty inchangé.

Équations :
    T(K) = T(°C) + 273,15 pour chaque température fournie.

Hypothèses :
    La conversion est exacte par définition de l'échelle Celsius.

Limites :
    N'applique aucune validation physique supplémentaire.

Statuts :
    ``TypeError``/``ValueError`` si une entrée n'est pas un nombre fini.

Références :
    TODO: à compléter après vérification des sources.
"""
        _check_number("t_evap_c", t_evap_c)
        _check_number("t_cond_c", t_cond_c)
        _check_number("q_evap_w", q_evap_w)
        t_source_k = None
        if t_source_c is not None:
            t_source_k = _check_number("t_source_c", t_source_c) + CELSIUS_OFFSET_K
        return cls(
            T_evap_K=float(t_evap_c) + CELSIUS_OFFSET_K,
            T_cond_K=float(t_cond_c) + CELSIUS_OFFSET_K,
            Q_evap_W=float(q_evap_w),
            T_source_K=t_source_k,
        )


@dataclass(frozen=True)
class StatePoint:
    """Un point d'état numéroté d'un cycle (SI).

Rôle :
    Décrit un état du cycle pour les bilans, le graphe et les diagrammes.

Entrées (champs, unités) :
    ``index`` (1) : rang contigu à partir de 1 ; ``role`` (str) :
    identifiant stable, unique dans le résultat ; ``label`` (str) ;
    ``T_K`` (K), ``P_Pa`` (Pa), ``h_J_per_kg`` (J/kg),
    ``s_J_per_kgK`` (J/(kg K)), ``rho_kg_per_m3`` (kg/m3) ;
    ``x`` (1 ou None hors du dôme).

Sorties (unités) :
    Même objet immuable (dataclass frozen), unités ci-dessus.

Équations :
    Aucune : valeurs produites par le cycle via le backend de propriétés.

Hypothèses :
    Les points sont numérotés contigu de 1 à N (règle du projet) ; l'ordre
    de boucle est documenté par chaque module de cycle.

Limites :
    ``x`` est None en monophasique ; aucun débit massique ici (il se
    déduit des rôles côté sérialisation, voir docs/contract.md).

Statuts :
    Aucun : simple conteneur produit par les cycles.

Références :
    TODO: à compléter après vérification des sources.
"""

    id: int
    label: str
    T_K: float
    P_Pa: float
    h_J_per_kg: float
    s_J_per_kgK: float
    rho_kg_per_m3: float
    x: float | None  # vapour quality; None for single-phase states
    role: str = ""  # stable machine-readable id, e.g. "comp1_discharge" (JSON contract)


@dataclass(frozen=True)
class Result:
    """Structure de résultat uniforme renvoyée par tous les cycles.

Rôle :
    Porte le statut, les performances et les points d'état d'un cycle,
    sans jamais masquer un échec derrière un nombre par défaut.

Entrées (champs, unités) :
    ``topology_id``/``status``/``reason``/``warnings``/``cop_basis`` ;
    ``cop`` (1), ``electric_power_W`` (W), ``thermal_input_power_W`` (W),
    ``mass_flow_kg_per_s`` (kg/s), ``condenser_duty_W`` (W),
    ``suction_volume_flow_m3_per_s`` (m3/s), ``pressure_ratio`` (1),
    ``discharge_temperature_K`` (K) ; listes par étage (rapports 1,
    températures K, débits volumiques m3/s, duties W) ;
    ``state_points`` ; ``parameters_used`` ; ``warnings`` ;
    ``stage_intercooler_duties_W`` (W) ; ``intercooler_duty_W`` (W ou None) ;
    ``diagnostics`` (scalaires du cycle, unités propres à chaque clé) ;
    extensions ultérieures (rétrocompatibles).

Sorties (unités) :
    Même objet immuable ; en statut non-ok, les champs numériques sont
    None et ``state_points`` est vide.

Équations :
    Celles de chaque cycle (voir son module) ; les bilans de masse et
    d'énergie se referment sur ces champs (tests à 1e-6).

Hypothèses :
    ``mass_flow_kg_per_s`` est le débit d'évaporateur (primaire) ;
    les champs par étage sont alignés sur les étages de compression.

Limites :
    Pas de champ pour les puissances compresseur/pompe séparées (voir
    ``diagnostics`` des cycles concernés) ni pour les aires éjecteur.

Statuts :
    ``ok`` = calcul complet ; ``not_converged``, ``infeasible``,
    ``out_of_domain`` = échec expliqué par ``reason``, sans nombre inventé.

Références :
    TODO: à compléter après vérification des sources.
"""

    topology_id: str
    status: Status
    reason: str | None
    cop: float | None
    electric_power_W: float | None
    thermal_input_power_W: float | None
    mass_flow_kg_per_s: float | None
    condenser_duty_W: float | None
    suction_volume_flow_m3_per_s: float | None
    pressure_ratio: float | None
    discharge_temperature_K: float | None
    state_points: tuple[StatePoint, ...] = ()
    parameters_used: dict[str, float | None] = field(default_factory=dict)
    # --- Extensions ultérieures (rétrocompatibles ; les défauts préservent les résultats antérieurs)
    warnings: tuple[str, ...] = ()
    stage_pressure_ratios: tuple[float, ...] = ()
    stage_discharge_temperatures_K: tuple[float, ...] = ()
    intercooler_duty_W: float | None = None
    mass_flows_kg_per_s: dict[str, float] = field(default_factory=dict)
    stage_suction_volume_flows_m3_per_s: tuple[float, ...] = ()
    stage_intercooler_duties_W: tuple[float, ...] = ()
    cop_basis: Literal["electric", "thermal", "hybrid"] = "electric"
    diagnostics: dict[str, float] = field(default_factory=dict)

    @property
    def COP(self) -> float | None:
        """Alias de ``cop`` avec la casse conventionnelle (COP).

Rôle :
    Expose le COP sous le nom usuel COP (contrat JSON).

Entrées (unités) :
    Aucune (propriété de ``Result``).

Sorties (unités) :
    ``cop`` (1 ou None), inchangé.

Équations :
    Aucune : simple alias.

Hypothèses :
    ``cop`` est déjà calculé par le cycle.

Limites :
    Ne dit rien de la base (voir ``cop_basis``).

Statuts :
    None quand le cycle est en échec.

Références :
    TODO: à compléter après vérification des sources.
"""
        return self.cop


@dataclass(frozen=True)
class ParameterSpec:
    """Métadonnées d'un paramètre de cycle éditable par l'utilisateur.

Rôle :
    Décrit un paramètre pour l'API et l'interface (nom, unité, bornes).

Entrées (champs, unités) :
    ``name`` (str) ; ``unit`` (str) ; ``minimum``/``maximum``/``default``
    (nombres dans l'unité du paramètre, ou None) ; ``description`` (str).

Sorties (unités) :
    Même objet immuable (dataclass frozen).

Équations :
    Aucune.

Hypothèses :
    ``default is None`` signifie « requis, sans valeur inventée » pour les
    paramètres physiques (règle du projet) ; les défauts définitoires
    (par ex. une surchauffe nulle) sont explicites dans la description.

Limites :
    Ne porte ni groupe ni indicateur « illustrative » : ces métadonnées
    d'interface sont ajoutées dans ``api/topology.py``.

Statuts :
    Aucun validation ici ; les cycles jugent les valeurs reçues.

Références :
    TODO: à compléter après vérification des sources.
"""

    name: str
    unit: str
    minimum: float | None
    maximum: float | None
    description: str
    default: float | None = None  # None means: required, no invented default
    depends_on: str | None = None
    active_values: tuple[int | float, ...] | None = None
    choices: tuple[str, ...] | None = None
