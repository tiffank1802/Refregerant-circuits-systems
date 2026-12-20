# 018 — Modèles de composants sélectionnables (contrat 1.1)

## Contexte

Les cycles frigorifiques R718 utilisaient jusqu'ici un seul modèle de compresseur (`eta_is` constant) et un seul modèle d'éjecteur (HEM 1D à mélange à pression constante). Pour comparer des modèles de fidélité différente sans dupliquer les topologies de cycles ni modifier l'API ou le frontend à chaque ajout, il faut rendre le modèle de composant sélectionnable par paramètre.

## Décision

1. **Protocoles et registres dédiés** : `CompressorModel` / `COMPRESSOR_MODELS` (`components/compressor_models.py`) et `EjectorModel` / `EJECTOR_MODELS` (`components/ejector_models.py`). Chaque modèle déclare son `id`, son `index`, son libellé français (`label_fr`), ses `ParameterSpec`, ses hypothèses, ses limites de validité et son statut de validation honnête (`non validé` tant qu'aucune comparaison à des données publiées n'existe).
2. **Modèles par défaut conservant le comportement existant** : `constant_isentropic_efficiency` (index `0`) et `hem_constant_pressure` (index `0`) délèguent aux fonctions historiques, garantissant des goldens physiques identiques octet par octet et une équivalence testée à `1e-12`.
3. **Contrat JSON `1.1`** : `ParameterSpec` ajoute trois champs optionnels (`depends_on`, `active_values`, `choices`). Les sélecteurs `compressor_model` et `ejector_model` sont des paramètres `int` dont les libellés figurent dans `choices`.
4. **Paramètres inactifs** : un paramètre connu mais inactif pour le sélecteur actif est accepté par l'API, ignoré par la physique et signalé explicitement dans `Result.warnings` (jamais silencieusement). Côté frontend, une fonction pure (`parameterFilter.ts`) filtre l'affichage et nettoie les configurations chargées.

## Conséquences

- Ajouter un second modèle de compresseur ou d'éjecteur ne nécessite ni modification de l'API ni modification de la logique du frontend.
- Les goldens HTTP/API passent en `contract_version: "1.1"` ; les goldens physiques (`backend/tests/golden/`) restent inchangés octet par octet.

## Alternatives écartées

- Créer une topologie distincte par combinaison `(cycle, modèle)` : explosion combinatoire contraire à la règle #7.
- Rejeter en HTTP 422 les paramètres inactifs : fragile lors du chargement d'anciennes configurations ou du basculement de modèle.
