"""Tests des registres de modèles de compresseur et d'éjecteur (M0a)."""

from __future__ import annotations

import pytest

from r718_cycles.components import (
    COMPRESSOR_MODELS,
    COMPRESSOR_MODEL_ORDER,
    DEFAULT_COMPRESSOR_MODEL_ID,
    DEFAULT_EJECTOR_MODEL_ID,
    EJECTOR_MODELS,
    EJECTOR_MODEL_ORDER,
    resolve_compressor_model,
    resolve_ejector_model,
)
from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.types import Conditions

VALID_STATUSES = {
    "vérifié par invariant",
    "vérifié par calcul à la main (tables de vapeur)",
    "non validé",
}


def test_compressor_registry_metadata() -> None:
    assert COMPRESSOR_MODEL_ORDER[0] == DEFAULT_COMPRESSOR_MODEL_ID
    assert set(COMPRESSOR_MODELS) == set(COMPRESSOR_MODEL_ORDER)
    for idx, model_id in enumerate(COMPRESSOR_MODEL_ORDER):
        spec = COMPRESSOR_MODELS[model_id]
        assert spec.id == model_id
        assert spec.index == idx
        assert spec.label_fr
        assert spec.parameters
        assert spec.assumptions
        assert spec.validity_limits
        assert spec.validation_status in VALID_STATUSES
        assert spec.validation_status == "non validé"


def test_ejector_registry_metadata() -> None:
    assert EJECTOR_MODEL_ORDER[0] == DEFAULT_EJECTOR_MODEL_ID
    assert set(EJECTOR_MODELS) == set(EJECTOR_MODEL_ORDER)
    for idx, model_id in enumerate(EJECTOR_MODEL_ORDER):
        spec = EJECTOR_MODELS[model_id]
        assert spec.id == model_id
        assert spec.index == idx
        assert spec.label_fr
        assert spec.parameters
        assert spec.assumptions
        assert spec.validity_limits
        assert spec.validation_status in VALID_STATUSES
        assert spec.validation_status == "non validé"


def test_resolve_compressor_model_validation() -> None:
    spec, reason = resolve_compressor_model({})
    assert reason is None and spec is not None and spec.id == DEFAULT_COMPRESSOR_MODEL_ID

    spec0, reason0 = resolve_compressor_model({"compressor_model": 0})
    assert reason0 is None and spec0 is not None and spec0.id == DEFAULT_COMPRESSOR_MODEL_ID

    spec_bad, reason_bad = resolve_compressor_model({"compressor_model": 99})
    assert spec_bad is None and reason_bad is not None and "out of range" in reason_bad

    spec_frac, reason_frac = resolve_compressor_model({"compressor_model": 0.5})
    assert spec_frac is None and reason_frac is not None and "integer" in reason_frac

    with pytest.raises(TypeError):
        resolve_compressor_model({"compressor_model": True})
    with pytest.raises(TypeError):
        resolve_compressor_model({"compressor_model": "0"})


def test_resolve_ejector_model_validation() -> None:
    spec, reason = resolve_ejector_model({})
    assert reason is None and spec is not None and spec.id == DEFAULT_EJECTOR_MODEL_ID

    spec0, reason0 = resolve_ejector_model({"ejector_model": 0})
    assert reason0 is None and spec0 is not None and spec0.id == DEFAULT_EJECTOR_MODEL_ID

    spec_bad, reason_bad = resolve_ejector_model({"ejector_model": -1})
    assert spec_bad is None and reason_bad is not None and "out of range" in reason_bad

    with pytest.raises(TypeError):
        resolve_ejector_model({"ejector_model": False})


def test_invalid_selector_returns_infeasible_in_cycles() -> None:
    cond = Conditions.from_celsius(5.0, 45.0, 1000.0)
    res_comp = TOPOLOGIES["simple_stage"].run(cond, {"eta_is": 0.7, "compressor_model": 3})
    assert res_comp.status == "infeasible" and res_comp.reason is not None

    res_ej = TOPOLOGIES["steam_jet_single"].run(
        cond,
        {
            "T_gen_K": 393.15,
            "eta_nozzle": 0.9,
            "eta_mix": 0.95,
            "eta_diffuser": 0.9,
            "eta_pump": 0.7,
            "ejector_model": 2,
        },
    )
    assert res_ej.status == "infeasible" and res_ej.reason is not None
