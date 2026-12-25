# r718_cycles.modeler.validation

Module : `backend/r718_cycles/modeler/validation.py`

<!-- GENERATED:begin -->
## `def validate_model(model: Any, catalog: Mapping[str, Any]) -> list[dict[str, Any]]`

Valide un modèle JSON contre le catalogue ; erreurs structurées.

Appliquer toutes les règles du docstring de module sans
construire de réseau TESPy, et rapporter chaque problème
avec le composant ou la connexion fautif quand il est connu.

**Entrées (unités)**

```text
``model`` : donnée JSON candidate (tout type est accepté en
entrée, les types incorrects deviennent des erreurs) ;
``catalog`` : catalogue introspectif (unités SI pour les
clés ``units``).
```

**Sorties (unités)**

```text
Liste d'erreurs ``{"kind", "message", "component_id",
"connection_id", "field"}`` ; vide si le modèle est valide.
La liste est plafonnée à ``MAX_ERRORS`` entrées.
```

**Équations**

```text
Aucune : contrôles structurels et recherches au catalogue.
```

**Hypothèses**

Le catalogue vient de ``generate_catalog`` (schéma complet) ;
un catalogue partiel dégrade les contrôles *_de* port en
listes vides plutôt qu'en exception.

**Limites**

La complétude des spécifications (modèle sous/sur-spécifié)
n'est pas jugée ici : c'est le diagnostic du solveur.

**Statuts**

Aucun statut propre : la liste vide vaut validation.

**Références**

``catalog.generate_catalog`` ; ``tespy.tools.units.SI_UNITS``.
<!-- GENERATED:end -->
