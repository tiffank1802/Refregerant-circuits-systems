# 006 — Dessins de circuits servis par le backend

## Contexte
AGENTS.md, règle 13 : « The frontend never hard-codes circuit drawings:
the canvas renders only the graph served by the backend (nodes, edges,
state roles). »

## Décision
La structure du circuit est décrite en Python (`r718_cycles/graphs.py`) et
servie par l'API ; le canvas React Flow n'a aucune logique de dessin propre.

## Conséquences
- Ajouter un cycle n'oblige pas à modifier le frontend.
- Les tests de contrat vérifient arêtes, rôles et conservation de masse.
- `graphs.py` renvoie à ce fichier comme référence de la règle.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
