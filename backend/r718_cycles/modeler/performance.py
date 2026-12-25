"""Indicateurs de performance du modèle du Studio (COP et ratios).

Un indicateur est un ratio structuré, jamais une expression libre :
``performance: [{"id", "numerator": {"component", "quantity",
"sign"?}, "denominator": [{"component", "quantity", "sign"?}, ...]}]``
où ``component`` nomme un composant du modèle et ``quantity`` un
paramètre résolu du catalogue de son type (``Q``, ``P``…), ``sign``
valant +1 (défaut) ou -1 (ex. chaleur rejetée par un condenseur,
``Q`` négatif côté TESPy). La valeur est le numérateur divisé par la
somme des termes du dénominateur, calculée uniquement sur un résultat
``ok`` ; tout terme manquant ou non fini, ou un dénominateur nul,
donne ``None`` — jamais de nombre inventé. Aucune expression n'est
évaluée : seuls des accès par identifiants validés au catalogue.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from r718_cycles.modeler.validation import _error, _is_number, _is_short_text

MAX_PERFORMANCE_INDICATORS = 16


def validate_performance(
    performance: Any,
    known: Mapping[str, Mapping[str, Any]],
    add: Any,
) -> None:
    """Contrôle la spécification ``performance`` d'un modèle candidate.

    Rôle : vérifier la structure des indicateurs (liste bornée, ids
    uniques), l'existence des composants nommés et la présence des
    grandeurs dans les paramètres du catalogue du type du composant,
    ainsi que des signes ±1. Appelé par ``validate_model`` ; module
    séparé pour le budget de lignes de ``validation.py``.

    Entrées (unités) : ``performance`` (donnée candidate, tout type) ;
    ``known`` : ``id -> {entry, constructor}`` de la validation des
    composants ; ``add`` : collecteur d'erreurs plafonné.

    Sorties (unités) : aucune ; erreurs structurées via ``add``.
    """
    if performance is None:
        return
    if not isinstance(performance, list):
        add(_error("invalid_performance", "'performance' must be a list of indicators", field="performance"))
        return
    if len(performance) > MAX_PERFORMANCE_INDICATORS:
        add(_error(
            "performance_too_many",
            f"at most {MAX_PERFORMANCE_INDICATORS} performance indicators are allowed",
            field="performance",
        ))
    seen: set[str] = set()
    for index, indicator in enumerate(performance):
        field = f"performance[{index}]"
        if not isinstance(indicator, Mapping):
            add(_error("invalid_indicator", "performance indicator must be an object", field=field))
            continue
        ind_id = indicator.get("id")
        if not _is_short_text(ind_id):
            add(_error("invalid_indicator_id", "indicator 'id' must be a short non-empty string", field=f"{field}.id"))
        elif ind_id in seen:
            add(_error("duplicate_indicator_id", f"duplicate indicator id {ind_id!r}", field=f"{field}.id"))
        else:
            seen.add(ind_id)
        _validate_term(indicator.get("numerator"), f"{field}.numerator", known, add)
        denominator = indicator.get("denominator")
        if not isinstance(denominator, list) or not denominator:
            add(_error("invalid_indicator_denominator", "indicator 'denominator' must be a non-empty list of terms", field=f"{field}.denominator"))
        else:
            for term_index, term in enumerate(denominator):
                _validate_term(term, f"{field}.denominator[{term_index}]", known, add)


def _validate_term(term: Any, field: str, known: Mapping[str, Mapping[str, Any]], add: Any) -> None:
    """Contrôle un terme {component, quantity, sign?} contre le catalogue."""
    if not isinstance(term, Mapping):
        add(_error("invalid_performance_term", "performance term must be an object {component, quantity}", field=field))
        return
    comp_id = term.get("component")
    if not _is_short_text(comp_id) or comp_id not in known:
        add(_error(
            "unknown_performance_component",
            f"performance term references unknown component {comp_id!r}",
            component_id=comp_id if _is_short_text(comp_id) else None,
            field=f"{field}.component",
        ))
        return
    quantity = term.get("quantity")
    parameters = (known[comp_id].get("entry") or {}).get("parameters") or {}
    if not _is_short_text(quantity) or quantity not in parameters:
        add(_error(
            "unknown_performance_quantity",
            f"quantity {quantity!r} is not a catalog parameter of component {comp_id!r}",
            component_id=comp_id,
            field=f"{field}.quantity",
        ))
    sign = term.get("sign", 1)
    if not _is_number(sign) or abs(float(sign)) != 1.0:
        add(_error("invalid_performance_sign", "term 'sign' must be 1 or -1", component_id=comp_id, field=f"{field}.sign"))


def _finite(value: Any) -> float | None:
    """Float fini depuis une valeur résolue, sinon ``None``."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _term_value(term: Any, comp_values: Mapping[str, Any]) -> float | None:
    """Valeur signée d'un terme, ou ``None`` si absente/non finie."""
    if not isinstance(term, Mapping):
        return None
    values = comp_values.get(term.get("component"))
    if not isinstance(values, Mapping):
        return None
    number = _finite(values.get(term.get("quantity")))
    if number is None:
        return None
    return -number if _finite(term.get("sign", 1)) == -1.0 else number


def compute_performance(model: Mapping[str, Any], comp_values: Mapping[str, Any]) -> dict[str, float | None]:
    """Calcule les indicateurs définis par le modèle sur des valeurs résolues.

    Rôle : numérateur / somme du dénominateur par indicateur ; ``None``
    si un terme manque ou n'est pas fini, si le dénominateur est nul
    ou si le ratio n'est pas fini. Le modèle est supposé validé ;
    toute entrée malformée est ignorée plutôt que de lever.

    Entrées (unités) : ``model`` (mapping JSON) ; ``comp_values`` :
    ``composant -> {paramètre: valeur SI résolue | None}``.

    Sorties (unités) : ``{id d'indicateur: valeur | None}`` dans
    l'ordre de définition ; vide si le modèle ne définit rien.
    """
    indicators = model.get("performance")
    result: dict[str, float | None] = {}
    if not isinstance(indicators, list):
        return result
    for indicator in indicators:
        if not isinstance(indicator, Mapping):
            continue
        ind_id = indicator.get("id")
        if not _is_short_text(ind_id) or ind_id in result:
            continue
        numerator = _term_value(indicator.get("numerator"), comp_values)
        denominator_terms = indicator.get("denominator")
        total: float | None = None
        if numerator is not None and isinstance(denominator_terms, list) and denominator_terms:
            total = 0.0
            for term in denominator_terms:
                value = _term_value(term, comp_values)
                if value is None:
                    total = None
                    break
                total += value
        result[ind_id] = _finite(numerator / total) if numerator is not None and total else None
    return result
