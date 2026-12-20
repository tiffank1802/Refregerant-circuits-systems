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
