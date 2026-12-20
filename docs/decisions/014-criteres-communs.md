# 014 — Critères communs de comparaison

## Contexte
AGENTS.md, règle 12 : « cross-cycle comparison goes through criteria/ ».
Faits propres à l'eau : « COP of electric cycles (compression) and thermal
cycles (steam ejector, absorption) are NOT comparable directly. Always
provide a common criterion (exergy efficiency or primary energy). »

## Décision
La comparaison inter-cycles passe par `criteria/` : exergie, énergie
primaire, rapport de Carnot, dimensionnement compresseur/éjecteur.

## Conséquences
- Chaque critère inapplicable vaut None avec une raison.
- Les paramètres (T0, facteurs d'énergie primaire, psi, vitesse, coefficient
  de travail) sont explicites et requis.
- Aucun classement direct entre bases de COP.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
