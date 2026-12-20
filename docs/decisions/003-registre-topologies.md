# 003 — Registre des topologies

## Contexte
AGENTS.md, règle 7 : « Every cycle is a function with the same signature
and the same Result structure, registered in a TOPOLOGIES registry. Adding a
cycle must not require editing the API or the frontend logic. »

## Décision
Chaque topologie est déclarée une fois dans `TOPOLOGIES`
(`backend/r718_cycles/cycles/__init__.py`) par un `CycleSpec` : identifiant,
libellé, description, fonction `run(conditions, params) -> Result`,
paramètres.

## Conséquences
- L'API, le graphe et les critères lisent le registre sans modification.
- Des tests d'exhaustivité vérifient que chaque topologie a ses entrées
  (famille cop_basis, carte des étages, constructeur de graphe, page).

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
