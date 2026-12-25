"""Constructeur de graphe du cycle C1 TESPy V2 (repompage vers le condenseur)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

_C1_EJECTOR_PARAMS = (
    "ejector_model",
    "eta_elbel",
    "eta_nozzle",
    "eta_mix",
    "eta_diffuser",
    "discharge_to_evap_pressure_ratio",
)


def build_c1_return_pump_tespy_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any:
    """Construit le graphe du cycle ``c1_return_pump_tespy`` (13 nœuds, 17 arêtes).

    Rôle :
    À utiliser depuis ``r718_cycles.graphs`` pour produire la description
    structurelle complète du cycle C1 TESPy V2 (évaporateur, détendeur,
    éjecteur TESPy, séparateur, compresseur, pompe de retour, mélangeur,
    condenseur, diviseur, pompe motrice et utilités), avec les 12 points
    d'état contigus 1..12 portés chacun par une arête réfrigérante unique.

    Entrées (unités) :
    ``builder_cls`` (classe ``_Builder`` de ``graphs.py``) ;
    ``params`` (mapping des paramètres de la simulation).

    Sorties (unités) :
    ``Graph`` (nœuds et arêtes conformes au contrat JSON, sans physique).

    Équations :
    Conservation exacte de la masse à chaque nœud réfrigérant :
    évaporateur (suction), éjecteur (suction + motive = ejector_total),
    séparateur (ejector_total = compressor + return_liquid), compresseur
    (compressor), pompe de retour (return_liquid), mélangeur/condenseur
    (compressor + return_liquid = condenser), diviseur (condenser =
    motive + suction), pompe motrice (motive) et détendeur (suction).

    Hypothèses :
    Les 12 points d'état de ``c1_return_pump_tespy`` sont tous portés par
    une arête réfrigérante (aucun rôle interne) ; chaque compresseur et
    pompe reçoit une arête de travail depuis ``power_source``.

    Limites :
        Les positions portent la disposition complète (convention de
        ``graphs.py``) : boucle fermée condenseur en haut, évaporateur en
        bas, compression à droite vers le haut, détente à gauche.

    Statuts :
    Aucune exception propre : construction déterministe.

    Références :
    ``cycles_tespy/c1_return_pump.py`` ; ``cycles_tespy/c1_states.py``.
    """
    b = builder_cls("c1_return_pump_tespy", params)
    b.node("load", "load", "Cooling load", 0, 4)
    b.node("evaporator", "evaporator", "Evaporator", 2, 4)
    b.node("evap_valve", "expansion_valve", "Evaporator expansion valve", 1, 3)
    b.node("ejector", "ejector", "Ejector (TESPy)", 3, 3, editable=_C1_EJECTOR_PARAMS)
    b.node("motive_pump", "pump", "Motive pump", 4, 5, editable=("pump_pr", "pump_eta_s"))
    b.node("separator", "separator", "Separator", 4, 3)
    b.node("compressor_1", "compressor", "Compressor", 4, 1, stage=1, editable=("eta_is",))
    b.node("return_pump", "pump", "Return pump", 5, 3, editable=("return_pump_eta_s",))
    b.node("condenser_merge", "mixer", "Condenser inlet merge", 5, 1)
    b.node("condenser", "condenser", "Condenser", 4, 0)
    b.node("condenser_splitter", "splitter", "Condensate splitter", 2, 0)
    b.node("heat_sink", "heat_sink", "Heat sink", 5, 0)

    # 12 arêtes réfrigérantes couvrant les 12 rôles contigus 1..12.
    b.refr("evap_valve", "evaporator", "evap_inlet", "suction", "out", "refrigerant_in")
    b.refr("evaporator", "ejector", "evap_outlet", "suction", "refrigerant_out", "suction")
    b.refr("motive_pump", "ejector", "ejector_motive_in", "motive", "discharge", "motive")
    b.refr("ejector", "separator", "ejector_outlet", "ejector_total", "outlet", "inlet")
    b.refr("separator", "compressor_1", "sep_vapor_out", "compressor", "vapour_out", "suction")
    b.refr("separator", "return_pump", "sep_liquid_out", "return_liquid", "liquid_out", "suction")
    b.refr("compressor_1", "condenser_merge", "comp_discharge", "compressor", "discharge", "in_1")
    b.refr("return_pump", "condenser_merge", "return_pump_out", "return_liquid", "discharge", "in_2")
    b.refr("condenser_merge", "condenser", "cond_inlet", "condenser", "out", "refrigerant_in")
    b.refr("condenser", "condenser_splitter", "cond_outlet", "condenser", "refrigerant_out", "in")
    b.refr("condenser_splitter", "motive_pump", "motive_pump_in", "motive", "out_1", "suction")
    b.refr("condenser_splitter", "evap_valve", "evap_feed", "suction", "out_2", "in")

    # Arêtes thermiques et électriques.
    b.edge("load", "evaporator", "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")
    b.power(
        [
            ("compressor_1", "W_comp_1_W"),
            ("motive_pump", "W_pump_1_W"),
            ("return_pump", "W_pump_2_W"),
        ],
        at=(5, 2),
    )
    return b.build()


__all__ = ["build_c1_return_pump_tespy_graph"]
