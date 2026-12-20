"""Exécution bloquante de la physique hors boucle d'événements, avec délai.

Un thread Python ne peut pas être interrompu : après un dépassement, la
réponse 504 est envoyée et le calcul se termine en arrière-plan, son
résultat inutilisé.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TypeVar

from starlette.concurrency import run_in_threadpool

from api.errors import ApiError

T = TypeVar("T")


async def run_with_timeout(func: Callable[[], T], timeout_s: float) -> T:
    """Exécute un calcul bloquant dans le thread pool, avec délai de requête.

Rôle :
    À utiliser pour protéger la boucle d'événements contre un calcul
    physique bloquant qui dépasserait le délai de requête. Le fil de
    calcul ne pouvant pas être interrompu, son résultat est
    simplement abandonné après l'envoi du 504.
Entrées (unités) :
    ``func`` (callable sans argument, synchrone) ; ``timeout_s`` (s, > 0).

Sorties (unités) :
    La valeur retournée par ``func`` (génériquement typée).

Équations :
    Attente bornée par asyncio.wait_for sur le thread pool de Starlette.

Hypothèses :
    Le calcul continue après un dépassement, mais sa réponse est abandonnée.

Limites :
    Ne met pas en cache et ne relance pas le calcul.

Statuts :
    ``ApiError`` 504 code timeout si le délai est dépassé ; les autres
    exceptions de ``func`` se propagent inchangées.

Références :
    TODO: à compléter après vérification des sources.
"""
    try:
        return await asyncio.wait_for(run_in_threadpool(func), timeout=timeout_s)
    except TimeoutError as exc:
        raise ApiError(
            504, "timeout", f"computation exceeded the {timeout_s:g} s request timeout"
        ) from exc


__all__ = ["run_with_timeout"]
