#!/usr/bin/env bash
# Résout les dépendances du site de documentation : docs/requirements.in ->
# docs/requirements.txt, avec hashes et en-tête daté (date + version Python).
# À lancer depuis n'importe où ; nécessite un accès à PyPI.
set -euo pipefail

cd "$(dirname "$0")/.."

OUT="docs/requirements.txt"
HEADER="# Généré par scripts/resolve_docs_deps.sh le $(date -u +%Y-%m-%dT%H:%M:%SZ) avec Python $(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')."

TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
{
    echo "$HEADER"
    echo "# Ne pas éditer à la main : régénérer avec scripts/resolve_docs_deps.sh."
    echo
    uv pip compile docs/requirements.in --generate-hashes --quiet
} > "$TMP"
mv "$TMP" "$OUT"
echo "wrote $OUT"
