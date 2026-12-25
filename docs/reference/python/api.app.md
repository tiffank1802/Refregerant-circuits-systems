# api.app

Module : `backend/api/app.py`

<!-- GENERATED:begin -->
## `def create_app(settings: Settings | None = None) -> FastAPI`

Construit l'application FastAPI v1 complète.

Assemble routeurs, enveloppe d'erreur, journalisation, CORS local,
délai de requête et cache de simulation, sous le préfixe /api/v1.

**Entrées (unités)**

```text
``settings`` (Settings ou None = environnement). Les autres valeurs
sont celles du contrat v1.0, portées par les modèles de schemas.
```

**Sorties (unités)**

```text
Application FastAPI prête à servir (voir /api/v1/docs).
```

**Équations**

```text
Aucune : assemblage uniquement.
```

**Hypothèses**

Le processus sert le code du dépôt ; le commit git affiché par
/health est celui du dépôt au démarrage (mis en cache).

**Limites**

Usage local mono-processus : cache en mémoire, pas d'authentification,
aucun balayage à la demande (cartes précalculées servies telles quelles).
CORS : origines localhost seules, sauf si ``R718_API_CORS_ALLOW_E2B_APP``
est explicitement activée, auquel cas les origines e2b.app sont aussi
admises.

**Statuts**

Les statuts physiques restent dans les réponses 200 ; les erreurs de
requête/timeout passent par l'enveloppe d'erreur installée ici.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
