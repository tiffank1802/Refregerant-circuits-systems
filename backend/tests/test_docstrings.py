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


def _missing_sections(doc: str) -> list[str]:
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
BATCH5_MODULES = {
    "r718_cycles/graphs.py",
    *(f"api/{name}" for name in (
        "__init__.py", "app.py", "criteria_inputs.py", "errors.py", "logging_mw.py",
        "maps_store.py", "presets.py", "routes_maps.py", "routes_meta.py",
        "routes_simulate.py", "routes_water.py", "runtime.py", "schemas.py",
        "schemas_http.py", "serialization.py", "service.py", "settings.py",
        "topology.py", "units.py", "validation.py", "water.py",
    )),
}
BATCH6A1_MODULES = {
    "r718_cycles/__init__.py",
    "r718_cycles/components/__init__.py",
    "r718_cycles/cycles/__init__.py",
    "r718_cycles/cycles/common.py",
}
CONVERTED_MODULES = (
    BATCH1_MODULES | BATCH2_MODULES | BATCH3_MODULES | BATCH4_MODULES
    | BATCH5_MODULES | BATCH6A1_MODULES
)


def _api_comment_text(path: Path, node: ast.AST) -> str:
    """Comment block directly above the node (skipping decorators) + its docstring."""
    lines = path.read_text(encoding="utf-8").splitlines()
    index = node.lineno - 1  # 0-based index of the def/class line
    collected: list[str] = []
    i = index - 1
    while i >= 0:
        stripped = lines[i].strip()
        if stripped.startswith("@"):
            i -= 1
            continue
        if stripped.startswith("#"):
            collected.append(stripped.lstrip("#").strip())
            i -= 1
            continue
        break
    collected.reverse()
    doc = ast.get_docstring(node) or ""
    return "\n".join([*collected, doc])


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
                doc = _api_comment_text(path, node) if rel.startswith("api/") \
                    else (ast.get_docstring(node) or "")
                missing = _missing_sections(doc)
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


def _role_text(doc: str) -> str:
    """Text of the Rôle section (between the Rôle heading and the next)."""
    lines = doc.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip().startswith("Rôle")), None)
    if start is None:
        return ""
    stop = next(
        (i for i in range(start + 1, len(lines))
         if any(lines[i].strip().startswith(s) for s in SECTIONS if s != "Rôle")),
        len(lines),
    )
    heading = lines[start].strip()
    remainder = heading.split(":", 1)[1].strip() if ":" in heading else ""
    parts = [remainder, *(line.strip() for line in lines[start + 1:stop])]
    return " ".join(part for part in parts if part).strip()


def test_role_sections_are_substantive_and_distinct() -> None:
    failures: list[str] = []
    for rel in sorted(CONVERTED_MODULES):
        path = BACKEND_DIR / rel
        for qualname, parent, node in _public_defs(path):
            # Same scope as the template test: module-level definitions,
            # classes, and PropertyBackend protocol methods.
            if parent is not None and parent != "PropertyBackend" \
                    and not isinstance(node, ast.ClassDef):
                continue
            doc = _api_comment_text(path, node) if rel.startswith("api/") \
                else (ast.get_docstring(node) or "")
            summary = (ast.get_docstring(node) or "").splitlines()
            summary = summary[0].strip().rstrip(".") if summary else ""
            role = _role_text(doc).rstrip(".")
            if len(role) < 60 or role == summary:
                failures.append(f"{rel}:{qualname} role_len={len(role)}")
    assert failures == [], f"Rôle sections too short or repeating the summary: {failures}"


_STEP_REFERENCE = re.compile(
    r"\b(?:step|steps|batch|batches|lot|lots)\b|\bétapes?\s+\d", re.IGNORECASE
)


def test_no_project_step_references_in_docstrings_or_comments() -> None:
    import io
    import tokenize

    offenders: list[str] = []
    for rel in sorted(CONVERTED_MODULES):
        path = BACKEND_DIR / rel
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        texts: list[str] = []
        for node in ast.walk(tree):
            if isinstance(
                node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                doc = ast.get_docstring(node)
                if doc:
                    texts.append(doc)
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT:
                texts.append(token.string)
        for text in texts:
            if _STEP_REFERENCE.search(text):
                offenders.append(rel)
                break
    assert offenders == [], f"project-step references in docstrings/comments: {offenders}"
