"""Application FastAPI de l'API v1 des cycles R718 (fabrique ``create_app``).

Lancement local depuis ``backend/`` ::

    uv run uvicorn api.app:create_app --factory --reload

Documentation interactive : ``/api/v1/docs`` ; OpenAPI :
``/api/v1/openapi.json``. Serveur prévu pour un usage local : CORS limité
aux origines localhost, aucune authentification. Les cartes de sélection
sont précalculées hors ligne par ``scripts/build_maps.py`` ; le serveur ne
lance jamais de balayage.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.errors import install_error_handlers
from api.logging_mw import install_logging
from api.routes_maps import router as maps_router
from api.routes_meta import router as meta_router
from api.routes_modeler import router as modeler_router
from api.routes_simulate import router as simulate_router
from api.routes_water import router as water_router
from api.schemas_http import ErrorResponse
from api.service import SimulationService
from api.settings import Settings

API_PREFIX = "/api/v1"
LOCALHOST_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
# Motif étendu aux origines e2b.app, uniquement si l'exploitant active
# explicitement R718_API_CORS_ALLOW_E2B_APP (désactivé par défaut).
_CORS_ORIGIN_REGEX_WITH_E2B = (
    r"^https?://((localhost|127\.0\.0\.1)(:\d+)?|([a-z0-9-]+\.)?e2b\.app)$"
)
_ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    404: {"model": ErrorResponse, "description": "Unknown topology, preset or map"},
    422: {"model": ErrorResponse, "description": "Invalid request"},
    504: {"model": ErrorResponse, "description": "Computation exceeded the request timeout"},
}


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construit l'application FastAPI v1 complète.

Rôle :
    Assemble routeurs, enveloppe d'erreur, journalisation, CORS local,
    délai de requête et cache de simulation, sous le préfixe /api/v1.

Entrées (unités) :
    ``settings`` (Settings ou None = environnement). Les autres valeurs
    sont celles du contrat v1.0, portées par les modèles de schemas.

Sorties (unités) :
    Application FastAPI prête à servir (voir /api/v1/docs).

Équations :
    Aucune : assemblage uniquement.

Hypothèses :
    Le processus sert le code du dépôt ; le commit git affiché par
    /health est celui du dépôt au démarrage (mis en cache).

Limites :
    Usage local mono-processus : cache en mémoire, pas d'authentification,
    aucun balayage à la demande (cartes précalculées servies telles quelles).
    CORS : origines localhost seules, sauf si ``R718_API_CORS_ALLOW_E2B_APP``
    est explicitement activée, auquel cas les origines e2b.app sont aussi
    admises.

Statuts :
    Les statuts physiques restent dans les réponses 200 ; les erreurs de
    requête/timeout passent par l'enveloppe d'erreur installée ici.

Références :
    TODO: à compléter après vérification des sources.
"""
    resolved = settings if settings is not None else Settings.from_env()
    app = FastAPI(
        title="R718 cycles API",
        version="1.1",
        description=(
            "Water (R718) refrigeration cycles: simulation, comparison criteria, "
            "circuit graphs and precomputed selection maps. SI units everywhere; "
            "see docs/contract.md. Physics statuses other than 'ok' are HTTP 200."
        ),
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        redoc_url=None,
    )
    app.state.settings = resolved
    app.state.service = SimulationService(resolved.cache_size)
    install_error_handlers(app)
    install_logging(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=(
            _CORS_ORIGIN_REGEX_WITH_E2B
            if resolved.cors_allow_e2b_app
            else LOCALHOST_ORIGIN_REGEX
        ),
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
        expose_headers=["X-Cache"],
    )
    for router in (meta_router, simulate_router, water_router, maps_router, modeler_router):
        app.include_router(router, prefix=API_PREFIX, responses=_ERROR_RESPONSES)
    return app


__all__ = ["API_PREFIX", "LOCALHOST_ORIGIN_REGEX", "create_app"]
