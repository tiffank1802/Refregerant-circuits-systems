"""Cycle frigorifique à compression de vapeur à un seul étage (simple_stage).

Le fluide (eau, R718) s'évapore à basse pression, est comprimé en une
seule étape, condensé, puis détendu isenthalpiquement jusqu'à
l'évaporateur.

Boucle : 1 -> compresseur -> 2 -> condenseur -> 3 -> détendeur -> 4 ->
évaporateur -> 1. (Le cycle est fonctionnellement simple, mais c'est le
cycle de référence auquel tous les autres se comparent.)

Points d'état (contigus 1..4 ; rôles = identifiants stables du contrat) :

| index | rôle | définition |
|---|---|---|
| 1 | `evap_outlet` | vapeur saturée à T_evap (aspiration compresseur) |
| 2 | `comp1_discharge` | refoulement compresseur à P_cond (surchauffé) |
| 3 | `cond_outlet` | liquide saturé à T_cond (entrée détendeur) |
| 4 | `evap_inlet` | sortie du détendeur isenthalpique à P_evap |

Paramètres requis : ``eta_is`` (1, rendement isentropique du compresseur,
sans défaut — valeur de fixture dans les tests, voir le registre).
Conditions : T_evap_K, T_cond_K (K), Q_evap_W (W) ; `T_source_K` inutilisé
(recopié dans les paramètres utilisés).

Hypothèses : sortie évaporateur en vapeur saturée ; sortie condenseur en
liquide saturé ; détendeur isenthalpique et adiabatique ; compresseur
selon ``components/compressor.py`` (adiabatique, eta_is constant) ;
aucune perte de pression ; énergies cinétique/potentielle négligées ;
``thermal_input_power_W`` nul (cycle électrique).

Grandeurs dérivées : débit ``m = Q_evap / (h1 − h4)`` ; puissance
``W = m·(h2 − h1)`` ; ``COP = Q_evap / W`` ; débit volumique aspiré
``m/ρ1`` ; rapport de pression ``P_cond/P_evap`` (pressions de saturation) ;
température de refoulement T2.
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping

from r718_cycles.components.compressor import specific_work_J_per_kg
from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.cycles.common import model_inactive_warnings
from r718_cycles.props import DEFAULT_BACKEND, FluidState, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result, StatePoint, Status

TOPOLOGY_ID = "simple_stage"

# Température du point triple de l'eau [K] ; en dessous, l'eau liquide n'existe pas.
TRIPLE_POINT_K = 273.16


def _parameters_used(conditions: Conditions, params: Mapping[str, float]) -> dict[str, float | None]:
    """Construit le dictionnaire des paramètres utilisés (conditions + numériques)."""
    used: dict[str, float | None] = {
        "T_evap_K": conditions.T_evap_K,
        "T_cond_K": conditions.T_cond_K,
        "Q_evap_W": conditions.Q_evap_W,
        "T_source_K": conditions.T_source_K,
    }
    for key, value in params.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            continue  # types faux rejetés par le contrôle de l'appelant, ci-dessous
        used[key] = float(value)
    return used


def _failure(
    conditions: Conditions,
    params: Mapping[str, float],
    status: Status,
    reason: str,
) -> Result:
    """Construit un Result en échec pour ce cycle (aucun nombre inventé)."""
    return Result(
        topology_id=TOPOLOGY_ID,
        status=status,
        reason=reason,
        cop=None,
        electric_power_W=None,
        thermal_input_power_W=None,
        mass_flow_kg_per_s=None,
        condenser_duty_W=None,
        suction_volume_flow_m3_per_s=None,
        pressure_ratio=None,
        discharge_temperature_K=None,
        state_points=(),
        parameters_used=_parameters_used(conditions, params),
    )


def _to_state_point(point_id: int, label: str, state: FluidState, role: str = "") -> StatePoint:
    """Convertit un FluidState en StatePoint du contrat (mêmes valeurs SI)."""
    return StatePoint(
        id=point_id,
        label=label,
        role=role,
        T_K=state.T_K,
        P_Pa=state.P_Pa,
        h_J_per_kg=state.h_J_per_kg,
        s_J_per_kgK=state.s_J_per_kgK,
        rho_kg_per_m3=state.rho_kg_per_m3,
        x=state.x,
    )


def run_simple_stage(
    conditions: Conditions,
    params: Mapping[str, float],
    backend: PropertyBackend | None = None,
) -> Result:
    """Exécute le cycle frigorifique à un seul étage.

Rôle :
    Calcule les quatre états, le débit imposé par le duty frigorifique,
    la puissance du compresseur et le COP électrique.

Entrées (unités) :
    ``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W ;
    T_source_K optionnel) ; ``params`` : ``eta_is`` (1, requis, dans
    (0, 1], sans défaut) ; ``backend`` optionnel (défaut : backend
    CoolProp partagé).

Sorties (unités) :
    ``Result`` (SI) : COP (1, base électrique), puissance électrique (W),
    duty condenseur (W), débit massique (kg/s), débit volumique aspiré
    (m3/s), rapport de pression (1), température de refoulement (K),
    quatre points d'état.

Équations :
    États : 1 vapeur saturée (T_evap, x=1) ; 3 liquide saturé
    (T_cond, x=0) ; 2 par le composant compresseur (h2 = h1 +
    (h2s − h1)/eta_is à P_cond) ; 4 par détente isenthalpique
    h4 = h3 à P_evap. Puis m = Q_evap/(h1 − h4), W = m·(h2 − h1),
    COP = Q_evap/W, bilan Q_cond = Q_evap + W.

Hypothèses :
    Celles du module : sorties saturées, détendeur isenthalpique,
    aucune perte de pression.

Limites :
    Un seul étage (refoulement très chaud aux forts rapports de
    pression) ; rendement constant sans carte de compresseur ; pas de
    surchauffe ni de sous-refroidissement imposés.

Statuts :
    ``infeasible`` si eta_is manque ou est hors (0, 1], si
    Q_evap <= 0, si T_cond <= T_evap, ou si l'effet frigorifique ou le
    travail massique n'est pas positif ; ``out_of_domain`` si T_evap est
    sous le point triple (273,16 K — garde explicite, CoolProp extrapole
    en dessous) ou hors domaine backend. Les types faux lèvent
    ``TypeError`` (erreur de programmation).

Références :
    TODO: à compléter après vérification des sources (voir la docstring du module ; le modèle d'éjecteur n'intervient pas ici).
"""
    # --- Erreurs de programmation : types des paramètres (levées, pas de statut) ---
    for key, value in params.items():
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(f"parameter {key!r} must be a real number, got {type(value).__name__}")

    # --- Entrées physiquement infaisables : rapportées, jamais levées ----------
    comp_spec, model_reason = resolve_compressor_model(params)
    if model_reason is not None or comp_spec is None:
        return _failure(conditions, params, "infeasible", model_reason or "invalid compressor_model")
    if (comp_reason := comp_spec.model.validate_params(params)) is not None:
        return _failure(conditions, params, "infeasible", comp_reason)
    if conditions.Q_evap_W <= 0.0:
        return _failure(
            conditions,
            params,
            "infeasible",
            f"Q_evap_W must be positive, got {conditions.Q_evap_W!r}",
        )
    if conditions.T_cond_K <= conditions.T_evap_K:
        return _failure(
            conditions,
            params,
            "infeasible",
            "T_cond_K must exceed T_evap_K "
            f"(got T_cond_K={conditions.T_cond_K!r}, T_evap_K={conditions.T_evap_K!r})",
        )

    if conditions.T_evap_K < TRIPLE_POINT_K:
        return _failure(
            conditions,
            params,
            "out_of_domain",
            f"T_evap_K={conditions.T_evap_K!r} is below the water triple point "
            f"({TRIPLE_POINT_K} K); liquid-vapour properties are undefined there",
        )

    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    try:
        p_evap = props.saturation_pressure(conditions.T_evap_K)
        p_cond = props.saturation_pressure(conditions.T_cond_K)

        state1 = props.state("T", conditions.T_evap_K, "Q", 1.0)  # saturated vapour
        state3 = props.state("T", conditions.T_cond_K, "Q", 0.0)  # saturated liquid
        state2 = comp_spec.model.compress(props, state1, p_cond, params)
        state4 = props.state("P", p_evap, "H", state3.h_J_per_kg)  # isenthalpic flash
    except PropertyDomainError as exc:
        return _failure(conditions, params, "out_of_domain", str(exc))

    refrigerating_effect = state1.h_J_per_kg - state4.h_J_per_kg
    if refrigerating_effect <= 0.0:
        return _failure(
            conditions,
            params,
            "infeasible",
            f"non-positive refrigerating effect h1-h4 = {refrigerating_effect!r} J/kg",
        )
    specific_work = specific_work_J_per_kg(state1, state2)
    if specific_work <= 0.0:
        return _failure(
            conditions,
            params,
            "infeasible",
            f"non-positive compressor specific work h2-h1 = {specific_work!r} J/kg",
        )

    mdot = conditions.Q_evap_W / refrigerating_effect
    electric_power = mdot * specific_work
    condenser_duty = mdot * (state2.h_J_per_kg - state3.h_J_per_kg)
    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=conditions.Q_evap_W / electric_power,
        electric_power_W=electric_power,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=mdot,
        condenser_duty_W=condenser_duty,
        suction_volume_flow_m3_per_s=mdot / state1.rho_kg_per_m3,
        pressure_ratio=p_cond / p_evap,
        discharge_temperature_K=state2.T_K,
        state_points=(
            _to_state_point(1, "compressor suction / evaporator outlet", state1, "evap_outlet"),
            _to_state_point(2, "compressor discharge / condenser inlet", state2, "comp1_discharge"),
            _to_state_point(3, "condenser outlet / expansion inlet", state3, "cond_outlet"),
            _to_state_point(4, "expansion outlet / evaporator inlet", state4, "evap_inlet"),
        ),
        parameters_used=_parameters_used(conditions, params),
        warnings=model_inactive_warnings(params, has_compressor=True),
        stage_pressure_ratios=(p_cond / p_evap,),
        stage_discharge_temperatures_K=(state2.T_K,),
        stage_suction_volume_flows_m3_per_s=(mdot / state1.rho_kg_per_m3,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"evaporator": mdot, "condenser": mdot},
    )


# Nom aligné sur le module/l'identifiant de topologie, pour la commodité d'import.
simple_stage = run_simple_stage
