"""Unit tests for scripts/check_code_unchanged.py (documentation-only guard)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_code_unchanged.py"
_SPEC = importlib.util.spec_from_file_location("check_code_unchanged", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
checker = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(checker)


def test_comment_only_change_is_equal() -> None:
    before = "x = 1\n"
    after = "# a comment\nx = 1  # trailing comment\n"
    assert checker.normalized_dump(before) == checker.normalized_dump(after)


def test_docstring_only_change_is_equal() -> None:
    before = '"""Module doc."""\n\n\ndef f() -> int:\n    """Old docstring."""\n    return 1\n'
    after = '"""New module docstring, in French."""\n\n\ndef f() -> int:\n    """Nouvelle doc."""\n    return 1\n'
    assert checker.normalized_dump(before) == checker.normalized_dump(after)


def test_docstring_only_body_becomes_pass() -> None:
    before = 'def f() -> None:\n    """Only documentation."""\n'
    after = "def f() -> None:\n    pass\n"
    assert checker.normalized_dump(before) == checker.normalized_dump(after)


def test_code_change_is_detected() -> None:
    assert checker.normalized_dump("x = 1\n") != checker.normalized_dump("x = 2\n")


def test_dataclass_field_reorder_is_detected() -> None:
    before = "from dataclasses import dataclass\n\n\n@dataclass\nclass C:\n    a: int = 0\n    b: int = 0\n"
    after = "from dataclasses import dataclass\n\n\n@dataclass\nclass C:\n    b: int = 0\n    a: int = 0\n"
    assert checker.normalized_dump(before) != checker.normalized_dump(after)


def test_moved_function_matches_by_qualified_name() -> None:
    source_a = "def helper(x: int) -> int:\n    return x + 1\n"
    source_b = '"""Other module."""\n\n\ndef helper(x: int) -> int:\n    """Doc."""\n    return x + 1\n'
    map_a = checker.build_qualified_map({"mod_a.py": source_a})
    map_b = checker.build_qualified_map({"mod_b.py": source_b})
    assert map_a == map_b


def test_changed_function_detected_in_qualified_map() -> None:
    before = checker.build_qualified_map({"m.py": "def f() -> int:\n    return 1\n"})
    after = checker.build_qualified_map({"m.py": "def f() -> int:\n    return 2\n"})
    assert before != after
    assert before["f"] != after["f"]


@pytest.mark.parametrize(
    ("before", "after", "equal"),
    [
        ("x = 1\n", "x = 1\n", True),
        ("x = 1\n", "# comment\nx = 1\n", True),
        ('def f():\n    """d"""\n    return 1\n', "def f():\n    return 1  # c\n", True),
        ("x = 1\n", "x = 1 + 0\n", False),
    ],
)
def test_normalized_dump_cases(before: str, after: str, equal: bool) -> None:
    assert (checker.normalized_dump(before) == checker.normalized_dump(after)) is equal


def test_is_test_path() -> None:
    assert checker.is_test_path("backend/tests/test_x.py") is True
    assert checker.is_test_path("tests/test_x.py") is True
    assert checker.is_test_path("backend/api/app.py") is False
    assert checker.is_test_path("backend/r718_cycles/tests_utils.py") is False


def test_split_test_files_preserves_order() -> None:
    files = ["backend/tests/a.py", "backend/mod.py", "scripts/tool.py", "backend/tests/b.py"]
    code_files, test_files = checker.split_test_files(files)
    assert code_files == ["backend/mod.py", "scripts/tool.py"]
    assert test_files == ["backend/tests/a.py", "backend/tests/b.py"]


def test_exclude_tests_option_separates_test_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Fake repo: one doc-only module and one test file with a code change.
    (tmp_path / "backend" / "tests").mkdir(parents=True)
    (tmp_path / "backend" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "backend" / "tests" / "test_x.py").write_text("y = 2\n", encoding="utf-8")
    monkeypatch.setattr(checker, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(
        checker, "changed_py_files",
        lambda repo=tmp_path: ["backend/mod.py", "backend/tests/test_x.py"],
    )
    monkeypatch.setattr(
        checker, "check_file", lambda repo, rel, **_kw: rel == "backend/mod.py"
    )

    # Without the option, the test-file code change fails the verdict.
    assert checker.main([]) == 1

    # With the option, the test file is reported separately and passes.
    assert checker.main(["--exclude-tests"]) == 0
    out = capsys.readouterr().out
    assert "tests/ changes (excluded from the doc-only verdict" in out
    assert "backend/tests/test_x.py" in out


def test_exclude_tests_option_reaches_cross_module_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[bool] = []

    def fake_sources(repo: Path, at_head: bool, exclude_tests: bool = False) -> dict[str, str]:
        seen.append(exclude_tests)
        return {}

    monkeypatch.setattr(checker, "_tree_sources", fake_sources)
    assert checker.check_cross_module(Path("."), exclude_tests=True) == []
    assert seen == [True, True]


def _git(repo: Path, *args: str) -> None:
    import subprocess

    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def test_check_file_against_an_explicit_base_ref(tmp_path: Path) -> None:
    import subprocess

    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    _git(tmp_path, "init", "-q", "repo")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "commit.gpgsign", "false")
    mod = repo / "pkg" / "mod.py"
    mod.write_text('"""Doc."""\n\nx = 1\n', encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    base = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()

    # Docstring-only change: equal against the base ref, and against HEAD.
    mod.write_text('"""Nouvelle doc."""\n\nx = 1  # commentaire\n', encoding="utf-8")
    assert checker.check_file(repo, "pkg/mod.py", base=base) is True

    # Code change: detected against the base ref.
    mod.write_text('"""Nouvelle doc."""\n\nx = 2\n', encoding="utf-8")
    assert checker.check_file(repo, "pkg/mod.py", base=base) is False
    assert checker.ref_source(repo, "pkg/mod.py", base) == '"""Doc."""\n\nx = 1\n'
