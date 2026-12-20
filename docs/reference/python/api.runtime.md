# api.runtime

Module : `backend/api/runtime.py`

<!-- GENERATED:begin -->
## `async def run_with_timeout(func: Callable[[], T], timeout_s: float) -> T`

Exécute un calcul bloquant dans le thread pool, avec délai de requête.

À utiliser pour protéger la boucle d'événements contre un calcul
physique bloquant qui dépasserait le délai de requête. Le fil de
calcul ne pouvant pas être interrompu, son résultat est
simplement abandonné après l'envoi du 504.

**Entrées (unités)**

```text
``func`` (callable sans argument, synchrone) ; ``timeout_s`` (s, > 0).
```

**Sorties (unités)**

```text
La valeur retournée par ``func`` (génériquement typée).
```

**Équations**

```text
Attente bornée par asyncio.wait_for sur le thread pool de Starlette.
```

**Hypothèses**

Le calcul continue après un dépassement, mais sa réponse est abandonnée.

**Limites**

Ne met pas en cache et ne relance pas le calcul.

**Statuts**

``ApiError`` 504 code timeout si le délai est dépassé ; les autres
exceptions de ``func`` se propagent inchangées.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
