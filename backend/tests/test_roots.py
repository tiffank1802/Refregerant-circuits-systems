"""Unit tests for the shared log-w root finder (cycles/_roots.py).

Synthetic residuals only — no thermodynamics involved.
"""

import math

import pytest

from r718_cycles.cycles._roots import find_log_roots

W_MIN, W_MAX, N_SCAN = 1e-3, 10.0, 40


def _scan_point(index: int) -> float:
    """The i-th scan w (1-based), replicating the helper's grid formula."""
    return math.exp(
        math.log(W_MIN) + index * (math.log(W_MAX) - math.log(W_MIN)) / (N_SCAN + 1)
    )


def test_no_sign_change_no_roots() -> None:
    result = find_log_roots(lambda w: math.log(w) - math.log(100.0))  # always < 0 here
    assert result.roots == ()
    assert result.n_valid == N_SCAN
    assert result.total_iterations == 0


def test_exactly_one_root() -> None:
    result = find_log_roots(lambda w: math.log(w) - math.log(0.7))
    assert len(result.roots) == 1
    assert result.roots[0] == pytest.approx(0.7, rel=1e-8)
    assert 1 <= result.total_iterations <= 200


def test_two_roots() -> None:
    def residual(w: float) -> float:
        x = math.log(w)
        return (x - math.log(0.1)) * (x - math.log(2.0))

    result = find_log_roots(residual)
    assert len(result.roots) == 2
    assert result.roots[0] == pytest.approx(0.1, rel=1e-8)
    assert result.roots[1] == pytest.approx(2.0, rel=1e-8)


def test_invalid_points_excluded_from_brackets() -> None:
    # Underlying root at w=1.0, but the whole neighbourhood is invalid:
    # valid points below are negative, above are positive, yet no adjacent
    # valid pair brackets the root, so no root may be reported.
    def residual(w: float) -> float | None:
        if 0.2 < w < 2.0:
            return None
        return math.log(w) - math.log(1.0)

    result = find_log_roots(residual)
    assert result.roots == ()
    assert result.n_valid < N_SCAN


def test_root_found_outside_invalid_region() -> None:
    # Root at 0.05 (valid region); invalid band 0.2..2 must not create or
    # destroy brackets elsewhere.
    def residual(w: float) -> float | None:
        if 0.2 < w < 2.0:
            return None
        return math.log(w) - math.log(0.05)

    result = find_log_roots(residual)
    assert len(result.roots) == 1
    assert result.roots[0] == pytest.approx(0.05, rel=1e-8)


def test_all_points_invalid() -> None:
    result = find_log_roots(lambda w: None)
    assert result.roots == ()
    assert result.n_valid == 0
    assert result.total_iterations == 0


def test_exact_zero_residual_counted_once() -> None:
    w_star = _scan_point(10)

    def residual(w: float) -> float:
        if w == w_star:
            return 0.0
        return math.log(w) - math.log(w_star)

    result = find_log_roots(residual)
    assert result.roots == (w_star,)
