# Refrigerant Circuits Systems — cycles frigorifiques au R718 (eau)

Plateforme interactive de comparaison de cycles frigorifiques utilisant l'**eau
(R718)** comme réfrigérant, pour le refroidissement industriel et le
refroidissement de centres de données.

L'eau est un réfrigérant naturel, sans impact climatique direct, mais elle
travaille sous vide profond (environ 1 kPa à 5 °C) avec un volume spécifique
énorme : le débit volumique aspiré par le compresseur devient la grandeur de
dimensionnement dominante. Ce projet sert à comparer, à hypothèses égales,
plusieurs architectures de cycles — compression simple ou bi-étagée, éjecteur
diphasique en pré-compression, éjecteur thermique, absorption, etc. — et à
comprendre pourquoi certaines configurations gagnent et d'autres non.

## Ce que contient le projet

- **Un cœur physique Python** (`backend/r718_cycles/`) : propriétés de l'eau,
  composants, cycles et critères de comparaison.
- **Un backend FastAPI** (`backend/api/`) qui expose les cycles au frontend.
- **Un frontend React + TypeScript** (`frontend/`) : canvas du circuit
  (React Flow), paramètres éditables, résultats et comparaison en direct.

Plage de fonctionnement visée : évaporation 5 à 15 °C, condensation 25 à
45 °C, puissances de l'ordre de 500 kW (démonstrateur) à 1 MW et plus
(industriel).

## Direction technique (décembre 2026)

Le solveur maison du backend va être remplacé par **[TESPy](https://tespy.readthedocs.io/)**,
la bibliothèque Python open source de simulation de systèmes thermiques par
composants. TESPy ne contient pas de modèle d'éjecteur diphasique
eau–vapeur : ce composant sera développé dans ce dépôt et branché au solveur
TESPy comme les autres composants. Le frontend actuel est conservé et enrichi
de visualisations inspirées d'[OpenFLUME](https://openflume.github.io/)
(canvas coloré par pression, profil de pression le long du circuit).

Le détail de cette décision, ses raisons et le plan de migration pas à pas
sont dans [`docs/RECOMMANDATION_TESPY.md`](docs/RECOMMANDATION_TESPY.md).

## Documentation

- [`AGENTS.md`](AGENTS.md) — règles du projet (unités SI, statuts de calcul,
  contrat JSON, conventions).
- [`docs/contract.md`](docs/contract.md) — contrat JSON entre backend et
  frontend.
- [`docs/ejector_model.md`](docs/ejector_model.md) — modèle d'éjecteur.
- [`docs/ROADMAP.md`](docs/ROADMAP.md) — feuille de route.
- [`docs/RECOMMANDATION_TESPY.md`](docs/RECOMMANDATION_TESPY.md) —
  recommandation d'architecture et directive de migration vers TESPy.

## Règles de lecture des résultats

- Les COP de bases différentes (électrique, thermique, hybride) ne sont
  **jamais** classés directement entre eux : la comparaison passe par des
  critères communs (rendement exergétique, énergie primaire).
- Un calcul qui échoue renvoie un statut explicite (`not_converged`,
  `infeasible`, `out_of_domain`) et une raison, jamais un nombre par défaut.
- Aucune valeur de littérature n'est inventée : toute valeur non vérifiée est
  marquée `# TODO: verify source`.
