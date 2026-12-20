# 008 — Français pour la documentation du code

## Contexte
AGENTS.md, règle 16 : « Code comments, docstrings and documentation under
docs/ are written in French; identifiers and contract keys stay in English.
Comments explain WHY and refer to equation labels of the model documents
(for example (E6)), not just WHAT the line does. »

## Décision
Docstrings, commentaires et docs/ sont en français ; les identifiants, clés
de contrat, statuts et rôles restent en anglais.

## Conséquences
- Les pages générées citent les docstrings françaises telles quelles.
- Les textes OpenAPI restent anglais (contrat public).
- Les messages de commit et de PR restent anglais.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
