# 011 — Modèle d'éjecteur 1D HEM

## Contexte
docs/ROADMAP.md, D2(f) : un modèle de détente hors équilibre seulement
avec un modèle sourcé, « otherwise keep HEM and the warning » ; F2 :
reproduire au moins un résultat publié par famille de cycle, références
fournies par le propriétaire du projet.

## Décision
L'éjecteur est modélisé en 1D à mélange à pression constante avec équilibre
homogène (HEM), sans choc, et un avertissement signale l'hypothèse.

## Conséquences
- `docs/ejector_model.md` spécifie les équations (E1)–(E19).
- Le modèle n'est pas validé sur un cas publié : voir `validation.md`.
- Le titre de sortie de tuyère est calculé, jamais supposé.

## Alternatives
À compléter par l'auteur (raison non écrite dans AGENTS.md ni docs/ROADMAP.md).
