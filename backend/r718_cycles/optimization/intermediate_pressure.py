"""Optimisation de la pression intermédiaire des cycles à deux étages.

Objectif : maximiser le COP sur ``P_int_Pa`` pour ``two_stage_flash_tank``
et ``two_stage_intercooler``, strictement entre P_evap et P_cond. La
variable optimisée est ln(P_int) ; tous les autres paramètres sont fixés
par l'appelant. SciPy est confiné à ce module ; aucun pandas.

Méthode (déterministe) : balayage grossier de 25 points en ln(P) — le
point 13 est exactement la moyenne géométrique — seules les évaluations
``ok`` sont gardées ; puis recherche bornée (méthode « bounded » de
SciPy) sur le bracket des voisins du meilleur point de grille, plus le
candidat de frontière de faisabilité du cycle intercooler. Les points
infaisables sont exclus, jamais transformés en COP fictif.
"""

from __future__ import annotations

import math
import numbers
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

from scipy.optimize import minimize_scalar

from r718_cycles.cycles import TOPOLOGIES
from r718_cycles.cycles.common import conditions_problem, triple_point_problem
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

SUPPORTED_CYCLES = ("two_stage_flash_tank", "two_stage_intercooler")
N_GRID = 25
GEOMETRIC_INDEX = 12  # 0-based: grid has 25 interior points over 26 intervals
_LOG_INSET = 1e-12  # keeps edge brackets strictly inside the open bounds


@dataclass(frozen=True)
class IntermediatePressureOptimum:
    """Résultat de l'optimisation de la pression intermédiaire.

Rôle :
    À utiliser pour récupérer l'optimum calculé (P_int, COP, gain
    sur la moyenne géométrique) et le Result complet correspondant.
    Les champs numériques sont None sauf si le statut est ok, hormis
    le COP de référence quand il est disponible.
Entrées (unités) :
    ``topology_id``/``status``/``reason`` ; optimum ``P_int_optimum_Pa``
    (Pa), ``cop_optimum``/``cop_geometric_mean`` (1),
    ``relative_gain_vs_geometric_mean`` (1) ; ``n_evaluations`` (1),
    ``converged`` (bool), ``result`` (Result complet à l'optimum) ;
    bornes ``P_evap_Pa``/``P_cond_Pa`` (Pa) ;
    ``at_feasibility_boundary`` (bool, cas intercooler).

Sorties (unités) :
    Même objet immuable ; champs numériques None sauf si ``status`` vaut ok
    (le COP à la moyenne géométrique peut exister même sans optimum).

Équations :
    Définis par ``optimize_P_int`` (objectif, grille et candidats ci-dessous).

Hypothèses :
    ``at_feasibility_boundary`` n'est vrai que si le candidat retenu est le
    point de frontière Tsat(P_int) = T_int_out_K du cycle intercooler.

Limites :
    Ne porte ni la courbe complète ni les autres paramètres (dans ``result``).

Statuts :
    ``ok`` avec candidat valide ; ``infeasible`` si moins de 3 points de
    grille sont ok ; ``out_of_domain`` sous le point triple ;
    ``converged`` reflète le succès de SciPy sur le point retenu.

Références :
    TODO: à compléter après vérification des sources.
"""

    topology_id: str
    status: Status
    reason: str | None
    P_int_optimum_Pa: float | None
    cop_optimum: float | None
    cop_geometric_mean: float | None
    relative_gain_vs_geometric_mean: float | None
    n_evaluations: int
    converged: bool
    result: Result | None
    P_evap_Pa: float | None = None
    P_cond_Pa: float | None = None
    at_feasibility_boundary: bool = False


def optimize_P_int(
    cycle_id: str,
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> IntermediatePressureOptimum:
    """Maximise le COP sur P_int_Pa pour un cycle à deux étages.

Rôle :
    À utiliser pour dimensionner la pression intermédiaire d'un
    cycle à deux étages quand le choix de P_int est la question :
    l'objectif est le COP électrique, les autres paramètres sont
    figés. Le résultat distingue l'optimum affiné, la frontière de
    faisabilité éventuelle et le meilleur point de grille.
Entrées (unités) :
    ``cycle_id`` (two_stage_flash_tank ou two_stage_intercooler) ;
    ``conditions`` (K, W) ; ``params`` (mapping : eta_is requis, et
    pour l'intercooler T_int_out_K/T_sink_K fixés par l'appelant ;
    toute clé P_int_Pa est remplacée par la recherche) ; ``backend``
    optionnel.

Sorties (unités) :
    ``IntermediatePressureOptimum`` : optimum P_int_Pa (Pa), COP à
    l'optimum et à la moyenne géométrique (1), gain relatif (1),
    nombre d'évaluations (1), drapeau de convergence, Result complet.

Équations :
    Objectif : maximiser COP(ln P_int) par minimize_scalar « bounded »
    sur le bracket des voisins du meilleur point de grille (tolérance
    xatol 1e-10 en ln(P)) ; grille de 25 points en ln(P) entre P_evap
    et P_cond (point 13 = moyenne géométrique) ; candidats comparés :
    point affiné SciPy, frontière de faisabilité intercooler
    Psat(T_int_out_K) si dans les bornes, meilleur point de grille.
    Points non-ok exclus comme candidats (valeur interne +infini,
    jamais un COP rapporté) ; aucun titre de séparateur n'intervient ici.

Hypothèses :
    Recherche déterministe (aucun aléatoire) ; les autres paramètres sont
    figés pendant l'optimisation ; le COP à la moyenne géométrique
    vient du point 13 de la grille (None s'il est infaisable).
    Garantie : l'optimum retenu ne peut pas être inférieur au meilleur
    point de grille ni à la moyenne géométrique quand elle est faisable
    (les candidats sont comparés avant la sélection).

Limites :
    Affinage seulement autour du meilleur point de grille : un objectif
    multimodal pourrait donc faire manquer un optimum situé ailleurs.
    Seuls les deux cycles à deux étages sont optimisés ; objectif = COP
    électrique (pas l'exergie) ; tous les autres paramètres sont figés.

Statuts :
    Ne lève jamais pour la physique : ``infeasible`` si < 3 points de
    grille ok (raison avec les comptages par statut) ;
    ``out_of_domain`` sous le point triple ou hors domaine backend.
    ``ValueError`` pour un cycle_id non supporté, ``TypeError`` pour
    des paramètres faux typés (erreurs de programmation).

Références :
    TODO: à compléter après vérification des sources.
"""
    if cycle_id not in SUPPORTED_CYCLES:
        raise ValueError(
            f"optimize_P_int supports {SUPPORTED_CYCLES}, got cycle_id={cycle_id!r}"
        )
    run = TOPOLOGIES[cycle_id].run
    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND

    def _empty(status: Status, reason: str, n_evaluations: int = 0) -> IntermediatePressureOptimum:
        return IntermediatePressureOptimum(
            topology_id=cycle_id,
            status=status,
            reason=reason,
            P_int_optimum_Pa=None,
            cop_optimum=None,
            cop_geometric_mean=None,
            relative_gain_vs_geometric_mean=None,
            n_evaluations=n_evaluations,
            converged=False,
            result=None,
        )

    problem = conditions_problem(conditions)
    if problem is not None:
        return _empty("infeasible", problem)
    domain_problem = triple_point_problem(conditions)
    if domain_problem is not None:
        return _empty("out_of_domain", domain_problem)

    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
    except PropertyDomainError as exc:
        return _empty("out_of_domain", str(exc))
    if not (math.isfinite(p_evap) and math.isfinite(p_cond) and p_cond > p_evap > 0.0):
        return _empty(
            "infeasible",
            f"invalid pressure bounds P_evap={p_evap!r}, P_cond={p_cond!r}",
        )

    cache: dict[float, Result] = {}
    n_evaluations = 0

    def evaluate(p_int: float) -> Result:
        nonlocal n_evaluations
        key = float(p_int)
        if key not in cache:
            n_evaluations += 1
            trial = dict(params)
            trial["P_int_Pa"] = key
            cache[key] = run(conditions, trial)
        return cache[key]

    log_lo, log_hi = math.log(p_evap), math.log(p_cond)
    grid_p = [
        math.exp(log_lo + i * (log_hi - log_lo) / (N_GRID + 1)) for i in range(1, N_GRID + 1)
    ]
    grid_results = [evaluate(p) for p in grid_p]
    # Le point 13 de la grille est la moyenne géométrique par construction.
    geo_result = grid_results[GEOMETRIC_INDEX]
    cop_geo = geo_result.cop if geo_result.status == "ok" else None

    ok_points = [
        (idx, p, res)
        for idx, (p, res) in enumerate(zip(grid_p, grid_results, strict=True))
        if res.status == "ok" and res.cop is not None
    ]
    if len(ok_points) < 3:
        counts = Counter(res.status for res in grid_results)
        return IntermediatePressureOptimum(
            topology_id=cycle_id,
            status="infeasible",
            reason=(
                f"only {len(ok_points)} of {N_GRID} grid points are feasible "
                f"(status counts: {dict(counts)})"
            ),
            P_int_optimum_Pa=None,
            cop_optimum=None,
            cop_geometric_mean=cop_geo,
            relative_gain_vs_geometric_mean=None,
            n_evaluations=n_evaluations,
            converged=False,
            result=None,
            P_evap_Pa=p_evap,
            P_cond_Pa=p_cond,
        )

    best_idx, best_grid_p, best_grid_result = max(ok_points, key=lambda item: item[2].cop)  # type: ignore[arg-type]

    # --- Affinage borné en ln(P_int) autour du meilleur point de grille -------
    def _objective(log_p: float) -> float:
        res = evaluate(math.exp(log_p))
        if res.status != "ok" or res.cop is None:
            return math.inf  # excluded from the optimum, never a fake COP
        return -res.cop

    lo_log = math.log(grid_p[best_idx - 1]) if best_idx > 0 else log_lo + _LOG_INSET
    hi_log = (
        math.log(grid_p[best_idx + 1])
        if best_idx < len(grid_p) - 1
        else log_hi - _LOG_INSET
    )
    converged = False
    scipy_candidate: tuple[float, Result] | None = None
    try:
        opt = minimize_scalar(
            _objective, bounds=(lo_log, hi_log), method="bounded", options={"xatol": 1e-10}
        )
        p_scipy = math.exp(float(opt.x))
        res_scipy = evaluate(p_scipy)
        if res_scipy.status == "ok" and res_scipy.cop is not None:
            scipy_candidate = (p_scipy, res_scipy)
            converged = bool(opt.success)
    except Exception:  # SciPy failure: fall back to the best grid point below.
        converged = False

    # --- Candidats : point affiné, frontière de faisabilité (2b), meilleure grille ---
    # L'ordre départage les égalités : les candidats affinés/frontière gagnent.
    candidates: list[tuple[str, float, Result]] = []
    if scipy_candidate is not None:
        candidates.append(("optimum", scipy_candidate[0], scipy_candidate[1]))
    if cycle_id == "two_stage_intercooler":
        t_int = params.get("T_int_out_K")
        if isinstance(t_int, numbers.Real) and not isinstance(t_int, bool) and math.isfinite(float(t_int)):
            try:
                p_boundary = props.saturation_pressure(float(t_int))
            except PropertyDomainError:
                p_boundary = math.nan
            if math.isfinite(p_boundary) and p_evap < p_boundary < p_cond:
                res_boundary = evaluate(p_boundary)
                if res_boundary.status == "ok" and res_boundary.cop is not None:
                    candidates.append(("boundary", p_boundary, res_boundary))
    candidates.append(("grid", best_grid_p, best_grid_result))

    kind, p_opt, res_opt = max(candidates, key=lambda item: item[2].cop)  # type: ignore[arg-type]
    cop_opt = res_opt.cop
    relative_gain = (
        cop_opt / cop_geo - 1.0
        if (cop_opt is not None and cop_geo is not None and cop_geo != 0.0)
        else None
    )
    return IntermediatePressureOptimum(
        topology_id=cycle_id,
        status="ok",
        reason=None,
        P_int_optimum_Pa=p_opt,
        cop_optimum=cop_opt,
        cop_geometric_mean=cop_geo,
        relative_gain_vs_geometric_mean=relative_gain,
        n_evaluations=n_evaluations,
        converged=converged,
        result=res_opt,
        P_evap_Pa=p_evap,
        P_cond_Pa=p_cond,
        at_feasibility_boundary=(kind == "boundary"),
    )


__all__ = ["IntermediatePressureOptimum", "SUPPORTED_CYCLES", "optimize_P_int"]
