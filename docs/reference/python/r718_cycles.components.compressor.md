# r718_cycles.components.compressor

Module : `backend/r718_cycles/components/compressor.py`

<!-- GENERATED:begin -->
## `def compress(backend: PropertyBackend, suction: FluidState, discharge_pressure_Pa: float, eta_is: float) -> FluidState`

Comprime un état d'aspiration jusqu'à la pression de refoulement.

Applique la détente inverse isentropique corrigée par ``eta_is`` pour
obtenir l'état réel de refoulement.

**Entrées (unités)**

```text
``backend`` (PropertyBackend) ; ``suction`` (FluidState SI) ;
``discharge_pressure_Pa`` (Pa) > 0 ; ``eta_is`` (1, dans (0, 1]).
```

**Sorties (unités)**

```text
``FluidState`` réel de refoulement (K, Pa, J/kg, J/(kg K), kg/m3,
titre 1 ou None), à ``discharge_pressure_Pa``.
```

**Équations**

```text
h2s = h(P_ref, s1) ; h2 = h1 + (h2s − h1)/eta_is ; état (P_ref, h2).
Voir la docstring du module.
```

**Hypothèses**

Celles du module : adiabatique, rendements constants, pas de perte
de pression interne, énergies cinétique/potentielle négligées.

**Limites**

Rendement constant indépendant du point (pas de carte de compresseur) ;
aucun couplage géométrie/performance (voir la feuille de route, D1).

**Statuts**

``ValueError`` si ``eta_is`` est hors (0, 1] ou la pression <= 0/non
finie ; ``TypeError`` si un type est faux ;
``PropertyDomainError`` si un état sort du domaine du backend.
(Ce sont des erreurs de programmation ou de domaine, pas un résultat
physique : les cycles les traduisent en statuts.)

**Références**

TODO: à compléter après vérification des sources.

## `def specific_work_J_per_kg(suction: FluidState, discharge: FluidState) -> float`

Travail massique du compresseur entre deux états.

Calcule ``h2 - h1`` pour les états d'aspiration et de refoulement.

**Entrées (unités)**

```text
``suction`` et ``discharge`` (FluidState SI).
```

**Sorties (unités)**

```text
Travail massique (J/kg), positif en compression.
```

**Équations**

```text
w = h_refoulement − h_aspiration (même définition que le module).
```

**Hypothèses**

Celles du module (adiabatique, énergies négligées).

**Limites**

Ne dit rien du rendement ni de la puissance (débit × w).

**Statuts**

Aucun : différence de deux champs finis par construction.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
