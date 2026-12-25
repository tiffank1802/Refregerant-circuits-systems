# r718_cycles.cycles_tespy.c1_states

Module : `backend/r718_cycles/cycles_tespy/c1_states.py`

<!-- GENERATED:begin -->
## `def build_c1_v2_state_points(built: C1ReturnPumpNetwork, scale: float) -> tuple[tuple[StatePoint, ...], str | None]`

Construit les 12 points d'état contigus en SI depuis le réseau TESPy V2 convergé.

À utiliser après convergence et validation de seconde loi du cycle
C1 TESPy V2 pour produire la séquence complète des points d'état
1..12 exigée par le contrat JSON (règle n°11). Toutes les propriétés
thermodynamiques sont évaluées par ``DEFAULT_BACKEND`` à partir des
grandeurs intensives convergées de chaque connexion TESPy.

**Entrées (unités)**

```text
``built`` (``C1ReturnPumpNetwork``, réseau TESPy convergé) ;
``scale`` (float > 0, facteur d'échelle linéaire appliqué aux débits,
inutilisé pour les propriétés intensives T, P, h, s, rho, x).
```

**Sorties (unités)**

```text
``(state_points, None)`` : tuple de 12 ``StatePoint`` en SI (K, Pa,
J/kg, J/(kg K), kg/m3) ; ou ``((), raison)`` si une propriété sort du
domaine ou n'est pas finie.
```

**Équations**

```text
Pour chaque connexion, lecture de ``p`` (Pa) et ``h`` (J/kg) depuis
la solution TESPy, puis appel ``DEFAULT_BACKEND.state("P", p, "H", h)``
pour obtenir T, s, rho et le titre x (None en monophasique).
```

**Hypothèses**

Les connexions du réseau TESPy convergé portent des valeurs SI
finies et cohérentes avec le modèle eau pure R718.

**Limites**

Ne vérifie ni la convergence du réseau ni la seconde loi ; suppose
ces contrôles effectués en amont par ``_extract_and_scale``.

**Statuts**

Retourne ``((), message)`` si ``PropertyDomainError`` ou valeur non
finie est rencontrée, sans lever d'exception.

**Références**

``docs/contract.md`` (points d'état) ; ``cycles_tespy/c1_return_pump.py``.
<!-- GENERATED:end -->
