"""Cycle C1 en précompression TESPy V2 (repompage vers le condenseur) — registre.

Enveloppe canonique ``run_c1_return_pump_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy V2 (``cycles_tespy/c1_return_pump.py``) dans le
registre ``TOPOLOGIES`` (règle n°7), avec choix du composant éjecteur TESPy
(``hem_constant_pressure`` index 0, défaut unifié, ou ``elbel_0d``
index 1).

Boucle (points d'état contigus 1..12, règle n°11) :
    1 évap_outlet -> 2 ejector_motive_in -> 3 ejector_outlet ->
    séparateur -> (4 sep_vapor_out -> 6 comp_discharge -> 8 cond_inlet)
    et (5 sep_liquid_out -> 7 return_pump_out -> 8 cond_inlet) ->
    9 cond_outlet -> (10 motive_pump_in -> 2) et (11 evap_feed ->
    12 evap_inlet -> 1).
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Mapping

from r718_cycles.components.ejector_tespy import (
    ELBEL_0D_MODEL_ID,
    TESPY_EJECTOR_COMPONENTS,
)
from r718_cycles.cycles.common import (
    check_param_types,
    failure_result,
    inactive_param_warnings,
    parameters_used_dict,
)
from r718_cycles.cycles_tespy.c1_return_pump import run_c1_return_pump_tespy
from r718_cycles.types import Conditions, ParameterSpec, Result, Status

TOPOLOGY_ID = "c1_return_pump_tespy"
# Convention unifiée (tous cycles) : 0 = hem_constant_pressure (défaut),
# 1 = elbel_0d.
DEFAULT_EJECTOR_INDEX = 0
TESPY_EJECTOR_IDS: tuple[str, ...] = ("hem_constant_pressure", ELBEL_0D_MODEL_ID)
TESPY_EJECTOR_LABELS: tuple[str, ...] = (
    "HEM 1D à mélange à pression constante (TESPy)",
    "Elbel 0D TESPy (Elbel0DEjector)",
)
C1_V2_TESPY_WARNING = (
    "C1 V2 TESPy cycle: simple initial values; unverified C1 threshold test "
    "not used as acceptance criterion"
)
HEM_FLASHING_WARNING = "HEM assumed; non-equilibrium flashing not modeled"


def c1_return_pump_tespy_parameters() -> tuple[ParameterSpec, ...]:
    """Déclare les paramètres éditables du cycle C1 TESPy V2 et de ses modèles d'éjecteur.

    Rôle :
    À utiliser lors de l'enregistrement du cycle C1 TESPy V2 dans
    ``TOPOLOGIES`` pour décrire le sélecteur d'éjecteur TESPy, les
    rendements associés et les paramètres des compresseurs et pompes,
    sans inventer de valeur de littérature (règle n°3 et n°12).

    Entrées (unités) :
    Aucune.

    Sorties (unités) :
    Tuple de ``ParameterSpec`` (unités SI ou sans dimension, bornes,
    dépendances ``depends_on``/``active_values`` et choix d'éjecteur).

    Équations :
    Aucune : métadonnées déclaratives du contrat.

    Hypothèses :
    Convention unifiée à tous les cycles : ``ejector_model = 0`` active
    ``hem_constant_pressure`` et ``ejector_model = 1`` active ``elbel_0d``
    (``Elbel0DEjector``). Le défaut unifié (index 0) est identique partout.

    Limites :
    Les valeurs par défaut numériques sont ``None`` (requises par l'appelant).

    Statuts :
    Aucun : construction déterministe.

    Références :
    ``cycles_tespy/c1_return_pump.py`` ; ``components/ejector_tespy/registry.py``.
    """
    return (
        ParameterSpec(
            name="ejector_model",
            unit="count",
            minimum=0.0,
            maximum=float(len(TESPY_EJECTOR_LABELS) - 1),
            description=(
                "Selected TESPy ejector component index "
                "(0 = HEM 1D constant-pressure TESPy, 1 = Elbel 0D TESPy Elbel0DEjector)."
            ),
            default=float(DEFAULT_EJECTOR_INDEX),
            choices=TESPY_EJECTOR_LABELS,
        ),
        ParameterSpec(
            name="eta_elbel",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="Elbel 0D ejector efficiency in [0, 1] (active for ejector_model = 1). Required. # TODO: verify source",
            default=None,
            depends_on="ejector_model",
            active_values=(1,),
        ),
        ParameterSpec(
            name="eta_nozzle",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="HEM TESPy motive nozzle efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source",
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_mix",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="HEM TESPy mixing efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source",
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_diffuser",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="HEM TESPy diffuser efficiency in (0, 1] (active for ejector_model = 0). Required. # TODO: verify source",
            default=None,
            depends_on="ejector_model",
            active_values=(0,),
        ),
        ParameterSpec(
            name="eta_is",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="Compressor isentropic efficiency in (0, 1]. Required. # TODO: verify source",
            default=None,
        ),
        ParameterSpec(
            name="pump_pr",
            unit="dimensionless",
            minimum=1.0,
            maximum=10.0,
            description="Motive pump pressure ratio (> 1.0). Required. # TODO: verify source",
            default=None,
        ),
        ParameterSpec(
            name="pump_eta_s",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="Motive pump isentropic efficiency in (0, 1]. Required. # TODO: verify source",
            default=None,
        ),
        ParameterSpec(
            name="return_pump_eta_s",
            unit="dimensionless",
            minimum=0.0,
            maximum=1.0,
            description="Return liquid pump isentropic efficiency in (0, 1]. Required. # TODO: verify source",
            default=None,
        ),
        ParameterSpec(
            name="discharge_to_evap_pressure_ratio",
            unit="dimensionless",
            minimum=1.0,
            maximum=5.0,
            description="Imposed ejector discharge-to-evaporator pressure ratio p_d / p_evap (> 1, p_d < p_cond). Required.",
            default=None,
        ),
    )


def _resolve_tespy_ejector_index(params: Mapping[str, float]) -> tuple[str | None, str | None]:
    """Résout l'index ``ejector_model`` en identifiant du registre TESPy d'éjecteurs."""
    raw = params.get("ejector_model")
    if raw is None:
        return TESPY_EJECTOR_IDS[DEFAULT_EJECTOR_INDEX], None
    if isinstance(raw, bool) or not isinstance(raw, numbers.Real):
        raise TypeError(f"parameter 'ejector_model' must be a real number, got {type(raw).__name__}")
    val = float(raw)
    if not math.isfinite(val) or not val.is_integer():
        return None, f"ejector_model must be an integer, got {raw!r}"
    idx = int(val)
    if not (0 <= idx < len(TESPY_EJECTOR_IDS)):
        return None, f"ejector_model index {idx} out of range [0, {len(TESPY_EJECTOR_IDS) - 1}]"
    model_id = TESPY_EJECTOR_IDS[idx]
    if model_id not in TESPY_EJECTOR_COMPONENTS:
        return None, f"TESPy ejector component {model_id!r} is not registered"
    return model_id, None


def run_c1_return_pump_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute le cycle C1 TESPy V2 avec choix du composant éjecteur TESPy.

    Rôle :
    Point d'entrée canonique pour le registre ``TOPOLOGIES`` et l'API
    HTTP : valide les paramètres, appelle ``run_c1_return_pump_tespy``,
    puis convertit le résultat en ``Result`` uniforme avec points d'état
    contigus 1..12, débits nommés et diagnostics conformes au contrat.

    Entrées (unités) :
    ``conditions`` (K, W) ; ``params`` : ``eta_is``, ``pump_pr``,
    ``pump_eta_s``, ``return_pump_eta_s``,
    ``discharge_to_evap_pressure_ratio``, ``ejector_model`` (0=HEM TESPy
    ``hem_constant_pressure``, défaut unifié ; 1=Elbel 0D ``elbel_0d``)
    et les paramètres actifs du modèle d'éjecteur choisi.

    Sorties (unités) :
    ``Result`` (SI) : COP électrique (1), puissance totale (W), chaleur
    condenseur (W), débits (kg/s), 12 points d'état contigus, flux
    nommés et diagnostics ; hors ``ok``, tous les champs numériques sont
    ``None`` et ``diagnostics`` est vide (règle n°5).

    Équations :
    Celles du réseau TESPy V2 (``cycles_tespy/c1_return_pump.py``) ;
    ``W_total = W_comp + W_mp + W_rp``, ``Q_cond = Q_evap + W_total``.

    Hypothèses :
    Celles du réseau TESPy V2 ; valeurs initiales TESPy simples ; le
    test de seuils C1 non vérifié n'est pas utilisé comme critère.

    Limites :
    Une non-convergence TESPy près des limites de domaine est rapportée
    honnêtement en ``not_converged`` sans nombre inventé.

    Statuts :
    ``ok``, ``not_converged``, ``infeasible`` ou ``out_of_domain`` ;
    ``TypeError`` pour un type de paramètre invalide (erreur de programme).

    Références :
    ``cycles_tespy/c1_return_pump.py`` ; ``components/ejector_tespy/elbel_0d.py``.
    """
    def fail(status: Status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    ejector_id, model_reason = _resolve_tespy_ejector_index(params)
    if model_reason is not None or ejector_id is None:
        return fail("infeasible", model_reason or "invalid ejector_model")

    tespy_params: dict[str, float | str] = {
        "ejector_model": ejector_id,
        "eta_is": float(params["eta_is"]) if "eta_is" in params else float("nan"),
        "pump_pr": float(params["pump_pr"]) if "pump_pr" in params else float("nan"),
        "pump_eta_s": float(params["pump_eta_s"]) if "pump_eta_s" in params else float("nan"),
        "return_pump_eta_s": float(params["return_pump_eta_s"]) if "return_pump_eta_s" in params else float("nan"),
        "discharge_to_evap_pressure_ratio": (
            float(params["discharge_to_evap_pressure_ratio"])
            if "discharge_to_evap_pressure_ratio" in params
            else float("nan")
        ),
    }
    # Laisser run_c1_return_pump_tespy renvoyer "infeasible" proprement si un scalaire manque.
    for scalar_key in (
        "eta_is", "pump_pr", "pump_eta_s", "return_pump_eta_s",
        "discharge_to_evap_pressure_ratio",
    ):
        if scalar_key not in params or not math.isfinite(float(params[scalar_key])):
            tespy_params.pop(scalar_key, None)
    if ejector_id == ELBEL_0D_MODEL_ID:
        if "eta_elbel" in params:
            tespy_params["eta"] = float(params["eta_elbel"])
    else:
        for key in ("eta_nozzle", "eta_mix", "eta_diffuser"):
            if key in params:
                tespy_params[key] = float(params[key])

    res = run_c1_return_pump_tespy(conditions, tespy_params)
    if res.status != "ok":
        return fail(res.status, res.reason or "TESPy C1 V2 failed")

    assert res.cop is not None and res.compressor_power_W is not None
    assert res.motive_pump_power_W is not None and res.return_pump_power_W is not None
    assert res.condenser_duty_W is not None and res.discharge_pressure_Pa is not None
    assert res.discharge_to_evap_pressure_ratio is not None and res.evaporator_duty_W is not None
    diag_src = res.diagnostics
    w_total = res.compressor_power_W + res.motive_pump_power_W + res.return_pump_power_W
    m_flows = dict(res.mass_flows_kg_per_s)
    m_flows["ejector_total"] = m_flows["motive"] + m_flows["suction"]
    p_evap = res.discharge_pressure_Pa / res.discharge_to_evap_pressure_ratio
    by_role = {sp.role: sp for sp in res.state_points}
    # Pression de condensation lue directement au point d'état 9 (cond_outlet).
    p_cond_val = by_role["cond_outlet"].P_Pa if "cond_outlet" in by_role else p_evap

    inactive = inactive_param_warnings(c1_return_pump_tespy_parameters(), params)
    warnings: tuple[str, ...] = (C1_V2_TESPY_WARNING, *res.warnings, *inactive)
    if ejector_id == "hem_constant_pressure" and HEM_FLASHING_WARNING not in warnings:
        warnings = (*warnings, HEM_FLASHING_WARNING)

    used = parameters_used_dict(conditions, params)
    if "ejector_model" not in used:
        used["ejector_model"] = float(DEFAULT_EJECTOR_INDEX)

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=res.cop,
        cop_basis="electric",
        electric_power_W=w_total,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m_flows["suction"],
        condenser_duty_W=res.condenser_duty_W,
        suction_volume_flow_m3_per_s=m_flows["compressor"] * by_role["sep_vapor_out"].rho_kg_per_m3,
        pressure_ratio=p_cond_val / by_role["sep_vapor_out"].P_Pa,
        discharge_temperature_K=by_role["comp_discharge"].T_K,
        state_points=res.state_points,
        parameters_used=used,
        warnings=warnings,
        stage_pressure_ratios=(p_cond_val / by_role["sep_vapor_out"].P_Pa,),
        stage_discharge_temperatures_K=(by_role["comp_discharge"].T_K,),
        intercooler_duty_W=None,
        mass_flows_kg_per_s=m_flows,
        stage_suction_volume_flows_m3_per_s=(
            m_flows["compressor"] * by_role["sep_vapor_out"].rho_kg_per_m3,
        ),
        stage_intercooler_duties_W=(),
        diagnostics={
            "w_entrainment_ratio": float(diag_src["mass_flow_secondary_kg_per_s"] / diag_src["mass_flow_primary_kg_per_s"]),
            "ejector_discharge_pressure_Pa": res.discharge_pressure_Pa,
            "discharge_to_evap_pressure_ratio": res.discharge_to_evap_pressure_ratio,
            "pressure_lift_Pa": res.discharge_pressure_Pa - p_evap,
            "compressor_power_W": res.compressor_power_W,
            "pump_power_W": res.motive_pump_power_W + res.return_pump_power_W,
        },
    )


__all__ = [
    "C1_V2_TESPY_WARNING",
    "TESPY_EJECTOR_IDS",
    "TESPY_EJECTOR_LABELS",
    "TOPOLOGY_ID",
    "c1_return_pump_tespy_parameters",
    "run_c1_return_pump_tespy_cycle",
]
