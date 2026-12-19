"""HTTP routes serving precomputed selection maps."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from api.maps_store import list_maps, load_map
from api.schemas_http import MapIndexOut

router = APIRouter(tags=["maps"])

__all__ = ["router"]


@router.get("/maps", response_model=MapIndexOut)
def get_maps(request: Request) -> MapIndexOut:
    """List the available precomputed selection maps."""
    return list_maps(request.app.state.settings.maps_dir)


@router.get("/maps/{name}")
def get_map(request: Request, name: str) -> dict[str, Any]:
    """Return one precomputed selection map by name."""
    return load_map(request.app.state.settings.maps_dir, name)
