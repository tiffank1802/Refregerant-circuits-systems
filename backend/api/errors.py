"""Enveloppe d'erreur de l'API HTTP.

Toute réponse non-2xx a le corps ``{"error": {"code", "message", "field"}}``.
Les statuts physiques (``infeasible``, ``out_of_domain``, ``not_converged``)
ne sont PAS des erreurs : ils sont HTTP 200 avec ``result.status``.
Les erreurs sont des problèmes de requête (4xx), un dépassement de délai
(504) ou un échec inattendu (500).
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("r718.api")


class ApiError(Exception):
    """Problème de requête rapporté dans l'enveloppe d'erreur.

    Rôle :
        À utiliser dans la couche HTTP pour signaler un problème de
        requête (topologie inconnue, paramètre hors bornes, délai
        dépassé) sous forme d'exception transportant code, message
        et champ fautif. Les statuts physiques ne transitent jamais
        par cette exception.
    Entrées (unités) :
        ``status_code`` (1) ; ``code`` (str) ; ``message`` (str) ;
        ``field`` (str ou None, chemin du champ fautif).

    Sorties (unités) :
        Exception transportant ces quatre valeurs vers les handlers.

    Équations :
        Aucune.

    Hypothèses :
        Le champ est un nom de champ du contrat, jamais une valeur physique.

    Limites :
        Ne porte ni corps de requête ni en-têtes.

    Statuts :
        Convertie par les handlers installés en réponse JSON d'erreur.

    Références :
        TODO: à compléter après vérification des sources.
    """

    def __init__(
        self, status_code: int, code: str, message: str, field: str | None = None
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field = field


def error_body(code: str, message: str, field: str | None = None) -> dict[str, object]:
    """Construit le corps JSON d'une réponse d'erreur.

Rôle :
    À utiliser pour construire le corps JSON uniforme de toute
    réponse d'erreur non-2xx. Le champ vaut null quand aucun champ
    précis n'est en cause (404, 500, délai dépassé).
Entrées (unités) :
    ``code`` (str) ; ``message`` (str) ; ``field`` (str ou None).

Sorties (unités) :
    Dict ``{"error": {code, message, field}}`` prêt pour JSONResponse.

Équations :
    Aucune : assemblage du dict d'enveloppe.

Hypothèses :
    Le champ null signifie « pas de champ précis » (404, 500, timeout).

Limites :
    Ne formate ni ne traduit les messages (ils sont en anglais, littéraux du contrat).

Statuts :
    Aucune exception propre.

Références :
    TODO: à compléter après vérification des sources.
"""
    return {"error": {"code": code, "message": message, "field": field}}


def install_error_handlers(app: FastAPI) -> None:
    """Convertit tous les échecs en enveloppe d'erreur.

Rôle :
    À utiliser au démarrage pour convertir tous les échecs HTTP en
    enveloppe d'erreur unique. L'exception inattendue est
    journalisée avec sa trace complète et répondue en 500 générique,
    sans jamais masquer les statuts physiques qui restent en 200.
Entrées (unités) :
    ``app`` (application FastAPI à équiper).

Sorties (unités) :
    None : handlers ApiError, validation, HTTP et inattendu installés.

Équations :
    Validation : premier problème rapporté (code validation_error, champ = loc joint).

Hypothèses :
    L'exception inattendue est journalisée (trace complète) et répondue en 500 générique.

Limites :
    Ne masque jamais les statuts physiques, qui ne passent pas par ces handlers.

Statuts :
    Aucune exception propre.

Références :
    TODO: à compléter après vérification des sources.
"""

    @app.exception_handler(ApiError)
    async def _api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.code, exc.message, exc.field),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(part) for part in first.get("loc", ())) or None
        message = str(first.get("msg", "invalid request"))
        return JSONResponse(
            status_code=422, content=error_body("validation_error", message, field)
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "not_found" if exc.status_code == 404 else "http_error"
        return JSONResponse(
            status_code=exc.status_code, content=error_body(code, str(exc.detail))
        )

    @app.exception_handler(Exception)
    async def _unexpected(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unexpected error: %s", exc)
        return JSONResponse(
            status_code=500, content=error_body("internal_error", "internal server error")
        )


__all__ = ["ApiError", "error_body", "install_error_handlers"]
