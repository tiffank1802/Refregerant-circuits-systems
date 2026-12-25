"""Cycle d'expansion à éjecteur (EERC) avec séparateur.

Le liquide saturé du condenseur se détend dans la tuyère de l'éjecteur
comme débit moteur, entraîne la vapeur de l'évaporateur, et le diffuseur
élève la pression jusqu'à la pression du séparateur P_d. La vapeur saturée
du séparateur est comprimée jusqu'au condenseur ; le liquide saturé est
détendu vers l'évaporateur.

Boucle : 3 -> 4 -> (mélange avec 1) -> 5 -> 6 -> séparateur -> 7 ->
compresseur -> 2 -> condenseur -> 3, et 8 -> 9 -> évaporateur -> 1.

Points d'état (contigus 1..9 ; rôles = identifiants stables du contrat) :

| index | rôle | définition |
|---|---|---|
| 1 | `evap_outlet` | vapeur saturée à P_evap (aspiration) |
| 2 | `comp_discharge` | refoulement compresseur à P_cond |
| 3 | `cond_outlet` | liquide saturé à P_cond (entrée motrice) |
| 4 | `nozzle_exit` | jet moteur détendu à P_evap (interne) |
| 5 | `mixing_section` | état statique mélangé à P_evap (interne) |
| 6 | `ejector_outlet` | sortie du diffuseur à l'arrêt à P_d (diphasique) |
| 7 | `sep_vapor_out` | vapeur saturée à P_d (aspiration compresseur) |
| 8 | `sep_liquid_out` | liquide saturé à P_d |
| 9 | `evap_inlet` | détendeur isenthalpique depuis 8 |

Correspondance avec docs/ejector_model.md : les indices du modèle (m, s, 1, mix, out) sont locaux au composant éjecteur et correspondent aux points du cycle : m -> 3, 1 -> 4, s -> 1, mix -> 5, out -> 6.

Paramètres requis : ``eta_is``, ``eta_nozzle``, ``eta_mix``,
``eta_diffuser`` (1, sans défaut). Voir docs/ejector_model.md §6 (E19).

Hypothèses : modèle éjecteur de ``components/ejector_point.py`` (HEM,
mélange à pression constante, u_s = 0 ; avertissement « flashing ») ;
séparation complète au séparateur (vapeur = m_m, liquide = m_s) ;
sorties saturées ; détendeur isenthalpique ; compresseur à eta_is
constant ; `T_source_K` inutilisé.

Fermeture (E19) : le titre au séparateur doit égaler 1/(1+w). Pour w
donné, le point éjecteur donne P_d et h0_mix, d'où x_sep(w) ; le résidu
r(w) = x_sep(w) - 1/(1+w) est résolu sur (1e-3, 10] par balayage log
(40 points) + bissection en ln(w) (tol. ~1e-10, 200 itér. par racine).
Les points non-ok ou x_sep hors (0, 1) sont exclus, jamais interpolés.
Racines multiples comptées en diagnostics ; COP maximal retenu.

Énergie : ``Q_evap = m_s*(h_1-h_8)`` (h_9 = h_8),
``W = m_m*(h_2-h_7)``, ``Q_cond = m_m*(h_2-h_3)`` ; bilan
``Q_cond = Q_evap + W``. COP électrique ``Q_evap/W``. Les sections sont
en `diagnostics` (mêmes clés que le jet de vapeur) ; le débit volumique
aspiré du compresseur (état 7) est le champ Result.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.components.ejector import EjectorPoint
from r718_cycles.components.ejector_models import resolve_ejector_model
from r718_cycles.cycles._roots import find_log_roots
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    model_inactive_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, Status

TOPOLOGY_ID = "ejector_expansion"
FLASHING_WARNING = "HEM assumed; non-equilibrium flashing not modeled"

_W_MIN, _W_MAX, _N_SCAN = 1e-3, 10.0, 40  # w_max: documented cap (realistic w << 10)
_ROOT_REL_TOL, _ROOT_MAX_ITER = 1e-10, 200  # log(w) width ~ relative tol on w
_NO_ROOT = "no entrainment-ratio root in (1e-3, 10] satisfying separator closure"
_REQUIRED_ETAS = ("eta_is", "eta_nozzle", "eta_mix", "eta_diffuser")


@dataclass
class _Candidate:
    """Racine de fermeture évaluée (point éjecteur + compresseur)."""
    w: float
    point: EjectorPoint
    sep_vapor: FluidState
    sep_liquid: FluidState
    x_sep: float
    comp_discharge: FluidState
    cop: float


def _require(state: FluidState | None) -> FluidState:
    assert state is not None  # present by construction on ok ejector points
    return state


def run_ejector_expansion(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle d'expansion à éjecteur.

Rôle :
    À utiliser pour évaluer le cycle où l'éjecteur remplace le
    détendeur : le liquide condensé se détend dans la tuyère,
    entraîne la vapeur d'évaporateur, puis le séparateur alimente le
    compresseur et l'évaporateur. La fermeture (E19) détermine w ;
    le COP reste électrique (compresseur seul).
Entrées (unités) :
    ``conditions`` (K, W) ; ``params`` : ``eta_is``, ``eta_nozzle``,
    ``eta_mix``, ``eta_diffuser`` (1, requis, sans défaut) ; ``backend``
    optionnel. Aucun paramètre de température de génération ni de pompe.

Sorties (unités) :
    ``Result`` (SI) : COP électrique (1), puissance compresseur (W),
    ``Q_cond`` (W), débits (kg/s) ; dans ``diagnostics`` : w (1), P_d (Pa),
    lift (Pa), x_sep (1), nombre de racines (1), vitesses/sections éjecteur.

Équations :
    Composant éjecteur (E1)-(E12), sections (E13)-(E16), fermeture (E19)
    de docs/ejector_model.md ; bilan ``Q_cond = Q_evap + W`` et identité
    ``w = (hg(P_d) - h_3) / (h_1 - hf(P_d))``.

Hypothèses :
    Celles du module : séparation complète, HEM sur un liquide saturé qui
    se détend (flashing), mélange à pression constante.

Limites :
    Voir le module et docs/ejector_model.md §9 : HEM de flashing,
    col indicatif pour un liquide, pas de blocage du débit aspiré.

Statuts :
    ``infeasible`` si un paramètre requis manque/hors bornes, si Q_evap
    ou W n'est pas positif, si le dimensionnement échoue, ou sans racine
    faisable (la raison donne les points valides et le nombre de racines) ;
    ``out_of_domain`` si T_evap est sous le point triple ou hors domaine
    backend ; ``TypeError`` si un type est faux (programmation).

Références :
    TODO: à compléter après vérification des sources.
"""
    def fail(status: Status, reason: str) -> Result:
        """Construit un Result en échec pour ce cycle."""
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    ej_choice = params.get("ejector_model", 0.0)
    if isinstance(ej_choice, bool) or not isinstance(ej_choice, (int, float)):
        raise TypeError(f"parameter 'ejector_model' must be a real number, got {type(ej_choice).__name__}")
    ej_val = float(ej_choice)
    if not math.isfinite(ej_val) or not ej_val.is_integer() or int(ej_val) not in (0, 1):
        return fail("infeasible", f"ejector_model must be 0 (hem_1d) or 1 (elbel_0d), got {ej_choice!r}")
    if int(ej_val) == 1:
        from r718_cycles.cycles._ejector_expansion_elbel import run_ejector_expansion_elbel

        return run_ejector_expansion_elbel(conditions, params, backend=backend)
    comp_spec, comp_model_reason = resolve_compressor_model(params)
    if comp_model_reason is not None or comp_spec is None:
        return fail("infeasible", comp_model_reason or "invalid compressor_model")
    ej_spec, ej_model_reason = resolve_ejector_model(params)
    if ej_model_reason is not None or ej_spec is None:
        return fail("infeasible", ej_model_reason or "invalid ejector_model")
    if (reason := comp_spec.model.validate_params(params) or ej_spec.model.validate_params(params)) is not None:
        return fail("infeasible", reason)
    if (reason := conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)
        evap_out = props.state("T", conditions.T_evap_K, "Q", 1.0)  # state 1
        cond_out = props.state("T", conditions.T_cond_K, "Q", 0.0)  # state 3
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    cache: dict[float, tuple[EjectorPoint, FluidState | None, FluidState | None, float | None]] = {}

    def evaluate(w: float) -> tuple[EjectorPoint, FluidState | None, FluidState | None, float | None]:
        """(point, sep_vapor, sep_liquid, x_sep); sep/x are None when invalid."""
        if w in cache:
            return cache[w]
        point = ej_spec.model.evaluate_point(
            props, cond_out.h_J_per_kg, p_cond, evap_out.h_J_per_kg, p_evap, w, params
        )
        sep_vapor = sep_liquid = None
        x_sep = None
        if point.status == "ok" and point.P_out_Pa is not None and point.h0_mix_J_per_kg is not None:
            try:
                liquid = props.state("P", point.P_out_Pa, "Q", 0.0)
                vapor = props.state("P", point.P_out_Pa, "Q", 1.0)
                denom = vapor.h_J_per_kg - liquid.h_J_per_kg
                if denom > 0.0:
                    x = (point.h0_mix_J_per_kg - liquid.h_J_per_kg) / denom
                    if 0.0 < x < 1.0:
                        sep_vapor, sep_liquid, x_sep = vapor, liquid, x
            except PropertyDomainError:
                pass
        cache[w] = (point, sep_vapor, sep_liquid, x_sep)
        return cache[w]

    # (E19) Résidu de fermeture : x_sep(w) doit égaler 1/(1+w).
    def residual(w: float) -> float | None:
        x_sep = evaluate(w)[3]
        return None if x_sep is None else x_sep - 1.0 / (1.0 + w)

    scan = find_log_roots(
        residual, w_min=_W_MIN, w_max=_W_MAX, n_scan=_N_SCAN,
        rel_tol=_ROOT_REL_TOL, max_iter=_ROOT_MAX_ITER,
    )
    n_valid = scan.n_valid
    total_iterations = scan.total_iterations
    unique_roots = list(scan.roots)
    n_roots = len(unique_roots)
    if n_roots == 0:
        return fail("infeasible", f"{_NO_ROOT} (valid scan points: {n_valid}/{_N_SCAN}, roots found: 0)")

    # Plusieurs racines possibles : on garde celle de COP maximal.
    candidates: list[_Candidate] = []
    for w in unique_roots:
        point, sep_vapor, sep_liquid, x_sep = evaluate(w)
        if point.status != "ok" or sep_vapor is None or sep_liquid is None or x_sep is None:
            continue
        try:
            comp_out = comp_spec.model.compress(props, sep_vapor, p_cond, params)
        except PropertyDomainError:
            continue
        denom = comp_out.h_J_per_kg - sep_vapor.h_J_per_kg
        if denom > 0.0:
            cop = w * (evap_out.h_J_per_kg - sep_liquid.h_J_per_kg) / denom
            candidates.append(_Candidate(w, point, sep_vapor, sep_liquid, x_sep, comp_out, cop))
    if not candidates:
        return fail("infeasible", f"{_NO_ROOT} (valid scan points: {n_valid}/{_N_SCAN}, "
                                  f"roots found: {n_roots}, but no root gave a feasible compressor state)")
    best = max(candidates, key=lambda c: c.cop)
    point, sep_vapor, sep_liquid = best.point, best.sep_vapor, best.sep_liquid
    p_d = point.P_out_Pa
    assert p_d is not None

    refrigerating_effect = evap_out.h_J_per_kg - sep_liquid.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail("infeasible", f"non-positive refrigerating effect h1-h8 = {refrigerating_effect!r} J/kg")
    m_suction = conditions.Q_evap_W / refrigerating_effect
    m_motive = m_suction / best.w
    electric_power = m_motive * (best.comp_discharge.h_J_per_kg - sep_vapor.h_J_per_kg)
    if electric_power <= 0.0:
        return fail("infeasible", f"non-positive compressor power W = {electric_power!r} W")
    condenser_duty = m_motive * (best.comp_discharge.h_J_per_kg - cond_out.h_J_per_kg)

    sections = ej_spec.model.size_sections(props, point, m_motive, params)
    if sections.status != "ok":
        return fail(sections.status, f"ejector sizing failed: {sections.reason}")
    try:
        evap_inlet = props.state("P", p_evap, "H", sep_liquid.h_J_per_kg)
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    compressor_suction_volume = m_motive / sep_vapor.rho_kg_per_m3
    diagnostics: dict[str, float] = {
        "w_entrainment_ratio": best.w,
        "nozzle_exit_velocity_m_per_s": point.u_motive_m_per_s or 0.0,
        "mixing_velocity_m_per_s": point.u_mix_m_per_s or 0.0,
        "ejector_discharge_pressure_Pa": p_d,
        "throat_area_m2": sections.throat_area_m2 or 0.0,
        "nozzle_exit_area_m2": sections.nozzle_exit_area_m2 or 0.0,
        "mixing_area_m2": sections.mixing_area_m2 or 0.0,
        "nozzle_exit_to_throat_area_ratio": sections.nozzle_exit_to_throat_ratio or 0.0,
        "mixing_to_throat_area_ratio": sections.mixing_to_throat_ratio or 0.0,
        "w_solver_iterations": float(total_iterations),
        "separator_quality": best.x_sep,
        "discharge_to_evap_pressure_ratio": p_d / p_evap,
        "pressure_lift_Pa": p_d - p_evap,
        "n_roots": float(n_roots),
        "ejector_suction_volume_flow_m3_per_s": m_suction / evap_out.rho_kg_per_m3,
    }
    if point.x_nozzle_exit is not None:
        diagnostics["nozzle_exit_quality"] = point.x_nozzle_exit

    elbel_inactive = (
        ("parameter 'eta_elbel' is inactive for ejector_model=0 and was ignored",)
        if "eta_elbel" in params and params["eta_elbel"] is not None
        else ()
    )
    return Result(
        topology_id=TOPOLOGY_ID, status="ok", reason=None,
        cop=conditions.Q_evap_W / electric_power, cop_basis="electric",
        electric_power_W=electric_power, thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m_suction, condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=compressor_suction_volume,
        pressure_ratio=p_cond / p_evap, discharge_temperature_K=best.comp_discharge.T_K,
        state_points=(
            to_state_point(1, "evaporator outlet / ejector suction", evap_out, "evap_outlet"),
            to_state_point(2, "compressor discharge / condenser inlet", best.comp_discharge, "comp_discharge"),
            to_state_point(3, "condenser outlet / ejector motive inlet", cond_out, "cond_outlet"),
            to_state_point(4, "motive nozzle exit", _require(point.nozzle_exit_state), "nozzle_exit"),
            to_state_point(5, "mixing section (constant-pressure mixing)", _require(point.mixed_state), "mixing_section"),
            to_state_point(6, "ejector outlet (separator inlet)", _require(point.outlet_state), "ejector_outlet"),
            to_state_point(7, "separator vapor outlet / compressor suction", sep_vapor, "sep_vapor_out"),
            to_state_point(8, "separator liquid outlet", sep_liquid, "sep_liquid_out"),
            to_state_point(9, "expansion outlet / evaporator inlet", evap_inlet, "evap_inlet"),
        ),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=(FLASHING_WARNING, *model_inactive_warnings(params, has_compressor=True, has_ejector=True), *elbel_inactive),
        stage_pressure_ratios=(p_cond / p_d,),
        stage_discharge_temperatures_K=(best.comp_discharge.T_K,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"motive": m_motive, "suction": m_suction, "condenser": m_motive},
        stage_suction_volume_flows_m3_per_s=(compressor_suction_volume,),
        stage_intercooler_duties_W=(),
        diagnostics=diagnostics,
    )


ejector_expansion = run_ejector_expansion
