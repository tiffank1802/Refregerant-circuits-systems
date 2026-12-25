# r718_cycles.components.ejector_tespy.registry

Module : `backend/r718_cycles/components/ejector_tespy/registry.py`

<!-- GENERATED:begin -->
## `def get_tespy_ejector_component(model_id: str | None = None) -> type[EjectorBase]`

Retourne la classe de composant TESPy pour ``model_id``.

Résoudre la classe de composant éjecteur TESPy correspondant
à un identifiant enregistré dans ``TESPY_EJECTOR_COMPONENTS``.

**Entrées (unités)**

```text
``model_id`` (str ou None) ; None désigne le modèle par défaut
(``DEFAULT_TESPY_EJECTOR_MODEL_ID`` = ``hem_constant_pressure``).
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

Les modèles adossés au registre maison partagent leur
identifiant (``hem_constant_pressure``) ; un composant TESPy
sans homologue maison porte son propre identifiant stable
(``elbel_0d``). Un identifiant inconnu n'est jamais remplacé
silencieusement.

**Limites**

Ne couvre que les modèles enregistrés dans
``TESPY_EJECTOR_COMPONENTS`` ; les autres modèles du registre
maison restent utilisables uniquement par le solveur maison.

**Statuts**

Lève ``KeyError`` si ``model_id`` n'est pas enregistré ici.

**Références**

``components/ejector_models.py`` (registre maison) ;
``elbel_0d.py`` (modèle 0D d'Elbel).
<!-- GENERATED:end -->
