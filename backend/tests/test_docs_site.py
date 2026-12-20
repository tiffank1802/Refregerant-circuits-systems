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
