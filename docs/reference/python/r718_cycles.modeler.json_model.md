# r718_cycles.modeler.json_model

Module : `backend/r718_cycles/modeler/json_model.py`

<!-- GENERATED:begin -->
## `class BuiltModel`

Réseau construit : network TESPy et registres par identifiant JSON.

## `def case_model(name: str) -> dict[str, Any]`

Charge un modèle JSON fourni avec le spike (``cases/<name>.json``).

## `def build_network(model: Mapping[str, Any]) -> BuiltModel`

Construit un réseau TESPy depuis un modèle JSON validé minimalement.

Instancier les composants par le registre introspectif,
créer les connexions fluide puis puissance (le pas de
différences finies commun ne s'applique qu'aux connexions
fluide), imposer spécifications de connexions et paramètres
de composants. Les types ne sont résolus que dans le
registre interne : aucun module nommé par l'entrée n'est
importé, et toute équation utilisateur est rejetée.

**Entrées (unités)**

```text
``model`` : mapping JSON du schéma décrit au module.
```

**Sorties (unités)**

```text
``BuiltModel`` : réseau non résolu, composants et connexions
par identifiant JSON, positions et libellés conservés.
```

**Équations**

```text
Celles des composants TESPy uniquement.
```

**Hypothèses**

Identifiants uniques ; types de composants présents dans le
registre introspectif ; ports tels que déclarés au catalogue.

**Limites**

Aucune validation de complétude des spécifications ici : la
sous/sur-spécification est le fait du solveur et de ses
diagnostics (voir ``specification_diagnostics``).

**Statuts**

``ValueError``/``KeyError``/exceptions TESPy si le modèle
JSON est mal formé (type inconnu, identifiant dupliqué,
extrémité inconnue) — erreurs de construction, pas de statut
de résolution.

**Références**

``tespy.networks.Network`` (0.12.4).

## `def solve_json_model(model: Mapping[str, Any], catalog: Mapping[str, Any] | None = None, timeout_s: float | None = None) -> dict[str, Any]`

Valide contre le catalogue, construit et résout un modèle JSON.

Barrière complète entre l'entrée et TESPy : validation
catalogue d'abord (aucune construction si elle échoue), puis
construction et résolution, éventuellement bornées en temps.

**Entrées (unités)**

```text
``model`` : mapping JSON du schéma du module ; ``catalog`` :
catalogue de validation (instantané commité par défaut) ;
``timeout_s`` : borne de temps de résolution en secondes
(aucune borne si ``None``).
```

**Sorties (unités)**

```text
Statuts explicites : ``ok`` (convergé, valeurs extraites),
``not_converged`` (échec TESPy, diagnostics joints),
``build_error`` (validation ou construction),
``timeout`` (borne de temps dépassée). Hors ``ok``, aucune
valeur de résultat n'est rapportée et ``errors`` structure
les problèmes (composant/connexion fautifs quand connus).
```

**Équations**

```text
Celles des composants TESPy uniquement.
```

**Hypothèses**

``catalog`` a la forme de ``generate_catalog`` ; le modèle
JSON respecte le schéma du module hors les défauts que la
validation rapporte.

**Limites**

Le dépassement de borne abandonne le résultat du fil de
résolution sans le tuer (il se termine seul, ignoré) ; les
équations utilisateur restent rejetées faute d'analyseur.

**Statuts**

Voir Sorties ; aucun nombre n'est calculé hors TESPy.

**Références**

``modeler.validation.validate_model`` ;
``tespy.networks.Network`` (0.12.4).

## `def specification_diagnostics(model: Mapping[str, Any]) -> dict[str, Any]`

Expose ce que TESPy diagnostique sur un modèle sous/sur-spécifié.

Construit le réseau, tente la résolution et rapporte l'erreur du
solveur (message comptable : variables/équations, réduction par
pré-solution), le journal de pré-solution structuré, l'analyse
structurelle (blocs sous-déterminés) et le contrôle de topologie.

## `def export_import_probe(model: Mapping[str, Any]) -> dict[str, Any]`

Exporte puis réimporte le réseau via le JSON natif TESPy, et compare.

Rapport (spike) : classes des composants après import (module
complet, conservation des composants personnalisés), convergence
avant/après, et écart maximal sur la variable primaire des
connexions (``m`` en fluide, ``E`` en puissance). Toute exception
d'export/import est rapportée, jamais masquée.
<!-- GENERATED:end -->
