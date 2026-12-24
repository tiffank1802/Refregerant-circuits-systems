# r718_cycles.components.ejector_tespy.registry

Module : `backend/r718_cycles/components/ejector_tespy/registry.py`

<!-- GENERATED:begin -->
## `def get_tespy_ejector_component(model_id: str | None = None) -> type[EjectorBase]`

Retourne la classe de composant TESPy pour ``model_id``.

Résoudre la classe de composant éjecteur TESPy correspondant
à un identifiant de modèle du registre maison.

**Entrées (unités)**

```text
``model_id`` (str ou None) ; None désigne le modèle par défaut.
```

**Sorties (unités)**

```text
La classe de composant (sous-classe de ``EjectorBase``), à
instancier avec un label puis à paramétrer par ``set_attr``.
```

**Équations**

```text
Aucune : simple recherche dans le registre local.
```

**Hypothèses**

Les identifiants sont ceux de ``components/ejector_models.py`` ;
un identifiant inconnu n'est jamais remplacé silencieusement.

**Limites**

Ne couvre que les modèles déjà portés en composant TESPy ;
les autres modèles du registre maison restent utilisables
uniquement par le solveur maison.

**Statuts**

Lève ``KeyError`` si ``model_id`` n'est pas enregistré ici.

**Références**

``components/ejector_models.py`` (registre des modèles).
<!-- GENERATED:end -->
