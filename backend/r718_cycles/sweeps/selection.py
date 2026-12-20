"""Contraintes, sélection, parcimonie, sensibilité et seuil de rentabilité.

Tout est postérieur au balayage : ``run_sweep`` ne prend aucune contrainte
et se calcule une fois ; ici on applique les contraintes, on choisit le
meilleur par point, on mesure la sensibilité aux limites et on valorise
la chaleur au seuil de rentabilité.

Règles des contraintes :

- les contraintes sur des grandeurs compresseur (Mach de pointe, roues,
  volume aspiré) ne sont **pas applicables** (donc satisfaites) pour les
  cycles sans compresseur (`has_compressor` issu de la carte des étages) ;
- un critère nécessaire absent (NaN) sous une contrainte active vaut
  violation ``"<champ>=unknown"``, jamais une satisfaction ;
- ``feasible`` = statut ok et aucune violation.

Parcimonie : parmi les candidats faisables dont la valeur est à
``parsimony_tol`` (relatif) du meilleur, on choisit le plus simple selon
l'ordre lexicographique ``complexity_order`` (défaut : has_heat_input,
n_ejectors, n_compression_stages — un choix de modélisation réordonnable).
Le sens de la tolérance suit le sens d'optimisation : pour un critère à
minimiser, éligible = valeur <= meilleur + tol*|meilleur|.

Seuil de rentabilité (par scénario, facteur électrique pe_el) : référence
= meilleure variante électrique faisable au même point (énergie primaire
minimale) ; ``pe_heat_breakeven = (PE_ref - P_el*pe_el)/Q_gen`` — en
dessous, la variante thermique/hybride gagne ; négatif = jamais, même
avec chaleur gratuite (`wins_with_free_heat` le dit directement).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import pandas as pd

from r718_cycles.criteria import CriteriaParams
from r718_cycles.criteria.stage_map import TOPOLOGY_STAGE_MAP
from r718_cycles.sweeps.sweep import Constraints

_CONSTRAINT_COLUMNS: dict[str, str] = {
    "max_discharge_temperature_K": "discharge_temperature_K",
    "max_tip_mach": "tip_mach_first_wheel",
    "max_n_wheels_continuous": "n_wheels_continuous",
    "max_compressor_suction_volume_m3_per_s_per_kW": (
        "compressor_suction_volume_flow_m3_per_s_per_kW"
    ),
}
_COMPRESSOR_ONLY_CONSTRAINTS = {
    "max_tip_mach",
    "max_n_wheels_continuous",
    "max_compressor_suction_volume_m3_per_s_per_kW",
}
_EJECTOR_TOPOLOGIES = {"steam_jet_single", "ejector_expansion", "ejector_boost"}
_MINIMIZE_CRITERIA = {
    "n_wheels", "n_wheels_continuous", "discharge_temperature_K",
    "compressor_suction_volume_flow_m3_per_s_per_kW",
    "evaporator_vapor_volume_flow_m3_per_s_per_kW", "primary_energy_W",
}
DEFAULT_COMPLEXITY_ORDER: tuple[str, ...] = (
    "has_heat_input", "n_ejectors", "n_compression_stages",
)


def _row_has_compressor(df: pd.DataFrame, idx: object) -> bool:
    if "has_compressor" in df.columns:
        value = df.at[idx, "has_compressor"]
        if isinstance(value, bool):
            return value
    entry = TOPOLOGY_STAGE_MAP.get(str(df.at[idx, "topology"]))
    return entry is not None and entry.kind != "none"


def apply_constraints(df: pd.DataFrame, constraints: Constraints | None = None) -> pd.DataFrame:
    """Applique des bornes supérieures et calcule faisabilité par ligne.

Rôle :
    À utiliser pour appliquer un jeu de contraintes à un balayage
    déjà calculé, sans relancer aucun cycle. Le résultat alimente
    les colonnes violations/feasible consommées par la sélection et
    le seuil de rentabilité contraint.
Entrées (unités) :
    ``df`` (balayage) ; ``constraints`` (Constraints ou None = aucune).

Sorties (unités) :
    Copie du DataFrame avec ``violations`` (liste de noms de contraintes
    violées, ``<champ>=unknown`` si le critère requis est absent) et
    ``feasible`` (bool : statut ok et aucune violation).

Équations :
    Pour chaque contrainte active : valeur > limite => violation ;
    valeur NaN => violation unknown, sauf grandeurs compresseur sur
    cycle sans compresseur (non applicables = satisfaites).

Hypothèses :
    Les contraintes compresseur ne s'appliquent que si has_compressor.

Limites :
    Ne modifie pas le DataFrame d'entrée (copie).

Statuts :
    Aucune exception propre : les absences deviennent des violations.

Références :
    TODO: à compléter après vérification des sources.
"""
    limits = constraints or Constraints()
    out = df.copy()
    violations_col: list[list[str]] = []
    feasible_col: list[bool] = []
    for idx, row in out.iterrows():
        violations: list[str] = []
        for field_name, column in _CONSTRAINT_COLUMNS.items():
            limit = getattr(limits, field_name)
            if limit is None:
                continue
            if field_name in _COMPRESSOR_ONLY_CONSTRAINTS and not _row_has_compressor(out, idx):
                continue  # not applicable without a compressor: satisfied
            value = row[column] if column in out.columns else None
            if value is None or pd.isna(value):
                violations.append(f"{field_name}=unknown")
            elif float(value) > float(limit):
                violations.append(field_name)
        violations_col.append(violations)
        feasible_col.append(bool(row.get("status") == "ok") and not violations)
    out["violations"] = violations_col
    out["feasible"] = feasible_col
    return out


def compute_breakeven(
    df: pd.DataFrame,
    scenarios: Mapping[str, CriteriaParams],
    constraints: Constraints | None = None,
) -> pd.DataFrame:
    """Ajoute les colonnes de seuil de rentabilité de la chaleur, par scénario.

Rôle :
    À utiliser après un balayage pour valoriser la chaleur : elle
    compare chaque variante thermique/hybride à la meilleure
    électrique faisable au même point, sous contrainte puis sans
    contrainte. Le signe du seuil dit si la variante peut gagner,
    même avec une chaleur gratuite.
Entrées (unités) :
    ``df`` (balayage, avec electric_power_W, thermal_input_power_W et les
    colonnes primary_energy_W__<scénario>) ; ``scenarios`` (noms ->
    CriteriaParams, seul pe_el est lu) ; ``constraints`` optionnel
    pour la référence contrainte.

Sorties (unités) :
    Copie avec, par scénario : ``pe_heat_breakeven__<s>`` (1 ou NaN),
    ``wins_with_free_heat__<s>`` (bool), ``breakeven_reason__<s>`` (str),
    les mêmes colonnes suffixées ``_unconstrained``, et
    ``electric_feasible_under_constraints`` (bool par point).

Équations :
    PE_ref = min énergie primaire électrique faisable (égalité : nom) ;
    pe_heat_breakeven = (PE_ref - P_el*pe_el)/Q_gen ;
    wins_with_free_heat = (P_el*pe_el < PE_ref). La version
    unconstrained ignore les contraintes pour la référence.

Hypothèses :
    Sans contrainte passée, la faisabilité vient de la colonne du
    DataFrame si présente, sinon du seul statut ok.

Limites :
    Négatif = ne gagne jamais, même avec chaleur gratuite ; NaN si pas
    de référence électrique ou pas de Q_gen > 0 (raison dans la colonne).

Statuts :
    Aucune exception propre : les cas indisponibles sont NaN + raison.

Références :
    TODO: à compléter après vérification des sources.
"""
    out = apply_constraints(df, constraints) if constraints is not None else (
        df.copy() if "feasible" in df.columns else apply_constraints(df, None)
    )
    # Par point de grille : une variante électrique est-elle faisable ?
    electric_feasible: dict[tuple[object, object], bool] = {}
    for (te, tc), group in out.groupby(["T_evap_C", "T_cond_C"], sort=False):
        electric_feasible[(te, tc)] = bool(
            ((group["cop_basis"] == "electric") & group["feasible"].astype(bool)).any()
        )
    out["electric_feasible_under_constraints"] = [
        electric_feasible[(row["T_evap_C"], row["T_cond_C"])]
        for _, row in out.iterrows()
    ]

    for name, template in scenarios.items():
        pe_el = float(template.primary_energy_per_electric)
        pe_col = f"primary_energy_W__{name}"
        cols = {
            "be": f"pe_heat_breakeven__{name}",
            "wins": f"wins_with_free_heat__{name}",
            "reason": f"breakeven_reason__{name}",
            "be_u": f"pe_heat_breakeven_unconstrained__{name}",
            "wins_u": f"wins_with_free_heat_unconstrained__{name}",
            "reason_u": f"breakeven_unconstrained_reason__{name}",
        }
        be_values: list[float] = [math.nan] * len(out)
        wins_values: list[bool] = [False] * len(out)
        reason_values: list[str] = [""] * len(out)
        be_u_values: list[float] = [math.nan] * len(out)
        wins_u_values: list[bool] = [False] * len(out)
        reason_u_values: list[str] = [""] * len(out)
        positions = {idx: pos for pos, idx in enumerate(out.index)}

        def _reference(group: pd.DataFrame, feasible_only: bool) -> float | None:
            if pe_col not in group.columns:
                return None
            mask = (group["cop_basis"] == "electric") & (group["status"] == "ok") \
                & group[pe_col].notna()
            if feasible_only:
                mask &= group["feasible"].astype(bool)
            electric = group[mask]
            if len(electric) == 0:
                return None
            ordered = electric.sort_values(by=[pe_col, "variant"], ascending=[True, True])
            return float(ordered.iloc[0][pe_col])

        for (_te, _tc), group in out.groupby(["T_evap_C", "T_cond_C"], sort=False):
            ref_constrained = _reference(group, feasible_only=True)
            ref_unconstrained = _reference(group, feasible_only=False)
            for idx, row in group.iterrows():
                if row.get("cop_basis") == "electric":
                    continue
                pos = positions[idx]
                q_gen = row.get("thermal_input_power_W")
                p_el = row.get("electric_power_W")
                for ref, be_arr, wins_arr, reason_arr, suffix in (
                    (ref_constrained, be_values, wins_values, reason_values, ""),
                    (ref_unconstrained, be_u_values, wins_u_values, reason_u_values, " (unconstrained)"),
                ):
                    if row.get("status") != "ok":
                        reason_arr[pos] = f"cycle status is {row.get('status')!r}"
                    elif ref is None:
                        reason_arr[pos] = (
                            "no feasible electric reference at this grid point"
                            if suffix == "" else
                            "no electric reference at this grid point"
                        )
                    elif q_gen is None or pd.isna(q_gen) or float(q_gen) <= 0.0:
                        reason_arr[pos] = "no positive thermal input (Q_gen)"
                    elif p_el is None or pd.isna(p_el):
                        reason_arr[pos] = "no electric power"
                    else:
                        be_arr[pos] = (ref - float(p_el) * pe_el) / float(q_gen)
                        wins_arr[pos] = bool(float(p_el) * pe_el < ref)
        out[cols["be"]] = be_values
        out[cols["wins"]] = wins_values
        out[cols["reason"]] = reason_values
        out[cols["be_u"]] = be_u_values
        out[cols["wins_u"]] = wins_u_values
        out[cols["reason_u"]] = reason_u_values
    return out


def _criterion_column(df: pd.DataFrame, criterion: str, scenario: str | None) -> str:
    if scenario is not None and f"{criterion}__{scenario}" in df.columns:
        return f"{criterion}__{scenario}"
    if criterion in df.columns:
        return criterion
    raise KeyError(f"criterion column not found: {criterion!r} (scenario={scenario!r})")


def _feasible_mask(df: pd.DataFrame, constraints: Constraints | None) -> pd.Series:
    if constraints is not None:
        return apply_constraints(df, constraints)["feasible"].astype(bool)
    if "feasible" in df.columns:
        return df["feasible"].fillna(False).astype(bool)
    return df["status"] == "ok"


def _complexity_value(row: pd.Series, field_name: str) -> float:
    if field_name == "has_heat_input":
        if "thermal_input_power_W" in row and not pd.isna(row["thermal_input_power_W"]):
            return 1.0 if float(row["thermal_input_power_W"]) > 0.0 else 0.0
        return 0.0 if row.get("cop_basis") == "electric" else 1.0
    if field_name == "n_ejectors":
        if "n_ejectors" in row and not pd.isna(row["n_ejectors"]):
            return float(row["n_ejectors"])
        return 1.0 if str(row.get("topology")) in _EJECTOR_TOPOLOGIES else 0.0
    if field_name == "n_compression_stages":
        if "n_compression_stages" in row and not pd.isna(row["n_compression_stages"]):
            return float(row["n_compression_stages"])
        n = row.get("N")
        return float(n) if n is not None and not pd.isna(n) else 0.0
    raise ValueError(f"unknown complexity field: {field_name!r}")


def select_best(
    df: pd.DataFrame,
    criterion: str,
    scenario: str | None = None,
    constraints: Constraints | None = None,
    restrict_basis: str | Sequence[str] | None = None,
    parsimony_tol: float | None = None,
    complexity_order: Sequence[str] = DEFAULT_COMPLEXITY_ORDER,
    maximize: bool | None = None,
) -> pd.DataFrame:
    """Meilleure variante faisable par point de grille, pour un critère.

Rôle :
    À utiliser pour choisir, par point de grille, la meilleure
    variante faisable selon un critère et un scénario, avec ou sans
    parcimonie. Le sens d'optimisation est explicite ou déduit des
    critères de coût connus ; les égalités sont départagées
    alphabétiquement.
Entrées (unités) :
    ``df`` (balayage) ; ``criterion`` (str) et ``scenario`` (str ou None) :
    colonne préférée ``<criterion>__<scenario>`` sinon ``<criterion>`` ;
    ``constraints`` optionnel (réappliqué ici) ; ``restrict_basis``
    (str ou séquence, bases COP autorisées) ; ``parsimony_tol`` (1 ou
    None) et ``complexity_order`` ; ``maximize`` (bool ou None = auto :
    minimisation pour n_wheels*, volumes, température de refoulement
    et primary_energy_W).

Sorties (unités) :
    DataFrame une ligne par point : winner, winner_basis, value,
    runner_up, runner_up_value, margin (relatif, signé selon le sens),
    n_feasible, free_cooling_possible, parsimonious_winner/basis/value,
    parsimony_applied, n_compression_stages (du choix parcimonieux).

Équations :
    Tri : valeur dans le sens choisi, puis nom alphabétique.
    Marge relative : (meilleur - dauphin)/|meilleur| en maximisation,
    (dauphin - meilleur)/|meilleur| en minimisation ; NaN sans dauphin
    ou si le meilleur vaut 0. Parcimonie : éligibles si la valeur est à
    tolérance inclusive du meilleur (max : >= meilleur - tol*|meilleur| ;
    min : <= meilleur + tol*|meilleur|), puis le plus simple selon
    complexity_order (défaut has_heat_input, n_ejectors,
    n_compression_stages — choix de modélisation réordonnable), puis la
    meilleure valeur dans le sens choisi, puis le nom alphabétique.

Hypothèses :
    Les NaN de critère sont exclus ; les contraintes passées sont
    réappliquées (la colonne feasible stockée n'est crue que sans
    argument constraints).

Limites :
    Aucun classement inter-bases implicite : restreindre avec
    restrict_basis pour comparer des familles séparément.

Statuts :
    ``KeyError`` si la colonne du critère (suffixée ou non) n'existe pas ;
    ``ValueError``/``TypeError`` si parsimony_tol est invalide ou si
    complexity_order nomme un champ inconnu (programmation).

Références :
    TODO: à compléter après vérification des sources.
"""
    if parsimony_tol is not None:
        if isinstance(parsimony_tol, bool) or not isinstance(parsimony_tol, (int, float)):
            raise TypeError("parsimony_tol must be a real number or None")
        if not math.isfinite(float(parsimony_tol)) or float(parsimony_tol) < 0.0:
            raise ValueError("parsimony_tol must be finite and >= 0")
    for field_name in complexity_order:
        if field_name not in DEFAULT_COMPLEXITY_ORDER:
            raise ValueError(f"unknown complexity field: {field_name!r}")
    column = _criterion_column(df, criterion, scenario)
    if maximize is None:
        maximize = criterion not in _MINIMIZE_CRITERIA
    feasible = _feasible_mask(df, constraints)
    basis_filter: set[str] | None = None
    if restrict_basis is not None:
        basis_filter = {restrict_basis} if isinstance(restrict_basis, str) else set(restrict_basis)

    def _sort_key(record: dict) -> tuple:
        value_key = -record["value"] if maximize else record["value"]
        return (value_key, record["variant"])

    rows: list[dict[str, object]] = []
    for (t_evap_C, t_cond_C), group in df.groupby(["T_evap_C", "T_cond_C"], sort=True):
        mask = feasible.loc[group.index] & group[column].notna()
        if basis_filter is not None:
            mask &= group["cop_basis"].isin(basis_filter)
        records = [
            {
                "variant": str(row["variant"]),
                "basis": str(row["cop_basis"]),
                "value": float(row[column]),
                "complexity": tuple(_complexity_value(row, f) for f in complexity_order),
                "n_stages": _complexity_value(row, "n_compression_stages"),
            }
            for _, row in group[mask].iterrows()
        ]
        records.sort(key=_sort_key)
        free_cooling = (
            bool(group["free_cooling_possible"].iloc[0])
            if "free_cooling_possible" in group.columns and len(group) > 0 else False
        )
        out_row: dict[str, object] = {
            "T_evap_C": float(t_evap_C), "T_cond_C": float(t_cond_C),
            "winner": None, "winner_basis": None, "value": math.nan,
            "runner_up": None, "runner_up_value": math.nan, "margin": math.nan,
            "n_feasible": len(records), "free_cooling_possible": free_cooling,
            "parsimonious_winner": None, "parsimonious_winner_basis": None,
            "parsimonious_value": math.nan, "parsimony_applied": False,
            "n_compression_stages": math.nan,
        }
        if records:
            best = records[0]
            out_row["winner"] = best["variant"]
            out_row["winner_basis"] = best["basis"]
            out_row["value"] = best["value"]
            if len(records) > 1:
                runner = records[1]
                out_row["runner_up"] = runner["variant"]
                out_row["runner_up_value"] = runner["value"]
                if best["value"] != 0.0:
                    gap = (best["value"] - runner["value"]) if maximize \
                        else (runner["value"] - best["value"])
                    out_row["margin"] = gap / abs(best["value"])
            # Choix parcimonieux parmi les candidats à tolérance du meilleur.
            pick = best
            if parsimony_tol is not None:
                tol_abs = float(parsimony_tol) * abs(best["value"])
                if maximize:
                    eligible = [r for r in records if r["value"] >= best["value"] - tol_abs]
                else:
                    eligible = [r for r in records if r["value"] <= best["value"] + tol_abs]
                pick = min(eligible, key=lambda r: (r["complexity"],) + _sort_key(r))
            out_row["parsimonious_winner"] = pick["variant"]
            out_row["parsimonious_winner_basis"] = pick["basis"]
            out_row["parsimonious_value"] = pick["value"]
            out_row["parsimony_applied"] = bool(pick["variant"] != best["variant"])
            out_row["n_compression_stages"] = pick["n_stages"]
        rows.append(out_row)
    return pd.DataFrame(rows)


def best_per_family(
    df: pd.DataFrame,
    criterion: str,
    scenario: str | None = None,
    constraints: Constraints | None = None,
    parsimony_tol: float | None = None,
    complexity_order: Sequence[str] = DEFAULT_COMPLEXITY_ORDER,
    maximize: bool | None = None,
) -> pd.DataFrame:
    """Meilleure variante par point de grille et par famille de base COP.

Rôle :
    À utiliser quand le classement doit rester dans chaque famille
    de base COP : elle rejoue la sélection séparément pour electric,
    thermal et hybrid. Aucun gagnant inter-familles n'est produit,
    conformément à la règle de non-classement entre bases.
Entrées (unités) :
    ``df``, ``criterion``, ``scenario``, ``constraints`` : comme
    ``select_best`` ; ``parsimony_tol``/``complexity_order``/``maximize``
    transmis tels quels.

Sorties (unités) :
    Concaténation des sélections par famille, avec colonne ``cop_basis``
    (electric, hybrid, thermal — ordre alphabétique déterministe).

Équations :
    Celles de ``select_best``, appliquées séparément par famille.

Hypothèses :
    Chaque famille conserve son propre gagnant (jamais de classement
    entre bases).

Limites :
    Sans candidat faisable dans une famille : ligne avec winner None.

Statuts :
    Celles de ``select_best``.

Références :
    TODO: à compléter après vérification des sources.
"""
    parts: list[pd.DataFrame] = []
    for basis in sorted({str(b) for b in df["cop_basis"].dropna().unique()}):
        part = select_best(df, criterion, scenario, constraints, restrict_basis=basis,
                           parsimony_tol=parsimony_tol, complexity_order=complexity_order,
                           maximize=maximize)
        part["cop_basis"] = basis
        parts.append(part)
    if not parts:
        return pd.DataFrame(
            columns=["T_evap_C", "T_cond_C", "winner", "winner_basis", "value",
                     "runner_up", "runner_up_value", "margin", "n_feasible",
                     "free_cooling_possible", "parsimonious_winner",
                     "parsimonious_winner_basis", "parsimonious_value",
                     "parsimony_applied", "n_compression_stages", "cop_basis"]
        )
    return pd.concat(parts, ignore_index=True)


def smallest_feasible_limits(
    df: pd.DataFrame,
    wheel_limits: Sequence[float],
    discharge_limits_K: Sequence[float],
) -> pd.DataFrame:
    """Plus petites limites simples rendant une variante électrique faisable.

Rôle :
    À utiliser pour cartographier, par point de grille, la plus
    petite limite (roues ou température de refoulement) qui rend au
    moins une variante électrique faisable. Chaque dimension est
    testée seule, jamais combinée à l'autre.
Entrées (unités) :
    ``df`` (balayage) ; ``wheel_limits`` (1) et ``discharge_limits_K``
    (K) : listes de limites testées en croissant, séparément.

Sorties (unités) :
    DataFrame par point : ``smallest_max_n_wheels_continuous`` (1 ou NaN)
    et ``smallest_max_discharge_temperature_K`` (K ou NaN).

Équations :
    Pour chaque dimension seule : première limite L telle qu'au moins une
    variante électrique ok ait le critère <= L (présent requis).

Hypothèses :
    Sensibilité à une contrainte à la fois (pas de combinaison conjointe).

Limites :
    NaN si aucune limite listée ne suffit, ou aucun critère présent.

Statuts :
    Aucune exception propre.

Références :
    TODO: à compléter après vérification des sources.
"""
    wheels_sorted = sorted(float(v) for v in wheel_limits)
    discharge_sorted = sorted(float(v) for v in discharge_limits_K)
    rows: list[dict[str, object]] = []
    for (te, tc), group in df.groupby(["T_evap_C", "T_cond_C"], sort=True):
        electric = group[(group["cop_basis"] == "electric") & (group["status"] == "ok")]

        def _smallest(column: str, limits: list[float]) -> float:
            if column not in electric.columns:
                return math.nan
            values = electric[column].dropna()
            for limit in limits:
                if bool((values <= limit).any()):
                    return limit
            return math.nan

        rows.append({
            "T_evap_C": float(te),
            "T_cond_C": float(tc),
            "smallest_max_n_wheels_continuous": _smallest("n_wheels_continuous", wheels_sorted),
            "smallest_max_discharge_temperature_K": _smallest(
                "discharge_temperature_K", discharge_sorted),
        })
    return pd.DataFrame(rows)


__all__ = [
    "DEFAULT_COMPLEXITY_ORDER",
    "apply_constraints",
    "best_per_family",
    "compute_breakeven",
    "select_best",
    "smallest_feasible_limits",
]
