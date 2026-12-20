"""Endpoints de calcul : graphe, simulation, comparaison.

Un statut physique autre que ``ok`` est une réponse HTTP 200 normale portant
``result.status`` et ``result.reason``. Seuls les problèmes de requête sont des
erreurs. ``/compare`` renvoie les éléments côte à côte sans jamais les classer :
les COPs de bases différentes ne doivent pas être classés entre eux.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from r718_cycles.graphs import graph_for
from r718_cycles.types import Conditions

from api.criteria_inputs import resolve_criteria
from api.errors import ApiError
from api.runtime import run_with_timeout
from api.schemas import ConditionsIn, GraphOut
from api.schemas_http import (
    CompareItemOut,
    CompareRequest,
    CompareResponse,
    GraphRequest,
    SimulateRequest,
    SimulateResponse,
)
from api.serialization import graph_to_json
from api.service import SimulationBundle, SimulationService
from api.settings import Settings
from api.validation import validate_params

router = APIRouter(tags=["simulation"])


def _conditions(body: ConditionsIn) -> Conditions:
    """Convertit le modèle de requête en Conditions du cœur (SI, inchangées)."""
    return Conditions(
        T_evap_K=body.T_evap_K, T_cond_K=body.T_cond_K,
        Q_evap_W=body.Q_evap_W, T_source_K=body.T_source_K,
    )


# Rôle : Construit le graphe de circuit d'une topologie sans lancer de
#     simulation.
# Entrées (unités) :
#     topology_id (str) et params (nombres du contrat) dans le corps.
# Sorties (unités) :
#     GraphOut (débits d'arêtes null : aucun résultat associé).
# Équations :
#     Aucune dans la route : voir le service et le cœur physique.
# Hypothèses :
#     Validation des paramètres contre la TopologySpec avant construction.
# Limites :
#     Ne calcule rien par elle-même.
# Statuts :
#     Statuts physiques en 200 ; problèmes de requête en 4xx enveloppés ; 504
#     si délai dépassé.
# Références : TODO: à compléter après vérification des sources
@router.post("/graph", response_model=GraphOut)
def post_graph(request: Request, body: GraphRequest) -> GraphOut:
    """Circuit graph of a topology for the given parameters (no simulation)."""
    settings: Settings = request.app.state.settings
    params = validate_params(body.topology_id, body.params, settings.max_n_stages)
    try:
        graph = graph_for(body.topology_id, params)
    except ValueError as exc:
        raise ApiError(422, "validation_error", str(exc), field="params") from exc
    return graph_to_json(graph, None)


# Rôle : Exécute un cycle et renvoie résultat, critères éventuels et graphe.
# Entrées (unités) :
#     topology_id, conditions (K, W), params (unités du contrat), et
#     criteria_params explicites ou preset (jamais les deux).
# Sorties (unités) :
#     SimulateResponse (200 même en statut physique non-ok) + en-tête X-Cache.
# Équations :
#     Aucune dans la route : voir le service et le cœur physique.
# Hypothèses :
#     Calcul délégué au thread pool avec délai de requête ; cache local aux
#     requêtes identiques.
# Limites :
#     Ne calcule rien par elle-même.
# Statuts :
#     Statuts physiques en 200 ; problèmes de requête en 4xx enveloppés ; 504
#     si délai dépassé.
# Références : TODO: à compléter après vérification des sources
@router.post("/simulate", response_model=SimulateResponse)
async def post_simulate(
    request: Request, response: Response, body: SimulateRequest
) -> SimulateResponse:
    """Run one cycle; optionally evaluate the comparison criteria."""
    settings: Settings = request.app.state.settings
    service: SimulationService = request.app.state.service
    params = validate_params(body.topology_id, body.params, settings.max_n_stages)
    conditions = _conditions(body.conditions)
    criteria, provenance = resolve_criteria(conditions, body.criteria_params, body.preset)

    bundle, hit = await run_with_timeout(
        lambda: service.simulate(body.topology_id, conditions, params, criteria),
        settings.request_timeout_s,
    )
    response.headers["X-Cache"] = "hit" if hit else "miss"
    request.state.log_fields = {
        "topology_id": body.topology_id,
        "result_status": bundle.result.status,
        "cache": "hit" if hit else "miss",
    }
    return SimulateResponse(
        result=bundle.result, criteria=bundle.criteria, graph=bundle.graph,
        criteria_provenance=provenance,
    )


# Rôle : Exécute plusieurs topologies aux mêmes conditions, sans aucun
#     classement.
# Entrées (unités) :
#     conditions partagées (K, W), items (<= 8 : topologie + paramètres),
#     criteria_params ou preset pour les critères.
# Sorties (unités) :
#     CompareResponse : items dans l'ordre demandé (résultat, critères),
#     provenance des critères ; aucun rang n'est renvoyé.
# Équations :
#     Aucune dans la route : voir le service et le cœur physique.
# Hypothèses :
#     Les COPs de bases différentes ne sont jamais comparés entre eux.
# Limites :
#     Ne calcule rien par elle-même.
# Statuts :
#     Statuts physiques en 200 ; problèmes de requête en 4xx enveloppés ; 504
#     si délai dépassé.
# Références : TODO: à compléter après vérification des sources
@router.post("/compare", response_model=CompareResponse)
async def post_compare(request: Request, body: CompareRequest) -> CompareResponse:
    """Run several topologies at the same conditions (no ranking)."""
    settings: Settings = request.app.state.settings
    service: SimulationService = request.app.state.service
    if not body.items:
        raise ApiError(422, "validation_error", "items must not be empty", field="items")
    if len(body.items) > settings.max_compare_items:
        raise ApiError(
            422, "too_many_items",
            f"at most {settings.max_compare_items} items can be compared", field="items",
        )
    conditions = _conditions(body.conditions)
    criteria, provenance = resolve_criteria(conditions, body.criteria_params, body.preset)
    validated: list[tuple[str, str, dict[str, float]]] = []
    for index, item in enumerate(body.items):
        try:
            params = validate_params(item.topology_id, item.params, settings.max_n_stages)
        except ApiError as exc:
            raise ApiError(
                exc.status_code, exc.code, exc.message, field=f"items.{index}.{exc.field}"
            ) from exc
        validated.append((item.label or item.topology_id, item.topology_id, params))

    def run_all() -> list[tuple[SimulationBundle, bool]]:
        return [
            service.simulate(topology_id, conditions, params, criteria)
            for _label, topology_id, params in validated
        ]

    outcomes = await run_with_timeout(run_all, settings.request_timeout_s)
    request.state.log_fields = {
        "topology_id": ",".join(topology_id for _l, topology_id, _p in validated),
        "result_status": ",".join(bundle.result.status for bundle, _hit in outcomes),
        "cache": ",".join("hit" if hit else "miss" for _bundle, hit in outcomes),
    }
    return CompareResponse(
        items=[
            CompareItemOut(
                label=label, topology_id=topology_id,
                result=bundle.result, criteria=bundle.criteria,
            )
            for (label, topology_id, _params), (bundle, _hit) in zip(
                validated, outcomes, strict=True
            )
        ],
        criteria_provenance=provenance,
    )


__all__ = ["router"]
