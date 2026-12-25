"""Cascade N-étages de ballons flash servie par un réseau TESPy — enveloppe du registre.

Enveloppe ``run_n_stage_flash_tespy_cycle(conditions, params) -> Result``
branchant le réseau TESPy (``cycles_tespy/n_stage_flash_ref.py`` :
évaporateur, N compresseurs entrecoupés de N−1 bouteilles flash —
mélangeur adiabatique et séparateur d'équilibre — condenseur,
valves de détente en cascade, fermé par un CycleCloser) dans le
registre ``TOPOLOGIES`` pour la topologie ``n_stage_flash_cascade``,
avec le même contrat ``Result`` que le cycle maison
(``cycles/n_stage_flash.py``), conservé comme implémentation de
référence pour les comparaisons de parité.

Boucle (points d'état contigus 1..4N, règle n°11) : 1 évap_outlet ->
compresseur 1 -> bouteille 1 -> compresseur 2 -> … -> bouteille
N−1 -> compresseur N -> condenseur -> détente vers la bouteille
N−1 -> … -> bouteille 1 -> détente -> évaporateur -> 1.
``n_stages`` et les pressions intermédiaires (suite géométrique par
défaut ou jeu complet ``P_int_1_Pa`` … ``P_int_{N-1}_Pa``) restent
imposés par l'appelant, comme chez la maison ; les répartitions des
bouteilles sortent des bilans du réseau, sans imposition. Pour
N = 1 on retrouve le cycle simple, pour N = 2 le cycle à bouteille
à deux étages.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from r718_cycles.components.compressor_models import resolve_compressor_model
from r718_cycles.cycles.common import (
    check_param_types,
    conditions_problem,
    failure_result,
    intermediate_pressures,
    model_inactive_warnings,
    parameters_used_dict,
    parse_n_stages,
    to_state_point,
    triple_point_problem,
)
from r718_cycles.cycles_tespy.n_stage_flash_ref import run_n_stage_flash_tespy
from r718_cycles.props import DEFAULT_BACKEND, PropertyDomainError
from r718_cycles.types import Conditions, Result

TOPOLOGY_ID = "n_stage_flash_cascade"
TESPY_N_FLASH_WARNING = (
    "n_stage_flash_cascade solved by a TESPy network (reference mass flow "
    "scaled linearly to Q_evap); house solver retained as reference implementation"
)


def _labels_in_order(n: int) -> list[str]:
    """Libellés des points d'état dans l'ordre des identifiants, comme la maison."""
    labels = [
        "evaporator outlet / compressor-1 suction",
        "compressor-1 discharge / condenser inlet"
        if n == 1
        else "compressor-1 discharge / flash-tank 1 inlet",
        "condenser outlet / expansion inlet",
    ]
    if n == 1:
        labels.append("expansion outlet / evaporator inlet")
    else:
        labels.append(
            f"flash of condenser liquid to P_{n - 1} / flash-tank {n - 1} inlet"
        )
        for k in range(n - 1, 0, -1):
            labels.append(f"flash-tank {k} liquid outlet")
            labels.append(f"flash-tank {k} vapor outlet / compressor-{k + 1} suction")
            labels.append(
                f"compressor-{k + 1} discharge / condenser inlet"
                if k + 1 == n
                else f"compressor-{k + 1} discharge / flash-tank {k + 1} inlet"
            )
            labels.append(
                f"flash of tank {k} liquid to P_{k - 1} / flash-tank {k - 1} inlet"
                if k > 1
                else "flash of tank 1 liquid to P_evap / evaporator inlet"
            )
    return labels


def run_n_stage_flash_tespy_cycle(
    conditions: Conditions,
    params: Mapping[str, float],
) -> Result:
    """Exécute ``n_stage_flash_cascade`` avec le réseau TESPy.

    Rôle :
        Point d'entrée canonique du registre ``TOPOLOGIES`` et de
        l'API HTTP pour ``n_stage_flash_cascade`` : valide les
        paramètres avec la même politique que le cycle maison
        (pressions intermédiaires géométriques par défaut ou jeu
        complet imposé, bilans de bouteille vérifiés étage par
        étage), résout le réseau TESPy
        (``cycles_tespy/n_stage_flash_ref.py``), puis convertit son
        résultat en ``Result`` uniforme (points d'état 1..4N
        contigus, mêmes rôles et libellés que le contrat historique).

    Entrées (unités) :
        ``conditions`` (K, W) ; ``params`` : ``eta_is`` (1, requis,
        sans défaut), ``n_stages`` (entier >= 1, requis),
        ``P_int_1_Pa`` … ``P_int_{N-1}_Pa`` (Pa, optionnels en jeu
        complet, strictement croissants entre les saturations),
        ``compressor_model`` (1, défaut 0).

    Sorties (unités) :
        ``Result`` (SI) : COP électrique (1), puissance totale des
        compresseurs (W), chaleur condenseur (W), débits de boucle
        ``m1``..``mN`` (kg/s), débits volumiques aspirés par étage
        (m3/s), 4N points d'état ; hors ``ok``, tous les champs
        numériques sont ``None`` et ``diagnostics`` est vide
        (règle n°5).

    Équations :
        Celles du réseau TESPy : bilans masse/énergie des mélangeurs
        et séparateurs d'équilibre des bouteilles, compresseurs à
        ``eta_s`` constant, valves isenthalpiques, propriétés par
        TESPy (CoolProp en interne) ; pressions ``P_k`` imposées en
        sortie des compresseurs k < N et propagées à chaque
        bouteille par les égalités de pression des nœuds ; résolution
        au débit de référence de 1 kg/s sur la boucle basse m1 puis
        échelle linéaire des débits et puissances vers ``Q_evap_W`` ;
        ``Q_cond = Q_evap + W`` (bilan télescopique). Les fractions
        vapeur des bouteilles ne sont imposées nulle part : ce sont
        les rapports des débits résolus des boucles.

    Hypothèses :
        Celles du cycle maison (bouteilles = mélange direct
        adiabatique puis séparation complète, sorties saturées,
        aucune perte de pression, détentes isenthalpiques) ;
        conversion des états convergés par
        ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec titres saturés
        restaurés sur les rôles saturés (évaporateur, condenseur,
        sorties de bouteille) ; le solveur maison demeure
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
        pressions intermédiaires invalides, effet frigorifique,
        dénominateur ou débit de bouteille non positifs, puissance
        non positive), ``out_of_domain`` (sous le point triple ou
        propriété hors domaine), ``not_converged`` (échec ou
        non-convergence du solveur TESPy, aspiration ou phase hors
        garde ; raison rapportée sans nombre) ; ``TypeError`` pour un
        type de paramètre invalide (erreur de programme).

    Références :
        ``cycles_tespy/n_stage_flash_ref.py`` (réseau) ;
        ``cycles/n_stage_flash.py`` (référence maison de parité) ;
        ``cycles/two_stage_flash_tespy.py`` (enveloppe du cas N = 2) ;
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
    n_stages, reason = parse_n_stages(params)
    if reason is not None or n_stages is None:
        return fail("infeasible", reason or "invalid n_stages")
    if (reason := triple_point_problem(conditions)) is not None:
        return fail("out_of_domain", reason)
    n = n_stages

    try:
        p_evap = DEFAULT_BACKEND.saturation_pressure(conditions.T_evap_K)
        p_cond = DEFAULT_BACKEND.saturation_pressure(conditions.T_cond_K)
        pressures, reason = intermediate_pressures(n, params, p_evap, p_cond)
        if reason is not None or pressures is None:
            return fail("infeasible", reason or "invalid pressures")
    except PropertyDomainError as exc:
        return fail("out_of_domain", str(exc))

    spike_params: dict[str, float] = {
        "eta_is": float(params["eta_is"]),
        "n_stages": float(n),
    }
    for k in range(1, n):
        spike_params[f"P_int_{k}_Pa"] = pressures[k]
    res = run_n_stage_flash_tespy(conditions, spike_params)
    if res.status != "ok":
        return fail(res.status, res.reason or "TESPy n_stage_flash_cascade failed")

    assert res.cop is not None and res.electric_power_W is not None
    assert res.condenser_duty_W is not None and res.mass_flows_kg_per_s is not None

    # Titres saturés restaurés sur les rôles saturés (la paire (P,H)
    # est ambiguë au bord du dôme, comme pour simple_stage).
    labels = _labels_in_order(n)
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
        x_restore: float | None = None
        if sp.role == "evap_outlet" or sp.role.endswith("_vapor_out"):
            x_restore = 1.0
        elif sp.role == "cond_outlet" or sp.role.endswith("_liquid_out"):
            x_restore = 0.0
        if x_restore is not None:
            state = type(state)(state.T_K, state.P_Pa, state.h_J_per_kg,
                                state.s_J_per_kgK, state.rho_kg_per_m3, x_restore)
        points.append(to_state_point(sp.id, labels[sp.id - 1], state, sp.role))

    by_role = {sp.role: sp for sp in points}
    mass = {k + 1: res.mass_flows_kg_per_s[k] for k in range(n)}

    # Bilans de la maison, mêmes contrôles et mêmes messages, dans le
    # même ordre : effet frigorifique, puis par bouteille le
    # dénominateur d'énergie et le débit de la boucle supérieure,
    # enfin la puissance totale.
    refrigerating_effect = points[0].h_J_per_kg - points[-1].h_J_per_kg
    if refrigerating_effect <= 0.0:
        return fail(
            "infeasible",
            f"non-positive refrigerating effect = {refrigerating_effect!r} J/kg",
        )
    for k in range(1, n):
        denominator = (
            by_role[f"tank{k}_vapor_out"].h_J_per_kg
            - by_role[f"tank{k}_inlet"].h_J_per_kg
        )
        if denominator <= 0.0:
            return fail(
                "infeasible",
                f"non-positive tank-{k} energy-balance denominator = {denominator!r} J/kg",
            )
        if mass[k + 1] <= 0.0:
            return fail(
                "infeasible",
                f"non-positive mass flow m{k + 1} = {mass[k + 1]!r} kg/s from tank-{k} balance",
            )
    if res.electric_power_W <= 0.0:
        return fail(
            "infeasible",
            f"non-positive total compressor power W = {res.electric_power_W!r} W",
        )

    warnings: tuple[str, ...] = model_inactive_warnings(params, has_compressor=True)
    warnings = (TESPY_N_FLASH_WARNING, *warnings)

    def suction_point(k: int):
        return points[0] if k == 1 else by_role[f"tank{k - 1}_vapor_out"]

    return Result(
        topology_id=TOPOLOGY_ID,
        status="ok",
        reason=None,
        cop=res.cop,
        cop_basis="electric",
        electric_power_W=res.electric_power_W,
        thermal_input_power_W=0.0,
        mass_flow_kg_per_s=mass[1],
        condenser_duty_W=res.condenser_duty_W,
        suction_volume_flow_m3_per_s=mass[1] / points[0].rho_kg_per_m3,
        pressure_ratio=by_role[f"comp{n}_discharge"].P_Pa / points[0].P_Pa,
        discharge_temperature_K=by_role[f"comp{n}_discharge"].T_K,
        state_points=tuple(points),
        parameters_used=parameters_used_dict(conditions, params),
        warnings=warnings,
        stage_pressure_ratios=tuple(
            pressures[k] / pressures[k - 1] for k in range(1, n + 1)
        ),
        stage_discharge_temperatures_K=tuple(
            by_role[f"comp{k}_discharge"].T_K for k in range(1, n + 1)
        ),
        intercooler_duty_W=None,
        mass_flows_kg_per_s={f"m{k}": mass[k] for k in range(1, n + 1)},
        stage_suction_volume_flows_m3_per_s=tuple(
            mass[k] / suction_point(k).rho_kg_per_m3 for k in range(1, n + 1)
        ),
        stage_intercooler_duties_W=(),
    )


__all__ = [
    "TESPY_N_FLASH_WARNING",
    "TOPOLOGY_ID",
    "run_n_stage_flash_tespy_cycle",
]
