# api.settings

Module : `backend/api/settings.py`

<!-- GENERATED:begin -->
## `class Settings`

Réglages du processus de l'API, surchargeables par l'environnement.

À utiliser au démarrage du processus pour fixer les limites
opérationnelles de l'API (délai, cache, gardes de ressources,
dossier des cartes). Ces réglages n'influencent aucun résultat
physique et restent surchargeables par l'environnement.
Limites et emplacements de l'API, surchargeables par l'environnement

**Entrées (unités)**

```text
``request_timeout_s`` (s) ; ``cache_size`` (1, entrées) ;
``max_compare_items`` (1) ; ``max_n_stages`` (1, garde de ressource) ;
``max_saturation_points`` (1) ; ``maps_dir`` (chemin des cartes JSON) ;
``cors_allow_e2b_app`` (1, activation explicite des origines e2b.app,
désactivée par défaut).
```

**Sorties (unités)**

```text
Même objet immuable (dataclass frozen) ; ``from_env`` lit
R718_API_TIMEOUT_S, R718_API_CACHE_SIZE, R718_API_MAX_N_STAGES,
R718_API_CORS_ALLOW_E2B_APP et R718_MAPS_DIR.
```

**Équations**

```text
Aucune : valeurs par défaut explicites, jamais de physique.
```

**Hypothèses**

Le dossier de cartes est un chemin local ; absent = liste vide côté API.

**Limites**

Ne valide pas les variables d'environnement (une valeur non numérique
lève l'erreur standard de conversion au démarrage).

**Statuts**

Aucun statut propre : construction au démarrage du processus.

**Références**

TODO: à compléter après vérification des sources.

### `def from_env(cls) -> Settings`

Construit les réglages depuis l'environnement, avec repli sur les défauts.
<!-- GENERATED:end -->
