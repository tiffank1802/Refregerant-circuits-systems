"""Rule 10 (AGENTS.md): files stay under 300 lines of CODE.

Code lines are counted without blank lines, comments and docstrings, using
the tokenizer (docstring spans come from the AST). Scope: the Python sources
under ``backend/r718_cycles``, ``backend/api`` and ``scripts`` (tests are
excluded). ``CODE_LINE_EXCEPTIONS`` is explicit and expected to stay empty;
a stale exception (file no longer over the limit) also fails, so the list
can only shrink.
"""

from __future__ import annotations

import ast
import io
import tokenize
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
MAX_CODE_LINES = 300

# path (relative to the repository root) -> reason. Must shrink over time:
# each exception must currently be over the limit (checked by the test).
CODE_LINE_EXCEPTIONS: dict[str, str] = {
    # Declarative registry of all 8 topologies (verbose ParameterSpec tuples).
    "backend/r718_cycles/cycles/__init__.py": "registre déclaratif des 8 topologies",
    # Post-hoc constraints, selection, parsimony, sensitivity and break-even.
    "backend/r718_cycles/sweeps/selection.py": "contraintes, sélection, parcimonie, sensibilité, break-even",
}


def count_code_lines(path: Path) -> int:
    """Number of physical lines carrying at least one code token."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    docstring_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(
            node,
            (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
        ):
            doc = ast.get_docstring(node, clean=False)
            if doc is not None and node.body:
                first = node.body[0]
                if (
                    isinstance(first, ast.Expr)
                    and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)
                ):
                    for lineno in range(first.lineno, first.end_lineno + 1):
                        docstring_lines.add(lineno)
    code_lines: set[int] = set()
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    for token in tokens:
        if token.type in (
            tokenize.COMMENT,
            tokenize.NL,
            tokenize.NEWLINE,
            tokenize.INDENT,
            tokenize.DEDENT,
            tokenize.ENCODING,
            tokenize.ENDMARKER,
        ):
            continue
        if token.start[0] in docstring_lines:
            continue
        code_lines.add(token.start[0])
    return len(code_lines)


def _scoped_python_files() -> list[Path]:
    files: list[Path] = []
    for root in (BACKEND_DIR / "r718_cycles", BACKEND_DIR / "api", REPO_ROOT / "scripts"):
        files.extend(p for p in sorted(root.rglob("*.py")) if "__pycache__" not in p.parts)
    return files


def test_files_stay_under_the_code_line_limit() -> None:
    over: dict[str, int] = {}
    for path in _scoped_python_files():
        rel = str(path.relative_to(REPO_ROOT))
        lines = count_code_lines(path)
        if lines >= MAX_CODE_LINES:
            over[rel] = lines
    unexpected = {rel: n for rel, n in over.items() if rel not in CODE_LINE_EXCEPTIONS}
    assert unexpected == {}, f"files at/over {MAX_CODE_LINES} code lines: {unexpected}"
    stale = [rel for rel in CODE_LINE_EXCEPTIONS if rel not in over]
    assert stale == [], f"stale size exceptions (remove them): {stale}"
