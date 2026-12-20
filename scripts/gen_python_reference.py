"""Génère la référence Python (docs/reference/python/) depuis le code, par AST.

Chaque module public de ``backend/r718_cycles`` et ``backend/api`` donne une
page ; les modules privés (``_x.py``) sont regroupés dans ``internes.md``.
Par définition publique : un titre portant la signature, le paragraphe
« Rôle », puis chaque section du gabarit (Entrées/Sorties en tableau quand
chaque ligne est ``name (unit): description``, Équations en bloc de code,
autres sections en prose). Un index liste les modules.

Usage ::

    uv run --project backend python scripts/gen_python_reference.py           # écrit
    uv run --project backend python scripts/gen_python_reference.py --check   # fraîcheur
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _docgen import (  # noqa: E402
    BACKEND_DIR, DOCS_DIR, SECTIONS, apply_markers, parse_docstring, public_definitions,
    render_section, signature, write_pages,
)

OUT_DIR = DOCS_DIR / "reference" / "python"
SCOPES = (BACKEND_DIR / "r718_cycles", BACKEND_DIR / "api")
INTERNES_PAGE = OUT_DIR / "internes.md"
INDEX_PAGE = OUT_DIR / "index.md"


def module_name(path: Path) -> str:
    parts = list(path.relative_to(BACKEND_DIR).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) or "backend"


def page_path(name: str) -> Path:
    return OUT_DIR / f"{name}.md"


def render_definition(qualname: str, node: ast.AST) -> list[str]:
    level = 2 + qualname.count(".")
    lines = [f"{'#' * level} `{signature(node)}`", ""]
    doc = ast.get_docstring(node) or ""
    if not doc:
        return lines
    summary, sections = parse_docstring(doc)
    if summary:
        lines += [summary, ""]
    if "Rôle" in sections:
        lines += [sections["Rôle"], ""]
    for name in SECTIONS:
        if name == "Rôle" or name not in sections:
            continue
        lines += [render_section(name, sections[name]), ""]
    return lines


def render_module(path: Path) -> list[str]:
    lines = [f"# {module_name(path)}", "", f"Module : `{path.relative_to(BACKEND_DIR.parent)}`", ""]
    for qualname, _parent, node in public_definitions(path):
        lines += render_definition(qualname, node)
    return lines


def render_internes(private: list[Path]) -> str:
    body = ["Introduction : modules privés (préfixe ``_``) regroupés ici ; "
            "leurs définitions publiques sont documentées comme les autres.", ""]
    for path in private:
        body += [f"## {module_name(path)}", ""] + render_module(path)[4:]
    return f"# Modules internes\n\n{apply_markers(None, chr(10).join(body).rstrip())}"


def render_index(public: list[Path], private: list[Path]) -> str:
    lines = [
        "# Référence Python",
        "",
        "Pages générées depuis le code par `scripts/gen_python_reference.py` : "
        "signatures, rôles et sections du gabarit de chaque définition publique.",
        "",
        "| Module | Page |",
        "|---|---|",
    ]
    lines += [f"| `{module_name(path)}` | [{module_name(path)}]({module_name(path)}.md) |"
              for path in public]
    if private:
        lines.append(f"| modules privés ({len(private)}) | [Internes](internes.md) |")
    return "\n".join(lines) + "\n"


def render_pages() -> dict[Path, str]:
    modules = sorted(p for scope in SCOPES for p in scope.rglob("*.py")
                     if "__pycache__" not in p.parts and ".venv" not in p.parts)
    public = [p for p in modules if not p.stem.startswith("_")]
    private = [p for p in modules if p.stem.startswith("_")]
    pages: dict[Path, str] = {}
    for path in public:
        name = module_name(path)
        lines = render_module(path)
        head, body = lines[:4], lines[4:]
        pages[page_path(name)] = "\n".join(head + [apply_markers(None, "\n".join(body).rstrip())])
    if private:
        pages[INTERNES_PAGE] = render_internes(private)
    pages[INDEX_PAGE] = render_index(public, private)
    return pages


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    return write_pages(render_pages(), check="--check" in argv)


if __name__ == "__main__":
    raise SystemExit(main())
