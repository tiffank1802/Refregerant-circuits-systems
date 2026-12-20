"""Endpoints de description en lecture seule : santé, topologies, presets."""

from __future__ import annotations

import subprocess
from functools import lru_cache
from importlib import metadata

import r718_cycles
from fastapi import APIRouter
from r718_cycles.cycles import TOPOLOGIES

from api.errors import ApiError
from api.presets import PRESETS
from api.schemas import TopologySpecOut
from api.schemas_http import HealthOut, PresetListOut, TopologyListOut
from api.settings import REPO_ROOT
from api.topology import build_topology_spec

API_VERSION = "v1"
router = APIRouter(tags=["meta"])


@lru_cache(maxsize=1)
def _git_commit() -> str | None:
    """Commit git du code exécuté, ou None hors dépôt (mis en cache)."""
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True,
            text=True, timeout=2.0, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    commit = completed.stdout.strip()
    return commit if completed.returncode == 0 and commit else None


# Rôle : Expose l'état du service et les versions qui conditionnent les résultats
#     (contrat, paquet, CoolProp, git).
# Entrées (unités) :
#     Aucun paramètre.
# Sorties (unités) :
#     HealthOut (contrat, statut, versions, commit git ou null).
# Équations :
#     Aucune dans la route : voir le service et le cœur physique.
# Hypothèses :
#     Aucune.
# Limites :
#     Ne calcule rien par elle-même.
# Statuts :
#     Statuts physiques en 200 ; problèmes de requête en 4xx enveloppés ; 504
#     si délai dépassé.
# Références : TODO: à compléter après vérification des sources
@router.get("/health", response_model=HealthOut)
def get_health() -> HealthOut:
    """Liveness and the versions every result depends on."""
    return HealthOut(
        api_version=API_VERSION,
        package_version=r718_cycles.__version__,
        coolprop_version=metadata.version("CoolProp"),
        git_commit=_git_commit(),
    )


# Rôle : Liste toutes les topologies enregistrées avec leurs paramètres.
# Entrées (unités) :
#     Aucun paramètre.
# Sorties (unités) :
#     TopologyListOut (les TopologySpec dans l'ordre du registre).
# Équations :
#     Aucune dans la route : voir le service et le cœur physique.
# Hypothèses :
#     Aucune.
# Limites :
#     Ne calcule rien par elle-même.
# Statuts :
#     Statuts physiques en 200 ; problèmes de requête en 4xx enveloppés ; 504
#     si délai dépassé.
# Références : TODO: à compléter après vérification des sources
@router.get("/topologies", response_model=TopologyListOut)
def get_topologies() -> TopologyListOut:
    """Every registered topology with its parameters."""
    return TopologyListOut(topologies=[build_topology_spec(tid) for tid in TOPOLOGIES])


# Rôle : Décrit une topologie et ses paramètres éditables pour l'interface.
# Entrées (unités) :
#     topology_id (str) en chemin.
# Sorties (unités) :
#     TopologySpecOut de la topologie demandée.
# Équations :
#     Aucune dans la route : voir le service et le cœur physique.
# Hypothèses :
#     Aucune.
# Limites :
#     Ne calcule rien par elle-même.
# Statuts :
#     Statuts physiques en 200 ; problèmes de requête en 4xx enveloppés ; 504
#     si délai dépassé.
# Références : TODO: à compléter après vérification des sources
@router.get("/topologies/{topology_id}", response_model=TopologySpecOut)
def get_topology(topology_id: str) -> TopologySpecOut:
    """One topology with its parameters."""
    if topology_id not in TOPOLOGIES:
        raise ApiError(
            404, "unknown_topology", f"unknown topology {topology_id!r}", field="topology_id"
        )
    return build_topology_spec(topology_id)


# Rôle : Liste les presets illustratifs nommés (valeurs non sourcées).
# Entrées (unités) :
#     Aucun paramètre.
# Sorties (unités) :
#     PresetListOut (presets avec leurs valeurs emballées illustratives).
# Équations :
#     Aucune dans la route : voir le service et le cœur physique.
# Hypothèses :
#     Aucune.
# Limites :
#     Ne calcule rien par elle-même.
# Statuts :
#     Statuts physiques en 200 ; problèmes de requête en 4xx enveloppés ; 504
#     si délai dépassé.
# Références : TODO: à compléter après vérification des sources
@router.get("/presets", response_model=PresetListOut)
def get_presets() -> PresetListOut:
    """Named illustrative presets (none of their values is a literature value)."""
    return PresetListOut(presets=list(PRESETS.values()))


__all__ = ["API_VERSION", "router"]
