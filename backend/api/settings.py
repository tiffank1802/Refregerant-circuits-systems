"""Configuration d'exécution de l'API HTTP (limites de processus, pas de physique).

Les valeurs par défaut sont des limites opérationnelles pour un serveur
local mono-utilisateur ; elles n'influencent aucun résultat physique et
sont surchargeables par variables d'environnement (voir ``Settings.from_env``).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    """Réglages du processus de l'API, surchargeables par l'environnement.

Rôle :
    À utiliser au démarrage du processus pour fixer les limites
    opérationnelles de l'API (délai, cache, gardes de ressources,
    dossier des cartes). Ces réglages n'influencent aucun résultat
    physique et restent surchargeables par l'environnement.
    Limites et emplacements de l'API, surchargeables par l'environnement

Entrées (unités) :
    ``request_timeout_s`` (s) ; ``cache_size`` (1, entrées) ;
    ``max_compare_items`` (1) ; ``max_n_stages`` (1, garde de ressource) ;
    ``max_saturation_points`` (1) ; ``maps_dir`` (chemin des cartes JSON) ;
    ``cors_allow_e2b_app`` (1, activation explicite des origines e2b.app,
    désactivée par défaut).

Sorties (unités) :
    Même objet immuable (dataclass frozen) ; ``from_env`` lit
    R718_API_TIMEOUT_S, R718_API_CACHE_SIZE, R718_API_MAX_N_STAGES,
    R718_API_CORS_ALLOW_E2B_APP et R718_MAPS_DIR.

Équations :
    Aucune : valeurs par défaut explicites, jamais de physique.

Hypothèses :
    Le dossier de cartes est un chemin local ; absent = liste vide côté API.

Limites :
    Ne valide pas les variables d'environnement (une valeur non numérique
    lève l'erreur standard de conversion au démarrage).

Statuts :
    Aucun statut propre : construction au démarrage du processus.

Références :
    TODO: à compléter après vérification des sources.
"""

    request_timeout_s: float = 10.0  # R718_API_TIMEOUT_S
    cache_size: int = 256  # R718_API_CACHE_SIZE (requêtes de simulation identiques)
    max_compare_items: int = 8
    max_n_stages: int = 20  # R718_API_MAX_N_STAGES (garde de ressource, pas de physique)
    max_saturation_points: int = 500
    maps_dir: Path = REPO_ROOT / "output" / "maps"  # R718_MAPS_DIR
    # Origines *.e2b.app : interdites sauf activation explicite (défaut : non).
    cors_allow_e2b_app: bool = False  # R718_API_CORS_ALLOW_E2B_APP

    @classmethod
    def from_env(cls) -> Settings:
        """Construit les réglages depuis l'environnement, avec repli sur les défauts."""
        defaults = cls()
        raw_e2b_flag = os.environ.get("R718_API_CORS_ALLOW_E2B_APP")
        cors_allow_e2b_app = defaults.cors_allow_e2b_app
        if raw_e2b_flag is not None:
            cors_allow_e2b_app = raw_e2b_flag.strip().lower() in ("1", "true", "yes", "on")
        return cls(
            cors_allow_e2b_app=cors_allow_e2b_app,
            request_timeout_s=float(
                os.environ.get("R718_API_TIMEOUT_S", defaults.request_timeout_s)
            ),
            cache_size=int(os.environ.get("R718_API_CACHE_SIZE", defaults.cache_size)),
            max_n_stages=int(os.environ.get("R718_API_MAX_N_STAGES", defaults.max_n_stages)),
            maps_dir=Path(os.environ.get("R718_MAPS_DIR", str(defaults.maps_dir))),
        )


__all__ = ["REPO_ROOT", "Settings"]
