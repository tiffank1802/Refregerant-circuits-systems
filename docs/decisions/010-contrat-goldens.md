# 010 — Contrat JSON versionné et goldens

## Contexte
AGENTS.md, règle de portabilité : « The JSON contract (Conditions, Result,
graph()) is versioned and documented in docs/contract.md. » et « Provide a
script scripts/make_golden.py that writes reference JSON outputs for a fixed
set of conditions into backend/tests/golden/. Tests must compare against
these files with explicit tolerances. »

## Décision
Le contrat v1.0 est documenté dans `docs/contract.md` et implémenté par les
schémas pydantic de `backend/api/schemas.py` ; les sorties de référence sont
des fichiers goldens comparés avec des tolérances explicites.

## Conséquences
- Un changement additif garde la version 1.x ; un retrait ou un
  changement d'unité/sens change la version majeure.
- Les goldens inchangés restent octet pour octet identiques.
- L'instantané OpenAPI est commité avec les goldens HTTP.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
