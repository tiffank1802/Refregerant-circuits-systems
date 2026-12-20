"""List every numeric literal of hand-written prose in the documentation.

Scanned: Markdown text outside fenced code blocks, outside tables and outside
the ``<!-- GENERATED:begin -->`` / ``<!-- GENERATED:end -->`` blocks. Inline
code spans are prose and are scanned. Numbers embedded in identifiers
(``R718``, ``E13``, ``h1``) are not standalone literals and are not reported.

Usage (from the repository root)::

    uv run --project backend python scripts/audit_doc_numbers.py            # docs/
    uv run --project backend python scripts/audit_doc_numbers.py FILE.md    # one file

This is an audit (it lists), not a gate: the exit code is always 0.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = REPO_ROOT / "docs"
UNTRACKED_RAW = {"PROJECT_OVERVIEW_FR.md"}
BEGIN = "<!-- GENERATED:begin -->"
END = "<!-- GENERATED:end -->"
NUMBER = re.compile(r"(?<![\w.-])\d+(?:[.,]\d+)?(?:[eE][+-]?\d+)?(?![\w-])")


def prose_lines(text: str) -> list[tuple[int, str]]:
    """(line number, line) of prose: no fences, no tables, no generated blocks."""
    kept: list[tuple[int, str]] = []
    in_fence = False
    in_generated = False
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if stripped == BEGIN:
            in_generated = True
            continue
        if stripped == END:
            in_generated = False
            continue
        if in_generated or stripped.startswith("|"):
            continue
        kept.append((number, line))
    return kept


def audit(path: Path) -> list[tuple[int, list[str]]]:
    """(line number, numeric literals) for every prose line with a literal."""
    found: list[tuple[int, list[str]]] = []
    for number, line in prose_lines(path.read_text(encoding="utf-8")):
        literals = NUMBER.findall(line)
        if literals:
            found.append((number, literals))
    return found


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    files = [Path(a) for a in argv] or sorted(
        p for p in DOCS_DIR.rglob("*.md") if p.name not in UNTRACKED_RAW
    )
    total = 0
    for path in files:
        for number, literals in audit(path):
            total += len(literals)
            print(f"{path.relative_to(REPO_ROOT) if path.is_absolute() else path}:{number}: "
                  + ", ".join(literals))
    print(f"-- {total} numeric literal(s) in {len(files)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
