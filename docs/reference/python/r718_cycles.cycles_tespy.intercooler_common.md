# r718_cycles.cycles_tespy.intercooler_common

Module : `backend/r718_cycles/cycles_tespy/intercooler_common.py`

<!-- GENERATED:begin -->
## `def intercooler_outlet_saturated(t_out_K: float, p_int_Pa: float, tol_K: float, *, backend: PropertyBackend = DEFAULT_BACKEND) -> bool`

Dit si une consigne de sortie d'échangeur tombe en saturation.

Tester l'appartenance de la consigne ``t_out_K`` à la bande de
saturation autour de ``Tsat(p_int_Pa)``, de demi-largeur
``tol_K`` : c'est la branche limite que la maison construit en
vapeur saturée ``(P_int, x=1)``.

**Entrées (unités)**

```text
``t_out_K`` (K) ; ``p_int_Pa`` (Pa) ; ``tol_K`` (K) ;
``backend`` optionnel (défaut ``DEFAULT_BACKEND``).
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| booléen | sans dimension | vrai ssi ``abs(t_out_K - Tsat(p_int_Pa)) <= tol_K``. |

**Équations**

```text
Évaluation directe de l'inégalité ci-dessus, ``Tsat`` par le
backend de propriétés.
```

**Hypothèses**

Même tolérance que la maison, fournie par l'appelant ; aucun
état n'est construit ici.

**Limites**

Voir le module : la bande existe parce que la spécification
TESPy en température y échoue ou y décrirait un liquide
aspiré (mesuré).

**Statuts**

Sans objet : booléen seul ; erreur du backend propagée si
``p_int_Pa`` est hors domaine.

**Références**

``cycles/two_stage_intercooler.py`` (branche maison) ; mesures
consignées dans la docstring du module.

## `def set_intercooler_outlet_spec(outlet: Connection, *, t_out_K: float, p_int_Pa: float, tol_K: float, backend: PropertyBackend = DEFAULT_BACKEND) -> bool`

Impose la spécification d'une sortie d'échangeur sur le réseau.

Écrire sur la connexion de sortie d'échangeur la spécification
du réseau : ``x=1`` (vapeur saturée, pression héritée de
l'amont par ``pr=1``) si la consigne tombe dans la bande de
saturation, sinon ``T=t_out_K``.

**Entrées (unités)**

```text
``outlet`` (connexion TESPy) ; ``t_out_K`` (K) ; ``p_int_Pa``
(Pa) ; ``tol_K`` (K) ; ``backend`` optionnel.
```

**Sorties (unités)**

| Nom | Unité | Description |
|---|---|---|
| booléen | sans dimension | vrai si la branche saturée a été imposée, faux si la température a été imposée. |

**Équations**

```text
Test de bande de ``intercooler_outlet_saturated`` puis
``outlet.set_attr(x=1.0)`` ou ``outlet.set_attr(T=t_out_K)``.
```

**Hypothèses**

L'échangeur amont porte ``pr=1``, de sorte que la branche
saturée hérite bien de ``p_int_Pa`` ; la pression de la
connexion n'est pas réimposée ici.

**Limites**

Voir le module : hors bande, une consigne sous ``Tsat`` décrirait
un liquide aspiré côté réseau comme côté maison rejette
(infeasible) ; dans la bande, seule la branche ``x=1`` décrit
l'état maison.

**Statuts**

Sans objet : booléen seul ; erreur du backend propagée si
``p_int_Pa`` est hors domaine.

**Références**

``cycles_tespy/two_stage_intercooler_ref.py`` (branche limite
mesurée la première) ; ``cycles/two_stage_intercooler.py``.

## `def liquid_compressor_inlet(points: tuple[TespyStatePoint, ...], inlet_roles: frozenset[str]) -> TespyStatePoint | None`

Repère une aspiration de compresseur qui n'est pas de la vapeur.

Garde post-résolution commune aux réseaux à échangeur fermé :
parmi les points d'état dont le rôle est une aspiration de
compresseur, signaler le premier dont le titre sort du domaine
vapeur. Le solveur TESPy peut converger vers une branche
d'aspiration de liquide sans lever d'erreur (mesuré) ; une
telle solution doit être rejetée sans nombre plutôt que
convertie.

**Entrées (unités)**

```text
``points`` (points d'état TESPy résolus) ; ``inlet_roles``
(rôles des aspirations : ``evap_outlet`` et chaque
``intercooler{k}_outlet``).
```

**Sorties (unités)**

```text
Le point fautif (``TespyStatePoint``) si une aspiration a
``x`` indéterminé ou inférieur à ``1 - VAPOUR_X_TOLERANCE`` ;
``None`` si toutes les aspirations sont de la vapeur.
```

**Équations**

```text
Test ``x < 1 - VAPOUR_X_TOLERANCE`` sur chaque aspiration
(``x`` sans dimension). Les aspirations vapeur convergent à
``x = 1`` exactement, saturées comme surchauffées (mesuré,
TESPy 0.12.4) ; la branche fautive mesurée est à ``x`` ≈ 0.
```

**Hypothèses**

Le titre TESPy d'une aspiration surchauffée vaut 1 (et non
``> 1``) : le critère vapeur est donc ``x`` au voisinage de 1
par le bas, jamais au-dessus.

**Limites**

La garde ne distingue pas les branches fautives à aspiration
restée vapeur (autres erreurs de convergence) ; elle ne couvre
que l'aspiration de liquide, seul mode fautif mesuré sur ces
réseaux. Elle ne remplace ni la bande de saturation (qui
évite la branche fautive en specifiant la vapeur saturée) ni
les bornes de faisabilité des enveloppes.

**Statuts**

Sans objet : le point fautif ou ``None`` ; l'appelant traduit
en statut ``not_converged`` sans nombre.

**Références**

Mesures consignées dans la docstring du module (branche
liquide à ``Tsat - 5e-7 K`` sans bande, réseau deux-étages).

## `def unexpected_flash_outlet(points: tuple[TespyStatePoint, ...], *, liquid_roles: frozenset[str], vapour_roles: frozenset[str]) -> TespyStatePoint | None`

Repère une sortie de bouteille flash hors de sa phase attendue.

Garde post-résolution des réseaux à bouteille flash : parmi
les points d'état dont le rôle est une sortie de bouteille,
signaler le premier dont le titre sort de la phase attendue —
liquide saturé (``x`` ≈ 0) pour une sortie basse, vapeur
saturée (``x`` ≈ 1) pour une sortie haute. Le solveur impose
les états des sorties du séparateur, mais une convergence sur
une branche à débit nul ou à phases inversées doit être
rejetée sans nombre plutôt que convertie.

**Entrées (unités)**

```text
``points`` (points d'état TESPy résolus) ; ``liquid_roles``
(rôles des sorties liquides attendues) ; ``vapour_roles``
(rôles des sorties vapeur attendues).
```

**Sorties (unités)**

```text
Le point fautif (``TespyStatePoint``) si une sortie liquide a
``x`` indéterminé ou supérieur à ``LIQUID_X_TOLERANCE``, ou si
une sortie vapeur a ``x`` indéterminé ou inférieur à
``1 - VAPOUR_X_TOLERANCE`` ; ``None`` si toutes les sorties
sont dans leur phase attendue.
```

**Équations**

```text
Tests directs sur ``x`` (sans dimension) de chaque sortie
listée. Mesuré sur le réseau à bouteille du dépôt (TESPy
0.12.4, balayage des bords de pression intermédiaire) :
sortie liquide à ``x`` = 0 (±1e-17), sortie vapeur à ``x`` =
1 (±1e-16).
```

**Hypothèses**

Les rôles fournis par l'appelant décrivent bien les sorties
de la bouteille modélisée ; le point d'entrée de la bouteille
(mélange quelconque) n'est jamais testé ici.

**Limites**

La garde ne couvre que la phase des sorties listées, pas les
autres modes de convergence fautive (débits nuls sur une
branche : ils restent visibles dans les débits rapportés et
traités par les contrôles d'enveloppe).

**Statuts**

Sans objet : le point fautif ou ``None`` ; l'appelant traduit
en statut ``not_converged`` sans nombre.

**Références**

Mesures consignées dans la docstring du module (réseau à
bouteille flash, ``Merge`` + ``EquilibriumSeparator`` TESPy).
<!-- GENERATED:end -->
