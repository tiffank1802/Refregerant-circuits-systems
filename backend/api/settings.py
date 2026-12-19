"""Runtime settings of the HTTP API (process configuration, not physics).

The defaults are operational limits chosen for a local single-user server.
They are not literature values and do not influence any physical result.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    """API limits and locations, overridable by environment variables."""

    request_timeout_s: float = 10.0  # R718_API_TIMEOUT_S
    cache_size: int = 256  # R718_API_CACHE_SIZE (identical simulate requests)
    max_compare_items: int = 8
    max_n_stages: int = 20  # R718_API_MAX_N_STAGES (resource guard, not physics)
    max_saturation_points: int = 500
    maps_dir: Path = REPO_ROOT / "output" / "maps"  # R718_MAPS_DIR

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from the environment, falling back to the defaults."""
        defaults = cls()
        return cls(
            request_timeout_s=float(
                os.environ.get("R718_API_TIMEOUT_S", defaults.request_timeout_s)
            ),
            cache_size=int(os.environ.get("R718_API_CACHE_SIZE", defaults.cache_size)),
            max_n_stages=int(os.environ.get("R718_API_MAX_N_STAGES", defaults.max_n_stages)),
            maps_dir=Path(os.environ.get("R718_MAPS_DIR", str(defaults.maps_dir))),
        )


__all__ = ["REPO_ROOT", "Settings"]
