"""Critères de comparaison inter-cycles : exergie, énergie primaire, rapport de Carnot, dimensionnement compresseur/éjecteur.

Fonctions pures sur un ``Result`` de cycle — ni pandas ni SciPy, et les
propriétés passent uniquement par ``PropertyBackend``.

Limitation de l'exergie de chaleur : la chaleur est supposée fournie de
façon isotherme à ``T_heat``. Cela surestime un peu l'exergie fournie,
car le liquide est préchauffé depuis la température de sortie de pompe
jusqu'à ``T_gen`` (une partie du duty du générateur est donc fournie sous
``T_gen`` par toute source réelle). Limitation documentée seulement ;
la formule est inchangée.

Paramètres illustratifs : ``T0_K``, les facteurs d'énergie primaire,
``tip_speed_m_per_s`` et ``work_coefficient`` (psi) sont des entrées
requises choisies par l'appelant — aucune valeur par défaut, aucune
valeur de littérature affirmée (voir ``CriteriaParams``).
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass, field

from r718_cycles.criteria.stage_map import stage_specs_for
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend, PropertyDomainError
from r718_cycles.types import Conditions, Result


def _num(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite, got {result!r}")
    return result


@dataclass(frozen=True)
class CriteriaParams:
    """Paramètres d'entrée des critères (tous requis, sans défaut).

Rôle :
    À utiliser pour fixer explicitement tous les choix de
    comparaison (référence T0, facteurs d'énergie primaire, psi,
    vitesse de pointe) avant d'appeler evaluate_criteria. Aucune de
    ces valeurs n'a de défaut : l'appelant assume ses hypothèses,
    qui sont rapportées telles quelles.
Entrées (unités) :
    ``T0_K`` (K, température de référence/puits) ;
    ``primary_energy_per_electric`` (1, > 0) et
    ``primary_energy_per_heat`` (1, >= 0 ; 0 = chaleur gratuite) ;
    ``tip_speed_m_per_s`` (m/s, > 0) ; ``work_coefficient`` psi (1,
    dans (0, 1]) ; ``heat_source_temperature_K`` (K ou None, calculé
    depuis T_gen du résultat s'il est None et s'il y a de la chaleur).

Sorties (unités) :
    Même objet immuable (dataclass frozen), champs en float finis (SI).
    ILLUSTRATIVE (choix de l'appelant, pas des valeurs de littérature) :
    T0_K, les deux facteurs d'énergie primaire, tip_speed_m_per_s et
    work_coefficient. heat_source_temperature_K est une donnée
    physique du scénario, pas une constante universelle.

Équations :
    Aucune : conteneur de paramètres validé par ``__post_init__``.

Hypothèses :
    Les valeurs invalides sont des erreurs de programmation (voir Statuts) ;
    la faisabilité physique est jugée par ``evaluate_criteria`` critère
    par critère, jamais par exception.
    ILLUSTRATIVE : T0_K, primary_energy_per_electric,
    primary_energy_per_heat, tip_speed_m_per_s, work_coefficient.

Limites :
    Ne porte ni scénario nommé ni conversion d'unités d'affichage.

Statuts :
    ``TypeError`` si un champ n'est pas un nombre réel (booléens inclus) ;
    ``ValueError`` si non fini ou hors domaine (pe_elec <= 0, pe_heat < 0,
    tip_speed <= 0, psi hors (0, 1], températures <= 0).

Références :
    TODO: à compléter après vérification des sources.
"""

    T0_K: float
    primary_energy_per_electric: float
    primary_energy_per_heat: float
    tip_speed_m_per_s: float
    work_coefficient: float
    heat_source_temperature_K: float | None = None

    def __post_init__(self) -> None:
        for name in (
            "T0_K", "primary_energy_per_electric", "primary_energy_per_heat",
            "tip_speed_m_per_s", "work_coefficient",
        ):
            object.__setattr__(self, name, _num(name, getattr(self, name)))
        if self.heat_source_temperature_K is not None:
            object.__setattr__(
                self, "heat_source_temperature_K",
                _num("heat_source_temperature_K", self.heat_source_temperature_K),
            )
            if self.heat_source_temperature_K <= 0.0:
                raise ValueError("heat_source_temperature_K must be positive")
        if self.T0_K <= 0.0:
            raise ValueError("T0_K must be positive")
        if self.primary_energy_per_electric <= 0.0:
            raise ValueError("primary_energy_per_electric must be > 0")
        if self.primary_energy_per_heat < 0.0:
            raise ValueError("primary_energy_per_heat must be >= 0")
        if self.tip_speed_m_per_s <= 0.0:
            raise ValueError("tip_speed_m_per_s must be > 0")
        if not (0.0 < self.work_coefficient <= 1.0):
            raise ValueError("work_coefficient must lie in (0, 1]")


@dataclass(frozen=True)
class CriteriaResult:
    """Valeurs des critères pour un résultat de cycle.

Rôle :
    À utiliser pour lire les valeurs des critères sans jamais
    confondre absence et zéro : chaque None est accompagné d'une
    raison dans ``reasons``. Le champ ``cop_basis`` rappelle la base
    du résultat évalué pour empêcher tout classement entre bases
    différentes.
Entrées (unités) :
    ``values`` (critère -> nombre ou None), ``reasons`` (critère ->
    raison, pour chaque valeur None), ``warnings`` (tuple de str),
    ``cop_basis`` (str : electric/thermal/hybrid, recopié du résultat).

Sorties (unités) :
    Même objet immuable ; ``values`` contient toutes les clés de
    ``_VALUE_KEYS`` en unités SI (voir ``evaluate_criteria``).

Équations :
    Définies par ``evaluate_criteria`` (formules en docstring de module).

Hypothèses :
    Un ``None`` a toujours une raison dans ``reasons`` ; les COPs de bases
    différentes ne sont jamais classés les uns contre les autres.

Limites :
    Ne porte ni le résultat source ni les paramètres d'entrée (pour la
    provenance complète, voir le preset et ses champs illustratifs).

Statuts :
    Aucun statut propre : en résultat non-ok, toutes les valeurs sont
    None avec la raison du cycle.

Références :
    TODO: à compléter après vérification des sources.
"""

    values: dict[str, float | None]
    reasons: dict[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    cop_basis: str = "electric"


_VALUE_KEYS = (
    "cold_exergy_W", "electric_exergy_W", "heat_exergy_W", "exergy_efficiency",
    "primary_energy_W", "primary_cop", "carnot_ratio",
    "evaporator_vapor_volume_flow_m3_per_s_per_kW",
    "compressor_suction_volume_flow_m3_per_s_per_kW",
    "compressor_specific_work_total_J_per_kg", "n_wheels", "n_wheels_continuous",
    "tip_mach_first_wheel",
    "ejector_throat_area_m2_per_kW", "ejector_nozzle_exit_area_m2_per_kW",
    "ejector_mixing_area_m2_per_kW", "ejector_nozzle_exit_to_throat_ratio",
    "ejector_mixing_to_throat_ratio",
    "discharge_temperature_K", "pressure_ratio",
)
_COMPRESSOR_KEYS = (
    "compressor_suction_volume_flow_m3_per_s_per_kW",
    "compressor_specific_work_total_J_per_kg", "n_wheels", "n_wheels_continuous",
    "tip_mach_first_wheel",
)
_EJECTOR_KEYS = (
    "ejector_throat_area_m2_per_kW", "ejector_nozzle_exit_area_m2_per_kW",
    "ejector_mixing_area_m2_per_kW", "ejector_nozzle_exit_to_throat_ratio",
    "ejector_mixing_to_throat_ratio",
)
_PE_HEAT_ZERO_WARNING = "primary energy factor for heat is zero (free waste heat): primary COP reflects electric power only and must not be used alone"
_HEAT_CLAMP_WARNING = "heat source temperature at or below reference temperature; heat exergy clamped to zero"
_T0_ABOVE_COND_WARNING = "reference temperature T0 is above the condensing temperature; refrigeration exergy is evaluated relative to a sink hotter than the condenser"


def evaluate_criteria(
    result: Result,
    conditions: Conditions,
    params: CriteriaParams,
    backend: PropertyBackend | None = None,
) -> CriteriaResult:
    """Évalue les critères de comparaison pour un résultat de cycle.

Rôle :
    À utiliser pour comparer des cycles de bases différentes sur des
    critères communs (exergie, énergie primaire) ou pour
    dimensionner grossièrement leurs compresseurs. La fonction ne
    recalcule aucun cycle : elle lit le Result et les conditions
    fournis, et répond None avec une raison pour tout critère non
    applicable.
Entrées (unités) :
    ``result`` (Result d'un cycle) ; ``conditions`` (T_evap_K, T_cond_K en
    K ; Q_evap_W en W) ; ``params`` (CriteriaParams : T0_K en K,
    facteurs d'énergie primaire (1), tip_speed_m_per_s (m/s),
    work_coefficient psi (1), heat_source_temperature_K (K ou None)) ;
    ``backend`` optionnel (défaut : backend partagé).

Sorties (unités) :
    ``CriteriaResult`` : valeurs absolues en W (exergies, énergie
    primaire), J/kg (travail massique total), K (température de
    refoulement) et 1 (rapports) ; valeurs par kW de froid : débits
    volumiques (m3/s par kW) et aires éjecteur (m2 par kW) ; raisons
    pour chaque None, avertissements, ``cop_basis`` recopiée.

Équations :
    (Q_evap = conditions.Q_evap_W ; les valeurs absolues sont en W,
    les volumes et aires sont par kW de froid) :
    exergie du froid = Q_evap*(T0/T_evap - 1) (None si T0 <= T_evap) ;
    exergie électrique = puissance électrique ; exergie de chaleur =
    Q_gen*(1 - T0/T_heat) bornée à 0 (+ avertissement si T_heat <= T0),
    T_heat = paramètre explicite ou T_gen_K du résultat ;
    rendement exergétique = exergie_froid/(électrique + chaleur) ;
    énergie primaire = P_el*pe_el + Q_gen*pe_heat, COP primaire =
    Q_evap/énergie_primaire (None si dénominateur nul) ;
    rapport de Carnot (base électrique seulement) =
    COP / (T_evap/(T_cond - T_evap)) ;
    roues : somme sur les étages de ceil(w_k/(psi*u_tip^2)) et somme
    continue somme_k w_k/(psi*u_tip^2), w_k = travail massique réel
    de l'étage k (J/kg) ; Mach de pointe = u_tip/a(entrée du premier
    compresseur) ; aires éjecteur par kW = diagnostics / (Q_evap en kW).

Hypothèses :
    Chaleur supposée fournie de façon isotherme à T_heat (optimiste :
    le préchauffage du liquide se fait sous T_gen — voir le module) ;
    paramètres ILLUSTRATIVE (choix de l'appelant, pas des valeurs de
    littérature) : T0_K, les facteurs d'énergie primaire,
    tip_speed_m_per_s et work_coefficient ;
    travaux par étage dérivés des points d'état et des rôles
    (stage_map) ; vitesse du son du backend (gaz seulement).

Limites :
    Le rendement exergétique suppose la chaleur isotherme ci-dessus ;
    le COP primaire à pe_heat = 0 ne reflète que la pompe (avertissement) ;
    le comptage de roues est un modèle simple en psi et u_tip imposés.

Statuts :
    Aucune exception pour la physique : un Result non-ok donne toutes les
    valeurs à None avec la raison du cycle ; chaque critère non
    applicable est None avec sa raison (jamais de nombre inventé).
    Le résultat d'entrée n'est jamais muté.

Références :
    TODO: à compléter après vérification des sources.
"""
    props: PropertyBackend = backend if backend is not None else DEFAULT_BACKEND
    values: dict[str, float | None] = {}
    reasons: dict[str, str] = {}
    warnings: list[str] = []

    def put(key: str, value: float | None, reason: str | None = None) -> None:
        values[key] = value
        if value is None:
            reasons[key] = reason or "not available for this cycle/parameters"
    if params.T0_K > conditions.T_cond_K:
        warnings.append(_T0_ABOVE_COND_WARNING)

    if result.status != "ok":
        for key in _VALUE_KEYS:
            put(key, None, f"cycle status is {result.status!r}: {result.reason}")
        return CriteriaResult(values, reasons, tuple(warnings), result.cop_basis)

    q_evap = conditions.Q_evap_W
    q_kw = q_evap / 1000.0
    t0, t_evap, t_cond = params.T0_K, conditions.T_evap_K, conditions.T_cond_K
    # --- Exergie : froid, électrique, chaleur, rendement ----------------------------------------------------------
    cold_exergy = None
    if t0 <= t_evap:
        put("cold_exergy_W", None, f"T0_K ({t0!r}) <= T_evap_K ({t_evap!r}): no refrigeration exergy")
    else:
        cold_exergy = q_evap * (t0 / t_evap - 1.0)
        put("cold_exergy_W", cold_exergy)

    electric_exergy = result.electric_power_W
    put("electric_exergy_W", electric_exergy,
        None if electric_exergy is not None else "result has no electric power")

    q_gen = result.thermal_input_power_W
    heat_exergy: float | None = None
    if q_gen is None:
        put("heat_exergy_W", None, "result has no thermal input power")
    elif q_gen == 0.0:
        heat_exergy = 0.0
        put("heat_exergy_W", 0.0)
    else:
        t_heat = params.heat_source_temperature_K
        if t_heat is None:
            raw = result.parameters_used.get("T_gen_K")
            t_heat = float(raw) if isinstance(raw, numbers.Real) else None
        if t_heat is None:
            put("heat_exergy_W", None, "no heat-source temperature available (set heat_source_temperature_K or T_gen_K)")
        elif t_heat <= t0:
            heat_exergy = 0.0
            put("heat_exergy_W", 0.0)
            warnings.append(_HEAT_CLAMP_WARNING)
        else:
            heat_exergy = q_gen * (1.0 - t0 / t_heat)
            put("heat_exergy_W", heat_exergy)

    if cold_exergy is None:
        put("exergy_efficiency", None, "cold exergy not available")
    elif electric_exergy is None or heat_exergy is None:
        put("exergy_efficiency", None, "electric or heat exergy not available")
    else:
        denom = electric_exergy + heat_exergy
        put("exergy_efficiency", cold_exergy / denom if denom > 0.0 else None,
            None if denom > 0.0 else "exergy input is zero")
    # --- Énergie primaire et COP primaire ----------------------------------------------------
    if params.primary_energy_per_heat == 0.0:
        warnings.append(_PE_HEAT_ZERO_WARNING)
    primary_energy: float | None = None
    if electric_exergy is None or q_gen is None:
        put("primary_energy_W", None, "electric/thermal power not available")
    else:
        primary_energy = electric_exergy * params.primary_energy_per_electric \
            + q_gen * params.primary_energy_per_heat
        put("primary_energy_W", primary_energy)
    if primary_energy is None:
        put("primary_cop", None, "primary energy not available")
    elif primary_energy == 0.0:
        put("primary_cop", None, "primary energy denominator is zero")
    else:
        put("primary_cop", q_evap / primary_energy)
    # --- Rapport de Carnot (COP électriques seulement) (electric COPs only) ---------------------------------
    if result.cop_basis != "electric":
        put("carnot_ratio", None,
            f"carnot_ratio is defined only for cop_basis='electric' (got {result.cop_basis!r})")
    elif result.cop is None:
        put("carnot_ratio", None, "result has no COP")
    elif t_cond <= t_evap:
        put("carnot_ratio", None, "T_cond_K <= T_evap_K: Carnot COP undefined")
    else:
        put("carnot_ratio", result.cop / (t_evap / (t_cond - t_evap)))
    # --- Volume de vapeur évaporée (tous cycles) (all cycles) -----------------------------
    by_role = {sp.role: sp for sp in result.state_points}
    evap_state = by_role.get("evap_outlet")
    if evap_state is None or result.mass_flow_kg_per_s is None or q_kw <= 0.0:
        put("evaporator_vapor_volume_flow_m3_per_s_per_kW", None,
            "no evap_outlet state or evaporator mass flow in result")
    else:
        put("evaporator_vapor_volume_flow_m3_per_s_per_kW",
            result.mass_flow_kg_per_s / evap_state.rho_kg_per_m3 / q_kw)
    # --- Dimensionnement compresseur -----------------------------------------------------
    specs, map_reason = stage_specs_for(result)
    if specs is None:
        for key in _COMPRESSOR_KEYS:
            put(key, None, map_reason)
    else:
        stage_data: list[tuple] = []
        derivation_reason: str | None = None
        for spec in specs:
            inlet = by_role.get(spec.inlet_role)
            discharge = by_role.get(spec.discharge_role)
            flow = (result.mass_flow_kg_per_s if spec.flow_key is None
                    else result.mass_flows_kg_per_s.get(spec.flow_key))
            if inlet is None or discharge is None or flow is None:
                derivation_reason = (
                    f"missing state/flow for compressor stage "
                    f"({spec.inlet_role} -> {spec.discharge_role}, flow key {spec.flow_key!r})")
                break
            work = discharge.h_J_per_kg - inlet.h_J_per_kg
            if work <= 0.0:
                derivation_reason = f"non-positive specific work in stage {spec.discharge_role}"
                break
            stage_data.append((inlet, discharge, float(flow), work))
        if derivation_reason is not None:
            for key in _COMPRESSOR_KEYS:
                put(key, None, derivation_reason)
        else:
            denom_wheel = params.work_coefficient * params.tip_speed_m_per_s ** 2
            put("compressor_suction_volume_flow_m3_per_s_per_kW",
                stage_data[0][2] / stage_data[0][0].rho_kg_per_m3 / q_kw)
            put("compressor_specific_work_total_J_per_kg",
                sum(item[3] for item in stage_data))
            put("n_wheels", float(sum(math.ceil(item[3] / denom_wheel) for item in stage_data)))
            put("n_wheels_continuous", sum(item[3] / denom_wheel for item in stage_data))
            first_inlet = stage_data[0][0]
            if first_inlet.x is not None and first_inlet.x < 1.0:
                put("tip_mach_first_wheel", None,
                    f"first compressor inlet is two-phase (x={first_inlet.x!r}); no sound speed")
            else:
                try:
                    if first_inlet.x == 1.0:
                        a_sound = props.sound_speed("P", first_inlet.P_Pa, "Q", 1.0)
                    else:
                        a_sound = props.sound_speed("P", first_inlet.P_Pa, "T", first_inlet.T_K)
                    put("tip_mach_first_wheel", params.tip_speed_m_per_s / a_sound)
                except PropertyDomainError as exc:
                    put("tip_mach_first_wheel", None, f"sound speed unavailable: {exc}")
    # --- Dimensionnement éjecteur --------------------------------------------------------
    diag = result.diagnostics
    area_map = {
        "ejector_throat_area_m2_per_kW": "throat_area_m2",
        "ejector_nozzle_exit_area_m2_per_kW": "nozzle_exit_area_m2",
        "ejector_mixing_area_m2_per_kW": "mixing_area_m2",
        "ejector_nozzle_exit_to_throat_ratio": "nozzle_exit_to_throat_area_ratio",
        "ejector_mixing_to_throat_ratio": "mixing_to_throat_area_ratio",
    }
    no_area_reason = (
        "ejector model does not compute 1D section areas (0D model)"
        if "ejector_discharge_pressure_Pa" in diag
        else "cycle has no ejector (no ejector diagnostics)"
    )
    for key, diag_key in area_map.items():
        if diag_key not in diag:
            put(key, None, no_area_reason)
        elif key.endswith("_per_kW"):
            put(key, diag[diag_key] / q_kw if q_kw > 0.0 else None,
                None if q_kw > 0.0 else "non-positive cooling duty")
        else:
            put(key, diag[diag_key])
    # --- Recopie directe ----------------------------------------------------------
    put("discharge_temperature_K", result.discharge_temperature_K,
        None if result.discharge_temperature_K is not None else "result has no discharge temperature")
    put("pressure_ratio", result.pressure_ratio,
        None if result.pressure_ratio is not None else "result has no pressure ratio")
    return CriteriaResult(values, reasons, tuple(warnings), result.cop_basis)


__all__ = ["CriteriaParams", "CriteriaResult", "evaluate_criteria"]
