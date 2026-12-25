# r718_cycles.modeler.analysis

Module : `backend/r718_cycles/modeler/analysis.py`

<!-- GENERATED:begin -->
## `def analyze_model(model: Mapping[str, Any], catalog: Mapping[str, Any] | None = None) -> dict[str, Any]`

Analyse structurelle d'un modèle JSON sans le résoudre.

Déterminer, par l'analyse structurelle native TESPy
(décomposition de Dulmage-Mendelsohn du problème préparé, jamais
résolu), si le modèle est sous-déterminé, bien posé ou
sur-déterminé, et rapporter les degrés de liberté, les variables
libres et les contraintes en conflit, chacune rattachée au
composant ou à la connexion JSON fautive. Lorsque le modèle est
sous-déterminé, proposer des spécifications candidates qui
ferment effectivement le système (vérifiées par reconstruction).

**Entrées (unités)**

```text
``model`` : mapping JSON du schéma du modélisateur (voir
``modeler.json_model``) ; ``catalog`` : catalogue de validation
(instantané commité par défaut).
```

**Sorties (unités)**

```text
``status`` (``under``/``well``/``over``/``invalid``/
``build_error``), ``dof`` (degrés de liberté signés, somme des
parties défectueuses), ``free_variables`` (variables des parties
sous-déterminées, objets JSON), ``underdetermined`` et
``conflicts`` (parties avec équations et variables traduites),
``suggestions`` (spécifications fantômes vérifiées, valeurs en
unités SI), ``errors`` (structurées si ``invalid``/``build_error``)
et ``note`` rappelant qu'une structure bien posée ne garantit pas
la convergence du solveur.
```

**Équations**

```text
Aucune en propre : comptage et décomposition structurelle TESPy
sur le problème préparé en ``init_only`` (aucune itération).
```

**Hypothèses**

Le modèle respecte le schéma hors les défauts que la validation
rapporte ; TESPy 0.12.4 fournit l'analyse structurelle.

**Limites**

L'analyse est structurelle : des équations structurellement
indépendantes peuvent rester numériquement dégénérées, et un
modèle bien posé peut ne pas converger. Les valeurs initiales
(``initial_guesses``) ne sont jamais comptées comme contraintes.
Le budget de vérification des candidates borne le coût sur les
grands modèles.

**Statuts**

``invalid`` si la validation catalogue échoue (aucune
construction) ; ``build_error`` si la construction ou la
préparation TESPy échoue ; sinon le statut structurel.

**Références**

``tespy.networks.Network.get_structural_analysis`` et
``get_structure`` (0.12.4) ; ``modeler.json_model.build_network``.
<!-- GENERATED:end -->
