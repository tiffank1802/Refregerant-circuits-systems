"""Shared fixtures for the contract tests (Step 5a).

Efficiencies are fixtures, not literature values (AGENTS.md Rule 12):
# TODO: verify source for every eta value below.
"""

from __future__ import annotations

import math

import pytest

from r718_cycles.props import DEFAULT_BACKEND
from r718_cycles.types import Conditions

C_TO_K = 273.15
EJECTOR = {"eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9}  # fixtures


def contract_fixture_params() -> dict[str, dict[str, float]]:
    """Fixture parameters per topology at 5/45 C (used by tests and goldens)."""
    p_evap = DEFAULT_BACKEND.saturation_pressure(5.0 + C_TO_K)
    p_cond = DEFAULT_BACKEND.saturation_pressure(45.0 + C_TO_K)
    p_int = math.sqrt(p_evap * p_cond)
    return {
        "simple_stage": {"eta_is": 0.7},
        "two_stage_flash_tank": {"eta_is": 0.7, "P_int_Pa": p_int},
        "two_stage_intercooler": {
            "eta_is": 0.7, "P_int_Pa": p_int, "T_int_out_K": 313.15, "T_sink_K": 308.15,
        },
        "n_stage_flash_cascade": {"eta_is": 0.7, "n_stages": 3.0},
        "n_stage_intercooler": {
            "eta_is": 0.7, "n_stages": 3.0, "T_int_out_K": 313.15, "T_sink_K": 308.15,
        },
        "steam_jet_single": {**EJECTOR, "eta_pump": 0.7, "T_gen_K": 393.15},
        "ejector_expansion": {"eta_is": 0.7, **EJECTOR},
        "c1_return_pump_tespy": {  # illustrative fixtures — TODO: verify source
            "ejector_model": 1.0,  # index unifié 1 = elbel_0d
            "eta_elbel": 0.65,  # fixture — TODO: verify source
            "eta_is": 0.7,  # fixture — TODO: verify source
            "pump_pr": 1.05,  # fixture — TODO: verify source
            "pump_eta_s": 0.7,  # fixture — TODO: verify source
            "return_pump_eta_s": 0.7,  # fixture — TODO: verify source
            "discharge_to_evap_pressure_ratio": 1.3,  # fixture — TODO: verify source
        },
        "ejector_boost": {
            **EJECTOR, "eta_is": 0.7, "eta_pump": 0.7, "T_gen_K": 393.15, "P_mid_Pa": p_int,
        },
        "open_base": {  # illustrative fixtures — TODO: verify source
            "eta_is": 0.7,
            "T_cold_return_K": 10.0 + C_TO_K,
            "T_hot_return_K": 37.0 + C_TO_K,
            "P_cold_loop_Pa": 101325.0,
            "P_hot_loop_Pa": 101325.0,
            "eta_pump_cold": 0.35,
            "eta_pump_hot": 0.35,
        },
        "open_ejector_evap": {  # illustrative fixtures — TODO: verify source
            "eta_is": 0.7,
            **EJECTOR,
            "T_cold_return_K": 10.0 + C_TO_K,
            "T_hot_return_K": 37.0 + C_TO_K,
            "P_cold_loop_Pa": 200000.0,
            "P_hot_loop_Pa": 101325.0,
            "eta_pump_cold": 0.7,
            "eta_pump_hot": 0.7,
        },
        "open_ejector_evap_two_stage": {  # illustrative fixtures — TODO: verify source
            "eta_is": 0.7,
            **EJECTOR,
            "P_int_Pa": p_int,
            "T_int_out_K": 313.15,
            "T_sink_K": 308.15,
            "T_cold_return_K": 10.0 + C_TO_K,
            "T_hot_return_K": 37.0 + C_TO_K,
            "P_cold_loop_Pa": 200000.0,
            "P_hot_loop_Pa": 101325.0,
            "eta_pump_cold": 0.7,
            "eta_pump_hot": 0.7,
        },
        "open_ejector_evap_cond": {  # illustrative fixtures — TODO: verify source
            "eta_is": 0.7,
            **EJECTOR,
            "T_cold_return_K": 10.0 + C_TO_K,
            "T_hot_return_K": 37.0 + C_TO_K,
            "P_cold_loop_Pa": 200000.0,
            "P_hot_loop_Pa": 101325.0,
            "eta_pump_cold": 0.7,
            "eta_pump_hot": 0.7,
        },
        "open_ejector_expansion": {  # illustrative fixtures — TODO: verify source
            "eta_is": 0.7,
            **EJECTOR,
            "T_cold_return_K": 10.0 + C_TO_K,
            "T_hot_return_K": 37.0 + C_TO_K,
            "P_cold_loop_Pa": 101325.0,
            "P_hot_loop_Pa": 101325.0,
            "eta_pump_cold": 0.7,
            "eta_pump_hot": 0.7,
        },
    }


@pytest.fixture(scope="session")
def contract_conditions() -> Conditions:
    return Conditions.from_celsius(t_evap_c=5.0, t_cond_c=45.0, q_evap_w=1000.0)


@pytest.fixture(scope="session")
def contract_params() -> dict[str, dict[str, float]]:
    return contract_fixture_params()


@pytest.fixture()
def api_client(tmp_path):
    """TestClient on the full application, with an empty temporary maps directory."""
    from fastapi.testclient import TestClient

    from api.app import create_app
    from api.settings import Settings

    return TestClient(create_app(Settings(maps_dir=tmp_path / "maps")))


SIMPLE_REQUEST = {
    "topology_id": "simple_stage",
    "conditions": {"T_evap_K": 278.15, "T_cond_K": 318.15, "Q_evap_W": 1000.0},
    "params": {"eta_is": 0.7},  # fixture, not a literature value
}
