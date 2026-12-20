"""Documentation tests (Step DOC): French docstring template and equation labels.

Every public function/class of a converted module must carry a docstring with
the sections in ``SECTIONS``. Modules not yet converted are listed in
``docstring_exemptions.txt``, which may only shrink — the batch-1 modules
must never appear in it. Equation labels ``(E<n>)`` cited in the converted
modules must exist in ``docs/ejector_model.md``.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
EXEMPTIONS_FILE = BACKEND_DIR / "tests" / "docstring_exemptions.txt"
MODEL_DOC = REPO_ROOT / "docs" / "ejector_model.md"

SECTIONS = (
    "Rôle", "Entrées", "Sorties", "Équations", "Hypothèses", "Limites", "Statuts", "Références",
)

# Modules converted by DOC batches 1-2 — their exemptions must have been removed.
BATCH1_MODULES = {
    "r718_cycles/components/ejector.py",
    "r718_cycles/components/ejector_point.py",
    "r718_cycles/components/ejector_sections.py",
    "r718_cycles/cycles/steam_jet.py",
    "r718_cycles/cycles/ejector_expansion.py",
    "r718_cycles/cycles/ejector_boost.py",
}


def _public_defs(path: Path) -> list[tuple[str, str | None, ast.AST]]:
    """Public top-level/class-level definitions: (qualname, parent class, node)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[tuple[str, str | None, ast.AST]] = []

    def visit(node: ast.AST, prefix: str, *, inside_function: bool, parent: str | None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                qualname = f"{prefix}{child.name}"
                if not inside_function and not child.name.startswith("_"):
                    found.append((qualname, parent, child))
                is_function = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                visit(child, f"{qualname}.", inside_function=is_function,
                      parent=child.name if isinstance(child, ast.ClassDef) else parent)
            elif not isinstance(child, ast.Lambda):
                visit(child, prefix, inside_function=inside_function, parent=parent)

    visit(tree, "", inside_function=False, parent=None)
    return found


def _missing_sections(node: ast.AST) -> list[str]:
    doc = ast.get_docstring(node) or ""
    return [section for section in SECTIONS if section not in doc]


BATCH2_MODULES = {
    "r718_cycles/props.py",
    "r718_cycles/types.py",
    "r718_cycles/components/compressor.py",
    "r718_cycles/cycles/simple_stage.py",
}
BATCH3_MODULES = {
    "r718_cycles/cycles/two_stage_flash.py",
    "r718_cycles/cycles/two_stage_intercooler.py",
    "r718_cycles/cycles/n_stage_flash.py",
    "r718_cycles/cycles/n_stage_intercooler.py",
    "r718_cycles/cycles/_roots.py",
}
BATCH4_MODULES = {
    "r718_cycles/criteria/__init__.py",
    "r718_cycles/criteria/core.py",
    "r718_cycles/criteria/stage_map.py",
    "r718_cycles/sweeps/__init__.py",
    "r718_cycles/sweeps/variants.py",
    "r718_cycles/sweeps/sweep.py",
    "r718_cycles/sweeps/selection.py",
    "r718_cycles/sweeps/maps.py",
    "r718_cycles/optimization/__init__.py",
    "r718_cycles/optimization/intermediate_pressure.py",
}
CONVERTED_MODULES = BATCH1_MODULES | BATCH2_MODULES | BATCH3_MODULES | BATCH4_MODULES


def test_converted_modules_have_the_full_template() -> None:
    failures: dict[str, list[str]] = {}
    for rel in sorted(CONVERTED_MODULES):
        path = BACKEND_DIR / rel
        defs = _public_defs(path)
        if not defs:
            # Re-export facade / package init: no public definition, but a
            # French module docstring is required instead.
            module_doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
            assert module_doc, f"no public definition and no module docstring in {rel}"
            continue
        for qualname, parent, node in defs:
            # Full template: module-level definitions, classes, and the
            # PropertyBackend protocol methods (the documented contract).
            # Other methods (concrete implementations) need a docstring only.
            template_required = (
                parent is None or parent == "PropertyBackend"
                or isinstance(node, ast.ClassDef)
            )
            if template_required:
                missing = _missing_sections(node)
            else:
                missing = [] if (ast.get_docstring(node) or "") else ["<docstring>"]
            if missing:
                failures[f"{rel}:{qualname}"] = missing
    assert failures == {}


def test_exemptions_file_shrinks_and_has_no_stale_entry() -> None:
    lines = EXEMPTIONS_FILE.read_text(encoding="utf-8").splitlines()
    listed = {line.strip() for line in lines if line.strip() and not line.startswith("#")}
    assert listed.isdisjoint(CONVERTED_MODULES), (
        "converted modules must be removed from the exemptions: "
        f"{sorted(listed & CONVERTED_MODULES)}"
    )
    stale = sorted(rel for rel in listed if not (BACKEND_DIR / rel).is_file())
    assert stale == [], f"exempted modules that no longer exist: {stale}"


def test_equation_labels_cited_exist_in_the_model_doc() -> None:
    doc_text = MODEL_DOC.read_text(encoding="utf-8")
    cited: set[str] = set()
    referenced_docs: set[str] = set()
    for rel in sorted(BATCH1_MODULES):
        text = (BACKEND_DIR / rel).read_text(encoding="utf-8")
        cited.update(re.findall(r"\(E(\d+)\)", text))
        referenced_docs.update(re.findall(r"docs/[A-Za-z0-9_/.-]+\.md", text))
    missing = sorted(n for n in cited if f"(E{n})" not in doc_text)
    assert missing == [], f"equation labels cited in code but absent from the model doc: {missing}"
    assert referenced_docs <= {"docs/ejector_model.md"}, referenced_docs
