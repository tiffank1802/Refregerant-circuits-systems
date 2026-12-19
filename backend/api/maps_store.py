"""Read precomputed selection-map JSON files (no computation).

The API serves maps as-is; it never runs sweeps. Maps are produced offline by
``scripts/build_maps.py`` and stored under ``Settings.maps_dir``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from api.errors import ApiError
from api.schemas_http import MapEntryOut, MapIndexOut

_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

__all__ = ["list_maps", "load_map"]


def _entry_from_data(name: str, data: dict[str, Any]) -> MapEntryOut:
    """Build a :class:`MapEntryOut` from a parsed map payload."""
    prov = data.get("provenance")
    prov_dict = prov if isinstance(prov, dict) else {}

    criterion = prov_dict.get("criterion")
    scenario = prov_dict.get("scenario")
    illustrative = prov_dict.get("illustrative")

    constraint_set: str | None = None
    raw_constraints = prov_dict.get("constraint_set")
    if isinstance(raw_constraints, dict):
        raw_name = raw_constraints.get("name")
        if isinstance(raw_name, str):
            constraint_set = raw_name

    return MapEntryOut(
        name=name,
        criterion=criterion if isinstance(criterion, str) else None,
        scenario=scenario if isinstance(scenario, str) else None,
        constraint_set=constraint_set,
        parsimonious=prov_dict.get("parsimony_tol") is not None,
        illustrative=illustrative if isinstance(illustrative, bool) else None,
    )


def list_maps(maps_dir: Path) -> MapIndexOut:
    """List the available precomputed maps in *maps_dir*.

    Returns an empty index (``maps_dir_exists=False``) when the directory is
    missing. ``index.json`` is excluded; unreadable or non-object JSON files are
    skipped silently.
    """
    if not maps_dir.is_dir():
        return MapIndexOut(maps_dir_exists=False, maps=[])

    entries: list[MapEntryOut] = []
    for path in sorted(maps_dir.glob("*.json")):
        if path.name == "index.json":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        entries.append(_entry_from_data(path.stem, data))
    return MapIndexOut(maps_dir_exists=True, maps=entries)


def load_map(maps_dir: Path, name: str) -> dict[str, Any]:
    """Load a single precomputed map by *name* (file stem).

    Raises :class:`ApiError` (404, ``unknown_map``) for invalid names, missing
    files, or non-object/invalid JSON content.
    """
    if not _NAME_RE.match(name) or ".." in name or name == "index":
        raise ApiError(404, "unknown_map", f"unknown map {name!r}", field="name")

    path = maps_dir / f"{name}.json"
    if not path.is_file():
        raise ApiError(404, "unknown_map", f"unknown map {name!r}", field="name")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ApiError(404, "unknown_map", f"unknown map {name!r}", field="name") from exc

    if not isinstance(data, dict):
        raise ApiError(404, "unknown_map", f"unknown map {name!r}", field="name")
    return data
