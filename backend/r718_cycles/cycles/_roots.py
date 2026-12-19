"""Shared log-w root finding for ejector cycles (pure function).

``find_log_roots`` scans a residual over w in ``(w_min, w_max]`` on a
log-spaced grid, brackets sign changes between *adjacent valid* scan
points, and refines each bracket by bisection in log(w) — the same
algorithm previously inline in ``ejector_expansion`` (Step 3b), now
shared with ``ejector_boost`` (Step 3c).

Residual contract: the callable returns the residual value, or ``None``
for points that are excluded (non-ok ejector point, or a state outside
its valid range). Excluded points never form brackets: a sign change
across an excluded gap is not a bracket, and bisection midpoints that
evaluate excluded shrink the upper bracket (documented heuristic).
An exact-zero residual at a scan point counts as a root and suppresses
brackets adjacent to it. Roots are deduplicated in log space
(closer than 1e-7 in log(w) counts once).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class RootScanResult:
    """Outcome of :func:`find_log_roots`."""

    roots: tuple[float, ...]
    n_valid: int
    n_scan: int
    total_iterations: int


def find_log_roots(
    residual: Callable[[float], float | None],
    w_min: float = 1e-3,
    w_max: float = 10.0,
    n_scan: int = 40,
    rel_tol: float = 1e-10,
    max_iter: int = 200,
) -> RootScanResult:
    """Find all roots of ``residual(w)`` for w in ``(w_min, w_max]``.

    ``rel_tol`` is the stopping width in log(w) (≈ relative tolerance
    on w); ``max_iter`` caps bisection iterations per bracket.
    """
    scan_w = [
        math.exp(math.log(w_min) + i * (math.log(w_max) - math.log(w_min)) / (n_scan + 1))
        for i in range(1, n_scan + 1)
    ]
    scan_r = [residual(w) for w in scan_w]
    n_valid = sum(1 for r in scan_r if r is not None)

    roots_w: list[float] = [w for w, r in zip(scan_w, scan_r, strict=True) if r == 0.0]
    total_iterations = 0
    for i in range(n_scan - 1):
        r_lo, r_hi = scan_r[i], scan_r[i + 1]
        if r_lo is None or r_hi is None or r_lo == 0.0 or r_hi == 0.0:
            continue
        if (r_lo < 0.0) == (r_hi < 0.0):
            continue
        lo, hi = math.log(scan_w[i]), math.log(scan_w[i + 1])
        for _ in range(max_iter):
            total_iterations += 1
            mid = 0.5 * (lo + hi)
            r_mid = residual(math.exp(mid))
            if r_mid is not None and (r_mid < 0.0) == (r_lo < 0.0):
                lo = mid
            else:  # sign change, exact zero, or excluded invalid point
                hi = mid
            if hi - lo <= rel_tol:
                break
        roots_w.append(math.exp(0.5 * (lo + hi)))

    roots_w.sort()
    unique: list[float] = []
    for w in roots_w:
        if not unique or abs(math.log(w / unique[-1])) > 1e-7:
            unique.append(w)
    return RootScanResult(
        roots=tuple(unique),
        n_valid=n_valid,
        n_scan=n_scan,
        total_iterations=total_iterations,
    )


__all__ = ["RootScanResult", "find_log_roots"]
