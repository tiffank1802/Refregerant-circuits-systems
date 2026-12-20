"""Helpers partagés des générateurs de documentation (AST, gabarit, marqueurs).

Les générateurs ``scripts/gen_*.py`` importent ce module : il centralise le
parsing des docstrings du gabarit du projet (Rôle / Entrées / Sorties /
Équations / Hypothèses / Limites / Statuts / Références), la construction des
tableaux et des blocs de code, les marqueurs ``<!-- GENERATED:begin -->`` /
``<!-- GENERATED:end -->`` qui préservent la prose écrite à la main, et la
détection des syntaxes Markdown propres à Material (interdites : les pages
doivent rester portables vers Zensical).
"""

from __future__ import annotations

import ast
import re
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = REPO_ROOT / "docs"
BACKEND_DIR = REPO_ROOT / "backend"

SECTIONS = (
    "Rôle", "Entrées", "Sorties", "Équations", "Hypothèses", "Limites", "Statuts", "Références",
)
_HEADING = re.compile(r"^(" + "|".join(SECTIONS) + r")\b[^:]*:\s*$")
BEGIN = "<!-- GENERATED:begin -->"
END = "<!-- GENERATED:end -->"


# --------------------------------------------------------------- docstrings
def parse_docstring(doc: str) -> tuple[str, dict[str, str]]:
    """(summary, {section: text}) of a project-template docstring."""
    summary: list[str] = []
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in doc.splitlines():
        match = _HEADING.match(line.strip())
        if match:
            current = match.group(1)
            sections.setdefault(current, [])
            continue
        (summary if current is None else sections[current]).append(line)
    cleaned = {key: _clean(value) for key, value in sections.items()}
    return _clean(summary), {key: value for key, value in cleaned.items() if value}


def _clean(lines: list[str]) -> str:
    return textwrap.dedent("\n".join(lines).strip("\n")).strip()


def public_definitions(path: Path) -> list[tuple[str, str | None, ast.AST]]:
    """Public top-level/class-level definitions: (qualname, parent class, node)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[tuple[str, str | None, ast.AST]] = []

    def visit(node: ast.AST, prefix: str, parent: str | None, inside_function: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                qualname = f"{prefix}{child.name}"
                if not inside_function and not child.name.startswith("_"):
                    found.append((qualname, parent, child))
                is_function = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                visit(child, f"{qualname}.", child.name if isinstance(child, ast.ClassDef) else parent,
                      inside_function=is_function)
            elif not isinstance(child, ast.Lambda):
                visit(child, prefix, parent, inside_function)

    visit(tree, "", None, False)
    return found


def signature(node: ast.AST) -> str:
    """One-line signature (or class header) of a function/class node."""
    if isinstance(node, ast.ClassDef):
        bases = ", ".join(ast.unparse(base) for base in node.bases)
        return f"class {node.name}({bases})" if bases else f"class {node.name}"
    args = node.args
    positional = [*args.posonlyargs, *args.args]
    defaults: list[ast.expr | None] = [None] * (len(positional) - len(args.defaults))
    defaults.extend(args.defaults)
    parts: list[str] = []
    for index, (arg, default) in enumerate(zip(positional, defaults)):
        text = arg.arg
        if arg.annotation:
            text += f": {ast.unparse(arg.annotation)}"
        if default is not None:
            text += f" = {ast.unparse(default)}"
        parts.append(text)
        if args.posonlyargs and index + 1 == len(args.posonlyargs):
            parts.append("/")
    if args.vararg:
        text = f"*{args.vararg.arg}"
        if args.vararg.annotation:
            text += f": {ast.unparse(args.vararg.annotation)}"
        parts.append(text)
    elif args.kwonlyargs:
        parts.append("*")
    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        text = arg.arg
        if arg.annotation:
            text += f": {ast.unparse(arg.annotation)}"
        if default is not None:
            text += f" = {ast.unparse(default)}"
        parts.append(text)
    if args.kwarg:
        text = f"**{args.kwarg.arg}"
        if args.kwarg.annotation:
            text += f": {ast.unparse(args.kwarg.annotation)}"
        parts.append(text)
    returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    keyword = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    return f"{keyword} {node.name}({', '.join(parts)}){returns}"


# ------------------------------------------------------------------ markdown
def fenced(text: str, lang: str = "text") -> str:
    return f"```{lang}\n{text.rstrip()}\n```"


_ENTRY = re.compile(r"^`?([A-Za-z_][\w.]*)`?\s*\(([^()]*)\)\s*:\s*(.+)$")


def entries_table(section: str) -> list[tuple[str, str, str]] | None:
    """Rows (name, unit, description) if every line is a single ``name (unit): desc``.

    Continuation lines belong to the previous description; a line carrying a
    second ``; name (...) :`` entry makes the section non-tabular (verbatim).
    """
    rows: list[tuple[str, str, str]] = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        match = _ENTRY.match(stripped)
        if match:
            rows.append((match.group(1), match.group(2).strip(), match.group(3).strip()))
        elif rows:
            name, unit, desc = rows[-1]
            rows[-1] = (name, unit, f"{desc} {stripped}")
        else:
            return None
    if not rows:
        return None
    if any(re.search(r";\s*`?[A-Za-z_][\w.]*`?\s*\([^()]*\)\s*:", row[2]) for row in rows):
        return None
    return rows


def render_section(name: str, text: str) -> str:
    """Markdown of one template section (tables for Entrées/Sorties, fence for Équations)."""
    label = f"**{name} (unités)**" if name in ("Entrées", "Sorties") else f"**{name}**"
    if name in ("Entrées", "Sorties"):
        rows = entries_table(text)
        if rows:
            table = ["| Nom | Unité | Description |", "|---|---|---|"]
            table += [f"| {n} | {u} | {d} |" for n, u, d in rows]
            return label + "\n\n" + "\n".join(table)
    if name in ("Entrées", "Sorties", "Équations"):
        return label + "\n\n" + fenced(text)
    return label + "\n\n" + text


# ------------------------------------------------------------- files/markers
def apply_markers(existing: str | None, content: str) -> str:
    """Replace the marked block of ``existing`` (prose preserved), or wrap ``content``."""
    block = f"{BEGIN}\n{content.rstrip()}\n{END}"
    if existing and BEGIN in existing and END in existing:
        head, rest = existing.split(BEGIN, 1)
        _old, tail = rest.split(END, 1)
        return head + block + tail
    return block + "\n"


def generated_block(text: str) -> str:
    """Content between the GENERATED markers (whole text when there are none)."""
    if BEGIN in text and END in text:
        return text.split(BEGIN, 1)[1].split(END, 1)[0].strip()
    return text


def write_pages(pages: dict[Path, str], check: bool = False) -> int:
    """Write pages (or with ``check``: verify committed == fresh). Returns exit code."""
    stale: list[str] = []
    for path, content in sorted(pages.items()):
        if check:
            committed = path.read_text(encoding="utf-8") if path.exists() else None
            if committed is None or generated_block(committed) != generated_block(content):
                stale.append(str(path.relative_to(REPO_ROOT)))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    if check:
        if stale:
            print("generated documentation is stale (rerun the generators):")
            for item in stale:
                print(f"  {item}")
            return 1
        print(f"fresh: {len(pages)} generated page(s) match a fresh generation")
    else:
        print(f"wrote {len(pages)} page(s)")
    return 0


def markdown_body(text: str) -> str:
    """Text without fenced code blocks (their content is not Markdown syntax)."""
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


_MATERIAL = (
    (re.compile(r"^\s*!!!", re.MULTILINE), "admonition !!!"),
    (re.compile(r"^\s*\?\?\?", re.MULTILINE), "collapsible ???"),
    (re.compile(r'^\s*===\s+"', re.MULTILINE), "content tabs"),
    (re.compile(r"\{[ :#.][^}\n]*\}"), "attribute list"),
    (re.compile(r":material-[\w-]+"), "icon shortcode"),
)


def material_only_offenses(text: str) -> list[str]:
    """Material-specific Markdown constructs found outside code fences."""
    body = markdown_body(text)
    return [label for pattern, label in _MATERIAL if pattern.search(body)]
