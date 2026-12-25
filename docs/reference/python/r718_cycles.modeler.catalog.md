# r718_cycles.modeler.catalog

Module : `backend/r718_cycles/modeler/catalog.py`

<!-- GENERATED:begin -->
## `def discover_component_classes() -> dict[str, type]`

Découvre les classes de composants disponibles, sans liste manuelle.

Scanner ``tespy.components`` (classes dont le module commence
par ``tespy.components``) et le paquet
``r718_cycles.components.ejector_tespy`` (sous-classes de
``EjectorBase`` définies dans ses modules, hors la base
abstraite elle-même) pour bâtir le registre nom -> classe
utilisé par le catalogue et par le constructeur JSON.

**Entrées (unités)**

```text
Aucune.
```

**Sorties (unités)**

```text
Dictionnaire nom de classe -> classe, trié par nom.
```

**Équations**

```text
Aucune : introspection ``inspect``/``pkgutil`` seule.
```

**Hypothèses**

TESPy 0.12.4 épinglé expose ses composants dans
``tespy.components`` ; les éjecteurs maison héritent de
``EjectorBase`` et vivent dans le paquet ``ejector_tespy``.

**Limites**

Un composant tiers non importé dans ces deux périmètres
n'est pas découvert ; l'enregistrement explicite reste un
point d'extension du modélisateur (voir le rapport du spike).

**Statuts**

Sans objet : aucun statut, le registre est un conteneur.

**Références**

``tespy.components`` (0.12.4) ;
``r718_cycles.components.ejector_tespy``.

## `def generate_catalog() -> dict[str, Any]`

Génère le catalogue complet des composants et connexions TESPy.

Découvrir les classes (voir ``discover_component_classes``),
instancier chacune aux valeurs par défaut pour lire ports
(fluide et puissance) et paramètres, et décrire les
propriétés spécifiables des connexions fluide et puissance.

**Entrées (unités)**

```text
Aucune.
```

**Sorties (unités)**

```text
Dictionnaire sérialisable JSON : version TESPy, nombre de
composants, entrées par nom de classe (module, ports,
paramètres avec quantité/unité SI/bornes, arguments de
construction admis, erreur d'instanciation éventuelle) et
connexions.
```

**Équations**

```text
Aucune : introspection seule.
```

**Hypothèses**

TESPy 0.12.4 épinglé ; unités SI de référence de
``tespy.tools.units.SI_UNITS``.

**Limites**

Bornes souvent celles, larges, du conteneur quand le
composant n'en déclare pas ; ports des nœuds à nombre
variable lus aux valeurs par défaut de construction.

**Statuts**

Sans objet : conteneur ; les échecs d'instanciation sont
rapportés dans l'entrée concernée, jamais masqués.

**Références**

``tespy.components``, ``tespy.connections``,
``tespy.tools.units`` (0.12.4).
<!-- GENERATED:end -->
