# r718_cycles.cycles.common

Module : `backend/r718_cycles/cycles/common.py`

<!-- GENERATED:begin -->
## `def model_inactive_warnings(params: Mapping[str, object], *, has_compressor: bool = False, has_ejector: bool = False) -> tuple[str, ...]`

Agrège les avertissements de paramètres inactifs des modèles actifs.

À utiliser par chaque cycle lors de la construction de son ``Result`` pour collecter les avertissements sur les paramètres inactifs des modèles de compresseur et d'éjecteur sélectionnés, sans jamais ignorer silencieusement une entrée fournie.

**Entrées (unités)**

```text
``params`` (mapping nom -> valeur) ; ``has_compressor`` et ``has_ejector`` (booléens indiquant les composants présents dans la topologie).
```

**Sorties (unités)**

```text
Tuple de chaînes d'avertissement (vide si aucun paramètre inactif n'a été fourni).
```

**Équations**

```text
Aucune : délègue à ``inactive_param_warnings`` sur les ``ParameterSpec`` des modèles concernés.
```

**Hypothèses**

Les registres de modèles exposent leurs sélecteurs et dépendances via ``depends_on`` et ``active_values``.

**Limites**

Ne vérifie que les paramètres portés par les registres de modèles de compresseur et d'éjecteur.

**Statuts**

Aucun statut propre : les chaînes retournées sont ajoutées à ``Result.warnings``.

**Références**

TODO: à compléter après vérification des sources.

## `def inactive_param_warnings(specs: tuple[ParameterSpec, ...], params: Mapping[str, object]) -> tuple[str, ...]`

Signale tout paramètre inactif fourni pour les sélecteurs actifs (contrat 1.1).

À utiliser pour détecter tout paramètre fourni dans ``params`` dont le sélecteur ``depends_on`` ne figure pas dans ``active_values``, afin d'émettre un avertissement explicite dans ``Result.warnings`` et de ne jamais ignorer silencieusement une entrée.

**Entrées (unités)**

```text
``specs`` (tuple de ``ParameterSpec``) ; ``params`` (mapping nom -> valeur fournie par l'appelant).
```

**Sorties (unités)**

```text
Tuple de chaînes d'avertissement nommant chaque paramètre inactif présent et la valeur du sélecteur.
```

**Équations**

```text
Aucune : test d'appartenance de la valeur résolue du sélecteur à ``active_values``.
```

**Hypothèses**

En l'absence du sélecteur dans ``params``, sa valeur par défaut déclarée dans ``specs`` est utilisée.

**Limites**

Ne modifie pas ``params`` et ne rejette aucun type : seuls les avertissements sont produits.

**Statuts**

Aucun statut propre : avertissements destinés à ``Result.warnings``.

**Références**

TODO: à compléter après vérification des sources.

## `def check_param_types(params: Mapping[str, object], allow_none: frozenset[str] = frozenset()) -> None`

Contrôle de type des paramètres d'un cycle.

À utiliser en tête de chaque cycle, avant toute physique, pour transformer une valeur non numérique en erreur de programmation explicite plutôt qu'en échec silencieux. Les paramètres explicitement optionnels (valeur None autorisée) passent sans contrôle de type.

**Entrées (unités)**

```text
``params`` (mapping nom -> valeur, sans unité) ; ``allow_none`` (frozenset de noms tolérant la valeur None).
```

**Sorties (unités)**

```text
``None`` si tout passe ; sinon ``TypeError`` nommant le paramètre fautif.
```

**Équations**

```text
Aucune : test booléen ou ``numbers.Real`` sur chaque valeur.
```

**Hypothèses**

Les booléens sont refusés bien qu'entiers en Python ; les types des autres paramètres sont supposés ensuite vérifiés par les appelants.

**Limites**

Ne juge ni bornes ni faisabilité : seuls les types sont contrôlés ici.

**Statuts**

``TypeError`` (erreur de programmation) ; aucun statut Result propre.

**Références**

TODO: à compléter après vérification des sources.

## `def eta_problem(params: Mapping[str, float]) -> str | None`

Raison d'infaisabilité du rendement isentropique eta_is.

À utiliser par les cycles à compresseur pour convertir l'absence ou l'invalidité de eta_is en raison d'infaisabilité rapportée dans le Result, jamais en exception. Le rendement est un paramètre requis sans valeur par défaut (règle du projet : aucune valeur inventée).

**Entrées (unités)**

```text
``params`` (mapping ; ``eta_is`` sans dimension, dans (0, 1]).
```

**Sorties (unités)**

```text
Chaîne de raison si eta_is est absent, non fini ou hors (0, 1] ; ``None`` sinon.
```

**Équations**

```text
Aucune : test d'appartenance à l'intervalle (0, 1].
```

**Hypothèses**

Appartenance ouverte en 0 : un rendement nul n'a pas de sens physique.

**Limites**

Ne vérifie pas les autres paramètres du cycle.

**Statuts**

Raison destinée à un ``Result(status="infeasible")`` chez l'appelant.

**Références**

TODO: à compléter après vérification des sources.

## `def conditions_problem(conditions: Conditions) -> str | None`

Raison d'infaisabilité des conditions communes d'un cycle.

À utiliser par chaque cycle pour vérifier les conditions d'entrée communes (chaleur frigorifique positive, écart évaporateur-condenseur) avant tout appel aux propriétés. Une condition défaillante devient une raison infeasible, ce qui permet aux balayages de traverser les points impossibles sans planter.

**Entrées (unités)**

```text
``conditions`` : T_evap_K et T_cond_K [K], Q_evap_W [W] (positif requis).
```

**Sorties (unités)**

```text
Chaîne de raison si Q_evap_W <= 0 ou T_cond_K <= T_evap_K ; ``None`` sinon.
```

**Équations**

```text
Aucune : comparaisons directes des conditions.
```

**Hypothèses**

La vérification du point triple est séparée (``triple_point_problem``).

**Limites**

Ne juge pas la faisabilité thermodynamique fine (pincements, titres).

**Statuts**

Raison destinée à un ``Result(status="infeasible")`` chez l'appelant.

**Références**

TODO: à compléter après vérification des sources.

## `def triple_point_problem(conditions: Conditions) -> str | None`

Raison hors domaine sous le point triple de l'eau.

À utiliser par chaque cycle juste après les conditions, parce que CoolProp extrapole silencieusement les propriétés de saturation sous le point triple au lieu d'échouer. La garde explicite rend l'échec visible en statut out_of_domain avec une raison.

**Entrées (unités)**

```text
``conditions`` : T_evap_K [K] comparée à ``TRIPLE_POINT_K`` (273.16 K).
```

**Sorties (unités)**

```text
Chaîne de raison si T_evap_K est sous le point triple ; ``None`` sinon.
```

**Équations**

```text
CoolProp extrapole les saturations sous le point triple (vérifié à 250 K) au lieu de lever : la comparaison ci-dessus est la seule garde.
```

**Hypothèses**

Borne lue dans la constante du module (273.16 K, valeur du backend).

**Limites**

Ne couvre que l'évaporateur ; les températures intermédiaires plus hautes héritent de la même garde par construction des cycles.

**Statuts**

Raison destinée à un ``Result(status="out_of_domain")`` chez l'appelant.

**Références**

TODO: à compléter après vérification des sources.

## `def parameters_used_dict(conditions: Conditions, params: Mapping[str, object]) -> dict[str, float | None]`

Conditions et paramètres réellement utilisés d'un Result.

À utiliser pour construire le champ parameters_used d'un Result, qu'il soit ok ou non, afin que chaque résultat porte les conditions et paramètres réellement employés. Les valeurs non numériques sont omises silencieusement car leur rejet relève de check_param_types.

**Entrées (unités)**

```text
``conditions`` (T_evap_K, T_cond_K [K] ; Q_evap_W [W] ; T_source_K [K ou None]) ; ``params`` (mapping nom -> object).
```

**Sorties (unités)**

```text
Dict nom -> float ou None : les quatre conditions, plus chaque paramètre numérique (float) ou None explicite.
```

**Équations**

```text
Aucune : recopie et conversion float des valeurs réelles.
```

**Hypothèses**

Les opérations booléennes sont omises ; None est conservé tel quel.

**Limites**

Ne complète aucun défaut du registre : seuls les paramètres fournis et effectivement présents sont étalés.

**Statuts**

Aucun statut propre : sert les Result ok comme non-ok.

**Références**

TODO: à compléter après vérification des sources.

## `def failure_result(topology_id: str, conditions: Conditions, params: Mapping[str, object], status: Status, reason: str) -> Result`

Result non-ok sans aucun nombre substitué.

À utiliser par les cycles pour tout retour non-ok : il garantit la règle « jamais un nombre inventé » en mettant tous les champs numériques à None et en laissant les points d'état vides. La raison et les paramètres utilisés restent présents pour le diagnostic.

**Entrées (unités)**

```text
``topology_id`` (str) ; ``conditions`` (K, W) ; ``params`` (mapping) ; ``status`` (infeasible, out_of_domain ou not_converged) ; ``reason`` (str).
```

**Sorties (unités)**

```text
``Result`` avec statut et raison donnés, COP/puissances/débits/duties à None, aucun point d'état, paramètres utilisés étalés.
```

**Équations**

```text
Aucune : construction du Result d'échec (règle 5).
```

**Hypothèses**

Les listes par étage restent vides (défauts du Result).

**Limites**

Ne tente aucune valeur de repli ni aucun calcul partiel.

**Statuts**

Le statut est fourni par l'appelant ; jamais ``ok`` ici.

**Références**

TODO: à compléter après vérification des sources.

## `def to_state_point(point_id: int, label: str, state: FluidState, role: str = '') -> StatePoint`

Conversion d'un FluidState en StatePoint du contrat.

À utiliser par les cycles pour convertir un FluidState du backend de propriétés en StatePoint du contrat, en recopiant les champs SI et le rôle stable. L'identifiant et le rôle sont fournis par l'appelant : la numérotation contiguë relève du cycle.

**Entrées (unités)**

```text
``point_id`` (entier) ; ``label`` (str) ; ``state`` (FluidState : T_K [K], P_Pa [Pa], h [J/kg], s [J/(kg K)], rho [kg/m3], x [1 ou None]) ; ``role`` (str, défaut vide).
```

**Sorties (unités)**

```text
``StatePoint`` du contrat avec les mêmes valeurs SI et le rôle fourni.
```

**Équations**

```text
Aucune : recopie champ à champ du FluidState.
```

**Hypothèses**

Le titre x reste None hors saturation (sentinelle du backend traduite en amont).

**Limites**

Ne calcule ni ne valide aucune propriété : le backend a déjà répondu.

**Statuts**

Aucun statut propre : la conversion est totale.

**Références**

TODO: à compléter après vérification des sources.

## `def parse_n_stages(params: Mapping[str, object]) -> tuple[int | None, str | None]`

Validation du paramètre requis n_stages des cascades.

À utiliser par les cascades N-étages pour valider le paramètre n_stages requis avant toute construction de boucle. Un entier manquant, non entier ou inférieur à 1 est une infaisabilité physique rapportée, pas une erreur de programmation.

**Entrées (unités)**

```text
``params`` (mapping ; ``n_stages`` sans dimension, entier >= 1, types supposés déjà vérifiés).
```

**Sorties (unités)**

```text
``(n_stages, None)`` si valide ; ``(None, raison)`` sinon (n_stages entier >= 1).
```

**Équations**

```text
Aucune : ``float(raw).is_integer()`` puis ``int(raw) >= 1``.
```

**Hypothèses**

Les types ont été vérifiés par ``check_param_types`` en amont.

**Limites**

N'impose aucune borne haute : le nombre d'étages est borné par la couche API (garde de ressource), pas ici.

**Statuts**

Raison destinée à un ``Result(status="infeasible")`` chez l'appelant.

**Références**

TODO: à compléter après vérification des sources.

## `def intermediate_pressures(n_stages: int, params: Mapping[str, object], p_evap: float, p_cond: float) -> tuple[list[float] | None, str | None]`

Suite des pressions d'étage d'un cycle N-étages.

À utiliser par les cascades pour obtenir la suite complète des pressions d'étage, par défaut géométrique (rapport égal par étage) ou entièrement imposée par les clés P_int_k_Pa. Toute surcharge partielle, hors plage ou non croissante est refusée avec une raison plutôt qu'ignorée.

**Entrées (unités)**

```text
``n_stages`` (entier >= 1) ; ``params`` (mapping ; clés optionnelles ``P_int_1_Pa``..``P_int_{N-1}_Pa`` [Pa]) ; ``p_evap`` et ``p_cond`` [Pa].
```

**Sorties (unités)**

```text
``([P_0, ..., P_N], None)`` en Pa (N+1 pressions, strictement croissantes de p_evap à p_cond) ; ``(None, raison)`` sinon.
```

**Équations**

```text
Défaut géométrique : P_k = exp(ln P_evap + k·(ln P_cond − ln P_evap)/N). Surcharge : les N−1 clés doivent toutes être présentes, strictement croissantes entre les deux saturations.
```

**Hypothèses**

Types supposés vérifiés en amont ; une clé P_int_* inattendue est infeasible plutôt qu'ignorée.

**Limites**

N = 1 donne [p_evap, p_cond] sans pression intermédiaire.

**Statuts**

Raison destinée à un ``Result(status="infeasible")`` chez l'appelant.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
