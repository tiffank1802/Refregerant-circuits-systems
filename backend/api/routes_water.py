"""HTTP routes for water saturation curves."""

from __future__ import annotations

from fastapi import APIRouter, Request

from api.runtime import run_with_timeout
from api.schemas_http import SaturationOut
from api.water import saturation_curve

router = APIRouter(tags=["water"])

__all__ = ["router"]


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
