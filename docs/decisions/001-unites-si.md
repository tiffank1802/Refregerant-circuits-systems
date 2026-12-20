# 001 — Unités SI en interne

## Contexte
AGENTS.md, règle 4 : « SI units internally (K, Pa, J/kg, kg/s, W). Convert
only for display. » Règle 15 : toutes les conversions d'unités d'affichage
vivent dans `frontend/src/units.ts`.

## Décision
Les grandeurs internes et échangées sont en SI, l'unité est portée par le
suffixe du nom de champ (`T_evap_K`, `Q_evap_W`) ; l'affichage convertit.

## Conséquences
- `docs/contract.md` documente l'unité de chaque champ du JSON.
- Aucun module de physique ne formate une valeur pour l'affichage.
- Les clés ouvertes (flux, diagnostics, critères) sont documentées dans
  `backend/api/units.py`.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
