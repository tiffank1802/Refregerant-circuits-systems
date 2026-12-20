"""Unit tests for scripts/audit_doc_numbers.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "audit_doc_numbers.py"
_SPEC = importlib.util.spec_from_file_location("audit_doc_numbers", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
audit_mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(audit_mod)


def test_prose_lines_skip_fences_tables_and_generated_blocks() -> None:
    text = "\n".join([
        "pression 872.6 Pa",                 # 1: prose
        "```text",                          # fence
        "valeur 9595.0 cachée",              # in fence
        "```",
        "| 1 | 278.15 | tableau |",          # table
        "<!-- GENERATED:begin -->",          # generated
        "COP = 3.88",
        "<!-- GENERATED:end -->",
        "h1 = 2510061 (état 1)",             # 9: prose
    ])
    lines = audit_mod.prose_lines(text)
    assert [n for n, _ in lines] == [1, 9]
    assert lines[1][1].startswith("h1 = ")


def test_audit_reports_literals_per_line(tmp_path: Path) -> None:
    page = tmp_path / "page.md"
    page.write_text("T_evap = 278.15 K et R718 reste hors audit.\n", encoding="utf-8")
    assert audit_mod.audit(page) == [(1, ["278.15"])]


def test_identifier_embedded_digits_are_not_literals() -> None:
    assert audit_mod.NUMBER.findall("R718, E13, v1.0, h1") == []
    assert audit_mod.NUMBER.findall("N = 3 et 45 °C") == ["3", "45"]
