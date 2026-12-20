"""Composant compresseur : compression adiabatique à rendement isentropique constant.

Hypothèses (règle n°6 du projet) :
- écoulement permanent, adiabatique (aucune perte vers l'extérieur) ;
- énergies cinétique et potentielle négligées dans le composant ;
- rendement isentropique constant ``eta_is`` au point de calcul, défini par
  ``eta_is = (h2s - h1) / (h2 - h1)`` où l'état 2s est la fin isentropique à
  la pression de refoulement, d'où ``h2 = h1 + (h2s - h1) / eta_is`` ;
- aucune perte de pression interne : les états sont évalués exactement aux
  pressions d'aspiration et de refoulement données ;
- la valeur de ``eta_is`` est fournie par l'appelant : aucune valeur de la
  littérature n'est affirmée ici (règle n°3, aucun défaut).

Fonction pure : entrées numériques/propriétés, état en sortie, sans E/S ni
état global (règle de portabilité). Voir docs/contract.md pour les unités.
"""

from __future__ import annotations

import math

from r718_cycles.props import FluidState, PropertyBackend


def compress(
    backend: PropertyBackend,
    suction: FluidState,
    discharge_pressure_Pa: float,
    eta_is: float,
) -> FluidState:
    """Comprime un état d'aspiration jusqu'à la pression de refoulement.

Rôle :
    Applique la détente inverse isentropique corrigée par ``eta_is`` pour
    obtenir l'état réel de refoulement.

Entrées (unités) :
    ``backend`` (PropertyBackend) ; ``suction`` (FluidState SI) ;
    ``discharge_pressure_Pa`` (Pa) > 0 ; ``eta_is`` (1, dans (0, 1]).

Sorties (unités) :
    ``FluidState`` réel de refoulement (K, Pa, J/kg, J/(kg K), kg/m3,
    titre 1 ou None), à ``discharge_pressure_Pa``.

Équations :
    h2s = h(P_ref, s1) ; h2 = h1 + (h2s − h1)/eta_is ; état (P_ref, h2).
    Voir la docstring du module.

Hypothèses :
    Celles du module : adiabatique, rendements constants, pas de perte
    de pression interne, énergies cinétique/potentielle négligées.

Limites :
    Rendement constant indépendant du point (pas de carte de compresseur) ;
    aucun couplage géométrie/performance (voir la feuille de route, D1).

Statuts :
    ``ValueError`` si ``eta_is`` est hors (0, 1] ou la pression <= 0/non
    finie ; ``TypeError`` si un type est faux ;
    ``PropertyDomainError`` si un état sort du domaine du backend.
    (Ce sont des erreurs de programmation ou de domaine, pas un résultat
    physique : les cycles les traduisent en statuts.)

Références :
    TODO: à compléter après vérification des sources.
"""
    if isinstance(eta_is, bool) or not isinstance(eta_is, (int, float)):
        raise TypeError(f"eta_is must be a real number, got {type(eta_is).__name__}")
    if isinstance(discharge_pressure_Pa, bool) or not isinstance(
        discharge_pressure_Pa, (int, float)
    ):
        raise TypeError(
            "discharge_pressure_Pa must be a real number, "
            f"got {type(discharge_pressure_Pa).__name__}"
        )
    if not math.isfinite(float(eta_is)) or not (0.0 < float(eta_is) <= 1.0):
        raise ValueError(f"eta_is must lie in (0, 1], got {eta_is!r}")
    if not math.isfinite(float(discharge_pressure_Pa)) or discharge_pressure_Pa <= 0.0:
        raise ValueError(
            f"discharge_pressure_Pa must be positive and finite, got {discharge_pressure_Pa!r}"
        )

    eta = float(eta_is)
    p2 = float(discharge_pressure_Pa)
    isentropic = backend.state("P", p2, "S", suction.s_J_per_kgK)
    h2 = suction.h_J_per_kg + (isentropic.h_J_per_kg - suction.h_J_per_kg) / eta
    return backend.state("P", p2, "H", h2)


def specific_work_J_per_kg(suction: FluidState, discharge: FluidState) -> float:
    """Travail massique du compresseur entre deux états.

Rôle :
    Calcule ``h2 - h1`` pour les états d'aspiration et de refoulement.

Entrées (unités) :
    ``suction`` et ``discharge`` (FluidState SI).

Sorties (unités) :
    Travail massique (J/kg), positif en compression.

Équations :
    w = h_refoulement − h_aspiration (même définition que le module).

Hypothèses :
    Celles du module (adiabatique, énergies négligées).

Limites :
    Ne dit rien du rendement ni de la puissance (débit × w).

Statuts :
    Aucun : différence de deux champs finis par construction.

Références :
    TODO: à compléter après vérification des sources.
"""
    return discharge.h_J_per_kg - suction.h_J_per_kg
