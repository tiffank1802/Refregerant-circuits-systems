"""Tests for the CoolProp backend wrapper (props.py).

Quality expectations were established by probing CoolProp 8.1.0 directly:
saturated states return exact 0.0/1.0; every single-phase state (superheated
vapour and subcooled liquid alike) returns the sentinel Q = -1.0, which the
backend must convert to None.
"""

import math

import pytest

from r718_cycles.props import (
    CONNECTION_PROPERTY_KEYS,
    DEFAULT_BACKEND,
    CoolPropBackend,
    PropertyDomainError,
    connection_properties,
)


@pytest.fixture(scope="module")
def backend() -> CoolPropBackend:
    return CoolPropBackend()


def test_saturated_vapour_quality_is_exactly_one(backend: CoolPropBackend) -> None:
    state = backend.state("T", 278.15, "Q", 1.0)
    assert state.x == 1.0
    assert backend.quality("T", 278.15, "Q", 1.0) == 1.0


def test_saturated_liquid_quality_is_exactly_zero(backend: CoolPropBackend) -> None:
    state = backend.state("T", 318.15, "Q", 0.0)
    assert state.x == 0.0
    assert backend.quality("T", 318.15, "Q", 0.0) == 0.0


def test_superheated_quality_is_none(backend: CoolPropBackend) -> None:
    # 9.59 kPa / 350 K is superheated vapour (Tsat ~ 318 K at that pressure).
    assert backend.quality("P", 9595.0, "T", 350.0) is None
    assert backend.state("P", 9595.0, "T", 350.0).x is None


def test_subcooled_liquid_quality_is_none(backend: CoolPropBackend) -> None:
    # Compressed liquid water well below its saturation temperature.
    assert backend.quality("P", 500_000.0, "T", 318.15) is None


def test_saturation_round_trip(backend: CoolPropBackend) -> None:
    for t_k in (278.15, 298.15, 318.15):
        p_sat = backend.saturation_pressure(t_k)
        assert backend.saturation_temperature(p_sat) == pytest.approx(t_k, rel=1e-9)


def test_sanity_values_at_reference_point(backend: CoolPropBackend) -> None:
    # Wide sanity bands around independently known water values at 5 C / 45 C.
    assert backend.saturation_pressure(278.15) == pytest.approx(872.6, rel=0.10)
    assert backend.saturation_pressure(318.15) == pytest.approx(9595.0, rel=0.10)


def test_state_from_any_valid_pair(backend: CoolPropBackend) -> None:
    # Superheated vapour via PT, then the same state via PH round-trip.
    # (A PT exactly on the saturation boundary is ambiguous, so stay clear
    # of it: 900 Pa / 300 K is unambiguously superheated.)
    by_pt = backend.state("P", 900.0, "T", 300.0)
    by_ph = backend.state("P", 900.0, "H", by_pt.h_J_per_kg)
    assert by_ph.T_K == pytest.approx(by_pt.T_K, rel=1e-6)
    assert by_pt.x is None
    for value in (by_pt.T_K, by_pt.P_Pa, by_pt.h_J_per_kg, by_pt.s_J_per_kgK, by_pt.rho_kg_per_m3):
        assert math.isfinite(value)


def test_below_triple_point_raises_domain_error(backend: CoolPropBackend) -> None:
    # PT-style pairs below the triple point are rejected by CoolProp itself.
    # NOTE: saturation_pressure() below the triple point is silently
    # extrapolated by CoolProp (verified: ~95 Pa at 250 K) — cycles must
    # guard the triple point themselves (simple_stage does).
    with pytest.raises(PropertyDomainError):
        backend.state("P", 1000.0, "T", 200.0)


def test_non_finite_input_raises_domain_error(backend: CoolPropBackend) -> None:
    with pytest.raises(PropertyDomainError):
        backend.state("P", math.nan, "T", 300.0)


def test_sound_speed_saturated_vapor(backend: CoolPropBackend) -> None:
    # Saturated vapour at 5 C: a_sound ~= 412.6 m/s (AbstractState probe).
    p_sat = backend.saturation_pressure(278.15)
    assert backend.sound_speed("P", p_sat, "Q", 1.0) == pytest.approx(412.6, rel=0.01)


def test_sound_speed_pt_boundary_never_liquid_branch(backend: CoolPropBackend) -> None:
    # PT exactly at saturation must return the vapour value (~413 m/s),
    # never the liquid branch (~1400 m/s) that a phase-blind call returns.
    p_sat = backend.saturation_pressure(278.15)
    speed = backend.sound_speed("P", p_sat, "T", 278.15)
    assert speed == pytest.approx(412.6, rel=0.01)
    assert speed < 1000.0


def test_sound_speed_pt_liquid_raises(backend: CoolPropBackend) -> None:
    with pytest.raises(PropertyDomainError):
        backend.sound_speed("P", 500_000.0, "T", 300.0)  # compressed liquid, not gas


def test_default_backend_satisfies_protocol() -> None:
    state = DEFAULT_BACKEND.state("T", 278.15, "Q", 1.0)
    assert state.x == 1.0
    assert DEFAULT_BACKEND.h("T", 278.15, "Q", 1.0) == pytest.approx(state.h_J_per_kg)


def test_triple_and_critical_temperature(backend: CoolPropBackend) -> None:
    t_triple = backend.triple_point_temperature()
    t_crit = backend.critical_temperature()
    assert t_triple == pytest.approx(273.16, abs=1e-6)
    assert t_crit == pytest.approx(647.096, abs=1e-3)
    assert t_triple < t_crit


def test_connection_properties_liquid_water() -> None:
    props = connection_properties({"Water": 1.0}, 300.0, 101325.0, 125_000.0)
    assert set(props) == set(CONNECTION_PROPERTY_KEYS)
    assert props["phase"] == "liquid"
    assert props["rho"] == pytest.approx(995.7, rel=0.01)
    assert props["cp"] == pytest.approx(4179.0, rel=0.01)
    assert props["cv"] is not None and props["cv"] < props["cp"]  # type: ignore[operator]
    assert props["mu"] is not None and props["mu"] > 0
    assert props["k"] == pytest.approx(0.61, rel=0.05)
    assert props["a"] == pytest.approx(1500.0, rel=0.05)
    assert props["Pr"] is not None and props["Pr"] > 1.0


def test_connection_properties_two_phase_via_enthalpy() -> None:
    # (T, p) saturated: only (p, h) fixes the two-phase state.
    backend = CoolPropBackend()
    p_sat = backend.saturation_pressure(318.15)
    h_mix = backend.h("T", 318.15, "Q", 0.5)
    props = connection_properties("Water", 318.15, p_sat, h_mix)
    assert props["phase"] == "two-phase"
    assert props["rho"] is not None and 0.0 < props["rho"] < 100.0  # type: ignore[operator]
    # Transport properties are undefined inside the dome.
    assert props["mu"] is None
    assert props["k"] is None


def test_connection_properties_gaps_are_none() -> None:
    props = connection_properties({"Water": 0.5, "Air": 0.5}, 300.0, 101325.0, 1.0e5)
    assert all(value is None for value in props.values())
    props = connection_properties({"Water": 1.0}, None, 101325.0, None)
    assert all(value is None for value in props.values())
    props = connection_properties({"NotAFluid": 1.0}, 300.0, 101325.0, 1.0e5)
    assert all(value is None for value in props.values())
