"""Carte des étages de compression par topologie (rôles + clés de débit).

Les critères dérivent le travail massique de chaque étage du ``Result``
lui-même : travail = h(état de refoulement) − h(état d'aspiration), les
états étant identifiés par leurs rôles stables, et le débit de l'étage
ses ``mass_flows_kg_per_s`` (ou ``mass_flow_kg_per_s`` quand la clé est
None). Chaque topologie enregistrée doit avoir une entrée ici — ses
étages, ou un marqueur explicite « pas de compresseur » — ce qu'un test
vérifie en parcourant ``TOPOLOGIES``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from r718_cycles.types import Result


@dataclass(frozen=True)
class StageSpec:
    """Un étage de compression : rôles d'entrée/sortie et clé de débit.

Rôle :
    À utiliser dans la carte des étages pour décrire un compresseur
    : les deux rôles bornent son travail massique (h_sortie −
    h_entrée) et la clé de débit donne son débit massique. Les
    cascades génèrent ces fiches par boucle plutôt que de les
    déclarer une à une.
Entrées (unités) :
    ``inlet_role``/``discharge_role`` (str, rôles du contrat) ;
    ``flow_key`` (str dans mass_flows, ou None = débit primaire du Result).

Sorties (unités) :
    Même objet immuable (dataclass frozen).

Équations :
    Aucune : données de correspondance seulement.

Hypothèses :
    Les rôles existent dans les résultats du cycle concerné (testé).

Limites :
    Pour les cascades, les rôles sont générés par ``stage_specs_for``
    selon le nombre d'étages présent dans le résultat.

Statuts :
    Aucun statut propre : ``stage_specs_for`` renvoie (None, raison)
    quand la topologie n'a pas de compresseur ou pas d'entrée.

Références :
    TODO: à compléter après vérification des sources.
"""

    inlet_role: str
    discharge_role: str
    flow_key: str | None  # None -> Result.mass_flow_kg_per_s


@dataclass(frozen=True)
class TopologyStages:
    """Disposition des compresseurs d'une topologie.

Rôle :
    À utiliser pour déclarer, par topologie, soit la liste fixe de
    ses étages, soit le générateur de rôles des cascades, soit le
    marqueur explicite d'absence de compresseur. Le test
    d'exhaustivité sur TOPOLOGIES garantit qu'aucune topologie n'est
    oubliée.
Entrées (unités) :
    ``kind`` (fixed / n_flash / n_intercooler / none) ; ``stages``
    (tuple de StageSpec, pour le cas fixe) ; ``reason`` (str ou None,
    pour le cas sans compresseur).

Sorties (unités) :
    Même objet immuable (dataclass frozen).

Équations :
    Aucune : données de correspondance seulement.

Hypothèses :
    ``steam_jet_single`` est explicitement « none » (pas de compresseur,
    seulement une pompe).

Limites :
    Les cascades n'ont pas de liste fixe : leurs rôles sont générés.

Statuts :
    Aucun statut propre.

Références :
    TODO: à compléter après vérification des sources.
"""

    kind: Literal["fixed", "n_flash", "n_intercooler", "none"]
    stages: tuple[StageSpec, ...] = ()
    reason: str | None = None  # for kind == "none"


TOPOLOGY_STAGE_MAP: dict[str, TopologyStages] = {
    "simple_stage": TopologyStages(
        "fixed", (StageSpec("evap_outlet", "comp1_discharge", "evaporator"),)
    ),
    "two_stage_flash_tank": TopologyStages(
        "fixed",
        (
            StageSpec("evap_outlet", "comp1_discharge", "evaporator"),
            StageSpec("tank1_vapor_out", "comp2_discharge", "condenser"),
        ),
    ),
    "two_stage_intercooler": TopologyStages(
        "fixed",
        (
            StageSpec("evap_outlet", "comp1_discharge", None),
            StageSpec("intercooler1_outlet", "comp2_discharge", None),
        ),
    ),
    "n_stage_flash_cascade": TopologyStages("n_flash"),
    "n_stage_intercooler": TopologyStages("n_intercooler"),
    "ejector_expansion": TopologyStages(
        "fixed", (StageSpec("sep_vapor_out", "comp_discharge", "motive"),)
    ),
    "c1_return_pump_tespy": TopologyStages(
        "fixed", (StageSpec("sep_vapor_out", "comp_discharge", "compressor"),)
    ),
    "ejector_boost": TopologyStages(
        "fixed", (StageSpec("ejector_outlet", "comp_discharge", "compressor"),)
    ),
    "steam_jet_single": TopologyStages(
        "none",
        reason="cycle has no compressor (steam-jet ejector; pump work is not compression)",
    ),
    "open_base": TopologyStages(
        "fixed", (StageSpec("evap_outlet", "comp1_discharge", "vapor"),)
    ),
    "open_ejector_evap": TopologyStages(
        "fixed", (StageSpec("sep1_vapor_out", "comp1_discharge", "vapor"),)
    ),
    "open_ejector_evap_cond": TopologyStages(
        "fixed", (StageSpec("sep1_vapor_out", "comp1_discharge", "vapor"),)
    ),
    "open_ejector_evap_two_stage": TopologyStages(
        "fixed",
        (
            StageSpec("sep1_vapor_out", "comp1_discharge", "vapor"),
            StageSpec("intercooler1_outlet", "comp2_discharge", "vapor"),
        ),
    ),
    "open_ejector_expansion": TopologyStages(
        "fixed", (StageSpec("sep_vapor_out", "comp1_discharge", "motive"),)
    ),
}

_COMP_STAGE_RE = re.compile(r"^comp(\d+)_discharge$")


def stage_specs_for(result: Result) -> tuple[tuple[StageSpec, ...] | None, str | None]:
    """Spécifications des étages de compression d'un résultat donné.

Rôle :
    À utiliser côté critères pour retrouver, sur un Result donné,
    les couples entrée/sortie de chaque compresseur et leur débit.
    Pour les cascades, le nombre d'étages est lu dans les rôles
    numérotés présents plutôt que depuis les paramètres.
Entrées (unités) :
    ``result`` (Result d'un cycle, états en SI).

Sorties (unités) :
    ``(specs, None)`` : tuple de StageSpec (rôles + clé de débit) ; ou
    ``(None, raison)`` si pas de compresseur ou topologie absente de la carte.

Équations :
    Pour les cascades : le nombre d'étages est lu dans les rôles
    ``comp{k}_discharge`` présents ; entrée du compresseur k :
    `evap_outlet` (k=1) ou `tank{k-1}_vapor_out` (flash) /
    `intercooler{k-1}_outlet` (intercooler) ; débit ``m{k}``.

Hypothèses :
    Les rôles et clés suivent la convention des cycles (contrat v1.0).

Limites :
    Une topologie future sans entrée ici renvoie une raison explicite
    plutôt qu'un travail inventé.

Statuts :
    ``(None, raison)`` pour une topologie sans compresseur, absente de la
    carte, ou sans rôle numéroté dans le résultat.

Références :
    TODO: à compléter après vérification des sources.
"""
    entry = TOPOLOGY_STAGE_MAP.get(result.topology_id)
    if entry is None:
        return None, f"no compressor stage map for topology {result.topology_id!r}"
    if entry.kind == "none":
        return None, entry.reason or "cycle has no compressor"
    if entry.kind == "fixed":
        return entry.stages, None

    stage_numbers = sorted(
        int(match.group(1))
        for sp in result.state_points
        if (match := _COMP_STAGE_RE.match(sp.role)) is not None
    )
    if not stage_numbers:
        return None, f"no numbered compressor discharge roles in result for {result.topology_id!r}"
    specs: list[StageSpec] = []
    for k in stage_numbers:
        if entry.kind == "n_flash":
            inlet = "evap_outlet" if k == 1 else f"tank{k - 1}_vapor_out"
        else:  # n_intercooler
            inlet = "evap_outlet" if k == 1 else f"intercooler{k - 1}_outlet"
        specs.append(StageSpec(inlet, f"comp{k}_discharge", f"m{k}"))
    return tuple(specs), None


__all__ = ["TOPOLOGY_STAGE_MAP", "StageSpec", "TopologyStages", "stage_specs_for"]
