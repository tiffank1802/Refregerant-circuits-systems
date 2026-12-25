# r718_cycles.components.ejector_tespy.elbel_0d

Module : `backend/r718_cycles/components/ejector_tespy/elbel_0d.py`

<!-- GENERATED:begin -->
## `class Elbel0DEjector(EjectorBase)`

Éjecteur TESPy 0D au rendement d'Elbel (forme produit).

Résoudre le point de l'éjecteur par le solveur TESPy avec la
corrélation 0D d'Elbel comme unique équation modèle : bilans
communs hérités (masse, énergie adiabatique) plus le résidu de
rendement aux états courants des connexions, qui détermine la
pression de sortie ``p_out``.

**Entrées (unités)**

```text
in1 primaire et in2 secondaire (SI, via les connexions) ;
``eta`` (1, requis, dans [0, 1], sans défaut — fixture du
côté appelant ``# TODO: verify source``).
```

**Sorties (unités)**

```text
out1 mélange (SI) ; paramètre ``w`` calculé (1, taux
d'entraînement) ; ``model_at_solution()`` retourne un
``EjectorPoint`` en ``ok`` ou ``infeasible`` (seconde loi),
sans aucun nombre dans le cas d'échec.
```

**Équations**

```text
Communes : masse totale et énergie adiabatique (base).
Modèle : ``eta*(h_m - h(p_d, s_m)) - w*(h(p_d, s_s) - h_s) = 0``
(forme produit — l'écriture ``eta = w*(h(p_d,s_s)-h_s)/
(h_m-h(p_d,s_m))`` serait divisée par un dénominateur qui peut
s'annuler) ; ``h(p_d, ·)`` et ``s`` calculés par
``PropertyBackend`` aux valeurs SI courantes. Après convergence,
garde de seconde loi : ``(1+w)*s_out >= s_m + w*s_s``.
```

**Hypothèses**

Rendement ``eta`` unique et constant (modèle 0D, aucune
géométrie ni section du diffuseur) ; écoulement permanent
adiabatique sans travail aux ports (bilans de la base) ;
les états de sortie construits par le bilan ne sont validés
qu'après coup par la garde de seconde loi.

**Limites**

Pas d'homologue dans ``components/ejector_models.py`` (registre
des modèles maison) : enregistré dans ``TESPY_EJECTOR_COMPONENTS``
sous ``elbel_0d`` et sélectionnable par
``get_tespy_ejector_component("elbel_0d")`` ou par construction
directe. ``eta`` est toujours requis (pas de mode « eta calculé »).
La garde de seconde loi ne s'exerce qu'après convergence
(``model_at_solution``), pas pendant les itérations.

**Statuts**

Paramètre ``eta`` absent : ``TESPyComponentError`` en
pré-traitement ; débits ou propriétés hors domaine pendant les
itérations : ``EjectorModelDomainError`` (comportement TESPy
mesuré par les tests). Après convergence :
``model_at_solution()`` retourne ``EjectorPoint(status="ok")``
si ``(1+w)*s_out >= s_m + w*s_s`` (tolérance relative 1e-9),
sinon ``EjectorPoint(status="infeasible")`` avec ``reason``
qualitatif et tous les champs numériques à ``None`` (règle
n°14) ; débits non positifs : ``EjectorModelDomainError``.

**Références**

Elbel & Hrnjak (2008), ``# TODO: verify source`` (corrélation
du rendement 0D, arbitrage C1/D4 du plan accepté).

### `def get_parameters(self) -> dict`

Ajoute le rendement Elbel, requis et borné dans [0, 1].

### `def get_mandatory_constraints(self) -> dict`

Contraintes héritées, le résidu Elbel déclarant ``eta``.

TESPy 0.12.4 ne rend un paramètre réglable par ``set_attr`` que
s'il porte sa propre équation ou s'il est consommé : déclaré
dans ``elements`` de la contrainte, ``eta`` est marqué consommé
à l'initialisation du composant (patron ``HemConstantPressureEjector``).

### `def model_pressure_func(self) -> float`

Résidu Elbel en forme produit (Pa·J/kg normalisé, sans division).

``eta*(h_m - h(p_d, s_m)) - w*(h(p_d, s_s) - h_s)`` avec
``w = m_in2/m_in1`` (débit primaire vérifié strictement positif
avant toute division) et les propriétés via ``PropertyBackend``.

### `def model_at_solution(self) -> EjectorPoint`

Réévaluation à la solution : garde de seconde loi (post-convergence).

Vérifie ``(1+w)*s_out >= s_m + w*s_s`` (tolérance relative
1e-9 sur le second membre) aux valeurs convergées. En cas de
violation, retourne un ``EjectorPoint`` ``infeasible`` dont le
``reason`` est qualitatif et les champs numériques tous ``None``
(règle n°14) — aucun nombre n'est fabriqué derrière un échec.
Les propriétés passent par ``PropertyBackend`` ; débits non
positifs ou propriétés hors domaine lèvent
``EjectorModelDomainError`` (patron de la base).
<!-- GENERATED:end -->
