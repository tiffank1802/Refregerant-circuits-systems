# 012 — Paramètres illustratifs et requis

## Contexte
AGENTS.md, règle 12 : les paramètres qui ne sont pas des valeurs de
littérature (température de référence, facteurs d'énergie primaire, vitesse
en périphérie, coefficient de travail) sont des entrées requises, jamais
des défauts. Règle 3 : ne jamais inventer une valeur de littérature ;
marquer `# TODO: verify source`.

## Décision
Un rendement ou facteur non sourcé est requis, sans défaut, marqué
illustratif dans l'API (`illustrative: true`, `source: null`).

## Conséquences
- Les presets de l'API portent des valeurs illustratives.
- Les cartes de sélection en dépendent : elles ne sont pas validées
  contre des données publiées.
- F1 du ROADMAP remplace ces valeurs quand des références sont fournies.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
