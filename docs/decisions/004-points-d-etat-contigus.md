# 004 — Points d'état contigus

## Contexte
AGENTS.md, règle 11 : « State points of every cycle are numbered
contiguously from 1 to N, with the loop order documented in the module
docstring. State point ids are part of the JSON contract. »

## Décision
Les points d'état d'un cycle sont numérotés 1..N sans trou, dans l'ordre de
boucle documenté dans la docstring du module, avec un rôle stable.

## Conséquences
- Les identifiants et rôles sont exposés dans le contrat JSON.
- Les graphes référencent les rôles, jamais les numéros.
- Les rôles internes (sortie de tuyère, mélange) n'ont pas d'arête.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
