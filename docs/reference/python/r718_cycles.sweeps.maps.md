# r718_cycles.sweeps.maps

Module : `backend/r718_cycles/sweeps/maps.py`

<!-- GENERATED:begin -->
## `def to_map(df_best: pd.DataFrame, provenance: Mapping[str, object] | None = None, value_unit: str = 'dimensionless') -> dict[str, object]`

Convertit un résultat de sélection en dictionnaire de matrices JSON.

À utiliser pour convertir une sélection en matrices JSON servies
par l'API et affichées par le frontend : les axes sont les
températures triées, les cellules nulles quand il n'y a pas de
gagnant. La provenance et les unités accompagnent toujours le
résultat.

**Entrées (unités)**

```text
``df_best`` (sortie de ``select_best`` : T_evap_C, T_cond_C, winner,
parsimonious_winner, value, margin, n_compression_stages,
free_cooling_possible) ; ``provenance`` optionnel (sinon un défaut
minimal marqué illustratif) ; ``value_unit`` (str).
```

**Sorties (unités)**

```text
Dict sérialisable en JSON : axes T_evap_C/T_cond_C triés, matrices
winner, winner_basis, parsimonious_winner, value, margin,
n_compression_stages, free_cooling_possible (lignes = T_evap,
colonnes = T_cond ; None si absent/NaN), plus ``units`` et
``provenance``.
```

**Équations**

```text
Aucune : simple transposition du DataFrame en listes alignées sur axes.
```

**Hypothèses**

Les points de grille absents donnent des cellules nulles, pas des erreurs.

**Limites**

Ne recalcule ni ne classe : reflète exactement ``df_best``.

**Statuts**

Aucune exception propre pour des entrées bien formées.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
