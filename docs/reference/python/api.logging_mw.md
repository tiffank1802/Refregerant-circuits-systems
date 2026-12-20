# api.logging_mw

Module : `backend/api/logging_mw.py`

<!-- GENERATED:begin -->
## `class JsonLogMiddleware(BaseHTTPMiddleware)`

Intergiciel de journalisation JSON des requêtes.

À utiliser pour produire exactement une ligne de journal
JSON par requête HTTP, utile au diagnostic local. Aucun
corps, en-tête ou paramètre de requête n'est jamais écrit,
et les exceptions sont relancées après journalisation.

**Entrées (unités)**

```text
Requête entrante (méthode, chemin) ; ``call_next`` du framework.
Les endpoints peuvent attacher ``request.state.log_fields`` (dict).
```

**Sorties (unités)**

```text
Réponse inchangée ; exactement un enregistrement JSON par requête
(INFO, ou ERROR avec le nom de l'exception si elle se propage).
```

**Équations**

```text
Durée mesurée au compteur monotone ; les cinq clés de base ne sont
jamais écrasées par les champs extra.
```

**Hypothèses**

Aucun corps ni en-tête n'est journalisé (vie privée et volume).

**Limites**

Ne modifie ni la réponse ni le flux de contrôle (relance les exceptions).

**Statuts**

Aucune exception propre ajoutée : les exceptions sont relancées après journalisation.

**Références**

TODO: à compléter après vérification des sources.

### `async def dispatch(self, request, call_next) -> Response`

Journalise la requête, puis relance la réponse ou l'exception.

## `def install_logging(app: FastAPI) -> None`

Installe le journaliseur de requêtes sur l'application.

À utiliser au démarrage de l'application pour brancher la
journalisation structurée en tête de la pile d'intergiciels.
L'installation est ainsi antérieure au CORS et couvre toutes les
réponses, y compris les erreurs.

**Entrées (unités)**

```text
``app`` (application FastAPI).
```

**Sorties (unités)**

```text
None : l'intergiciel est ajouté en tête de la pile.
```

**Équations**

```text
Aucune.
```

**Hypothèses**

À installer avant le CORS pour que tout soit journalisé.

**Limites**

Sans effet sur les réponses.

**Statuts**

Aucune exception propre.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
