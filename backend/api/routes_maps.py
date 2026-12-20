"""Routes HTTP servant les cartes de sélection précalculées."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from api.maps_store import list_maps, load_map
from api.schemas_http import MapIndexOut

router = APIRouter(tags=["maps"])

__all__ = ["router"]


# Rôle : Liste les cartes précalculées disponibles.
#     La route ne calcule rien elle-même et délègue au service et au cœur physique.
# Entrées (unités) :
#     Aucun paramètre (le dossier vient de la configuration du service).
# Sorties (unités) :
#     MapIndexOut pour la liste ; le dict JSON de la carte pour un nom.
# Équations :
#     Aucune : lecture de fichiers précalculés (voir api/maps_store.py).
# Hypothèses :
#     Les fichiers sont ceux produits hors ligne par scripts/build_maps.py.
# Limites :
#     Aucun calcul à la demande : une carte absente n'est pas générée.
# Statuts :
#     404 unknown_map si le nom est inconnu ou invalide.
# Références :
#     TODO: à compléter après vérification des sources
@router.get("/maps", response_model=MapIndexOut)
def get_maps(request: Request) -> MapIndexOut:
    """List the available precomputed selection maps."""
    return list_maps(request.app.state.settings.maps_dir)


# Rôle : Sert une carte précalculée par son nom, avec sa provenance.
#     La route ne calcule rien elle-même et délègue au service et au cœur physique.
# Entrées (unités) :
#     ``name`` (str, nom de fichier sans extension) en paramètre de chemin.
# Sorties (unités) :
#     MapIndexOut pour la liste ; le dict JSON de la carte pour un nom.
# Équations :
#     Aucune : lecture de fichiers précalculés (voir api/maps_store.py).
# Hypothèses :
#     Les fichiers sont ceux produits hors ligne par scripts/build_maps.py.
# Limites :
#     Aucun calcul à la demande : une carte absente n'est pas générée.
# Statuts :
#     404 unknown_map si le nom est inconnu ou invalide.
# Références :
#     TODO: à compléter après vérification des sources
@router.get("/maps/{name}")
def get_map(request: Request, name: str) -> dict[str, Any]:
    """Return one precomputed selection map by name."""
    return load_map(request.app.state.settings.maps_dir, name)
