# api.errors

Module : `backend/api/errors.py`

<!-- GENERATED:begin -->
## `class ApiError(Exception)`

Problème de requête rapporté dans l'enveloppe d'erreur.

À utiliser dans la couche HTTP pour signaler un problème de
requête (topologie inconnue, paramètre hors bornes, délai
dépassé) sous forme d'exception transportant code, message
et champ fautif. Les statuts physiques ne transitent jamais
par cette exception.

**Entrées (unités)**

```text
``status_code`` (1) ; ``code`` (str) ; ``message`` (str) ;
``field`` (str ou None, chemin du champ fautif).
```

**Sorties (unités)**

```text
Exception transportant ces quatre valeurs vers les handlers.
```

**Équations**

```text
Aucune.
```

**Hypothèses**

Le champ est un nom de champ du contrat, jamais une valeur physique.

**Limites**

Ne porte ni corps de requête ni en-têtes.

**Statuts**

Convertie par les handlers installés en réponse JSON d'erreur.

**Références**

TODO: à compléter après vérification des sources.

## `def error_body(code: str, message: str, field: str | None = None) -> dict[str, object]`

Construit le corps JSON d'une réponse d'erreur.

À utiliser pour construire le corps JSON uniforme de toute
réponse d'erreur non-2xx. Le champ vaut null quand aucun champ
précis n'est en cause (404, 500, délai dépassé).

**Entrées (unités)**

```text
``code`` (str) ; ``message`` (str) ; ``field`` (str ou None).
```

**Sorties (unités)**

```text
Dict ``{"error": {code, message, field}}`` prêt pour JSONResponse.
```

**Équations**

```text
Aucune : assemblage du dict d'enveloppe.
```

**Hypothèses**

Le champ null signifie « pas de champ précis » (404, 500, timeout).

**Limites**

Ne formate ni ne traduit les messages (ils sont en anglais, littéraux du contrat).

**Statuts**

Aucune exception propre.

**Références**

TODO: à compléter après vérification des sources.

## `def install_error_handlers(app: FastAPI) -> None`

Convertit tous les échecs en enveloppe d'erreur.

À utiliser au démarrage pour convertir tous les échecs HTTP en
enveloppe d'erreur unique. L'exception inattendue est
journalisée avec sa trace complète et répondue en 500 générique,
sans jamais masquer les statuts physiques qui restent en 200.

**Entrées (unités)**

```text
``app`` (application FastAPI à équiper).
```

**Sorties (unités)**

```text
None : handlers ApiError, validation, HTTP et inattendu installés.
```

**Équations**

```text
Validation : premier problème rapporté (code validation_error, champ = loc joint).
```

**Hypothèses**

L'exception inattendue est journalisée (trace complète) et répondue en 500 générique.

**Limites**

Ne masque jamais les statuts physiques, qui ne passent pas par ces handlers.

**Statuts**

Aucune exception propre.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
