"""Journalisation structurée des requêtes HTTP (une ligne JSON par requête).

Logger ``r718.api`` : méthode, chemin, statut, durée, et les champs que les
endpoints attachent à ``request.state.log_fields`` (topologie, statut
physique, cache). Jamais de corps, d'en-têtes ou de chaîne de requête.
"""

import json
import logging
import time
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import FastAPI
from starlette.responses import Response

LOGGER_NAME = "r718.api"


class JsonLogMiddleware(BaseHTTPMiddleware):
    """Intergiciel de journalisation JSON des requêtes.

    Rôle :
        À utiliser pour produire exactement une ligne de journal
        JSON par requête HTTP, utile au diagnostic local. Aucun
        corps, en-tête ou paramètre de requête n'est jamais écrit,
        et les exceptions sont relancées après journalisation.
    Entrées (unités) :
        Requête entrante (méthode, chemin) ; ``call_next`` du framework.
        Les endpoints peuvent attacher ``request.state.log_fields`` (dict).

    Sorties (unités) :
        Réponse inchangée ; exactement un enregistrement JSON par requête
        (INFO, ou ERROR avec le nom de l'exception si elle se propage).

    Équations :
        Durée mesurée au compteur monotone ; les cinq clés de base ne sont
        jamais écrasées par les champs extra.

    Hypothèses :
        Aucun corps ni en-tête n'est journalisé (vie privée et volume).

    Limites :
        Ne modifie ni la réponse ni le flux de contrôle (relance les exceptions).

    Statuts :
        Aucune exception propre ajoutée : les exceptions sont relancées après journalisation.

    Références :
        TODO: à compléter après vérification des sources.
    """

    async def dispatch(self, request, call_next) -> Response:
        """Journalise la requête, puis relance la réponse ou l'exception."""
        start = time.perf_counter()
        try:
            response: Response = await call_next(request)
        except Exception as exc:  # noqa: BLE001
            # Charge utile avec le statut 500 et le nom de l'erreur, puis relance.
            payload = {
                "event": "request",
                "method": request.method,
                "path": request.url.path,
                "status": 500,
                "duration_ms": round((time.perf_counter() - start) * 1000, 3),
                "error": exc.__class__.__name__,
            }
            logger = logging.getLogger(LOGGER_NAME)
            logger.error(json.dumps(payload, sort_keys=True, default=str))
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 3)
        payload = {
            "event": "request",
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        }

        # Fusionne les champs extra de log_fields, en ignorant les collisions de clés.
        extra = getattr(request.state, "log_fields", None)
        if isinstance(extra, dict):
            for key in extra:
                if key not in {
                    "event",
                    "method",
                    "path",
                    "status",
                    "duration_ms",
                }:
                    payload[key] = extra[key]

        logger = logging.getLogger(LOGGER_NAME)
        logger.info(json.dumps(payload, sort_keys=True, default=str))
        return response


def install_logging(app: FastAPI) -> None:
    """Installe le journaliseur de requêtes sur l'application.

Rôle :
    À utiliser au démarrage de l'application pour brancher la
    journalisation structurée en tête de la pile d'intergiciels.
    L'installation est ainsi antérieure au CORS et couvre toutes les
    réponses, y compris les erreurs.
Entrées (unités) :
    ``app`` (application FastAPI).

Sorties (unités) :
    None : l'intergiciel est ajouté en tête de la pile.

Équations :
    Aucune.

Hypothèses :
    À installer avant le CORS pour que tout soit journalisé.

Limites :
    Sans effet sur les réponses.

Statuts :
    Aucune exception propre.

Références :
    TODO: à compléter après vérification des sources.
"""
    app.add_middleware(JsonLogMiddleware)


__all__ = ["JsonLogMiddleware", "LOGGER_NAME", "install_logging"]
