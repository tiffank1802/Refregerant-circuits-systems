# 015 — Pile technique et portage

## Contexte
AGENTS.md, « Tech stack » : Python 3.11+ avec CoolProp, NumPy, SciPy,
FastAPI, pydantic, pytest ; frontend Vite + React + TypeScript, React Flow,
Zustand. Règles de portabilité : composants et cycles purs, contrat JSON
versionné, « future in-browser / Rust port ».

## Décision
Le cœur physique est du Python pur derrière `PropertyBackend` ; l'API est
FastAPI et l'interface React/TypeScript. Le portage navigateur ou Rust est
prévu mais différé.

## Conséquences
- Aucun module de physique n'importe pydantic, FastAPI ou pandas.
- SciPy reste confiné à `optimization/intermediate_pressure.py`.
- Le frontend ne suppose pas que le calcul tourne sur un serveur.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
