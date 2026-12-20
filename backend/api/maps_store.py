"""Lecture des cartes de sélection précalculées (JSON seulement, aucun calcul).

L'API sert les fichiers tels quels ; elle ne lance jamais de balayage.
Les cartes sont produites hors ligne par ``scripts/build_maps.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from api.errors import ApiError
from api.schemas_http import MapEntryOut, MapIndexOut

_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

__all__ = ["list_maps", "load_map"]


def _entry_from_data(name: str, data: dict[str, Any]) -> MapEntryOut:
    """Build a :class:`MapEntryOut` from a parsed map payload."""
    prov = data.get("provenance")
    prov_dict = prov if isinstance(prov, dict) else {}

    criterion = prov_dict.get("criterion")
    scenario = prov_dict.get("scenario")
    illustrative = prov_dict.get("illustrative")

    constraint_set: str | None = None
    raw_constraints = prov_dict.get("constraint_set")
    if isinstance(raw_constraints, dict):
        raw_name = raw_constraints.get("name")
        if isinstance(raw_name, str):
            constraint_set = raw_name

    return MapEntryOut(
        name=name,
        criterion=criterion if isinstance(criterion, str) else None,
        scenario=scenario if isinstance(scenario, str) else None,
        constraint_set=constraint_set,
        parsimonious=prov_dict.get("parsimony_tol") is not None,
        illustrative=illustrative if isinstance(illustrative, bool) else None,
    )


def list_maps(maps_dir: Path) -> MapIndexOut:
    """Liste les cartes précalculées disponibles dans un dossier.

Rôle :
    À utiliser pour découvrir quelles cartes de sélection
    précalculées sont servables par l'API. La lecture est purement
    déclarative : aucun fichier n'est créé, modifié ou recalculé.
Entrées (unités) :
    ``maps_dir`` (Path) : dossier des fichiers JSON de cartes.

Sorties (unités) :
    ``MapIndexOut`` : existence du dossier (bool) et une entrée par
    carte valide (nom, critère, scénario, ensemble de contraintes,
    drapeau parcimonieux, drapeau illustrative).

Équations :
    index.json est exclu ; les fichiers illisibles ou non-objet sont ignorés.

Hypothèses :
    La provenance de chaque carte est lue dans son champ « provenance ».

Limites :
    Ne crée ni ne modifie aucun fichier.

Statuts :
    Aucune exception propre : dossier absent => liste vide avec exists=False.

Références :
    TODO: à compléter après vérification des sources.
"""
    if not maps_dir.is_dir():
        return MapIndexOut(maps_dir_exists=False, maps=[])

    entries: list[MapEntryOut] = []
    for path in sorted(maps_dir.glob("*.json")):
        if path.name == "index.json":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        entries.append(_entry_from_data(path.stem, data))
    return MapIndexOut(maps_dir_exists=True, maps=entries)


def load_map(maps_dir: Path, name: str) -> dict[str, Any]:
    """Charge une carte précalculée par son nom.

Rôle :
    À utiliser pour servir une carte précalculée par son nom,
    provenance comprise. Le nom est validé avant tout accès au
    disque afin d'empêcher tout chemin sortant du dossier des
    cartes.
Entrées (unités) :
    ``maps_dir`` (Path) ; ``name`` (str, nom de fichier sans extension,
    caractères alphanumériques, « . », « - », « _ » uniquement).

Sorties (unités) :
    Le dict JSON de la carte, inchangé (clés du schéma de cartes).

Équations :
    Aucune : lecture et parsing JSON du fichier nommé.

Hypothèses :
    « index » et tout nom avec « .. » sont refusés avant tout accès disque.

Limites :
    Ne modifie aucun fichier ; ne recalcule rien.

Statuts :
    ``ApiError`` 404 unknown_map si le nom est invalide, absent, ou si le
    fichier n'est pas un objet JSON valide.

Références :
    TODO: à compléter après vérification des sources.
"""
    if not _NAME_RE.match(name) or ".." in name or name == "index":
        raise ApiError(404, "unknown_map", f"unknown map {name!r}", field="name")

    path = maps_dir / f"{name}.json"
    if not path.is_file():
        raise ApiError(404, "unknown_map", f"unknown map {name!r}", field="name")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ApiError(404, "unknown_map", f"unknown map {name!r}", field="name") from exc

    if not isinstance(data, dict):
        raise ApiError(404, "unknown_map", f"unknown map {name!r}", field="name")
    return data
