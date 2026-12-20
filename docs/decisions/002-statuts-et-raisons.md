# 002 — Statuts et raisons

## Contexte
AGENTS.md, règle 5 : « Never hide a failed computation behind a default
number. Return a status (ok, not_converged, infeasible, out_of_domain) plus
a reason. » Règle 14 : l'interface n'affiche jamais un nombre quand le
statut n'est pas ok.

## Décision
Tout Result porte `status` et `reason` ; un statut non-ok laisse tous les
champs numériques à None et les points d'état vides.

## Conséquences
- `failure_result` centralise la construction des Results d'échec.
- Côté API, un statut non-ok reste une réponse HTTP 200.
- Les balayages conservent les points en échec avec leur statut.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
