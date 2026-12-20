# 009 — Interface PropertyBackend unique

## Contexte
AGENTS.md, règle de portabilité : « All fluid properties go through the
PropertyBackend interface in props.py (methods: h, s, p, T, rho, quality
from valid pairs). No other module may import CoolProp directly. »

## Décision
Toute propriété de fluide passe par `PropertyBackend` ; seul `props.py`
connaît CoolProp, qui est le premier backend fourni.

## Conséquences
- Un backend IF97 ou tabulé pourra s'ajouter sans toucher les cycles.
- Les cycles et composants restent purs (pas d'import CoolProp).
- `sound_speed` complète l'interface pour le nombre de Mach en entrée
  monophasique.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
