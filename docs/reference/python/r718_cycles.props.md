# r718_cycles.props

Module : `backend/r718_cycles/props.py`

<!-- GENERATED:begin -->
## `class PropertyDomainError(ValueError)`

Évaluation de propriété hors du domaine valide du backend.

À utiliser implicitement : toute méthode des backends la lève
quand une propriété est demandée hors domaine. Elle conserve la
description des entrées fautives pour que l'appelant traduise
l'échec en statut out_of_domain avec une raison exploitable,
sans jamais substituer une valeur par défaut.

**Entrées (unités)**

```text
``message`` (str) et ``inputs`` (str, description des entrées).
```

**Sorties (unités)**

```text
Exception ``ValueError`` ; attribut ``inputs`` (str).
```

**Équations**

```text
Aucune.
```

**Hypothèses**

Aucune sur les valeurs : toute entrée peut être signalée.

**Limites**

Ne porte pas la valeur fautive normalisée, seulement sa description.

**Statuts**

Levée par toutes les méthodes du backend hors domaine ; jamais
convertie en valeur par défaut.

**Références**

TODO: à compléter après vérification des sources.

## `class FluidState`

État thermodynamique complet de l'eau (liquide ou vapeur) en un point.

Conteneur immuable des propriétés d'un état ponctuel d'un cycle.

**Entrées (unités)**

```text
``T_K`` (K), ``P_Pa`` (Pa), ``h_J_per_kg`` (J/kg),
``s_J_per_kgK`` (J/(kg K)), ``rho_kg_per_m3`` (kg/m3),
``x`` (1, ou None hors du dôme).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen) en SI.
```

**Équations**

```text
Aucune : valeurs lues par le backend.
```

**Hypothèses**

État d'équilibre homogène défini par deux propriétés indépendantes.

**Limites**

``x`` est None en monophasique (surchauffe ou liquide sous-refroidi).

**Statuts**

Aucun : simple conteneur, la validité est établie par le backend.

**Références**

TODO: à compléter après vérification des sources.

## `class PropertyBackend(Protocol)`

Interface que tout backend de fluide doit fournir (règle de portabilité).

Contrat unique d'accès aux propriétés, indépendant du backend
(CoolProp aujourd'hui ; IF97 ou tabulé plus tard).

**Entrées (unités)**

```text
Méthodes par paire : deux clés CoolProp (par exemple ``"P"``/``"T"``,
``"P"``/``"H"``, ``"P"``/``"S"``, ``"P"``/``"Q"``, ``"T"``/``"Q"``) et
leurs valeurs dans les unités du contrat (K, Pa, J/kg, J/(kg K), 1).
```

**Sorties (unités)**

```text
Voir chaque méthode : état complet (SI), h (J/kg), s (J/(kg K)),
p (Pa), T (K), rho (kg/m3), qualité (1 ou None), pressions et
températures de saturation (Pa, K), vitesse du son (m/s),
températures du point triple et critique (K).
```

**Équations**

```text
Aucune dans le protocole : chaque méthode délègue au backend sur une
paire valide.
```

**Hypothèses**

Toute implémentation respecte les mêmes conventions d'unités et la
convention de titre (None hors du dôme).

**Limites**

Les domaines valides dépendent du backend (par exemple l'extrapolation
CoolProp sous le point triple n'est pas du contrat). La vitesse du son
n'est définie qu'en phase gazeuse (``PropertyDomainError`` sinon, y
compris en diphasique). La garde du point triple (températures
>= 273,16 K) est appliquée par les cycles, pas par le backend :
``saturation_pressure`` peut extrapoler en dessous du point triple.

**Statuts**

Les implémentations lèvent ``PropertyDomainError`` hors domaine ou
pour une entrée non numérique/non finie ; jamais de valeur inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def state(self, key1: str, value1: float, key2: str, value2: float) -> FluidState`

État complet depuis une paire valide..

À utiliser pour obtenir l'état complet en une seule notion
d'état : c'est la lecture de référence des cycles, qui en
déduisent toutes les autres propriétés si besoin. La paire
d'entrée choisie doit être physiquement complète pour l'état
visé.

**Entrées (unités)**

```text
``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).
```

**Sorties (unités)**

```text
``FluidState`` complet (K, Pa, J/kg, J/(kg K), kg/m3, titre 1 ou None).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def h(self, key1: str, value1: float, key2: str, value2: float) -> float`

Enthalpie massique depuis une paire valide..

À utiliser quand seule l'enthalpie est nécessaire (par exemple
une détente isentropique ou un bilan) : un seul appel au backend
plutôt qu'un état complet. La paire choisie doit définir l'état
de façon univoque.

**Entrées (unités)**

```text
``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).
```

**Sorties (unités)**

```text
Enthalpie massique (J/kg).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def s(self, key1: str, value1: float, key2: str, value2: float) -> float`

Entropie massique depuis une paire valide..

À utiliser quand seule l'entropie est nécessaire, notamment dans
les recherches de racine sur s(P, h) où un appel mono-sortie
suffit. La paire choisie doit définir l'état de façon univoque.

**Entrées (unités)**

```text
``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).
```

**Sorties (unités)**

```text
Entropie massique (J/(kg K)).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def p(self, key1: str, value1: float, key2: str, value2: float) -> float`

Pression depuis une paire valide..

À utiliser quand seule la pression est nécessaire, par exemple
pour inverser une saturation. La paire choisie doit définir
l'état de façon univoque.

**Entrées (unités)**

```text
``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).
```

**Sorties (unités)**

```text
Pression (Pa).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def T(self, key1: str, value1: float, key2: str, value2: float) -> float`

Température depuis une paire valide..

À utiliser quand seule la température est nécessaire, par
exemple pour convertir un état (P, h) en température affichable.
La paire choisie doit définir l'état de façon univoque.

**Entrées (unités)**

```text
``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).
```

**Sorties (unités)**

```text
Température (K).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def rho(self, key1: str, value1: float, key2: str, value2: float) -> float`

Masse volumique depuis une paire valide..

À utiliser quand seule la densité est nécessaire, notamment pour
les sections d'écoulement et les débits volumiques. La paire
choisie doit définir l'état de façon univoque.

**Entrées (unités)**

```text
``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).
```

**Sorties (unités)**

```text
Masse volumique (kg/m3).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def quality(self, key1: str, value1: float, key2: str, value2: float) -> float | None`

Titre de vapeur depuis une paire valide..

À utiliser pour savoir si un état est dans le dôme et à quel
titre : le résultat None signale un état monophasique
(surchauffé ou liquide), jamais un nombre inventé. La paire
choisie doit définir l'état de façon univoque.

**Entrées (unités)**

```text
``key1``/``value1`` et ``key2``/``value2`` : paire valide et ses valeurs (unités du contrat).
```

**Sorties (unités)**

```text
Titre (1 dans le dôme, None en monophasique).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def saturation_pressure(self, T_K: float) -> float`

Pression de saturation à température donnée..

À utiliser pour passer d'une température de saturation à sa
pression, par exemple pour fixer les pressions d'évaporateur et
de condenseur d'un cycle. Attention : ce backend extrapole sous
le point triple au lieu d'échouer.

**Entrées (unités)**

```text
``T_K`` (K).
```

**Sorties (unités)**

```text
Pression de saturation (Pa).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def saturation_temperature(self, P_Pa: float) -> float`

Température de saturation à pression donnée..

À utiliser pour passer d'une pression de saturation à sa
température, par exemple pour contrôler une température
d'aspiration ou lever une ambiguïté de phase. Attention :
extrapolation possible sous le point triple côté CoolProp.

**Entrées (unités)**

```text
``P_Pa`` (Pa).
```

**Sorties (unités)**

```text
Température de saturation (K).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def sound_speed(self, key1: str, value1: float, key2: str, value2: float) -> float`

Vitesse du son depuis une paire valide..

À utiliser uniquement pour un nombre de Mach en entrée
monophasique d'un compresseur : les états diphasiques sont
refusés parce que le son y dépend de la répartition des phases.
Pour une vapeur saturée, appeler avec (P, Q=1) plutôt que (P, T)
au bord du dôme.

**Entrées (unités)**

```text
``key1``/``value1`` et ``key2``/``value2`` : paire (P, T), (P, Q), (P, H) ou (P, S) et ses valeurs.
```

**Sorties (unités)**

```text
Vitesse du son (m/s), monophasique seulement (PT : phase gaz vérifiée).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def triple_point_temperature(self) -> float`

Température du point triple de l'eau..

À utiliser comme borne basse des propriétés liquide-vapeur : les
cycles s'en servent pour renvoyer out_of_domain en dessous,
plutôt que de faire confiance à une extrapolation. La valeur est
lue dans le backend, jamais recopiée en dur par les appelants.

**Entrées (unités)**

```text
Aucune entrée.
```

**Sorties (unités)**

```text
Température du point triple (K).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

### `def critical_temperature(self) -> float`

Température critique de l'eau..

À utiliser comme borne haute des courbes de saturation (par
exemple l'endpoint de la courbe d'eau du frontend). La valeur
est lue dans le backend, jamais recopiée en dur.

**Entrées (unités)**

```text
Aucune entrée.
```

**Sorties (unités)**

```text
Température critique (K).
```

**Équations**

```text
Aucune : lecture directe par le backend via une paire valide.
```

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

**Statuts**

PropertyDomainError si l'entrée est non numérique/non finie ou hors
domaine ; jamais de valeur par défaut inventée.

**Références**

TODO: à compléter après vérification des sources.

## `def coolprop_fluid_names() -> list[str]`

Liste triée des fluides purs CoolProp (noms canoniques, sans alias).

Énumérer le référentiel fermé des fluides purs reconnus par la
version installée de CoolProp, pour alimenter le sélecteur de
fluide du Studio sans qu'aucun autre module n'appelle CoolProp.

**Entrées (unités)**

```text
Aucune.
```

**Sorties (unités)**

```text
Noms canoniques des fluides purs (chaînes), triés par ordre
alphabétique croissant.
```

**Équations**

```text
Aucune : lecture directe de la table des fluides de CoolProp.
```

**Hypothèses**

Les noms renvoyés sont ceux que ``PropsSI`` et ``AbstractState``
acceptent tels quels pour ce fluide.

**Limites**

Les mélanges pré-mélangés de CoolProp (pseudo-fluides) n'y figurent
pas : seuls les fluides purs y sont listés, ce qui borne le domaine
du sélecteur aux états à un seul constituant.

**Statuts**

Aucun statut physique : la fonction retourne toujours la liste,
jamais de valeur inventée.

**Références**

Documentation CoolProp, ``FluidsList`` (liste des fluides purs).

## `def backend_for_fluid(name: str) -> CoolPropBackend`

Backend CoolProp sur le fluide ``name`` (nom ou alias accepté).

Construire le backend de propriétés du fluide demandé à partir de
son nom ou de l'un de ses alias CoolProp, en canonisant le nom vers
la forme officielle utilisée dans tous les appels ultérieurs.

**Entrées (unités)**

```text
``name`` (chaîne) : nom canonique ou alias CoolProp du fluide pur
(par exemple « R290 » pour le propane, « water » pour l'eau).
```

**Sorties (unités)**

```text
``CoolPropBackend`` prêt à l'emploi, dont l'attribut ``fluid``
porte le nom canonique résolu.
```

**Équations**

```text
Aucune en propre : la résolution d'alias interroge la table des
alias de CoolProp et le backend délègue ensuite à ``PropsSI``.
```

**Hypothèses**

Le fluide demandé est un fluide pur présent dans la table CoolProp
de la version installée.

**Limites**

Tout nom inconnu ou vide lève ``PropertyDomainError``
immédiatement : aucun fluide de repli n'est jamais substitué
silencieusement à celui demandé.

**Statuts**

``PropertyDomainError`` si le nom est invalide ou inconnu de
CoolProp ; jamais de backend sur un autre fluide que celui nommé.

**Références**

Documentation CoolProp, ``get_fluid_param_string`` (alias) et
``FluidsList`` (noms canoniques).

## `class CoolPropBackend`

Backend CoolProp (corrélation interne de l'eau de CoolProp).

Implémente ``PropertyBackend`` via ``PropsSI`` avec cache par sortie ;
seul module du paquet à importer CoolProp.

**Entrées (unités)**

```text
Celles du protocole (paires valides en unités SI).
```

**Sorties (unités)**

```text
Celles du protocole (SI).
```

**Équations**

```text
Aucune en propre : les corrélations sont celles de CoolProp ; les
appels mono-sortie évitent de recalculer les autres propriétés.
```

**Hypothèses**

Celles du protocole, plus les domaines de validité de CoolProp.

**Limites**

Extrapolation silencieuse sous le point triple pour les saturations
(les cycles protègent ce point) ; vitesse du son refusée en diphasique.

**Statuts**

``PropertyDomainError`` sur toute entrée non numérique/non finie, tout
échec CoolProp et tout résultat non fini.

**Références**

TODO: à compléter après vérification des sources.

### `def state(self, key1: str, value1: float, key2: str, value2: float) -> FluidState`

État complet via les appels mono-sortie (voir le protocole).

### `def h(self, key1: str, value1: float, key2: str, value2: float) -> float`

Enthalpie massique (voir le protocole).

### `def s(self, key1: str, value1: float, key2: str, value2: float) -> float`

Entropie massique (voir le protocole).

### `def p(self, key1: str, value1: float, key2: str, value2: float) -> float`

Pression (voir le protocole).

### `def T(self, key1: str, value1: float, key2: str, value2: float) -> float`

Température (voir le protocole).

### `def rho(self, key1: str, value1: float, key2: str, value2: float) -> float`

Masse volumique (voir le protocole).

### `def quality(self, key1: str, value1: float, key2: str, value2: float) -> float | None`

Titre converti (voir le protocole et la convention du module).

### `def saturation_pressure(self, T_K: float) -> float`

Pression de saturation via (T, Q=0) — voir la limite point triple du module.

### `def saturation_temperature(self, P_Pa: float) -> float`

Température de saturation via (P, Q=0).

### `def sound_speed(self, key1: str, value1: float, key2: str, value2: float) -> float`

Vitesse du son par AbstractState ; PT refuse toute phase non gazeuse.

### `def triple_point_temperature(self) -> float`

Température du point triple lue dans CoolProp (Ttriple).

### `def critical_temperature(self) -> float`

Température critique lue dans CoolProp (Tcrit).

## `def connection_properties(fluid: object, T_K: object, p_Pa: object, h_J_per_kg: object = None) -> dict[str, float | str | None]`

Propriétés dérivées d'un point d'état de connexion fluide.

Pour l'affichage Studio, calculer depuis ``(T, p)`` — qui fixent
l'état d'un fluide pur — les propriétés que TESPy ne rapporte pas
directement : masse volumique, énergie interne, chaleurs
spécifiques, viscosité, conductivité, vitesse du son, nombre de
Prandtl et phase. Chaque propriété est isolée : un échec CoolProp
ou un résultat non fini donne ``None`` pour cette clé seule.

**Entrées (unités)**

```text
``fluid`` : nom d'un fluide pur CoolProp (ou alias), ou
composition à un seul constituant ``{nom: fraction}`` ;
``T_K`` (K) et ``p_Pa`` (Pa) : température et pression du point ;
``h_J_per_kg`` (J/kg, optionnel) : enthalpie du point, qui fixe
l'état diphasique quand ``(T, p)`` seul est indéterminé.
```

**Sorties (unités)**

```text
Dictionnaire des clés ``CONNECTION_PROPERTY_KEYS`` : ``rho``
(kg/m3), ``u`` (J/kg), ``cp`` et ``cv`` (J/(kg K)), ``mu``
(Pa s), ``k`` (W/(m K)), ``a`` (m/s), ``Pr`` (sans unité),
``phase`` (chaîne lisible) ; ``None`` quand la propriété n'est
pas définie en ce point.
```

**Équations**

```text
Aucune en propre : chaque valeur est la sortie CoolProp
correspondante évaluée sur le fluide, mise en cache par
``_props_si_cached`` ; la paire essayée est ``(P, H)`` quand
l'enthalpie est fournie (elle fixe aussi le diphasique), sinon
``(T, P)`` — repli sur l'autre paire en cas d'échec ; la phase
traduit l'indice CoolProp ``Phase`` via ``_PHASE_NAMES``
(indices inconnus : ``None``).
```

**Hypothèses**

Le point provient d'une résolution convergée ; pour un fluide
pur, ``(p, h)`` suffit à fixer l'état, y compris en diphasique.

**Limites**

Les mélanges (plusieurs constituants) ne sont pas évalués :
toutes les clés valent ``None`` plutôt qu'une valeur approchée.
La vitesse du son peut être indéfinie en diphasique selon le
backend ; chaque clé dégradée indépendamment.

**Statuts**

Aucun statut physique : la fonction retourne toujours le
dictionnaire complet, jamais de valeur inventée ; les composantes
non définies valent ``None``.

**Références**

Documentation CoolProp, sorties ``D``, ``U``, ``C``, ``CVMASS``,
``V``, ``L``, ``A``, ``PRANDTL`` et indice ``Phase``.
<!-- GENERATED:end -->
