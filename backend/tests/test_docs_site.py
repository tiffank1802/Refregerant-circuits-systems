"""Documentation site checks (batch 6): internal links, nav targets, equation labels.

- Every relative markdown link in docs/ resolves to an existing file.
- Every ``.md`` entry in mkdocs.yml nav exists under docs/ (a nav entry is
  only added together with its page).
- Every equation label ``(E<n>)`` cited in the Python sources exists in
  docs/ejector_model.md.
- Every topology of the registry has a cycle page (pages created in 6b;
  skipped with an explicit reason until then).
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
DOCS_DIR = REPO_ROOT / "docs"
sys.path.insert(0, str(BACKEND_DIR))

# Untracked raw material (user inventory), never committed: excluded here.
_EXCLUDED = {"PROJECT_OVERVIEW_FR.md"}


def _markdown_files() -> list[Path]:
    return sorted(
        p for p in DOCS_DIR.rglob("*.md") if p.name not in _EXCLUDED
    )


def test_internal_links_resolve() -> None:
    failures: list[str] = []
    for md in _markdown_files():
        for target in re.findall(r"\]\(([^)\s]+)\)", md.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            rel = target.split("#", 1)[0]
            if rel and not (md.parent / rel).exists():
                failures.append(f"{md.relative_to(REPO_ROOT)} -> {target}")
    assert failures == [], f"unresolved internal links: {failures}"


def test_nav_entries_exist() -> None:
    text = (REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    nav = text[re.search(r"^nav:", text, re.MULTILINE).end():]  # comments above nav may cite .md files
    entries = sorted(set(re.findall(r"([\w./-]+\.md)\b", nav)))
    assert entries, "mkdocs.yml nav has no .md entry"
    missing = [e for e in entries if not (DOCS_DIR / e).exists()]
    assert missing == [], f"nav entries without a page: {missing}"


def test_equation_labels_cited_in_code_exist_in_the_model_doc() -> None:
    model_doc = (DOCS_DIR / "ejector_model.md").read_text(encoding="utf-8")
    cited: set[str] = set()
    for root in (BACKEND_DIR / "r718_cycles", BACKEND_DIR / "api", REPO_ROOT / "scripts"):
        for path in root.rglob("*.py"):
            cited.update(re.findall(r"\(E(\d+)\)", path.read_text(encoding="utf-8")))
    missing = sorted(n for n in cited if f"(E{n})" not in model_doc)
    assert missing == [], f"equation labels cited in code but absent from ejector_model.md: {missing}"


@pytest.mark.skipif(
    not (DOCS_DIR / "modeles" / "cycles").exists(),
    reason="cycle pages are created in 6b",
)
def test_every_topology_has_a_cycle_page() -> None:
    from r718_cycles.cycles import TOPOLOGIES

    missing = [
        tid for tid in TOPOLOGIES
        if not (DOCS_DIR / "modeles" / "cycles" / f"{tid}.md").exists()
    ]
    assert missing == [], f"topologies without a cycle page: {missing}"


_STEP_REFERENCE = re.compile(
    r"\b(?:step|steps|batch|batches|lot|lots)\b|\bétapes?\s+\d", re.IGNORECASE
)

# The roadmap is the one page whose subject IS the project steps (phases and
# their status), so it is excluded from the vocabulary check, like the
# generated Python reference pages that quote no step references.
# RECOMMANDATION_TESPY.md is a step-by-step migration directive and
# PROJETS_OPEN_SOURCE.md cross-references its steps, so both are excluded
# for the same reason (their subject is the project steps themselves).
_STEP_EXCLUDED = {
    "ROADMAP.md",
    "PROJECT_OVERVIEW_FR.md",
    "RECOMMANDATION_TESPY.md",
    "PROJETS_OPEN_SOURCE.md",
}


def test_no_project_step_references_in_docs() -> None:
    offenders: dict[str, list[int]] = {}
    for md in _markdown_files():
        if md.name in _STEP_EXCLUDED:
            continue
        hits = [
            number
            for number, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1)
            if _STEP_REFERENCE.search(line)
        ]
        if hits:
            offenders[str(md.relative_to(REPO_ROOT))] = hits
    assert offenders == {}, f"project-step vocabulary in docs: {offenders}"


def test_validation_page_citations_exist() -> None:
    page = DOCS_DIR / "validation.md"
    assert page.exists(), "validation.md is missing"
    citations = re.findall(
        r"(tests/[\w/]+\.py)(?:::(\w+))?", page.read_text(encoding="utf-8")
    )
    assert citations, "validation.md cites no test"
    missing: list[str] = []
    for rel, function in sorted(set(citations)):
        path = BACKEND_DIR / rel
        if not path.exists():
            missing.append(rel)
            continue
        if function:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            names = {
                node.name
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            if function not in names:
                missing.append(f"{rel}::{function}")
    assert missing == [], f"cited tests that do not exist: {missing}"


def test_validation_statuses_are_restricted() -> None:
    allowed = {
        "vérifié par invariant",
        "vérifié par calcul à la main (tables de vapeur)",
        "non validé",
    }
    rows = [
        line for line in (DOCS_DIR / "validation.md").read_text(encoding="utf-8").splitlines()
        if line.startswith("|") and line.count("|") >= 7 and "---" not in line
    ][1:]  # drop the header row
    statuses = {row.split("|")[5].strip() for row in rows}
    assert statuses, "no status row parsed in validation.md"
    assert statuses <= allowed, f"unexpected statuses: {statuses - allowed}"
    assert "validé" not in (statuses - allowed | {s for s in statuses if s == "validé"})
