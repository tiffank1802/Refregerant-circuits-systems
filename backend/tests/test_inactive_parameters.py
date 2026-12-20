"""Tests du contrat 1.1 : paramètres inactifs acceptés, ignorés et signalés."""

from __future__ import annotations

from r718_cycles.cycles.common import inactive_param_warnings
from r718_cycles.types import ParameterSpec


def test_inactive_param_emits_warning_and_never_silent() -> None:
    specs = (
        ParameterSpec(
            name="compressor_model",
            unit="count",
            minimum=0.0,
            maximum=1.0,
            description="selector",
            default=0.0,
            choices=("M0", "M1"),
        ),
        ParameterSpec(
            name="eta_is",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="active for 0",
            default=None,
            depends_on="compressor_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_poly",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="active for 1",
            default=None,
            depends_on="compressor_model",
            active_values=(1,),
        ),
    )

    # Sélecteur par défaut (=0) : eta_is actif, eta_poly inactif.
    warnings = inactive_param_warnings(specs, {"eta_is": 0.7, "eta_poly": 0.8})
    assert len(warnings) == 1
    assert "eta_poly" in warnings[0] and "inactive" in warnings[0]

    # Aucun paramètre inactif fourni -> aucun avertissement.
    assert inactive_param_warnings(specs, {"eta_is": 0.7}) == ()

    # Sélecteur explicite = 1 : eta_is devient inactif.
    warnings_1 = inactive_param_warnings(
        specs, {"compressor_model": 1, "eta_is": 0.7, "eta_poly": 0.8}
    )
    assert len(warnings_1) == 1
    assert "eta_is" in warnings_1[0] and "inactive" in warnings_1[0]
