# r718_cycles.modeler.diagrams

Module : `backend/r718_cycles/modeler/diagrams.py`

<!-- GENERATED:begin -->
### `def dome(self) -> dict[str, Any]`

### `def quality(self) -> dict[str, Any]`

### `def isobars(self) -> dict[str, Any]`

### `def isotherms(self) -> dict[str, Any]`

### `def isentropes(self) -> dict[str, Any]`

### `def isenthalps(self) -> dict[str, Any]`

### `def isochores(self) -> dict[str, Any]`

### `def build(self, families: list[str]) -> dict[str, Any]`

## `def diagram_data(fluid: str, diagram: str, families: list[str] | None = None, n_points: int = 48, domain: dict[str, Any] | None = None) -> dict[str, Any]`

Courbes des familles demandées pour le diagramme ``ph`` ou ``ts`` d'un fluide pur.

Calculer, pour le fluide pur demandé, les polylignes des familles
thermodynamiques utiles aux diagrammes p-h et T-s du Studio
(cloche de saturation, titres, isobares, isothermes, isentropes,
isenthalpes, isochores), en coordonnées SI, prêtes pour affichage
et export.

**Entrées (unités)**

```text
``fluid`` (nom ou alias CoolProp) ; ``diagram`` (« ph » ou
« ts ») ; ``families`` (sous-liste de ``FAMILIES``, défaut toutes) ;
``n_points`` (points par balayage, borné à [8, 200]) ;
``domain`` (optionnel : ``t_lo_k``, ``t_hi_k``, ``p_lo_pa``,
``p_hi_pa`` resserrant les plages par défaut du fluide).
```

**Sorties (unités)**

```text
``status`` (« ok » ou « error » avec ``reason``), ``fluid``
canonique, ``families`` (chaque famille : libellé et lignes
``{key, label, segments}``, segments = listes imbriquées de
couples [x, y] SI : p [Pa] et h [J/kg] pour « ph », s [J/(kg K)]
et T [K] pour « ts »), ``critical_t_k`` et ``ranges`` utilisées.
```

**Équations**

```text
Aucune en propre : chaque point est l'état du backend de
propriétés sur la paire qui définit la famille (saturation
(T, Q), titre (P, Q), isobare/isotherme (P, T), isentrope
(P, S), isenthalpe (P, H), isochore (P, D)).
```

**Hypothèses**

Fluide pur CoolProp ; températures strictement entre les points
triple et critique par défaut (sous-critique).

**Limites**

Les points hors domaine du backend — et les états valides mais
très hors échelle du graphe (surchauffe extrême à basse pression)
— sont omis (segments brisés, jamais extrapolés) ; aucun point
d'état de cycle n'est calculé
ici — la fenêtre des lignes peut donc manquer une partie du
domaine transcritique, non couvert.

**Statuts**

« error » si le fluide est inconnu, le diagramme invalide ou les
bornes incohérentes ; aucun nombre fabriqué dans ce cas.

**Références**

``r718_cycles.props.backend_for_fluid`` (seul accès CoolProp).
<!-- GENERATED:end -->
