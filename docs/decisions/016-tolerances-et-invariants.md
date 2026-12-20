# 016 — Tolérances et invariants

## Contexte
AGENTS.md, règle 8 : « Mass and energy balances must close (tolerance
1e-6) in tests. » Règle de portabilité : les tests comparent aux goldens
« with explicit tolerances ».

## Décision
Les bilans de masse et d'énergie se ferment à 1e-6 dans les tests ; les
comparaisons aux goldens utilisent des tolérances explicites par grandeur.

## Conséquences
- Les tests de contrat vérifient les bilans sur chaque cycle.
- Les propriétés de saturation sont comparées avec une tolérance relative
  documentée dans les tests.
- Un écart au golden non expliqué fait échouer la suite.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
