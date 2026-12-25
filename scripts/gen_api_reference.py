"""Génère docs/reference/api.md depuis le snapshot OpenAPI commité.

Source : ``backend/tests/golden_http/openapi.json`` (instantané vérifié du
schéma servi par l'API v1). Introduction et structure en français ; les
descriptions de champs restent le texte OpenAPI en anglais, qui est le
contrat public, et les unités viennent de la clé ``unit`` des schémas.

Usage ::

    uv run --project backend python scripts/gen_api_reference.py           # écrit
    uv run --project backend python scripts/gen_api_reference.py --check   # fraîcheur
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _docgen import (  # noqa: E402
    DOCS_DIR, REPO_ROOT, apply_markers, write_pages,
)

SNAPSHOT = REPO_ROOT / "backend" / "tests" / "golden_http" / "openapi.json"
PAGE = DOCS_DIR / "reference" / "api.md"


def schema_name(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def type_of(schema: dict) -> str:
    if "$ref" in schema:
        return f"[{schema_name(schema['$ref'])}](#{schema_name(schema['$ref']).lower()})"
    if "anyOf" in schema:
        return " | ".join(type_of(item) for item in schema["anyOf"])
    if schema.get("type") == "array":
        return f"array[{type_of(schema.get('items', {}))}]"
    return schema.get("type", "-")


def schema_table(properties: dict, required: list[str]) -> list[str]:
    lines = ["| Champ | Type | Unité | Requis |", "|---|---|---|---|"]
    for name, prop in properties.items():
        unit = prop.get("unit", "-")
        lines.append(f"| {name} | {type_of(prop)} | {unit} | {'oui' if name in required else 'non'} |")
    return lines


def render_operation(method: str, path: str, op: dict) -> list[str]:
    lines = [f"### {method.upper()} {path}", ""]
    if op.get("summary"):
        lines += [op["summary"], ""]
    if op.get("description"):
        lines += [op["description"], ""]
    for param in op.get("parameters", []):
        schema = param.get("schema", {})
        lines.append(
            f"- Paramètre `{param['name']}` ({param['in']}, "
            f"{'requis' if param.get('required') else 'optionnel'}) : {type_of(schema)}"
        )
    if op.get("parameters"):
        lines.append("")
    body = op.get("requestBody")
    if body:
        schema = body["content"]["application/json"]["schema"]
        if "$ref" in schema:
            target = f"[{schema_name(schema['$ref'])}](#{schema_name(schema['$ref']).lower()})"
        else:
            target = type_of(schema) if schema.get("type") else "JSON libre"
        lines += [f"Corps de requête : {target}"
                  f"{' (requis)' if body.get('required') else ''}", ""]
    responses = op.get("responses", {})
    if responses:
        lines += ["| Code | Description | Schéma de réponse |", "|---|---|---|"]
        for code, response in responses.items():
            content = response.get("content", {}).get("application/json", {})
            schema = content.get("schema", {})
            name = schema_name(schema["$ref"]) if "$ref" in schema else type_of(schema)
            lines.append(f"| {code} | {response.get('description', '')} | {name} |")
        lines.append("")
    return lines


def render_schema(name: str, schema: dict) -> list[str]:
    lines = [f"### {name}", ""]
    if schema.get("description"):
        lines += [schema["description"], ""]
    properties = schema.get("properties", {})
    if properties:
        lines += schema_table(properties, schema.get("required", []))
        lines.append("")
    return lines


def render_pages() -> dict[Path, str]:
    spec = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    info = spec["info"]
    body: list[str] = [
        "## Points d'entrée",
        "",
        "| Méthode | Chemin | Résumé |",
        "|---|---|---|",
    ]
    for path, operations in spec["paths"].items():
        for method, op in operations.items():
            body.append(f"| {method.upper()} | {path} | {op.get('summary', '')} |")
    body.append("")
    for path, operations in spec["paths"].items():
        for method, op in operations.items():
            body += render_operation(method, path, op)
    body += ["## Schémas de données", "", "| Schéma | Description |", "|---|---|"]
    for name, schema in sorted(spec["components"]["schemas"].items()):
        body.append(f"| [{name}](#{name.lower()}) | {schema.get('description', '')} |")
    body.append("")
    for name, schema in sorted(spec["components"]["schemas"].items()):
        body += render_schema(name, schema)
    intro = (
        "# Référence de l'API HTTP\n\n"
        f"API « {info['title']} », version {info['version']} (contrat v1.0). "
        "Page générée par `scripts/gen_api_reference.py` depuis le snapshot "
        "OpenAPI commité `backend/tests/golden_http/openapi.json`.\n\n"
        "Les titres et descriptions de champs restent en anglais : c'est le texte "
        "OpenAPI servi par l'API, donc le contrat public. Les unités sont celles "
        "de la clé `unit` des schémas (SI, voir `contract.md`).\n\n"
        f"{info.get('description', '')}\n\n"
    )
    return {PAGE: intro + apply_markers(None, "\n".join(body).rstrip())}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    return write_pages(render_pages(), check="--check" in argv)


if __name__ == "__main__":
    raise SystemExit(main())
