# 013 — Cartes de sélection précalculées

## Contexte
docs/ROADMAP.md, A1 : « GET /maps and GET /maps/{name} (serve the
precomputed JSON, with provenance). No live sweeps (too slow): maps come
from scripts/build_maps.py (offline). »

## Décision
L'API sert des cartes JSON précalculées hors ligne (provenance incluse) et
ne lance jamais de balayage à la demande.

## Conséquences
- `scripts/build_maps.py` produit les fichiers.
- Les cartes portent commit, version de modèle et paramètres illustratifs.
- Un balayage complet prend des dizaines de secondes à minutes : trop long
  pour une requête HTTP locale.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
