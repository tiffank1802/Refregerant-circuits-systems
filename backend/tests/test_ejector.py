"""Tests for the 1-D HEM ejector component (Step 3a).

Efficiencies are fixtures, not literature values (Rule #3):
# TODO: verify source for eta_nozzle / eta_mix / eta_diffuser adopted values.
"""

import math

import pytest

from r718_cycles.components.ejector import (
    HEM_WARNING,
    ejector_point,
    ejector_sections,
)
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions  # noqa: F401  (kept for symmetry with cycle tests)

ETA_NOZZLE = 0.9  # fixture — TODO: verify source
ETA_MIX = 0.95  # fixture — TODO: verify source
ETA_DIFFUSER = 0.9  # fixture — TODO: verify source
C_TO_K = 273.15


@pytest.fixture(scope="module")
def motive_suction() -> tuple[float, float, float, float]:
    """(h_m, P_m, h_s, P_s): saturated vapour at 120 C / saturated vapour at 5 C."""
    motive = DEFAULT_BACKEND.state("T", 120.0 + C_TO_K, "Q", 1.0)
    suction = DEFAULT_BACKEND.state("T", 5.0 + C_TO_K, "Q", 1.0)
    return motive.h_J_per_kg, motive.P_Pa, suction.h_J_per_kg, suction.P_Pa


def _point(motive_suction: tuple[float, float, float, float], w: float):
    hm, pm, hs, ps = motive_suction
    return ejector_point(
        DEFAULT_BACKEND, hm, pm, hs, ps, w, ETA_NOZZLE, ETA_MIX, ETA_DIFFUSER
    )


def test_mixed_total_enthalpy_and_momentum(motive_suction: tuple[float, float, float, float]) -> None:
    hm, _pm, hs, _ps = motive_suction
    w = 0.3
    point = _point(motive_suction, w)
    assert point.status == "ok"
    assert point.h0_mix_J_per_kg == pytest.approx((hm + w * hs) / (1.0 + w), rel=1e-9)
    assert point.u_mix_m_per_s == pytest.approx(
        ETA_MIX * (point.u_motive_m_per_s or 0.0) / (1.0 + w), rel=1e-9  # type: ignore[operator]
    )
    # Static mixed enthalpy = stagnation enthalpy minus kinetic energy.
    assert point.h_mix_J_per_kg == pytest.approx(
        (point.h0_mix_J_per_kg or 0.0) - 0.5 * (point.u_mix_m_per_s or 0.0) ** 2, rel=1e-9  # type: ignore[operator]
    )
    assert HEM_WARNING in point.warnings


def test_p_out_monotonically_decreasing_in_w(motive_suction: tuple[float, float, float, float]) -> None:
    pressures = []
    for w in (0.0, 0.1, 0.3, 0.6, 1.0):
        point = _point(motive_suction, w)
        assert point.status == "ok", point.reason
        pressures.append(point.P_out_Pa)
    assert all(b < a for a, b in zip(pressures, pressures[1:], strict=False))  # type: ignore[operator]


def test_w_zero_limit_exceeds_suction_pressure(motive_suction: tuple[float, float, float, float]) -> None:
    _hm, pm, _hs, ps = motive_suction
    point = _point(motive_suction, 0.0)
    assert point.status == "ok"
    assert point.P_out_Pa is not None and ps < point.P_out_Pa < pm


def test_mixed_enthalpy_below_saturated_liquid_infeasible() -> None:
    # Artificial but admissible stagnation inputs: a very cold, dense suction
    # stream at high pressure diluted by a small motive flow drives the
    # static mixed enthalpy below hf(P_s) -> infeasible with a reason.
    motive = DEFAULT_BACKEND.state("T", 120.0 + C_TO_K, "Q", 1.0)
    point = ejector_point(
        DEFAULT_BACKEND,
        motive.h_J_per_kg,
        motive.P_Pa,
        100_000.0,  # suction stagnation enthalpy (subcooled liquid)
        101_325.0,  # suction pressure; hf(101325 Pa) ~ 419 kJ/kg
        20.0,
        ETA_NOZZLE,
        ETA_MIX,
        ETA_DIFFUSER,
    )
    assert point.status == "infeasible"
    assert point.reason is not None and "below the saturated-liquid" in point.reason
    assert point.P_out_Pa is None


def test_no_mach_number_reported() -> None:
    # CoolProp has no reliable two-phase speed of sound: velocities only.
    field_names = set(EjectorPoint_fields())
    assert not any("mach" in name.lower() for name in field_names)
    assert not any("sound" in name.lower() for name in field_names)


def EjectorPoint_fields() -> tuple[str, ...]:
    from dataclasses import fields

    from r718_cycles.components.ejector import EjectorPoint

    return tuple(f.name for f in fields(EjectorPoint))


def test_throat_maximum_is_interior(motive_suction: tuple[float, float, float, float]) -> None:
    hm, pm, _hs, ps = motive_suction
    point = _point(motive_suction, 0.3)
    sections = ejector_sections(DEFAULT_BACKEND, point, 0.01)
    assert sections.status == "ok", sections.reason
    assert sections.P_throat_Pa is not None and ps < sections.P_throat_Pa < pm
    # Independent scan: the refined maximum beats both endpoint fluxes.
    s_m = point.s_motive_J_per_kgK
    assert s_m is not None

    def flux(p_pa: float) -> float:
        state = DEFAULT_BACKEND.state("P", p_pa, "S", s_m)
        dh = hm - state.h_J_per_kg
        return state.rho_kg_per_m3 * math.sqrt(2.0 * dh) if dh > 0 else 0.0

    assert sections.G_max_kg_per_m2s is not None
    assert sections.G_max_kg_per_m2s > flux(pm)
    assert sections.G_max_kg_per_m2s > flux(ps)


def test_section_areas_positive_and_scale_linearly(
    motive_suction: tuple[float, float, float, float],
) -> None:
    point = _point(motive_suction, 0.3)
    small = ejector_sections(DEFAULT_BACKEND, point, 0.01)
    large = ejector_sections(DEFAULT_BACKEND, point, 0.02)
    assert small.status == large.status == "ok"
    for name in ("throat_area_m2", "nozzle_exit_area_m2", "mixing_area_m2"):
        small_val, large_val = getattr(small, name), getattr(large, name)
        assert small_val is not None and small_val > 0
        assert large_val == pytest.approx(2.0 * small_val, rel=1e-9)
    assert small.nozzle_exit_to_throat_ratio == pytest.approx(
        large.nozzle_exit_to_throat_ratio, rel=1e-9  # type: ignore[arg-type]
    )
    assert small.mixing_to_throat_ratio == pytest.approx(
        large.mixing_to_throat_ratio, rel=1e-9  # type: ignore[arg-type]
    )


def test_ideal_limit_all_efficiencies_one(motive_suction) -> None:
    """All efficiencies 1 and w = 0: the diffuser root is exactly P_m."""
    hm, pm, hs, ps = motive_suction
    point = ejector_point(DEFAULT_BACKEND, hm, pm, hs, ps, 0.0, 1.0, 1.0, 1.0)
    assert point.status == "ok", point.reason
    assert point.P_out_Pa == pytest.approx(pm, rel=1e-9)


def test_positive_residual_at_motive_pressure_infeasible() -> None:
    """Constructed case with s(P_m, h_out_s) > s_mix beyond tolerance:
    superheated motive (1 MPa, 400 K) with a hot suction (101 kPa, 350 K)
    at w = 0.5 gives a positive residual at P_m, i.e. the formal root
    would exceed the motive pressure -> infeasible with the exact reason."""
    motive = DEFAULT_BACKEND.state("P", 1e6, "T", 400.0)
    suction = DEFAULT_BACKEND.state("P", 101325.0, "T", 350.0)
    point = ejector_point(
        DEFAULT_BACKEND,
        motive.h_J_per_kg,
        1e6,
        suction.h_J_per_kg,
        101325.0,
        0.5,
        ETA_NOZZLE,
        ETA_MIX,
        ETA_DIFFUSER,
    )
    assert point.status == "infeasible"
    assert point.reason == (
        "P_out would exceed the motive pressure; not physical for an adiabatic diffuser"
    )
