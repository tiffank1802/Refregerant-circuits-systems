# r718_cycles.components.ejector_tespy.hem_constant_pressure

Module : `backend/r718_cycles/components/ejector_tespy/hem_constant_pressure.py`

<!-- GENERATED:begin -->
## `class HemConstantPressureEjector(EjectorBase)`

Éjecteur TESPy du modèle HEM à pression constante.

Résoudre le point de l'éjecteur HEM par le solveur TESPy :
bilans communs hérités, plus le résidu de pression du modèle
HEM aux états courants des connexions.

**Entrées (unités)**

```text
in1 primaire et in2 secondaire (SI, via les connexions) ;
``eta_nozzle``, ``eta_mix``, ``eta_diffuser`` (1, requis,
dans [0, 1], sans défaut — fixtures des tests marquées
``# TODO: verify source`` côté appelant).
```

**Sorties (unités)**

```text
out1 mélange (SI) ; paramètre ``w`` calculé (1) ;
``model_at_solution()`` retourne le ``EjectorPoint`` du modèle
réévalué à la solution (états internes inclus).
```

**Équations**

```text
Communes : masse totale et énergie adiabatique (base).
Modèle : p_out - P_out_HEM(in1, in2, w) = 0, avec P_out_HEM
issu de (E1)-(E12) via ``HemConstantPressureEjector.evaluate_point``.
```

**Hypothèses**

Celles du modèle HEM (constantes dans son registre) : HEM,
écoulement 1D permanent adiabatique, aspiration au repos,
mélange à pression constante, sortie diffuseur à l'arrêt,
rendements constants fournis par l'appelant.

**Limites**

Hérite des limites du modèle HEM (pas de choc ni de blocage
sonique explicites) ; validation « non validé » inchangée.

**Statuts**

Paramètre requis absent : ``TESPyComponentError`` en
pré-traitement ; modèle hors domaine aux valeurs courantes
(itérés ou solution) : ``EjectorModelDomainError``.

**Références**

``docs/ejector_model.md`` (E1)-(E12) ;
``components/ejector_models.py`` (registre du modèle) ;
``docs/RECOMMANDATION_TESPY.md`` (étape du composant éjecteur).

### `def get_parameters(self) -> dict`

Ajoute les trois rendements HEM, requis et bornés dans [0, 1].

### `def get_mandatory_constraints(self) -> dict`

Contraintes héritées, le résidu modèle déclarant ses paramètres.

TESPy 0.12.4 ne rend un paramètre réglable par ``set_attr`` que
s'il porte sa propre équation ou s'il est consommé : déclaré
dans ``elements`` d'une contrainte obligatoire, le paramètre
est marqué consommé à l'initialisation du composant. Nos
rendements n'ont pas d'équation propre (ils lisent le résidu
de pression), ils sont donc déclarés ici.
<!-- GENERATED:end -->
