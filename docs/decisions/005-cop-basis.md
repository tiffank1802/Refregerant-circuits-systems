# 005 — Base du COP

## Contexte
AGENTS.md, règle 12 : « cop_basis is 'electric', 'thermal' or 'hybrid'.
COPs of different bases are never ranked against each other; cross-cycle
comparison goes through criteria/. »

## Décision
Chaque Result déclare `cop_basis` ; aucune comparaison ne classe des COPs
de bases différentes, la comparaison passe par les critères communs.

## Conséquences
- `criteria/core.py` recopie la base et refuse les critères non
  applicables (par exemple le rapport de Carnot hors base électrique).
- `sweeps/selection.py` sélectionne par famille de base COP.
- La page de comparaison du frontend n'affiche aucun rang inter-bases.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
