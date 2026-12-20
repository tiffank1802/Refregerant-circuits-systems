"""Orchestration des simulations pour l'API HTTP : cycle, critères, graphe, cache.

Le service appelle les fonctions physiques pures et sérialise leur sortie ;
il ne recalcule aucune physique formellement (les dérivations de sérialisation
sont dans ``serialization.py``) et ne lève jamais pour un statut physique :
``infeasible``/``out_of_domain`` sont des résultats normaux.

Les requêtes identiques sont répondues depuis un cache local borné et
sûr en thread (HIT/MISS) ; la physique étant déterministe, une réponse
en cache est exacte. Cache perdu à l'arrêt du processus, non partagé.
"""

from __future__ import annotations

import json
from collections import OrderedDict
from dataclasses import astuple, dataclass
from threading import Lock

from r718_cycles.criteria import CriteriaParams, evaluate_criteria
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.graphs import graph_for
from r718_cycles.types import Conditions

from api.errors import ApiError
from api.schemas import CriteriaResultOut, GraphOut, ResultOut
from api.serialization import criteria_to_json, graph_to_json, result_to_json


@dataclass(frozen=True)
class SimulationBundle:
    """Sortie sérialisée d'une simulation (résultat, critères, graphe).

Rôle :
    À utiliser comme conteneur intermédiaire entre le calcul
    physique et les modèles de réponse HTTP. Il regroupe les trois
    sérialisations (résultat, critères éventuels, graphe) sans
    porter ni les entrées ni la provenance, qui vivent dans
    l'enveloppe HTTP.
Entrées (unités) :
    ``result``/``criteria``/``graph`` : objets du contrat v1.0 (SI) ;
    ``criteria`` est None sans paramètres de critères.

Sorties (unités) :
    Même objet immuable (dataclass frozen).

Équations :
    Aucune : assemblage des trois sérialisations.

Hypothèses :
    Les objets sont ceux produits par ``_compute`` puis mis en cache.

Limites :
    Ne porte ni les entrées ni la provenance des critères (enveloppe HTTP).

Statuts :
    Aucun statut propre.

Références :
    TODO: à compléter après vérification des sources.
"""

    result: ResultOut
    criteria: CriteriaResultOut | None
    graph: GraphOut


class SimulationService:
    """Exécute les simulations et mémorise les réponses aux requêtes identiques.

Rôle :
    À utiliser pour exécuter les simulations de l'API en réponse aux
    requêtes HTTP, avec mémorisation des requêtes identiques. Le
    cache local borné rend les réponses répétées exactes et
    immédiates dans la durée de vie du processus.
Entrées (unités) :
    ``cache_size`` (entier >= 0 ; 0 désactive le cache).

Sorties (unités) :
    Méthodes ``simulate`` (bundle + indicateur de hit) et compteurs
    ``hits``/``misses`` (1).

Équations :
    Clé de cache : JSON canonique (topologie, conditions, paramètres
    triés, critères) ; insertion en fin de file LRU bornée.

Hypothèses :
    Le calcul reste déterministe : un hit est exact, jamais périmé
    dans la vie du processus.

Limites :
    Cache local au processus : perdu à l'arrêt, non partagé entre processus.

Statuts :
    ``simulate`` ne lève que ``ApiError`` 422 pour un graphe non
    constructible (paramètres déjà validés en amont normalement).

Références :
    TODO: à compléter après vérification des sources.
"""

    def __init__(self, cache_size: int) -> None:
        self._cache_size = max(0, int(cache_size))
        self._cache: OrderedDict[str, SimulationBundle] = OrderedDict()
        self._lock = Lock()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def _key(
        topology_id: str,
        conditions: Conditions,
        params: dict[str, float],
        criteria: CriteriaParams | None,
    ) -> str:
        return json.dumps(
            [
                topology_id,
                list(astuple(conditions)),
                sorted(params.items()),
                None if criteria is None else list(astuple(criteria)),
            ]
        )

    def simulate(
        self,
        topology_id: str,
        conditions: Conditions,
        params: dict[str, float],
        criteria: CriteriaParams | None = None,
    ) -> tuple[SimulationBundle, bool]:
        """Simule un cycle (avec cache) et renvoie bundle et hit/miss.

Rôle :
    À utiliser côté routes pour simuler un cycle déjà validé et
    savoir si la réponse vient du cache. La méthode ne lève pas pour
    un statut physique : infeasible ou out_of_domain sont des
    résultats normaux rapportés dans le Result.
Entrées (unités) :
    ``topology_id`` (str) ; ``conditions`` (K, W) ; ``params`` (mapping
    validé, unités du contrat) ; ``criteria`` (CriteriaParams ou None).

Sorties (unités) :
    ``(SimulationBundle, cache_hit)`` : résultat/critères/graphe
    sérialisés (SI) et booléen d hit de cache.

Équations :
    Clé = dump JSON de [topologie, conditions, paramètres triés,
    critères] ; calcul délégué à ``_compute`` en cas de miss.

Hypothèses :
    Les paramètres sont supposés déjà validés par la couche HTTP.

Limites :
    Un hit ne relance aucun calcul ; un miss calcule hors verrou.

Statuts :
    Aucune exception pour les statuts physiques (ils sont dans le Result).

Références :
    TODO: à compléter après vérification des sources.
"""
        key = self._key(topology_id, conditions, params, criteria)
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                self.hits += 1
                return cached, True

        bundle = self._compute(topology_id, conditions, params, criteria)
        with self._lock:
            self.misses += 1
            if self._cache_size > 0:
                self._cache[key] = bundle
                self._cache.move_to_end(key)
                while len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)
        return bundle, False

    @staticmethod
    def _compute(
        topology_id: str,
        conditions: Conditions,
        params: dict[str, float],
        criteria: CriteriaParams | None,
    ) -> SimulationBundle:
        result = TOPOLOGIES[topology_id].run(conditions, params)
        try:
            graph = graph_for(topology_id, params)
        except ValueError as exc:
            raise ApiError(422, "validation_error", str(exc), field="params") from exc
        criteria_out = (
            None
            if criteria is None
            else criteria_to_json(evaluate_criteria(result, conditions, criteria))
        )
        return SimulationBundle(
            result=result_to_json(result, conditions),
            criteria=criteria_out,
            graph=graph_to_json(graph, result),
        )


__all__ = ["SimulationBundle", "SimulationService"]
