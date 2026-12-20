# 007 — Conversions d'unités côté frontend

## Contexte
AGENTS.md, règle 15 : « All unit conversions live in frontend/src/units.ts;
components never convert inline. »

## Décision
Le frontend convertit uniquement dans `frontend/src/units.ts` ; les
composants affichent des valeurs déjà converties ou brutes selon ce module.

## Conséquences
- Le backend n'émet que du SI.
- Un test Vitest couvre les conversions.
- Aucune conversion inline dans les composants.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
