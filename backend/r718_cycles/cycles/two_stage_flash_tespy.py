"""Cycle deux-étages à bouteille flash ouverte servi par un réseau TESPy — enveloppe du registre.

Enveloppe ``run_two_stage_flash_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy (``cycles_tespy/two_stage_flash_ref.py`` :
évaporateur, compresseur 1, bouteille formée d'un mélangeur et d'un
séparateur d'équilibre, compresseur 2, condenseur, valves de détente,
fermé par un CycleCloser) dans le registre ``TOPOLOGIES`` pour la
topologie ``two_stage_flash_tank``, avec le même contrat ``Result``
que le cycle maison (``cycles/two_stage_flash.py``), conservé comme
implémentation de référence pour les comparaisons de parité.

Boucle (points d'état contigus 1..8, règle n°11) : 1 évap_outlet ->
compresseur 1 -> 2 comp1_discharge -> bouteille (avec 4 tank1_inlet)
-> 6 tank1_vapor_out -> compresseur 2 -> 7 comp2_discharge ->
condenseur -> 3 cond_outlet -> valve -> 4 -> bouteille ; et
5 tank1_liquid_out -> valve -> 8 evap_inlet -> évaporateur -> 1.
``P_int_Pa`` reste imposée par l'appelant, comme chez la maison ; la
répartition de la bouteille entre ses deux sorties sort des bilans
du réseau, sans imposition.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    model_inactive_warnings,
    parameters_used_dict,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.cycles_tespy.two_stage_flash_ref import run_two_stage_flash_tespy
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import Conditions, Result

TOPOLOGY_ID = "two_stage_flash_tank"
TESPY_TWO_STAGE_FLASH_WARNING = (
    "two_stage_flash_tank solved by a TESPy network (reference mass flow "
    "scaled linearly to Q_evap); house solver retained as reference implementation"
)

# Libellés des points d'état, identiques au cycle maison (contrat inchangé).
_LABELS: dict[int, str] = {
    1: "evaporator outlet / compressor-1 suction",
    2: "compressor-1 discharge / flash-tank 1 inlet",
    3: "condenser outlet / expansion inlet",
    4: "flash of condenser liquid to P_int / flash-tank 1 inlet",
    5: "flash-tank 1 liquid outlet",
    6: "flash-tank 1 vapor outlet / compressor-2 suction",
    7: "compressor-2 discharge / condenser inlet",
    8: "flash of tank 1 liquid to P_evap / evaporator inlet",
}


def run_two_stage_flash_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute ``two_stage_flash_tank`` avec le réseau TESPy.

    Rôle :
        Point d'entrée canonique du registre ``TOPOLOGIES`` et de
        l'API HTTP pour ``two_stage_flash_tank`` : valide les
        paramètres avec la même politique que le cycle maison
        (pression intermédiaire imposée strictement entre les
        saturations, bilans de bouteille vérifiés), résout le réseau
        TESPy (``cycles_tespy/two_stage_flash_ref.py``), puis
        convertit son résultat en ``Result`` uniforme (points
        d'état 1..8 contigus, mêmes rôles et libellés que le contrat
        historique, deux débits de boucle ``evaporator``/``condenser``).

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
        sans défaut), ``P_int_Pa`` (Pa, requis, strictement entre les
        saturations), ``compressor_model`` (1, défaut 0).

    Sorties (unités) :
        ``Result`` (SI) : COP électrique (1), puissance totale des
        compresseurs (W), chaleur condenseur (W), débits m1 (boucle
        basse) et m3 (boucle haute) en kg/s, débits volumiques
        aspirés par étage (m3/s), 8 points d'état ; hors ``ok``,
        tous les champs numériques sont ``None`` et ``diagnostics``
        est vide (règle n°5).

    Équations :
        Celles du réseau TESPy : bilans masse/énergie du mélangeur et
        du séparateur d'équilibre de la bouteille, compresseurs à
        ``eta_s`` constant, valves isenthalpiques, propriétés par
        TESPy (CoolProp en interne) ; ``P_int_Pa`` imposée en sortie
        du compresseur 1 et propagée à la bouteille par les égalités
        de pression des nœuds ; résolution au débit de référence de
        1 kg/s sur la boucle basse puis échelle linéaire des débits
        et puissances vers ``Q_evap_W`` ; ``Q_cond = Q_evap + W``.
        La fraction vapeur de la bouteille n'est imposée nulle part :
        elle est le rapport des débits résolus des deux boucles.

    Hypothèses :
        Celles du cycle maison (bouteille = mélange direct adiabatique
        puis séparation complète, sorties saturées, aucune perte de
        pression, détentes isenthalpiques) ; conversion des états
        convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
        titres saturés restaurés sur les rôles saturés (évaporateur,
        condenseur, sorties de bouteille) ; le solveur maison demeure
        l'implémentation de référence de parité.

    Limites :
        Rendement constant sans carte ; l'échelle linéaire cesse
        d'être exacte dès qu'un composant dimensionné entre dans le
        réseau ; le backend de propriétés personnalisé du cycle
        maison n'est pas applicable (TESPy impose son fluide eau).
        Gardes post-résolution (module commun
        ``cycles_tespy/intercooler_common.py``) : toute aspiration de
        compresseur non vapeur ou sortie de bouteille hors de sa
        phase attendue rejette la solution en ``not_converged`` sans
        nombre ; aucun repli sur le solveur maison.

    Statuts :
        ``ok``, ``infeasible`` (paramètre ou condition infaisable,
        ``P_int_Pa`` hors intervalle, effet frigorifique, dénominateur
        de bouteille, débit haute boucle ou puissance non positifs),
        ``out_of_domain`` (sous le point triple ou propriété hors
        domaine), ``not_converged`` (échec ou non-convergence du
        solveur TESPy, aspiration ou phase hors garde ; raison
        rapportée sans nombre) ; ``TypeError`` pour un type de
        paramètre invalide (erreur de programme).

    Références :
        ``cycles_tespy/two_stage_flash_ref.py`` (réseau) ;
        ``cycles/two_stage_flash.py`` (référence maison de parité) ;
        ``docs/RECOMMANDATION_TESPY.md``.
    """
    def fail(status, reason: str) -> Result:
        return failure_result(TOPOLOGY_ID, conditions, params, status, reason)

    check_param_types(params)
    comp_spec, comp_reason = resolve_compressor_model(params)
    if comp_reason is not None or comp_spec is None:
        return fail("infeasible", comp_reason or "invalid compressor_model")
    if (reason := comp_spec.model.validate_params(params) or conditions_problem(conditions)) is not None:
        return fail("infeasible", reason)
    if "P_int_Pa" not in params:
        return fail("infeasible", "missing required parameter: P_int_Pa")
    p_int = float(params["P_int_Pa"])
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)

    # Borne de faisabilité dépendant des saturations : même contrôle
    # et même message que le cycle maison (validation uniquement).
    try:
        p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
        if not (p_evap < p_int < p_cond):
            return fail(
                "infeasible",
                "P_int_Pa must lie strictly between P_evap and P_cond "
                f"(got P_int_Pa={p_int!r}, P_evap={p_evap!r}, P_cond={p_cond!r})",
            )
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    res = run_two_stage_flash_tespy(
        conditions,
        {
            "eta_is": float(params["eta_is"]),
            "P_int_Pa": p_int,
        },
    )
    if res.status != "ok":
        return fail(res.status, res.reason or "TESPy two_stage_flash_tank failed")

    assert res.cop is not None and res.electric_power_W is not None
    assert res.condenser_duty_W is not None
    assert res.mass_flow_evaporator_kg_per_s is not None
    assert res.mass_flow_condenser_kg_per_s is not None

    # Titres saturés restaurés sur les rôles saturés (la paire (P,H)
    # est ambiguë au bord du dôme, comme pour simple_stage).
    x_restore: dict[int, float] = {1: 1.0, 3: 0.0, 5: 0.0, 6: 1.0}
    points = []
    for sp in res.state_points:
        if not (math.isfinite(sp.P_Pa) and math.isfinite(sp.h_J_per_kg)):
            return fail(
                "out_of_domain",
                f"non-finite converged state at point {sp.id} from TESPy network",
            )
        try:
            state = DEFAULT_BACKEND.state("P", sp.P_Pa, "H", sp.h_J_per_kg)
        except PropertyDomainError as exc:
            return fail(
                "out_of_domain",
                f"property domain error converting TESPy point {sp.id}: {exc}",
            )
        if sp.id in x_restore:
            state = type(state)(state.T_K, state.P_Pa, state.h_J_per_kg,
                                state.s_J_per_kgK, state.rho_kg_per_m3, x_restore[sp.id])
        points.append(to_state_point(sp.id, _LABELS[sp.id], state, sp.role))

    # Bilans de la maison, mêmes contrôles et mêmes messages, dans le
    # même ordre : effet frigorifique, dénominateur de bouteille,
    # débit haute boucle, puissance totale.
    refrigerating_effect = points[0].h_J_per_kg - points[7].h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail(
            "infeasible",
            f"non-positive refrigerating effect h1-h8 = {refrigerating_effect!r} J/kg",
        )
    tank_denominator = points[5].h_J_per_kg - points[3].h_J_per_kg
    if tank_denominator <= 0.0:
        return fail(
            "infeasible",
            f"non-positive tank energy denominator h6-h4 = {tank_denominator!r} J/kg",
        )
    m1 = res.mass_flow_evaporator_kg_per_s
    m3 = res.mass_flow_condenser_kg_per_s
    if m3 <= 0.0:
        return fail(
            "infeasible",
            f"non-positive condenser mass flow m3 = {m3!r} kg/s from tank balance",
        )
    if res.electric_power_W <= 0.0:
        return fail(
            "infeasible",
            f"non-positive total compressor power W = {res.electric_power_W!r} W",
        )

    warnings: tuple[str, ...] = model_inactive_warnings(params, has_compressor=True)
    warnings = (TESPY_TWO_STAGE_FLASH_WARNING, *warnings)

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=res.cop,
        cop_basis="electric",
        electric_power_W=res.electric_power_W,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=m1,
        condenser_duty_W=res.condenser_duty_W,
        suction_volume_flow_m3_per_s=m1 / points[0].rho_kg_per_m3,
        pressure_ratio=points[6].P_Pa / points[0].P_Pa,
        discharge_temperature_K=points[6].T_K,
        state_points=tuple(points),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=(points[1].P_Pa / points[0].P_Pa, points[6].P_Pa / points[5].P_Pa),
        stage_discharge_temperatures_K=(points[1].T_K, points[6].T_K),
        stage_suction_volume_flows_m3_per_s=(
            m1 / points[0].rho_kg_per_m3,
            m3 / points[5].rho_kg_per_m3,
        ),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={"evaporator": m1, "condenser": m3},
    )


__all__ = [
    "TESPY_TWO_STAGE_FLASH_WARNING",
    "TOPOLOGY_ID",
    "run_two_stage_flash_tespy_cycle",
]
