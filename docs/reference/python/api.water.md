# api.water

Module : `backend/api/water.py`

<!-- GENERATED:begin -->
## `def saturation_curve(T_min_K: float, T_max_K: float, n: int, max_points: int, backend: PropertyBackend | None = None) -> SaturationOut`

Courbe de saturation de l'eau entre T_min et T_max.

À utiliser pour fournir aux diagrammes p-h, T-s et p-v les deux
branches de la courbe de saturation de l'eau. Toutes les
propriétés passent par PropertyBackend, et les températures
extrêmes restent dans le domaine liquide-vapeur.

**Entrées (unités)**

```text
``T_min_K``/``T_max_K`` (K) avec T_min >= point triple et
T_max < point critique ; ``n`` (1, 2..max_points) ; ``max_points``
(1) ; ``backend`` optionnel.
```

**Sorties (unités)**

```text
``SaturationOut`` : tableaux T_K (K), P_Pa (Pa), hf/hg (J/kg),
sf/sg (J/(kg K)), vf/vg (m3/kg), et les deux températures de borne.
```

**Équations**

```text
Aux températures linéairement espacées : états (T, Q=0) et (T, Q=1) du
backend ; P, h, s lus directement, v = 1/rho de chaque état saturé.
```

**Hypothèses**

Le dernier point est forcé à exactement T_max_K.

**Limites**

Aucun point au-delà du critique (exclu) ni sous le triple.

**Statuts**

``ApiError`` 422 out_of_bounds (champ fautif nommé) ; 422
out_of_domain si un état saturé sort du domaine du backend.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
