"""Routes HTTP des courbes de saturation de l'eau."""

from __future__ import annotations

from fastapi import APIRouter, Request

from api.runtime import run_with_timeout
from api.schemas_http import SaturationOut
from api.water import saturation_curve

router = APIRouter(tags=["water"])

__all__ = ["router"]


# Rôle : Expose la courbe de saturation de l'eau pour les diagrammes de cycle.
# Entrées (unités) :
#     Paramètres de requête T_min_K et T_max_K (K), n (1, défaut 100).
# Sorties (unités) :
#     SaturationOut (tableaux alignés : T_K, P_Pa, hf/hg, sf/sg, vf/vg).
# Équations :
#     Aucune, hors la courbe de saturation du backend (voir api/water.py).
# Hypothèses :
#     Le calcul est délégué au thread pool avec le délai de requête.
# Limites :
#     Bornes triple-point/critique et nombre maximal de points imposés.
# Statuts :
#     422 out_of_bounds/validation_error/out_of_domain selon le cas ; 504 si
#     le calcul dépasse le délai.
# Références :
#     TODO: à compléter après vérification des sources
@router.get("/water/saturation", response_model=SaturationOut)
async def get_saturation(
    request: Request, T_min_K: float, T_max_K: float, n: int = 100
) -> SaturationOut:
    """Saturation curve of water between the triple and critical points."""
    settings = request.app.state.settings
    return await run_with_timeout(
        lambda: saturation_curve(T_min_K, T_max_K, n, settings.max_saturation_points),
        settings.request_timeout_s,
    )
