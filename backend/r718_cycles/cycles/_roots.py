"""Recherche de racines partagée des cycles éjecteur (balayage log + bissection).

``find_log_roots`` évalue un résidu r(w) sur une grille logarithmique,
encadre les changements de signe entre points valides adjacents et affine
chaque bracket par bissection en ln(w). Fonction pure : le résidu est
fourni par l'appelant (point éjecteur ou fermeture de cycle), les points
invalides (None) sont exclus et ne forment jamais de bracket.

Utilisé par ``ejector_expansion`` et ``ejector_boost`` ; le cycle à jet de
vapeur garde sa propre méthode (voir sa docstring).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class RootScanResult:
    """Résultat d'un balayage de racines en w.

Rôle :
    Porte les racines trouvées, leur nombre et le coût de la recherche.

Entrées (champs, unités) :
    ``roots`` (tuple de float, rapports w sans dimension) ;
    ``n_valid``/``n_scan``/``total_iterations`` (comptages, 1).

Sorties (unités) :
    Même objet immuable (dataclass frozen) ; ``roots`` trié croissant.

Équations :
    Aucune : produit de ``find_log_roots``.

Hypothèses :
    Les racines sont dédoublonnées à 1e-7 près en ln(w).

Limites :
    Une racine située entièrement dans une zone invalide du résidu
    n'est pas détectée (pas de bracket à travers un trou).

Statuts :
    Aucun : conteneur de résultats, y compris vide (aucune racine).

Références :
    TODO: à compléter après vérification des sources.
"""

    roots: tuple[float, ...]
    n_valid: int
    n_scan: int
    total_iterations: int


def find_log_roots(
    residual: Callable[[float], float | None],
    w_min: float = 1e-3,
    w_max: float = 10.0,
    n_scan: int = 40,
    rel_tol: float = 1e-10,
    max_iter: int = 200,
) -> RootScanResult:
    """Cherche toutes les racines d'un résidu en w par balayage + bissection.

Rôle :
    Évalue le résidu sur une grille logarithmique, encadre les changements
    de signe entre points valides adjacents et affine chaque bracket.

Entrées (unités) :
    ``residual`` : fonction w (1, > 0) -> résidu (unité du résidu de
    l'appelant) ou None si le point est exclu ; ``w_min``/``w_max`` (1) ;
    ``n_scan`` (1) ; ``rel_tol`` (1, largeur d'arrêt en ln(w)) ;
    ``max_iter`` (1).

Sorties (unités) :
    ``RootScanResult`` : racines ``w`` (1), points valides et itérations
    de bissection au total (1).

Équations :
    Grille : w_i = exp(ln(w_min) + i·(ln(w_max) − ln(w_min))/(n_scan+1)),
    i = 1..n_scan (la moyenne géométrique est donc un point de grille
    quand n_scan est impair). Bissection en ln(w) jusqu'à largeur
    ``rel_tol`` ou ``max_iter`` itérations par bracket.

Hypothèses :
    Le résidu est continu sur les zones valides ; un point médian invalide
    rétrécit la borne haute (heuristique documentée) ; un résidu nul exact
    sur la grille compte comme une racine et supprime les brackets voisins.

Limites :
    Une racine uniquement dans une zone invalide n'est pas trouvée ;
    les racines plus proches que 1e-7 en ln(w) sont fusionnées.

Statuts :
    Aucun statut propre : les points invalides sont ceux que le résidu
    déclare ``None`` ; l'appelant décide du statut final.

Références :
    TODO: à compléter après vérification des sources.
"""
    # Balayage log : chaque point est évalué une fois ; les invalides sont exclus.
    scan_w = [
        math.exp(math.log(w_min) + i * (math.log(w_max) - math.log(w_min)) / (n_scan + 1))
        for i in range(1, n_scan + 1)
    ]
    scan_r = [residual(w) for w in scan_w]
    n_valid = sum(1 for r in scan_r if r is not None)

    roots_w: list[float] = [w for w, r in zip(scan_w, scan_r, strict=True) if r == 0.0]
    total_iterations = 0
    for i in range(n_scan - 1):
        r_lo, r_hi = scan_r[i], scan_r[i + 1]
        if r_lo is None or r_hi is None or r_lo == 0.0 or r_hi == 0.0:
            continue
        if (r_lo < 0.0) == (r_hi < 0.0):
            continue
        lo, hi = math.log(scan_w[i]), math.log(scan_w[i + 1])
        for _ in range(max_iter):
            total_iterations += 1
            mid = 0.5 * (lo + hi)
            r_mid = residual(math.exp(mid))
            if r_mid is not None and (r_mid < 0.0) == (r_lo < 0.0):
                lo = mid
            else:  # sign change, exact zero, or excluded invalid point
                hi = mid
            if hi - lo <= rel_tol:
                break
        roots_w.append(math.exp(0.5 * (lo + hi)))

    roots_w.sort()
    unique: list[float] = []
    for w in roots_w:
        if not unique or abs(math.log(w / unique[-1])) > 1e-7:
            unique.append(w)
    return RootScanResult(
        roots=tuple(unique),
        n_valid=n_valid,
        n_scan=n_scan,
        total_iterations=total_iterations,
    )


__all__ = ["RootScanResult", "find_log_roots"]
