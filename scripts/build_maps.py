"""Offline builder for precomputed selection-map JSON files.

The HTTP API serves these maps as-is; it never runs sweeps. This script runs
one sweep and writes one JSON file per (criterion, scenario, constraint set),
plus a ``__parsimonious`` variant per combination, and an ``index.json``.

Run from anywhere with:
    uv run python scripts/build_maps.py [--quick] [--output DIR]
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from r718_cycles import __version__ as PACKAGE_VERSION  # noqa: E402
from r718_cycles.criteria import CriteriaParams  # noqa: E402
from r718_cycles.sweeps import (  # noqa: E402
    Constraints,
    default_variants,
    run_sweep,
    select_best,
    to_map,
)

C_TO_K = 273.15

SCENARIOS: dict[str, CriteriaParams] = {
    "waste": CriteriaParams(  # fixture values — TODO: verify source
        T0_K=308.15,
        primary_energy_per_electric=2.5,
        primary_energy_per_heat=0.0,
        tip_speed_m_per_s=350.0,
        work_coefficient=0.5,
    ),
    "boiler": CriteriaParams(  # fixture values — TODO: verify source
        T0_K=308.15,
        primary_energy_per_electric=2.5,
        primary_energy_per_heat=1.11,
        tip_speed_m_per_s=350.0,
        work_coefficient=0.5,
    ),
}

CONSTRAINT_SETS: dict[str, Constraints | None] = {
    "none": None,
    "illustrative": Constraints(
        max_discharge_temperature_K=200.0 + C_TO_K,
        max_n_wheels_continuous=6.0,
    ),
}

CRITERIA: tuple[str, ...] = ("exergy_efficiency", "primary_cop")


def _git_output(args: list[str]) -> str | None:
    """Return stripped git stdout, or None if git is unavailable/fails."""
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return completed.stdout.strip()


def _git_commit() -> str | None:
    return _git_output(["rev-parse", "HEAD"])


def _git_dirty() -> bool | None:
    status = _git_output(["status", "--porcelain"])
    if status is None:
        return None
    return status != ""


def _coolprop_version() -> str:
    return importlib.metadata.version("CoolProp")


def _provenance(
    criterion: str,
    scenario_name: str,
    set_name: str,
    constraints: Constraints | None,
    parsimony_tol: float | None,
    *,
    git_commit: str | None,
    git_dirty: bool | None,
    package_version: str,
    coolprop_version: str,
    grid: dict[str, list[float]],
    quick: bool,
) -> dict[str, Any]:
    """Build the provenance object for one exported map."""
    template = SCENARIOS[scenario_name]
    return {
        "illustrative": True,
        "eta_is": 0.7,  # fixture — TODO: verify source
        "eta_nozzle": 0.9,  # fixture — TODO: verify source
        "eta_mix": 0.95,  # fixture — TODO: verify source
        "eta_diffuser": 0.9,  # fixture — TODO: verify source
        "eta_pump": 0.7,  # fixture — TODO: verify source
        "primary_energy_per_electric": template.primary_energy_per_electric,
        "primary_energy_per_heat": template.primary_energy_per_heat,
        "condenser_pinch_K": 10.0,
        "work_coefficient": template.work_coefficient,
        "tip_speed_m_per_s": template.tip_speed_m_per_s,
        "T0_rule": "T0_K = T_cond_K - condenser_pinch_K",
        "constraint_set": {
            "name": set_name,
            "max_discharge_temperature_K": (
                constraints.max_discharge_temperature_K if constraints else None
            ),
            "max_n_wheels_continuous": (
                constraints.max_n_wheels_continuous if constraints else None
            ),
        },
        "criterion": criterion,
        "scenario": scenario_name,
        "parsimony_tol": parsimony_tol,
        "git_commit": git_commit,
        "git_dirty": git_dirty,
        "package_version": package_version,
        "coolprop_version": coolprop_version,
        "grid": grid,
        "quick": quick,
    }


def _write_json(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _build_variants(quick: bool) -> list[Any]:
    variants = default_variants(
        eta_is=0.7,  # fixture — TODO: verify source
        eta_nozzle=0.9,  # fixture — TODO: verify source
        eta_mix=0.95,  # fixture — TODO: verify source
        eta_diffuser=0.9,  # fixture — TODO: verify source
        eta_pump=0.7,  # fixture — TODO: verify source
        intercooler_sink_K=308.15,
        intercooler_approach_K=5.0,
        t_gen_C=[60.0, 80.0, 100.0, 120.0, 140.0, 160.0],
    )
    if quick:
        keep = {
            "simple_stage",
            "flash_N2",
            "steam_jet_Tgen120C",
            "ejector_boost_Tgen120C_exp0.50",
        }
        variants = [v for v in variants if v.name in keep]
    return variants


def _grid(quick: bool) -> tuple[list[float], list[float]]:
    if quick:
        t_evap_c = [5.0, 15.0]
        t_cond_c = [35.0, 45.0]
    else:
        t_evap_c = [5.0, 10.0, 15.0, 20.0, 25.0]
        t_cond_c = [25.0, 30.0, 35.0, 40.0, 45.0, 50.0]
    return t_evap_c, t_cond_c


def main(argv: list[str] | None = None) -> int:
    """Build precomputed selection maps and write them as JSON files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "output" / "maps",
        help="Directory where map JSON files are written.",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Use the small grid / few variants subset.",
    )
    args = parser.parse_args(argv)

    output_dir: Path = args.output
    quick: bool = bool(args.quick)
    output_dir.mkdir(parents=True, exist_ok=True)

    t_evap_c, t_cond_c = _grid(quick)
    variants = _build_variants(quick)
    grid = {"T_evap_C": list(t_evap_c), "T_cond_C": list(t_cond_c)}

    df = run_sweep(
        variants,
        [t + C_TO_K for t in t_evap_c],
        [t + C_TO_K for t in t_cond_c],
        1000.0,
        SCENARIOS,
        condenser_pinch_K=10.0,
    )

    git_commit = _git_commit()
    git_dirty = _git_dirty()
    package_version = PACKAGE_VERSION
    coolprop_version = _coolprop_version()

    map_names: list[str] = []
    for scenario_name in SCENARIOS:
        for set_name, constraints in CONSTRAINT_SETS.items():
            for criterion in CRITERIA:
                base_name = f"{criterion}__{scenario_name}__{set_name}"
                best = select_best(df, criterion, scenario_name, constraints)
                result_map = to_map(
                    best,
                    provenance=_provenance(
                        criterion,
                        scenario_name,
                        set_name,
                        constraints,
                        None,
                        git_commit=git_commit,
                        git_dirty=git_dirty,
                        package_version=package_version,
                        coolprop_version=coolprop_version,
                        grid=grid,
                        quick=quick,
                    ),
                    value_unit="dimensionless",
                )
                _write_json(output_dir / f"{base_name}.json", result_map)
                map_names.append(base_name)

                parsimonious_name = f"{base_name}__parsimonious"
                parsimonious = select_best(
                    df, criterion, scenario_name, constraints, parsimony_tol=0.02
                )
                p_map = to_map(
                    parsimonious,
                    provenance=_provenance(
                        criterion,
                        scenario_name,
                        set_name,
                        constraints,
                        0.02,
                        git_commit=git_commit,
                        git_dirty=git_dirty,
                        package_version=package_version,
                        coolprop_version=coolprop_version,
                        grid=grid,
                        quick=quick,
                    ),
                    value_unit="dimensionless",
                )
                _write_json(output_dir / f"{parsimonious_name}.json", p_map)
                map_names.append(parsimonious_name)

    map_names = sorted(map_names)
    index = {
        "maps": map_names,
        "git_commit": git_commit,
        "git_dirty": git_dirty,
        "package_version": package_version,
        "coolprop_version": coolprop_version,
        "n_evaluations": df.attrs["n_evaluations"],
        "elapsed_s": df.attrs["elapsed_s"],
        "quick": quick,
    }
    _write_json(output_dir / "index.json", index)

    elapsed_s = float(df.attrs.get("elapsed_s", 0.0))
    n_evaluations = int(df.attrs.get("n_evaluations", 0))
    print(
        f"Wrote {len(map_names)} maps to {output_dir} "
        f"({n_evaluations} evaluations, {elapsed_s:.1f}s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
