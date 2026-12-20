# api.maps_store

Module : `backend/api/maps_store.py`

<!-- GENERATED:begin -->
## `def list_maps(maps_dir: Path) -> MapIndexOut`

Liste les cartes précalculées disponibles dans un dossier.

À utiliser pour découvrir quelles cartes de sélection
précalculées sont servables par l'API. La lecture est purement
déclarative : aucun fichier n'est créé, modifié ou recalculé.

**Entrées (unités)**

```text
``maps_dir`` (Path) : dossier des fichiers JSON de cartes.
```

**Sorties (unités)**

```text
``MapIndexOut`` : existence du dossier (bool) et une entrée par
carte valide (nom, critère, scénario, ensemble de contraintes,
drapeau parcimonieux, drapeau illustrative).
```

**Équations**

```text
index.json est exclu ; les fichiers illisibles ou non-objet sont ignorés.
```

**Hypothèses**

La provenance de chaque carte est lue dans son champ « provenance ».

**Limites**

Ne crée ni ne modifie aucun fichier.

**Statuts**

Aucune exception propre : dossier absent => liste vide avec exists=False.

**Références**

TODO: à compléter après vérification des sources.

## `def load_map(maps_dir: Path, name: str) -> dict[str, Any]`

Charge une carte précalculée par son nom.

À utiliser pour servir une carte précalculée par son nom,
provenance comprise. Le nom est validé avant tout accès au
disque afin d'empêcher tout chemin sortant du dossier des
cartes.

**Entrées (unités)**

```text
``maps_dir`` (Path) ; ``name`` (str, nom de fichier sans extension,
caractères alphanumériques, « . », « - », « _ » uniquement).
```

**Sorties (unités)**

```text
Le dict JSON de la carte, inchangé (clés du schéma de cartes).
```

**Équations**

```text
Aucune : lecture et parsing JSON du fichier nommé.
```

**Hypothèses**

« index » et tout nom avec « .. » sont refusés avant tout accès disque.

**Limites**

Ne modifie aucun fichier ; ne recalcule rien.

**Statuts**

``ApiError`` 404 unknown_map si le nom est invalide, absent, ou si le
fichier n'est pas un objet JSON valide.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
