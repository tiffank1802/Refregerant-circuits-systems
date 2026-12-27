#!/usr/bin/env bash
# Construit tesrust.wasm (wasm32-unknown-unknown, backend pur-Rust IF97,
# sans CoolProp) depuis tiffank1802/tesrust épinglé à TESRUST_REV, et
# l'installe dans frontend/public/tesrust.wasm (servi par Vite sous
# /tesrust.wasm). Prérequis : git + cargo (rustup) avec la cible
# wasm32-unknown-unknown installée (`rustup target add wasm32-unknown-unknown`).
# Le binaire n'est pas commité (.gitignore) : ce script est la source.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TESRUST_REV="${TESRUST_REV:-011e105cc3f4b9ea5c2e671a2e2f02d3df080975}"
BUILD_DIR="${TESRUST_BUILD_DIR:-$REPO_ROOT/.tesrust-build/tesrust}"

if [ ! -d "$BUILD_DIR/.git" ]; then
  mkdir -p "$(dirname "$BUILD_DIR")"
  git clone https://github.com/tiffank1802/tesrust.git "$BUILD_DIR"
fi
git -C "$BUILD_DIR" fetch --quiet origin
git -C "$BUILD_DIR" checkout --quiet "$TESRUST_REV"

cargo build --release --target wasm32-unknown-unknown \
  --manifest-path "$BUILD_DIR/Cargo.toml"

mkdir -p "$REPO_ROOT/frontend/public"
cp "$BUILD_DIR/target/wasm32-unknown-unknown/release/tesrust.wasm" \
  "$REPO_ROOT/frontend/public/tesrust.wasm"
echo "OK: frontend/public/tesrust.wasm (tesrust@$TESRUST_REV)"
