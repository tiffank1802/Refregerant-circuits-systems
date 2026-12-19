"""Cross-cycle comparison criteria (pure functions; see ``core.py``)."""

from r718_cycles.criteria.core import CriteriaParams, CriteriaResult, evaluate_criteria
from r718_cycles.criteria.stage_map import TOPOLOGY_STAGE_MAP, stage_specs_for

__all__ = [
    "TOPOLOGY_STAGE_MAP",
    "CriteriaParams",
    "CriteriaResult",
    "evaluate_criteria",
    "stage_specs_for",
]
