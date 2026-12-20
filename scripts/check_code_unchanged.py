#!/usr/bin/env python3
"""Check that changed Python files differ from git HEAD only by comments/docstrings.

For every changed ``.py`` file, the AST of the working tree is compared with
the AST of the ``HEAD`` version after stripping docstrings (module, class and
function docstrings are replaced by ``pass``). Comments never appear in an
AST, and ``ast.dump`` without attributes ignores line numbers, so a pure
documentation change compares equal. Any executable difference (including a
reordered dataclass field, which changes the ``__init__`` signature) fails.

Usage (from the repository root)::

    uv run python scripts/check_code_unchanged.py            # changed files
    uv run python scripts/check_code_unchanged.py FILE.py    # specific files
    uv run python scripts/check_code_unchanged.py --cross-module
    uv run python scripts/check_code_unchanged.py --exclude-tests
    uv run python scripts/check_code_unchanged.py --base <ref> FILE.py

``--base`` compares against another git ref instead of HEAD (CI: the
merge-base with the base branch); it is not combinable with ``--cross-module``.

``--exclude-tests`` reports changed files under a ``tests/`` directory in a
separate section and does not count them in the verdict: extending a test is
a deliberate code change, not a documentation-only change.

``--cross-module`` compares, over the whole tree, the stripped AST of every
function/class by qualified name (and every module-level assignment by
target name): a function moved to another module is therefore not a change.
That mode is the verification for a pure code-move refactor commit.
Untracked files have no HEAD version and are skipped in the default mode.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _strip_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    """Remove a leading docstring; insert ``pass`` when nothing remains."""
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        rest = body[1:]
        return rest if rest else [ast.Pass()]
    return body


def strip_docstrings(tree: ast.AST) -> ast.AST:
    """Return ``tree`` with every docstring removed (in place)."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            node.body = _strip_docstring(node.body)  # type: ignore[attr-defined]
    return tree


def normalized_dump(source: str) -> str:
    """AST dump of ``source`` without docstrings, locations or comments."""
    return ast.dump(strip_docstrings(ast.parse(source)), include_attributes=False)


def qualified_map(source: str) -> dict[str, str]:
    """Map qualified names to stripped AST dumps for one module's source.

    Keys are dotted qualified names inside the module (for example
    ``"ClassName.method"``). Module-level assignments are keyed
    ``"@assign:<name>"``. Comparing maps built by this function across
    modules (same keys) verifies a pure move.
    """
    tree = strip_docstrings(ast.parse(source))
    out: dict[str, str] = {}

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                qualname = f"{prefix}{child.name}"
                out[qualname] = ast.dump(child, include_attributes=False)
                visit(child, f"{qualname}.")
            elif prefix == "" and isinstance(child, ast.Assign) and len(child.targets) == 1 \
                    and isinstance(child.targets[0], ast.Name):
                out[f"@assign:{child.targets[0].id}"] = ast.dump(child, include_attributes=False)

    visit(tree, "")
    return out


def build_qualified_map(sources: dict[str, str]) -> dict[str, set[str]]:
    """Merge qualified maps of several modules: qualname -> {AST dumps}."""
    merged: dict[str, set[str]] = {}
    for source in sources.values():
        for qualname, dump in qualified_map(source).items():
            merged.setdefault(qualname, set()).add(dump)
    return merged


def is_test_path(rel_path: str) -> bool:
    """True when a ``tests`` directory is a component of ``rel_path``."""
    return "tests" in Path(rel_path).parts


def split_test_files(files: list[str]) -> tuple[list[str], list[str]]:
    """Split ``files`` into (non-test files, test files), order preserved."""
    code_files = [f for f in files if not is_test_path(f)]
    test_files = [f for f in files if is_test_path(f)]
    return code_files, test_files


def changed_py_files(repo: Path = REPO_ROOT) -> list[str]:
    """Tracked ``.py`` files differing from HEAD (staged or unstaged)."""
    completed = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-only", "HEAD"],
        capture_output=True, text=True, check=True,
    )
    return [line.strip() for line in completed.stdout.splitlines()
            if line.strip().endswith(".py")]


def ref_source(repo: Path, rel_path: str, ref: str = "HEAD") -> str | None:
    """Source of ``rel_path`` at ``ref``, or None if not tracked there."""
    completed = subprocess.run(
        ["git", "-C", str(repo), "show", f"{ref}:{rel_path}"],
        capture_output=True, text=True, check=False,
    )
    return completed.stdout if completed.returncode == 0 else None


def head_source(repo: Path, rel_path: str) -> str | None:
    """Source of ``rel_path`` at HEAD, or None if the file is not tracked there."""
    return ref_source(repo, rel_path, "HEAD")


def check_file(repo: Path, rel_path: str, base: str = "HEAD") -> bool:
    """True when ``rel_path`` differs from ``base`` only by comments/docstrings."""
    head = ref_source(repo, rel_path, base)
    if head is None:
        return True  # untracked/new file: nothing to compare against
    worktree = (repo / rel_path).read_text(encoding="utf-8")
    return normalized_dump(head) == normalized_dump(worktree)


def _tree_sources(repo: Path, at_head: bool, exclude_tests: bool = False) -> dict[str, str]:
    """All Python sources of backend/ and scripts/, from HEAD or the worktree."""
    roots = [repo / "backend", repo / "scripts"]
    sources: dict[str, str] = {}
    for root in roots:
        if at_head:
            completed = subprocess.run(
                ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "HEAD",
                 str(root.relative_to(repo))],
                capture_output=True, text=True, check=True,
            )
            for rel in completed.stdout.splitlines():
                if rel.endswith(".py") and not (exclude_tests and is_test_path(rel)):
                    source = head_source(repo, rel)
                    if source is not None:
                        sources[rel] = source
        else:
            for path in sorted(root.rglob("*.py")):
                if "__pycache__" in path.parts or ".venv" in path.parts:
                    continue
                rel = str(path.relative_to(repo))
                if exclude_tests and is_test_path(rel):
                    continue
                sources[rel] = path.read_text(encoding="utf-8")
    return sources


def check_cross_module(repo: Path = REPO_ROOT, exclude_tests: bool = False) -> list[str]:
    """Differences between HEAD and worktree qualified-name maps (empty = ok)."""
    head_map = build_qualified_map(_tree_sources(repo, at_head=True, exclude_tests=exclude_tests))
    work_map = build_qualified_map(_tree_sources(repo, at_head=False, exclude_tests=exclude_tests))
    differences: list[str] = []
    for qualname in sorted(set(head_map) | set(work_map)):
        if head_map.get(qualname) != work_map.get(qualname):
            differences.append(qualname)
    return differences


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cross_module = "--cross-module" in args
    exclude_tests = "--exclude-tests" in args
    args = [a for a in args if a != "--exclude-tests"]
    base = "HEAD"
    if "--base" in args:
        idx = args.index("--base")
        if idx + 1 >= len(args):
            print("--base requires a git ref argument")
            return 2
        base = args[idx + 1]
        args = args[:idx] + args[idx + 2:]
    cross_module = "--cross-module" in args
    args = [a for a in args if a != "--cross-module"]
    if cross_module and base != "HEAD":
        print("--base is not combinable with --cross-module")
        return 2
    if cross_module:
        differences = check_cross_module(exclude_tests=exclude_tests)
        if differences:
            print("executable differences by qualified name:")
            for qualname in differences:
                print(f"  {qualname}")
            return 1
        print("cross-module check passed: qualified-name ASTs identical to HEAD")
        return 0

    files = args or changed_py_files()
    if exclude_tests:
        files, test_files = split_test_files(files)
    else:
        test_files = []
    if not files and not test_files:
        print("no changed .py files")
        return 0
    failures: list[str] = []
    for rel_path in files:
        path = Path(rel_path)
        absolute = path if path.is_absolute() else REPO_ROOT / rel_path
        if not absolute.exists():
            print(f"skip (missing): {rel_path}")
            continue
        rel = str(absolute.relative_to(REPO_ROOT))
        if check_file(REPO_ROOT, rel, base=base):
            print(f"ok (comments/docstrings only): {rel}")
        else:
            print(f"CHANGED (executable difference): {rel}")
            failures.append(rel)
    if test_files:
        print("tests/ changes (excluded from the doc-only verdict, --exclude-tests):")
        for rel_path in test_files:
            print(f"  {rel_path}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
