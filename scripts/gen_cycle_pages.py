"""Génère une page par topologie : docs/modeles/cycles/<topology_id>.md.

Contenu du bloc généré (entre marqueurs, la prose écrite à la main est
préservée) : tableau des paramètres du registre, exemple de conception
documenté, tableau des points d'état (index, rôle, définition uniquement,
sans aucune valeur calculée) et organigramme Mermaid construit depuis
``graph_for``. Pour les cascades N-étages, N = 3.

L'exemple de conception n'est PAS une valeur de littérature : conditions
5/45 °C et 1 kW, rendements du preset illustratif de l'API, T_gen = 120 °C,
pression intermédiaire géométrique (majorée d'une petite marge pour
l'intercooler N-étages).

Usage ::

    uv run --project backend python scripts/gen_cycle_pages.py           # écrit
    uv run --project backend python scripts/gen_cycle_pages.py --check   # fraîcheur
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _docgen import (  # noqa: E402
    BACKEND_DIR, DOCS_DIR, apply_markers, write_pages,
)

sys.path.insert(0, str(BACKEND_DIR))

from r718_cycles.cycles import TOPOLOGIES  # noqa: E402
from r718_cycles.graphs import Graph, graph_for  # noqa: E402
from r718_cycles.props import CoolPropBackend  # noqa: E402
from r718_cycles.types import Conditions  # noqa: E402

OUT_DIR = DOCS_DIR / "modeles" / "cycles"
N_EXAMPLE = 3
CONDITIONS = Conditions(T_evap_K=278.15, T_cond_K=318.15, Q_evap_W=1000.0)
# Rendements du preset illustratif de l'API (aucune valeur de littérature).
EFFICIENCIES = {
    "eta_is": 0.7, "eta_nozzle": 0.9, "eta_mix": 0.95, "eta_diffuser": 0.9, "eta_pump": 0.7,
}
T_GEN_K = 393.15  # 120 °C, exemple de conception


def _pressures() -> tuple[float, float, float]:
    backend = CoolPropBackend()
    p_evap = backend.saturation_pressure(CONDITIONS.T_evap_K)
    p_cond = backend.saturation_pressure(CONDITIONS.T_cond_K)
    return p_evap, p_cond, math.sqrt(p_evap * p_cond)


def example_params(topology_id: str) -> dict[str, float]:
    """Example design point for one topology (documented on its page)."""
    p_evap, p_cond, p_mid = _pressures()
    p_high_int = p_evap * (p_cond / p_evap) ** ((N_EXAMPLE - 1) / N_EXAMPLE)
    t_sat_high_int = CoolPropBackend().saturation_temperature(p_high_int)
    candidates = {
        **EFFICIENCIES,
        "T_gen_K": T_GEN_K,
        "P_mid_Pa": p_mid,
        "P_int_Pa": p_mid,
        "T_int_out_K": t_sat_high_int + 0.5,
        "n_stages": N_EXAMPLE,
        "T_cold_return_K": 283.15,  # 10 °C, exemple illustratif (5 °C + 5 K)
        "T_hot_return_K": 310.15,   # 37 °C, exemple illustratif (45 °C - 8 K)
        "P_cold_loop_Pa": 101325.0,
        "P_hot_loop_Pa": 101325.0,
        "eta_pump_cold": 0.35,  # TODO: verify source
        "eta_pump_hot": 0.35,   # TODO: verify source
        "eta_elbel": 0.65,      # TODO: verify source
        "pump_pr": 1.05,        # TODO: verify source
        "pump_eta_s": 0.7,      # TODO: verify source
        "return_pump_eta_s": 0.7,  # TODO: verify source
        "discharge_to_evap_pressure_ratio": 1.3,  # TODO: verify source
    }
    return {p.name: candidates[p.name] for p in TOPOLOGIES[topology_id].parameters
            if p.name in candidates}


def _fmt(value: float) -> str:
    return f"{value:g}"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def parameters_table(topology_id: str) -> list[str]:
    lines = ["| Nom | Unité | Défaut | Bornes | Description |", "|---|---|---|---|---|"]
    for spec in TOPOLOGIES[topology_id].parameters:
        default = "-" if spec.default is None else _fmt(float(spec.default))
        if spec.default is None:
            default = "requis"
        if spec.minimum is not None and spec.maximum is not None:
            bounds = f"[{_fmt(spec.minimum)}, {_fmt(spec.maximum)}]"
        elif spec.minimum is not None:
            bounds = f"≥ {_fmt(spec.minimum)}"
        elif spec.maximum is not None:
            bounds = f"≤ {_fmt(spec.maximum)}"
        else:
            bounds = "-"
        lines.append(f"| {spec.name} | {spec.unit} | {default} | {bounds} | {_cell(spec.description)} |")
    return lines


def example_table(params: dict[str, float]) -> list[str]:
    lines = [
        f"Conditions : T_evap_K = {_fmt(CONDITIONS.T_evap_K)} K, "
        f"T_cond_K = {_fmt(CONDITIONS.T_cond_K)} K, "
        f"Q_evap_W = {_fmt(CONDITIONS.Q_evap_W)} W.",
        "",
        "| Paramètre | Valeur d'exemple |",
        "|---|---|",
    ]
    lines += [f"| {name} | {_fmt(value)} |" for name, value in params.items()]
    notes = ["rendements du preset illustratif de l'API"]
    if "T_gen_K" in params:
        notes.append("T_gen = 120 °C")
    if "P_int_Pa" in params or "P_mid_Pa" in params:
        notes.append("pression intermédiaire géométrique")
    if "T_int_out_K" in params:
        notes.append("T_int_out_K = Tsat(P_2) + 0.5 K")
    if "pump_pr" in params:
        notes.append("paramètres illustratifs C1 TESPy (# TODO: verify source)")
    lines += ["", "Point de conception d'exemple, aucune valeur de littérature : "
              + ", ".join(notes) + "."]
    return lines


def state_table(topology_id: str, params: dict[str, float]) -> list[str]:
    result = TOPOLOGIES[topology_id].run(CONDITIONS, params)
    if result.status != "ok":
        raise SystemExit(f"{topology_id}: example is not ok ({result.status}: {result.reason})")
    lines = ["| Index | Rôle | Définition |", "|---|---|---|"]
    for point in result.state_points:
        lines.append(f"| {point.id} | {point.role or '—'} | {_cell(point.label)} |")
    return lines


def mermaid(graph: Graph) -> str:
    circles = {"load", "power_source", "heat_source", "heat_sink"}
    subroutines = {"flash_tank", "separator", "intercooler"}
    lines = ["flowchart LR"]
    for node in graph.nodes:
        if node.type in circles:
            lines.append(f'    {node.id}(("{node.label}"))')
        elif node.type in subroutines:
            lines.append(f'    {node.id}[["{node.label}"]]')
        else:
            lines.append(f'    {node.id}["{node.label}"]')
    for edge in graph.edges:
        label = edge.state_role or edge.flow_key or ""
        arrow = "-->" if edge.kind == "refrigerant" else "-.->"
        lines.append(f"    {edge.source} {arrow}|{label}| {edge.target}" if label
                     else f"    {edge.source} {arrow} {edge.target}")
    return "\n".join(lines)


def render_page(topology_id: str) -> str:
    spec = TOPOLOGIES[topology_id]
    params = example_params(topology_id)
    path = OUT_DIR / f"{topology_id}.md"
    block = [
        "## Paramètres", "", *parameters_table(topology_id), "",
        "## Exemple documenté", "", *example_table(params), "",
        "## Points d'état de l'exemple", "",
        "Index, rôle et définition seulement : aucune valeur calculée "
        "(elles dépendent des conditions et sont produites par l'API).", "",
        *state_table(topology_id, params), "",
        "## Schéma du circuit", "", "```mermaid", mermaid(graph_for(topology_id, params)), "```",
    ]
    if path.exists():
        # Prose hand-written around the block is preserved (never inside it).
        return apply_markers(path.read_text(encoding="utf-8"), "\n".join(block))
    return (
        f"# {spec.label}\n\n{spec.description}\n\n"
        + apply_markers(None, "\n".join(block))
    )


def render_pages() -> dict[Path, str]:
    return {OUT_DIR / f"{tid}.md": render_page(tid) for tid in sorted(TOPOLOGIES)}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    return write_pages(render_pages(), check="--check" in argv)


if __name__ == "__main__":
    raise SystemExit(main())
