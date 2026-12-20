"""Contrôles de la documentation générée (lot 6a2).

- fraîcheur : la sortie commitée de chaque générateur est identique à une
  génération neuve (seul le bloc entre marqueurs est comparé) ;
- Markdown portable : aucune syntaxe propre à Material hors blocs de code ;
- aucune perte de contenu : chaque ligne non vide des docstrings des
  définitions publiques se retrouve dans la référence Python générée.
"""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
SCRIPTS = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(BACKEND_DIR))

GENERATORS = ["gen_python_reference", "gen_hypotheses", "gen_api_reference", "gen_cycle_pages"]
UNTRACKED_RAW = {"PROJECT_OVERVIEW_FR.md"}


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


docgen = _load("_docgen")


@pytest.mark.parametrize("name", GENERATORS)
def test_generated_pages_are_fresh(name: str) -> None:
    pages = _load(name).render_pages()
    assert pages, f"{name} generated nothing"
    stale = [
        str(path.relative_to(REPO_ROOT))
        for path, content in pages.items()
        if not path.exists()
        or docgen.generated_block(path.read_text(encoding="utf-8"))
        != docgen.generated_block(content)
    ]
    assert stale == [], f"stale generated pages for {name}: {stale}"


def test_docs_use_portable_markdown_only() -> None:
    offenders: dict[str, list[str]] = {}
    for path in sorted((REPO_ROOT / "docs").rglob("*.md")):
        if path.name in UNTRACKED_RAW:
            continue
        found = docgen.material_only_offenses(path.read_text(encoding="utf-8"))
        if found:
            offenders[str(path.relative_to(REPO_ROOT))] = found
    assert offenders == {}, f"Material-only Markdown syntax: {offenders}"


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("`", "")).strip()


def missing_docstring_lines(doc: str, page: str) -> list[str]:
    """Lines of ``doc`` whose content is absent from ``page``.

    A line counts as present when it appears verbatim after whitespace and
    backtick normalization, or when it was reformatted into a table and all
    its words are present.
    """
    page_norm = _normalize(page)
    missing: list[str] = []
    for line in doc.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.match(r"^(Rôle|Entrées|Sorties|Équations|Hypothèses|Limites|Statuts|Références)\b[^:]*:\s*$", line):
            continue  # structural heading: its content is rendered under the section
        if _normalize(line) in page_norm:
            continue
        tokens = re.findall(r"\w+", _normalize(line))
        if tokens and all(token in page_norm for token in tokens):
            continue
        missing.append(line)
    return missing


def test_no_docstring_content_is_lost_in_the_python_reference() -> None:
    gen = _load("gen_python_reference")
    pages = gen.render_pages()
    failures: dict[str, list[str]] = {}
    for scope in (BACKEND_DIR / "r718_cycles", BACKEND_DIR / "api"):
        for path in sorted(scope.rglob("*.py")):
            if "__pycache__" in path.parts or ".venv" in path.parts:
                continue
            page = pages[gen.INTERNES_PAGE] if path.stem.startswith("_") \
                else pages[gen.page_path(gen.module_name(path))]
            for qualname, _parent, node in docgen.public_definitions(path):
                missing = missing_docstring_lines(ast.get_docstring(node) or "", page)
                if missing:
                    failures[f"{gen.module_name(path)}:{qualname}"] = missing
    assert failures == {}, f"docstring content missing from the reference: {failures}"
