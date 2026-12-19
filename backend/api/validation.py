"""Request-parameter validation at the HTTP boundary.

This module checks the parameters of a cycle request before they reach the
physics core. Only request problems are reported here, as :class:`ApiError`
with a 4xx status: an unknown topology, an unknown parameter name, a value
that is not a finite number, an integer parameter given a fractional value,
a value outside the declared bounds, or a missing required parameter.

Physics problems are deliberately NOT checked here. For example an
intermediate pressure outside the cycle range, or an intercooler outlet
temperature that is thermodynamically impossible, depend on the operating
conditions; the cycle itself evaluates them and reports them in the result
with status ``"infeasible"`` (HTTP 200), not as an error.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

from r718_cycles.cycles import TOPOLOGIES

from api.errors import ApiError
from api.topology import build_topology_spec

# Intermediate-pressure keys accepted by the cascade topologies.
_DYNAMIC_KEY_PATTERN = r"P_int_[1-9][0-9]*_Pa"


def _is_number(value: object) -> bool:
    """True for a real int/float, excluding bool (a subclass of int)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_params(
    topology_id: str,
    params: Mapping[str, float | None],
    max_n_stages: int,
) -> dict[str, float]:
    """Validate request parameters for a topology and return them as floats.

    Entries whose value is ``None`` are dropped. Keys keep the order in which
    they were given. Raises :class:`ApiError` for an unknown topology (404),
    an unknown parameter, a non-finite or non-numeric value, a fractional
    integer parameter, a value out of bounds, or a missing required
    parameter (422).
    """
    if topology_id not in TOPOLOGIES:
        raise ApiError(
            404,
            "unknown_topology",
            f"unknown topology {topology_id!r}",
            field="topology_id",
        )

    spec = build_topology_spec(topology_id)
    static = {parameter.name: parameter for parameter in spec.parameters}
    allows_dynamic = bool(spec.dynamic_parameters)

    validated: dict[str, float] = {}
    for name, value in params.items():
        if value is None:
            continue
        is_dynamic = (
            allows_dynamic and re.fullmatch(_DYNAMIC_KEY_PATTERN, name) is not None
        )
        parameter = static.get(name)
        if parameter is None and not is_dynamic:
            raise ApiError(
                422,
                "unknown_parameter",
                f"unknown parameter {name!r} for topology {topology_id!r}",
                field=f"params.{name}",
            )
        if not _is_number(value) or not math.isfinite(value):
            raise ApiError(
                422,
                "validation_error",
                f"parameter {name!r} must be a finite number",
                field=f"params.{name}",
            )
        if parameter is not None:
            if parameter.kind == "int" and not float(value).is_integer():
                raise ApiError(
                    422,
                    "validation_error",
                    f"parameter {name!r} must be an integer",
                    field=f"params.{name}",
                )
            if parameter.min is not None and value < parameter.min:
                raise ApiError(
                    422,
                    "out_of_bounds",
                    f"parameter {name!r} value {value} is below the minimum "
                    f"{parameter.min}",
                    field=f"params.{name}",
                )
            if parameter.max is not None and value > parameter.max:
                raise ApiError(
                    422,
                    "out_of_bounds",
                    f"parameter {name!r} value {value} is above the maximum "
                    f"{parameter.max}",
                    field=f"params.{name}",
                )
        if name == "n_stages" and value > max_n_stages:
            raise ApiError(
                422,
                "out_of_bounds",
                f"n_stages must not exceed {max_n_stages}",
                field="params.n_stages",
            )
        if is_dynamic and value <= 0:
            raise ApiError(
                422,
                "out_of_bounds",
                f"parameter {name!r} must be positive",
                field=f"params.{name}",
            )
        validated[name] = float(value)

    for parameter in spec.parameters:
        if parameter.required and parameter.name not in validated:
            raise ApiError(
                422,
                "missing_parameter",
                f"missing required parameter {parameter.name!r}",
                field=f"params.{parameter.name}",
            )

    return validated


__all__ = ["validate_params"]
