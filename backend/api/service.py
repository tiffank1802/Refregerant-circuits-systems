"""Simulation orchestration for the HTTP API: cycle, criteria, graph, cache.

The service calls the pure physics functions and serializes their output.
It never recomputes physics and never raises for a physics status: an
``infeasible`` or ``out_of_domain`` cycle is a normal result.

Identical requests are answered from a process-local, bounded, thread-safe
cache. The physics is deterministic, so a cached answer is exact. The cache
is lost when the process stops and is not shared between processes.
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
    """Serialized outcome of one simulation."""

    result: ResultOut
    criteria: CriteriaResultOut | None
    graph: GraphOut


class SimulationService:
    """Runs simulations and remembers the answers to identical requests."""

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
        """Return ``(bundle, cache_hit)`` for validated inputs."""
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
