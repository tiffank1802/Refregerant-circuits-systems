"""Génère docs/hypotheses.md depuis les sections « Hypothèses » et « Limites ».

Source de vérité : les docstrings du code (aucun chiffre de résultat, aucune
prose inventée). Une entrée par module, puis par définition portant au moins
une des deux sections, dans l'ordre du source.

Usage ::

    uv run --project backend python scripts/gen_hypotheses.py           # écrit
    uv run --project backend python scripts/gen_hypotheses.py --check   # fraîcheur
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _docgen import (  # noqa: E402
    BACKEND_DIR, DOCS_DIR, apply_markers, parse_docstring, write_pages,
)

PAGE = DOCS_DIR / "hypotheses.md"
SCOPES = (BACKEND_DIR / "r718_cycles", BACKEND_DIR / "api")


def all_definitions(path: Path) -> list[tuple[str, ast.AST]]:
    """Every function/class (public or private, methods included) in source order."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[tuple[str, ast.AST]] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                qualname = f"{prefix}{child.name}"
                found.append((qualname, child))
                visit(child, f"{qualname}.")
            elif not isinstance(child, ast.Lambda):
                visit(child, prefix)

    visit(tree, "")
    return found


def render_module(path: Path) -> list[str]:
    rel = path.relative_to(BACKEND_DIR.parent).as_posix()
    entries: list[str] = []
    for qualname, node in all_definitions(path):
        doc = ast.get_docstring(node) or ""
        _summary, sections = parse_docstring(doc)
        kept = {name: sections[name] for name in ("Hypothèses", "Limites") if name in sections}
        if not kept:
            continue
        entries += [f"### `{qualname}`", ""]
        for name, text in kept.items():
            entries += [f"**{name}**", "", text, ""]
    if not entries:
        return []
    return [f"## {rel}", ""] + entries


def render_pages() -> dict[Path, str]:
    modules = sorted(p for scope in SCOPES for p in scope.rglob("*.py")
                     if "__pycache__" not in p.parts and ".venv" not in p.parts)
    body: list[str] = []
    for path in modules:
        body += render_module(path)
    intro = (
        "# Hypothèses et limites\n\n"
        "Page générée par `scripts/gen_hypotheses.py` depuis les sections "
        "« Hypothèses » et « Limites » des docstrings du code "
        "(`backend/r718_cycles` et `backend/api`). Le code est la source de vérité.\n\n"
    )
    return {PAGE: intro + apply_markers(None, "\n".join(body).rstrip())}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    return write_pages(render_pages(), check="--check" in argv)


if __name__ == "__main__":
    raise SystemExit(main())
