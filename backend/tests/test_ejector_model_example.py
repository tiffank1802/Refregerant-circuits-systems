"""Exemple chiffré du §7 de docs/ejector_model.md, recalculé par le code.

Le document est un instantané daté, non généré : les valeurs y sont arrondies
à la main. Ce test s'assure d'abord que le document contient encore les
chaînes documentées (une modification du texte force donc une revue), puis
recalcule le cycle à jet de vapeur aux mêmes conditions et compare w, la
vitesse et le titre de sortie de tuyère, la température de refoulement et la
section de mélange par kW de froid, à 0,5 % près (arrondis du document).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from r718_cycles.cycles.steam_jet import run_steam_jet
from r718_cycles.types import Conditions

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_DOC = REPO_ROOT / "docs" / "ejector_model.md"

CONDITIONS = Conditions(T_evap_K=278.15, T_cond_K=318.15, Q_evap_W=1000.0)
PARAMS = {
    "T_gen_K": 393.15,
    "eta_nozzle": 0.9,
    "eta_mix": 0.95,
    "eta_diffuser": 0.9,
    "eta_pump": 0.7,
}
TOLERANCE = 0.005  # 0.5 %: the document rounds to 3-4 significant digits

# (documented text, value, unit of the comparison)
DOCUMENTED: dict[str, tuple[str, float]] = {
    "w": ("w = 0,288", 0.288),
    "u_nozzle_exit": ("u_1 ≈ 1 141 m/s", 1141.0),
    "x_nozzle_exit": ("x_1 ≈ 0,817", 0.817),
    "T_out": ("température de sortie 86,7 °C", 86.7),
    "A_mix_per_kW": ("section de mélange 3,095 cm²/kW", 3.095),
}


def test_documented_example_lines_are_still_in_the_model_doc() -> None:
    text = MODEL_DOC.read_text(encoding="utf-8")
    missing = [fragment for fragment, _value in DOCUMENTED.values() if fragment not in text]
    assert missing == [], f"documented example lines changed or removed: {missing}"


@pytest.fixture(scope="module")
def steam_jet():
    result = run_steam_jet(CONDITIONS, PARAMS)
    assert result.status == "ok", result.reason
    return result


def test_worked_example_matches_the_code(steam_jet) -> None:
    diagnostics = steam_jet.diagnostics
    computed = {
        "w": diagnostics["w_entrainment_ratio"],
        "u_nozzle_exit": diagnostics["nozzle_exit_velocity_m_per_s"],
        "x_nozzle_exit": diagnostics["nozzle_exit_quality"],
        "T_out": steam_jet.discharge_temperature_K - 273.15,
        "A_mix_per_kW": diagnostics["mixing_area_m2"] / (CONDITIONS.Q_evap_W / 1000.0) * 1e4,
    }
    for key, (fragment, documented) in DOCUMENTED.items():
        assert computed[key] == pytest.approx(documented, rel=TOLERANCE), (
            f"{key}: code gives {computed[key]!r}, document says {fragment!r}"
        )
