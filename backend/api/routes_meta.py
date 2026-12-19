"""Read-only description endpoints: health, topologies, presets."""

from __future__ import annotations

import subprocess
from functools import lru_cache
from importlib import metadata

import r718_cycles
from fastapi import APIRouter
from r718_cycles.cycles import TOPOLOGIES

from api.errors import ApiError
from api.presets import PRESETS
from api.schemas import TopologySpecOut
from api.schemas_http import HealthOut, PresetListOut, TopologyListOut
from api.settings import REPO_ROOT
from api.topology import build_topology_spec

API_VERSION = "v1"
router = APIRouter(tags=["meta"])


@lru_cache(maxsize=1)
def _git_commit() -> str | None:
    """Commit of the running code, or None outside a git checkout."""
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True,
            text=True, timeout=2.0, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    commit = completed.stdout.strip()
    return commit if completed.returncode == 0 and commit else None


@router.get("/health", response_model=HealthOut)
def get_health() -> HealthOut:
    """Liveness and the versions every result depends on."""
    return HealthOut(
        api_version=API_VERSION,
        package_version=r718_cycles.__version__,
        coolprop_version=metadata.version("CoolProp"),
        git_commit=_git_commit(),
    )


@router.get("/topologies", response_model=TopologyListOut)
def get_topologies() -> TopologyListOut:
    """Every registered topology with its parameters."""
    return TopologyListOut(topologies=[build_topology_spec(tid) for tid in TOPOLOGIES])


@router.get("/topologies/{topology_id}", response_model=TopologySpecOut)
def get_topology(topology_id: str) -> TopologySpecOut:
    """One topology with its parameters."""
    if topology_id not in TOPOLOGIES:
        raise ApiError(
            404, "unknown_topology", f"unknown topology {topology_id!r}", field="topology_id"
        )
    return build_topology_spec(topology_id)


@router.get("/presets", response_model=PresetListOut)
def get_presets() -> PresetListOut:
    """Named illustrative presets (none of their values is a literature value)."""
    return PresetListOut(presets=list(PRESETS.values()))


__all__ = ["API_VERSION", "router"]
