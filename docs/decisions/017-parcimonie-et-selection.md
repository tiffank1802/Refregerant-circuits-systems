# 017 — Parcimonie et sélection

## Contexte
docs/ROADMAP.md : étape 4c « speed/parsimony/sensitivity/JSON maps » ; D4
prévoit un rapport de parcimonie. La raison du critère de parcimonie
n'est pas écrite dans AGENTS.md ni dans le ROADMAP.

## Décision
`select_best` peut départager des variantes à valeur quasi égale par
parcimonie (moins d'entrées de chaleur, moins d'éjecteurs, moins d'étages de
compression), dans l'ordre `complexity_order` (réordonnable).

## Conséquences
- La variante retenue est la plus simple parmi celles à tolérance du
  meilleur, pas nécessairement la valeur maximale exacte.
- La marge relative et les égalités restent visibles dans les résultats.
- Les cartes de sélection distinguent gagnant et gagnant parcimonieux.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
