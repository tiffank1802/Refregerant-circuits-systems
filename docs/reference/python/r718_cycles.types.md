# r718_cycles.types

Module : `backend/r718_cycles/types.py`

<!-- GENERATED:begin -->
## `class Conditions`

Conditions de fonctionnement partagées par tous les cycles.

Conteneur immuable des conditions communes, entré par l'utilisateur.

**Entrées (unités)**

```text
``T_evap_K`` (K), ``T_cond_K`` (K), ``Q_evap_W`` (W) : requis ;
``T_source_K`` (K ou None) : température de source motrice éventuelle,
inutilisée par les cycles électriques purs (recopiée en résultats).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen), champs en float finis (SI).
```

**Équations**

```text
Aucune ; la faisabilité physique est jugée par chaque cycle.
```

**Hypothèses**

Les températures sont celles des saturations évaporateur/condenseur ;
``Q_evap_W`` est le duty frigorifique requis (> 0 pour un résultat ok).

**Limites**

Ne valide pas la faisabilité physique (voir le module) ; ne convertit
pas d'unités (``from_celsius`` est un constructeur de confort).

**Statuts**

``TypeError``/``ValueError`` si un champ est d'un type faux, un
booléen, ou non fini (erreur de programmation uniquement).

**Références**

TODO: à compléter après vérification des sources.

### `def from_celsius(cls, t_evap_c: float, t_cond_c: float, q_evap_w: float, t_source_c: float | None = None) -> Conditions`

Construit des Conditions depuis des températures en °C.

Constructeur de confort pour tests et affichages (conversion unique ici).

**Entrées (unités)**

```text
``t_evap_c``, ``t_cond_c``, ``t_source_c`` (°C, ce dernier optionnel) ;
``q_evap_w`` (W).
```

**Sorties (unités)**

```text
``Conditions`` en SI (K, W) : °C + 273,15, duty inchangé.
```

**Équations**

```text
T(K) = T(°C) + 273,15 pour chaque température fournie.
```

**Hypothèses**

La conversion est exacte par définition de l'échelle Celsius.

**Limites**

N'applique aucune validation physique supplémentaire.

**Statuts**

``TypeError``/``ValueError`` si une entrée n'est pas un nombre fini.

**Références**

TODO: à compléter après vérification des sources.

## `class StatePoint`

Un point d'état numéroté d'un cycle (SI).

Décrit un état du cycle pour les bilans, le graphe et les diagrammes.

**Entrées (unités)**

```text
``index`` (1) : rang contigu à partir de 1 ; ``role`` (str) :
identifiant stable, unique dans le résultat ; ``label`` (str) ;
``T_K`` (K), ``P_Pa`` (Pa), ``h_J_per_kg`` (J/kg),
``s_J_per_kgK`` (J/(kg K)), ``rho_kg_per_m3`` (kg/m3) ;
``x`` (1 ou None hors du dôme).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen), unités ci-dessus.
```

**Équations**

```text
Aucune : valeurs produites par le cycle via le backend de propriétés.
```

**Hypothèses**

Les points sont numérotés contigu de 1 à N (règle du projet) ; l'ordre
de boucle est documenté par chaque module de cycle.

**Limites**

``x`` est None en monophasique ; aucun débit massique ici (il se
déduit des rôles côté sérialisation, voir docs/contract.md).

**Statuts**

Aucun : simple conteneur produit par les cycles.

**Références**

TODO: à compléter après vérification des sources.

## `class Result`

Structure de résultat uniforme renvoyée par tous les cycles.

Porte le statut, les performances et les points d'état d'un cycle,
sans jamais masquer un échec derrière un nombre par défaut.

**Entrées (unités)**

```text
``topology_id``/``status``/``reason``/``warnings``/``cop_basis`` ;
``cop`` (1), ``electric_power_W`` (W), ``thermal_input_power_W`` (W),
``mass_flow_kg_per_s`` (kg/s), ``condenser_duty_W`` (W),
``suction_volume_flow_m3_per_s`` (m3/s), ``pressure_ratio`` (1),
``discharge_temperature_K`` (K) ; listes par étage (rapports 1,
températures K, débits volumiques m3/s, duties W) ;
``state_points`` ; ``parameters_used`` ; ``warnings`` ;
``stage_intercooler_duties_W`` (W) ; ``intercooler_duty_W`` (W ou None) ;
``diagnostics`` (scalaires du cycle, unités propres à chaque clé) ;
extensions ultérieures (rétrocompatibles).
```

**Sorties (unités)**

```text
Même objet immuable ; en statut non-ok, les champs numériques sont
None et ``state_points`` est vide.
```

**Équations**

```text
Celles de chaque cycle (voir son module) ; les bilans de masse et
d'énergie se referment sur ces champs (tests à 1e-6).
```

**Hypothèses**

``mass_flow_kg_per_s`` est le débit d'évaporateur (primaire) ;
les champs par étage sont alignés sur les étages de compression.

**Limites**

Pas de champ pour les puissances compresseur/pompe séparées (voir
``diagnostics`` des cycles concernés) ni pour les aires éjecteur.

**Statuts**

``ok`` = calcul complet ; ``not_converged``, ``infeasible``,
``out_of_domain`` = échec expliqué par ``reason``, sans nombre inventé.

**Références**

TODO: à compléter après vérification des sources.

### `def COP(self) -> float | None`

Alias de ``cop`` avec la casse conventionnelle (COP).

Expose le COP sous le nom usuel COP (contrat JSON).

**Entrées (unités)**

```text
Aucune (propriété de ``Result``).
```

**Sorties (unités)**

```text
``cop`` (1 ou None), inchangé.
```

**Équations**

```text
Aucune : simple alias.
```

**Hypothèses**

``cop`` est déjà calculé par le cycle.

**Limites**

Ne dit rien de la base (voir ``cop_basis``).

**Statuts**

None quand le cycle est en échec.

**Références**

TODO: à compléter après vérification des sources.

## `class ParameterSpec`

Métadonnées d'un paramètre de cycle éditable par l'utilisateur.

Décrit un paramètre pour l'API et l'interface (nom, unité, bornes).

**Entrées (unités)**

```text
``name`` (str) ; ``unit`` (str) ; ``minimum``/``maximum``/``default``
(nombres dans l'unité du paramètre, ou None) ; ``description`` (str).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen).
```

**Équations**

```text
Aucune.
```

**Hypothèses**

``default is None`` signifie « requis, sans valeur inventée » pour les
paramètres physiques (règle du projet) ; les défauts définitoires
(par ex. une surchauffe nulle) sont explicites dans la description.

**Limites**

Ne porte ni groupe ni indicateur « illustrative » : ces métadonnées
d'interface sont ajoutées dans ``api/topology.py``.

**Statuts**

Aucun validation ici ; les cycles jugent les valeurs reçues.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
