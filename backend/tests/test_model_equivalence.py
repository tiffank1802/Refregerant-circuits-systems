"""Preuve d'équivalence (tolérance 1e-12) entre ancien chemin et modèles par défaut."""

from __future__ import annotations

import math
import random

import pytest

from r718_cycles.components import (
    COMPRESSOR_MODELS,
    DEFAULT_COMPRESSOR_MODEL_ID,
    DEFAULT_EJECTOR_MODEL_ID,
    EJECTOR_MODELS,
    compress,
    ejector_point,
    ejector_sections,
)
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions, Result

REL_TOL = 1e-12
ABS_TOL = 1e-12


def _assert_result_equivalent(actual: Result, expected: Result, label: str) -> None:
    assert actual.status == expected.status, label
    assert actual.topology_id == expected.topology_id, label
    assert actual.cop_basis == expected.cop_basis, label
    assert actual.warnings == expected.warnings, label
    if expected.status != "ok":
        return
    for field_name in (
        "cop",
        "electric_power_W",
        "thermal_input_power_W",
        "mass_flow_kg_per_s",
        "condenser_duty_W",
        "suction_volume_flow_m3_per_s",
        "pressure_ratio",
        "discharge_temperature_K",
        "intercooler_duty_W",
    ):
        a_val = getattr(actual, field_name)
        e_val = getattr(expected, field_name)
        if e_val is None:
            assert a_val is None, f"{label}.{field_name}"
        else:
            assert a_val == pytest.approx(e_val, rel=REL_TOL, abs=ABS_TOL), f"{label}.{field_name}"
    assert len(actual.state_points) == len(expected.state_points), label
    for sp_a, sp_e in zip(actual.state_points, expected.state_points, strict=True):
        assert (sp_a.id, sp_a.role, sp_a.label) == (sp_e.id, sp_e.role, sp_e.label)
        for attr in ("T_K", "P_Pa", "h_J_per_kg", "s_J_per_kgK", "rho_kg_per_m3", "x"):
            va, ve = getattr(sp_a, attr), getattr(sp_e, attr)
            if ve is None:
                assert va is None
            else:
                assert va == pytest.approx(ve, rel=REL_TOL, abs=ABS_TOL)
    assert set(actual.diagnostics) == set(expected.diagnostics)
    for k, ve in expected.diagnostics.items():
        assert actual.diagnostics[k] == pytest.approx(ve, rel=REL_TOL, abs=ABS_TOL), f"{label}.diag.{k}"


def test_component_level_equivalence_seeded_grid() -> None:
    rng = random.Random(20260401)
    comp_model = COMPRESSOR_MODELS[DEFAULT_COMPRESSOR_MODEL_ID].model
    ej_model = EJECTOR_MODELS[DEFAULT_EJECTOR_MODEL_ID].model

    for _ in range(12):
        t_evap = rng.uniform(276.0, 293.0)
        t_cond = rng.uniform(t_evap + 10.0, 328.0)
        eta_is = rng.uniform(0.55, 0.95)
        suction = DEFAULT_BACKEND.state("T", t_evap, "Q", 1.0)
        p_cond = DEFAULT_BACKEND.saturation_pressure(t_cond)

        old_state = compress(DEFAULT_BACKEND, suction, p_cond, eta_is)
        new_state = comp_model.compress(DEFAULT_BACKEND, suction, p_cond, {"eta_is": eta_is})
        for attr in ("T_K", "P_Pa", "h_J_per_kg", "s_J_per_kgK", "rho_kg_per_m3"):
            assert getattr(new_state, attr) == pytest.approx(
                getattr(old_state, attr), rel=REL_TOL, abs=ABS_TOL
            )

    for _ in range(8):
        t_evap = rng.uniform(277.0, 290.0)
        t_gen = rng.uniform(373.15, 423.15)
        w = rng.uniform(0.15, 0.8)
        ej_params = {
            "eta_nozzle": rng.uniform(0.75, 0.95),
            "eta_mix": rng.uniform(0.75, 0.98),
            "eta_diffuser": rng.uniform(0.75, 0.95),
        }
        motive = DEFAULT_BACKEND.state("T", t_gen, "Q", 1.0)
        suction = DEFAULT_BACKEND.state("T", t_evap, "Q", 1.0)
        old_pt = ejector_point(
            DEFAULT_BACKEND,
            motive.h_J_per_kg,
            motive.P_Pa,
            suction.h_J_per_kg,
            suction.P_Pa,
            w,
            ej_params["eta_nozzle"],
            ej_params["eta_mix"],
            ej_params["eta_diffuser"],
        )
        new_pt = ej_model.evaluate_point(
            DEFAULT_BACKEND,
            motive.h_J_per_kg,
            motive.P_Pa,
            suction.h_J_per_kg,
            suction.P_Pa,
            w,
            ej_params,
        )
        assert new_pt.status == old_pt.status
        if old_pt.status == "ok":
            assert new_pt.P_out_Pa == pytest.approx(old_pt.P_out_Pa, rel=REL_TOL, abs=ABS_TOL)
            old_sec = ejector_sections(DEFAULT_BACKEND, old_pt, 0.01)
            new_sec = ej_model.size_sections(DEFAULT_BACKEND, new_pt, 0.01, ej_params)
            assert new_sec.status == old_sec.status
            if old_sec.status == "ok":
                assert new_sec.throat_area_m2 == pytest.approx(
                    old_sec.throat_area_m2, rel=REL_TOL, abs=ABS_TOL
                )


@pytest.mark.parametrize("topology_id", sorted(TOPOLOGIES))
def test_cycle_equivalence_seeded_grid(topology_id: str) -> None:
    rng = random.Random(20260401 + hash(topology_id) % 1000)
    spec = TOPOLOGIES[topology_id]

    for idx in range(5):
        t_evap = rng.uniform(277.15, 290.15)
        t_cond = rng.uniform(t_evap + 15.0, 323.15)
        q_evap = rng.uniform(500.0, 5000.0)
        cond = Conditions(T_evap_K=t_evap, T_cond_K=t_cond, Q_evap_W=q_evap)
        p_evap = DEFAULT_BACKEND.saturation_pressure(t_evap)
        p_cond = DEFAULT_BACKEND.saturation_pressure(t_cond)
        p_geom = math.sqrt(p_evap * p_cond)

        base_params: dict[str, float] = {}
        if topology_id != "steam_jet_single":
            base_params["eta_is"] = rng.uniform(0.6, 0.85)
        if topology_id == "c1_return_pump_tespy":
            base_params.update({  # fixtures — TODO: verify source
                "eta_elbel": rng.uniform(0.45, 0.85),
                "pump_pr": 1.05,
                "pump_eta_s": 0.7,
                "return_pump_eta_s": 0.7,
                "discharge_to_evap_pressure_ratio": 1.3,
            })
        if topology_id in ("two_stage_flash_tank", "two_stage_intercooler", "open_ejector_evap_two_stage"):
            base_params["P_int_Pa"] = p_geom
        if topology_id in ("two_stage_intercooler", "n_stage_intercooler", "open_ejector_evap_two_stage"):
            base_params["T_int_out_K"] = t_cond - 2.0
        if topology_id in ("n_stage_flash_cascade", "n_stage_intercooler"):
            base_params["n_stages"] = float(2 + (idx % 3))
        if topology_id in ("steam_jet_single", "ejector_expansion", "ejector_boost", "open_ejector_evap", "open_ejector_evap_cond", "open_ejector_evap_two_stage", "open_ejector_expansion"):
            base_params["eta_nozzle"] = rng.uniform(0.8, 0.95)
            base_params["eta_mix"] = rng.uniform(0.8, 0.98)
            base_params["eta_diffuser"] = rng.uniform(0.8, 0.95)
        if topology_id in ("steam_jet_single", "ejector_boost"):
            base_params["eta_pump"] = rng.uniform(0.6, 0.85)
            base_params["T_gen_K"] = rng.uniform(388.15, 423.15)
        if topology_id == "ejector_boost":
            base_params["P_mid_Pa"] = p_geom
        if topology_id in ("open_base", "open_ejector_evap", "open_ejector_evap_cond", "open_ejector_evap_two_stage", "open_ejector_expansion"):
            base_params["T_cold_return_K"] = t_evap + 5.0
            base_params["T_hot_return_K"] = t_cond - 6.0
            base_params["P_cold_loop_Pa"] = 200000.0 if topology_id in ("open_ejector_evap", "open_ejector_evap_cond", "open_ejector_evap_two_stage") else 101325.0
            base_params["P_hot_loop_Pa"] = 101325.0
            base_params["eta_pump_cold"] = 0.7 if topology_id != "open_base" else 0.35
            base_params["eta_pump_hot"] = 0.7 if topology_id != "open_base" else 0.35

        implicit_res = spec.run(cond, base_params)
        explicit_params = dict(base_params)
        if topology_id != "steam_jet_single":
            explicit_params["compressor_model"] = 0
        if topology_id in ("steam_jet_single", "ejector_expansion", "ejector_boost", "open_ejector_evap", "open_ejector_evap_cond", "open_ejector_evap_two_stage", "open_ejector_expansion"):
            explicit_params["ejector_model"] = 0
        explicit_res = spec.run(cond, explicit_params)

        _assert_result_equivalent(explicit_res, implicit_res, f"{topology_id}[{idx}]")
