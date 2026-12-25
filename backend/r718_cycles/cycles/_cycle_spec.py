"""Type d'enregistrement d'une topologie du registre (contrat interne).

Définit le type de fonction de cycle canonique et l'enregistrement
``CycleSpec`` consommés par le registre ``TOPOLOGIES`` : identité,
fonction de cycle et métadonnées des paramètres en un seul objet
immuable. Le registre lui-même vit dans ``_topologies.py`` et le paquet
``cycles`` le ré-exporte sans changement d'interface.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from r718_cycles.types import Conditions, ParameterSpec, Result

CycleFn = Callable[[Conditions, Mapping[str, float]], Result]


@dataclass(frozen=True)
class CycleSpec:
    """Enregistrement d'une topologie dans le registre TOPOLOGIES.

    Rôle :
        À utiliser pour déclarer une topologie dans le registre TOPOLOGIES : identité, fonction de cycle et métadonnées des paramètres en un seul enregistrement. L'API et le frontend lisent ce registre sans jamais être modifiés lors de l'ajout d'un cycle (règle 7).

    Entrées (unités) :
        ``topology_id`` (str) ; ``label`` (str) ; ``description`` (str) ; ``run`` (callable Conditions, params -> Result) ; ``parameters`` (tuple de ParameterSpec : noms, unités SI, défauts éventuels et bornes).

    Sorties (unités) :
        Même objet immuable (dataclass frozen), stocké dans ``TOPOLOGIES`` sous la clé ``topology_id``.

    Équations :
        Aucune : donnée déclarative du registre.

    Hypothèses :
        Chaque fonction de cycle suit la signature canonique et renvoie un Result avec statut ; les paramètres sans défaut sont requis (pas de valeur de littérature inventée).

    Limites :
        Le registre est l'unique endroit où une topologie se déclare ; un CycleSpec incomplet serait détecté par les tests de contrat.

    Statuts :
        Aucun statut propre : la construction est totale pour des champs valides.

    Références :
        TODO: à compléter après vérification des sources.
    """

    topology_id: str
    label: str
    description: str
    run: CycleFn
    parameters: tuple[ParameterSpec, ...]

__all__ = ["CycleFn", "CycleSpec"]
