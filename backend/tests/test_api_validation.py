"""Tests for api.validation: request-parameter validation at the boundary."""

from __future__ import annotations

import pytest

from api.errors import ApiError
from api.validation import validate_params
from r718_cycles.cycles import TOPOLOGIES

MAX_N_STAGES = 20


def assert_api_error(
    excinfo: pytest.ExceptionInfo[ApiError],
    status_code: int,
    code: str,
    field: str,
) -> None:
    """Check the status, code and field of a raised ApiError."""
    error = excinfo.value
    assert error.status_code == status_code
    assert error.code == code
    assert error.field == field


def test_valid_simple_stage_returns_float_values() -> None:
    result = validate_params("simple_stage", {"eta_is": 0.7}, MAX_N_STAGES)
    assert result == {"eta_is": 0.7}
    assert all(isinstance(value, float) for value in result.values())


def test_int_value_is_converted_to_float() -> None:
    result = validate_params(
        "n_stage_flash_cascade", {"eta_is": 0.7, "n_stages": 3}, MAX_N_STAGES
    )
    assert result["n_stages"] == 3.0
    assert type(result["n_stages"]) is float


def test_none_values_are_dropped() -> None:
    result = validate_params(
        "two_stage_intercooler",
        {
            "T_sink_K": None,
            "eta_is": 0.7,
            "P_int_Pa": 2900.0,
            "T_int_out_K": 313.15,
        },
        MAX_N_STAGES,
    )
    assert result == {"eta_is": 0.7, "P_int_Pa": 2900.0, "T_int_out_K": 313.15}
    assert "T_sink_K" not in result


def test_unknown_topology() -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params("not_a_topology", {}, MAX_N_STAGES)
    assert_api_error(excinfo, 404, "unknown_topology", "topology_id")


def test_unknown_parameter() -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params("simple_stage", {"eta_is": 0.7, "bogus": 1.0}, MAX_N_STAGES)
    assert_api_error(excinfo, 422, "unknown_parameter", "params.bogus")


def test_dynamic_key_accepted_for_cascade() -> None:
    result = validate_params(
        "n_stage_flash_cascade",
        {"eta_is": 0.7, "n_stages": 3, "P_int_1_Pa": 5000.0},
        MAX_N_STAGES,
    )
    assert result["P_int_1_Pa"] == 5000.0


def test_dynamic_key_rejected_for_simple_stage() -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params(
            "simple_stage", {"eta_is": 0.7, "P_int_1_Pa": 5000.0}, MAX_N_STAGES
        )
    assert_api_error(excinfo, 422, "unknown_parameter", "params.P_int_1_Pa")


@pytest.mark.parametrize("name", ["P_int_0_Pa", "P_int_x_Pa"])
def test_malformed_dynamic_key_rejected_for_cascade(name: str) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params(
            "n_stage_flash_cascade",
            {"eta_is": 0.7, "n_stages": 3, name: 5000.0},
            MAX_N_STAGES,
        )
    assert_api_error(excinfo, 422, "unknown_parameter", f"params.{name}")


@pytest.mark.parametrize("value", [0.0, -100.0])
def test_non_positive_dynamic_value(value: float) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params(
            "n_stage_flash_cascade",
            {"eta_is": 0.7, "n_stages": 3, "P_int_1_Pa": value},
            MAX_N_STAGES,
        )
    assert_api_error(excinfo, 422, "out_of_bounds", "params.P_int_1_Pa")


def test_missing_required_parameter() -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params("simple_stage", {}, MAX_N_STAGES)
    assert_api_error(excinfo, 422, "missing_parameter", "params.eta_is")


@pytest.mark.parametrize("value", [1.5, -0.1])
def test_eta_is_out_of_bounds(value: float) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params("simple_stage", {"eta_is": value}, MAX_N_STAGES)
    assert_api_error(excinfo, 422, "out_of_bounds", "params.eta_is")


def test_eta_is_upper_bound_is_inclusive() -> None:
    assert validate_params("simple_stage", {"eta_is": 1.0}, MAX_N_STAGES) == {
        "eta_is": 1.0
    }


def test_n_stages_fractional() -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params(
            "n_stage_flash_cascade", {"eta_is": 0.7, "n_stages": 2.5}, MAX_N_STAGES
        )
    assert_api_error(excinfo, 422, "validation_error", "params.n_stages")


@pytest.mark.parametrize("value", [0, 21])
def test_n_stages_out_of_bounds(value: int) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params(
            "n_stage_flash_cascade", {"eta_is": 0.7, "n_stages": value}, MAX_N_STAGES
        )
    assert_api_error(excinfo, 422, "out_of_bounds", "params.n_stages")


@pytest.mark.parametrize("value", [True, float("nan")])
def test_non_finite_or_bool_value(value: float) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params("simple_stage", {"eta_is": value}, MAX_N_STAGES)
    assert_api_error(excinfo, 422, "validation_error", "params.eta_is")


@pytest.mark.parametrize("topology_id", sorted(TOPOLOGIES))
def test_empty_params_report_missing_parameter(topology_id: str) -> None:
    with pytest.raises(ApiError) as excinfo:
        validate_params(topology_id, {}, MAX_N_STAGES)
    error = excinfo.value
    assert error.status_code == 422
    assert error.code == "missing_parameter"
    assert error.field is not None
    assert error.field.startswith("params.")
