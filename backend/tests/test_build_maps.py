"""Tests for the offline selection-map builder script."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from api.maps_store import list_maps

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_build_maps_module() -> object:
    """Load scripts/build_maps.py as a module."""
    script_path = REPO_ROOT / "scripts" / "build_maps.py"
    spec = importlib.util.spec_from_file_location("build_maps", script_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_maps_quick(tmp_path: Path) -> None:
    module = _load_build_maps_module()
    main = getattr(module, "main")

    result = main(["--quick", "--output", str(tmp_path)])

    assert result == 0

    map_files = sorted(p for p in tmp_path.glob("*.json") if p.name != "index.json")
    assert len(map_files) == 16
    assert (tmp_path / "index.json").is_file()

    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert len(index["maps"]) == 16
    assert index["maps"] == sorted(index["maps"])
    assert set(index["maps"]) == {p.stem for p in map_files}

    sample = json.loads(map_files[0].read_text(encoding="utf-8"))
    for key in (
        "T_evap_C",
        "T_cond_C",
        "winner",
        "parsimonious_winner",
        "value",
        "margin",
        "free_cooling_possible",
        "units",
        "provenance",
    ):
        assert key in sample

    provenance = sample["provenance"]
    assert provenance["illustrative"] is True
    assert provenance["quick"] is True
    assert isinstance(provenance["package_version"], str)
    assert isinstance(provenance["coolprop_version"], str)
    assert "git_commit" in provenance
    assert "git_dirty" in provenance

    raw = map_files[0].read_text(encoding="utf-8")
    json.loads(raw)
    assert "NaN" not in raw

    listed = list_maps(tmp_path)
    assert listed.maps_dir_exists is True
    assert len(listed.maps) == 16
