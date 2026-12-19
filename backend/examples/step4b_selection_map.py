"""Step 4b example: full sweep + selection maps.

Full grid: T_evap = 5..25 C, T_cond = 25..50 C, 1 kW, eta_is = 0.7,
ejector fixtures as in Steps 3a-3c, condenser pinch 10 K, scenarios
waste heat (pe_heat = 0) and boiler (pe_el = 2.5, pe_heat = 1.11;
illustrative, not sourced). Constraint sets: none, and illustrative
{max discharge 200 C, max continuous wheels 6}. Writes the full sweep
to output/step4b_sweep.csv (repo root, gitignored) and prints winner
matrices, best-per-family, the hybrid break-even table at 5/45 C and
15/35 C, the free-cooling mask, and elapsed time. Use --quick for a
small grid/variant subset (the full run takes minutes).

Run from ``backend/`` with:
    PYTHONPATH=. uv run python examples/step4b_selection_map.py [--quick]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import pandas as pd

from r718_cycles.components.ejector import ejector_point
from r718_cycles.criteria import CriteriaParams
from r718_cycles.sweeps import (
    Constraints,
    best_per_family,
    compute_breakeven,
    default_variants,
    run_sweep,
    select_best,
    smallest_feasible_limits,
    to_map,
)
from r718_cycles.sweeps.variants import Variant

C_TO_K = 273.15
REPO_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS: dict[str, CriteriaParams] = {
    "waste": CriteriaParams(  # fixture values — TODO: verify source
        T0_K=308.15, primary_energy_per_electric=2.5,
        primary_energy_per_heat=0.0, tip_speed_m_per_s=350.0, work_coefficient=0.5,
    ),
    "boiler": CriteriaParams(  # fixture values — TODO: verify source
        T0_K=308.15, primary_energy_per_electric=2.5,
        primary_energy_per_heat=1.11, tip_speed_m_per_s=350.0, work_coefficient=0.5,
    ),
}
CONSTRAINT_SETS: dict[str, Constraints | None] = {
    "none": None,
    "illustrative": Constraints(
        max_discharge_temperature_K=200.0 + C_TO_K,
        max_n_wheels_continuous=6.0,
    ),
}


def _family(name: str) -> str:
    for prefix, label in (
        ("simple_stage", "simple_stage"),
        ("flash_", "flash cascade"),
        ("intercooler_", "intercooler cascade"),
        ("ejector_expansion", "ejector expansion"),
        ("steam_jet_", "steam jet"),
        ("ejector_boost_", "ejector boost"),
    ):
        if name.startswith(prefix):
            return label
    return name


def _print_matrix(title: str, result_map: dict[str, object], field: str = "winner") -> None:
    # Printed from the exported map dict itself (same data as the JSON files).
    print(title)
    t_evap_axis = result_map["T_evap_C"]  # type: ignore[assignment]
    t_cond_axis = result_map["T_cond_C"]  # type: ignore[assignment]
    winners = result_map[field]
    cells_matrix = [
        [str(c) if c is not None else "-" for c in row] for row in winners  # type: ignore[union-attr]
    ]
    width = max(
        [len("Te\\Tc")] + [len(f"{tc:g}") for tc in t_cond_axis]  # type: ignore[union-attr]
        + [len(c) for row in cells_matrix for c in row]
    )
    label_w = max(len(f"{te:g}") for te in t_evap_axis) + 1  # type: ignore[union-attr]
    header = "Te\\Tc".ljust(label_w) + " | ".join(f"{tc:g}".ljust(width) for tc in t_cond_axis)  # type: ignore[union-attr]
    print("  " + header)
    for te, cells in zip(t_evap_axis, cells_matrix, strict=True):
        print(f"  {f'{te:g}:'.ljust(label_w)}" + " | ".join(c.ljust(width) for c in cells))
    print()


def _provenance(criterion: str, scenario_name: str, set_name: str,
                constraints: Constraints | None, parsimony_tol: float | None) -> dict[str, object]:
    template = SCENARIOS[scenario_name]
    return {
        "illustrative": True,
        "eta_is": 0.7,
        "eta_nozzle": 0.9,
        "eta_mix": 0.95,
        "eta_diffuser": 0.9,
        "eta_pump": 0.7,
        "primary_energy_per_electric": template.primary_energy_per_electric,
        "primary_energy_per_heat": template.primary_energy_per_heat,
        "condenser_pinch_K": 10.0,
        "work_coefficient": template.work_coefficient,
        "tip_speed_m_per_s": template.tip_speed_m_per_s,
        "T0_rule": "T0_K = T_cond_K - condenser_pinch_K",
        "constraint_set": {
            "name": set_name,
            "max_discharge_temperature_K": (
                constraints.max_discharge_temperature_K if constraints else None),
            "max_n_wheels_continuous": (
                constraints.max_n_wheels_continuous if constraints else None),
        },
        "criterion": criterion,
        "scenario": scenario_name,
        "parsimony_tol": parsimony_tol,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="small grid / few variants")
    args = parser.parse_args()

    variants = default_variants(
        eta_is=0.7,  # fixture — TODO: verify source
        eta_nozzle=0.9, eta_mix=0.95, eta_diffuser=0.9, eta_pump=0.7,  # fixtures — TODO: verify source
        intercooler_sink_K=308.15, intercooler_approach_K=5.0,
        t_gen_C=[60.0, 80.0, 100.0, 120.0, 140.0, 160.0],
    )
    if args.quick:
        keep = {"simple_stage", "flash_N2", "steam_jet_Tgen120C",
                "ejector_boost_Tgen120C_exp0.50"}
        variants = [v for v in variants if v.name in keep]
        t_evap_C = [5.0, 15.0]
        t_cond_C = [35.0, 45.0]
    else:
        t_evap_C = [5.0, 10.0, 15.0, 20.0, 25.0]
        t_cond_C = [25.0, 30.0, 35.0, 40.0, 45.0, 50.0]

    families: dict[str, list[Variant]] = {}
    for variant in variants:
        families.setdefault(_family(variant.name), []).append(variant)

    parts: list[pd.DataFrame] = []
    total_evaluations = 0
    total_elapsed = 0.0
    for family, family_variants in families.items():
        print(f"[{family}] running {len(family_variants)} variants...", flush=True)
        part = run_sweep(
            family_variants,
            [t + C_TO_K for t in t_evap_C],
            [t + C_TO_K for t in t_cond_C],
            1000.0,
            SCENARIOS,
            condenser_pinch_K=10.0,
        )
        total_evaluations += int(part.attrs.get("n_evaluations", 0))
        total_elapsed += float(part.attrs.get("elapsed_s", 0.0))
        print(f"[{family}] done in {part.attrs.get('elapsed_s', 0.0):.1f}s "
              f"({part.attrs.get('n_evaluations', 0)} evaluations)", flush=True)
        parts.append(part)
    df = pd.concat(parts, ignore_index=True)
    df.attrs["elapsed_s"] = total_elapsed
    df.attrs["n_evaluations"] = total_evaluations

    output_dir = REPO_ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "step4b_sweep.csv"
    df.to_csv(csv_path, index=False)
    print(f"Wrote {csv_path} ({len(df)} rows)")
    print(f"Free-cooling mask (T0=T_cond-10K <= T_evap):")
    points = (
        df.drop_duplicates(subset=["T_evap_C", "T_cond_C"])
        .sort_values(["T_evap_C", "T_cond_C"])
    )
    for te in sorted(points["T_evap_C"].unique()):
        cells = []
        for tc in sorted(points["T_cond_C"].unique()):
            hit = points[(points["T_evap_C"] == te) & (points["T_cond_C"] == tc)]
            cells.append("FREE" if len(hit) and bool(hit.iloc[0]["free_cooling_possible"]) else "----")
        print(f"  Te={te:g}: " + " ".join(cells) + f"   (Tc={sorted(points['T_cond_C'].unique())})")
    print()

    maps_dir = output_dir / "maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    for scenario_name, template in SCENARIOS.items():
        if template.primary_energy_per_heat == 0.0:
            print(
                f"WARNING [{scenario_name}]: primary_cop winners are dominated by the "
                "pump power and that the break-even table is the decision tool."
            )
        for set_name, constraints in CONSTRAINT_SETS.items():
            for criterion in ("exergy_efficiency", "primary_cop"):
                best = select_best(df, criterion, scenario_name, constraints)
                result_map = to_map(
                    best,
                    provenance=_provenance(criterion, scenario_name, set_name, constraints, None),
                    value_unit="dimensionless",
                )
                map_path = maps_dir / f"{criterion}__{scenario_name}__{set_name}.json"
                map_path.write_text(json.dumps(result_map, indent=2) + "\n", encoding="utf-8")
                _print_matrix(
                    f"[{scenario_name} / constraints={set_name}] winner by {criterion}:",
                    result_map,
                )
                parsimonious = select_best(
                    df, criterion, scenario_name, constraints, parsimony_tol=0.02
                )
                p_map = to_map(
                    parsimonious,
                    provenance=_provenance(criterion, scenario_name, set_name, constraints, 0.02),
                    value_unit="dimensionless",
                )
                p_path = maps_dir / f"{criterion}__{scenario_name}__{set_name}__parsimonious.json"
                p_path.write_text(json.dumps(p_map, indent=2) + "\n", encoding="utf-8")
                if criterion == "exergy_efficiency":
                    _print_matrix(
                        f"[{scenario_name} / constraints={set_name}] parsimonious (tol 2%) by {criterion}:",
                        p_map,
                        field="parsimonious_winner",
                    )
                    print("  n_compression_stages of parsimonious picks:")
                    for te, row in zip(p_map["T_evap_C"], p_map["n_compression_stages"], strict=True):  # type: ignore[arg-type]
                        print(f"    Te={te:g}: {row}")
                    print()
    print(f"Wrote JSON maps to {maps_dir}")

    print("Best per family (boiler scenario, illustrative constraints, exergy_efficiency):")
    family_best = best_per_family(
        df, "exergy_efficiency", "boiler", CONSTRAINT_SETS["illustrative"]
    )
    for basis in sorted(family_best["cop_basis"].unique()):
        sub = family_best[family_best["cop_basis"] == basis]
        cells = [
            f"Te{r.T_evap_C:g}/Tc{r.T_cond_C:g}={r.winner}"
            for r in sub.itertuples()
            if isinstance(r.winner, str)
        ]
        print(f"  {basis}: " + "; ".join(cells))
    print()

    print("Constraint sensitivity (smallest single limit admitting >=1 electric variant):")
    sens = smallest_feasible_limits(
        df, [3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0],
        [c + C_TO_K for c in (150.0, 200.0, 250.0, 300.0)],
    )
    for column, label in (
        ("smallest_max_n_wheels_continuous", "max_n_wheels_continuous"),
        ("smallest_max_discharge_temperature_K", "max_discharge_temperature_K [C]"),
    ):
        print(f"  {label}:")
        for te in sorted(sens["T_evap_C"].unique()):
            cells = []
            for tc in sorted(sens["T_cond_C"].unique()):
                hit = sens[(sens["T_evap_C"] == te) & (sens["T_cond_C"] == tc)]
                value = hit.iloc[0][column] if len(hit) else None
                if value is None or pd.isna(value):
                    cells.append("-")
                elif column.endswith("_K"):
                    cells.append(f"{float(value) - C_TO_K:g}")
                else:
                    cells.append(f"{float(value):g}")
            print(f"    Te={te:g}: " + " | ".join(cells))
    print("  Winner family per limit value (boiler, exergy_efficiency):")
    for dim, limits, kwargs in (
        ("wheels", [3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0], "max_n_wheels_continuous"),
        ("discharge[C]", [150.0, 200.0, 250.0, 300.0], "max_discharge_temperature_K"),
    ):
        for limit in limits:
            limit_K = limit + C_TO_K if dim.startswith("discharge") else limit
            cons = Constraints(**{kwargs: limit_K})
            best_at = select_best(df, "exergy_efficiency", "boiler", cons)
            families = []
            for te_c, tc_c in ((5.0, 45.0), (15.0, 35.0)):
                hit = best_at[(best_at["T_evap_C"] == te_c) & (best_at["T_cond_C"] == tc_c)]
                families.append(
                    str(hit.iloc[0]["winner_basis"]) if len(hit) and isinstance(hit.iloc[0]["winner"], str) else "-"
                )
            print(f"    {dim} limit {limit:g}: 5/45 -> {families[0]}, 15/35 -> {families[1]}")
    print()

    print("Break-even table (hybrid variants, illustrative constraints, boiler pe_el):")
    with_be = compute_breakeven(df, SCENARIOS, CONSTRAINT_SETS["illustrative"])
    for t_evap_c, t_cond_c in ((5.0, 45.0), (15.0, 35.0)):
        sub = with_be[
            (with_be["T_evap_C"] == t_evap_c)
            & (with_be["T_cond_C"] == t_cond_c)
            & (with_be["cop_basis"] == "hybrid")
        ]
        electric_ok = bool(sub.iloc[0]["electric_feasible_under_constraints"]) if len(sub) else False
        print(f"  Te={t_evap_c:g} Tc={t_cond_c:g} (electric_feasible_under_constraints={electric_ok}):")
        for row in sub.itertuples():
            row_d = row._asdict()
            print(f"    {row.variant:<34} pe_heat_breakeven={row_d.get('pe_heat_breakeven__boiler')} "
                  f"wins_with_free_heat={row_d.get('wins_with_free_heat__boiler')} "
                  f"pe_heat_breakeven_unconstrained={row_d.get('pe_heat_breakeven_unconstrained__boiler')}")
    print()

    if importlib.util.find_spec("matplotlib") is not None:
        print("matplotlib is installed; heatmap PNG generation is optional and skipped here.")
    else:
        print("matplotlib not installed; skipping PNG heatmaps (JSON maps printed above).")
    cache_info = ejector_point.cache_info()  # type: ignore[attr-defined]
    hit_rate = cache_info.hits / max(1, cache_info.hits + cache_info.misses)
    print(f"ejector_point cache: hits={cache_info.hits} misses={cache_info.misses} "
          f"hit_rate={hit_rate:.3f} currsize={cache_info.currsize}")
    print(f"Elapsed: {total_elapsed:.1f}s, cycle evaluations: {total_evaluations}")


if __name__ == "__main__":
    main()
