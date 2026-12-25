"""Constructeurs de graphes des cycles ouverts R718 (SERENADE).

Disposition (voir la convention de ``graphs.py``) : la boucle vapeur
principale garde condenseur en haut et évaporateur en bas ; les boucles
d'eau froide et chaude sont refermées visuellement autour de leurs
vaisseaux (pompe et détendeur en ports externes séparés), sans ajouter
aucune arête — seules les positions changent.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

_COMPRESSOR_PARAMS = ("compressor_model", "eta_is")
_EJECTOR_PARAMS = ("ejector_model", "eta_nozzle", "eta_mix", "eta_diffuser")


def build_open_base_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any:
    """Graphe du cycle ouvert à contact direct (SERENADE fig. 7)."""
    b = builder_cls("open_base", params)
    b.node("evaporator", "evaporator", "Evaporator vessel", 2, 4)
    b.node("compressor_1", "compressor", "Compressor 1", 4, 2, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser vessel", 3, 0)
    b.node("pump_cold", "pump", "Cold loop pump", 1, 5, editable=("P_cold_loop_Pa", "eta_pump_cold"))
    b.node("valve_cold", "expansion_valve", "Cold loop valve", 3, 5, editable=("T_cold_return_K",))
    b.node("valve_makeup", "expansion_valve", "Condensate return valve", 1, 2)
    b.node("pump_hot", "pump", "Hot loop pump", 1, 0, editable=("P_hot_loop_Pa", "eta_pump_hot"))
    b.node("valve_hot", "expansion_valve", "Hot loop valve", 2, 1, editable=("T_hot_return_K",))
    b.utilities("evaporator", "condenser", load_xy=(0, 4), sink_xy=(4, 0))
    b.refr("evaporator", "compressor_1", "evap_outlet", "vapor", "refrigerant_out", "suction")
    b.refr("compressor_1", "condenser", "comp1_discharge", "vapor", "discharge", "refrigerant_in")
    b.refr("evaporator", "pump_cold", "evap_liquid_out", "cold_loop", "refrigerant_out", "suction")
    b.refr("pump_cold", "valve_cold", "cold_load_outlet", "cold_loop", "discharge", "in")
    b.refr("valve_cold", "evaporator", "evap_inlet", "cold_loop", "out", "refrigerant_in")
    b.refr("condenser", "pump_hot", "cond_outlet", "hot_loop", "refrigerant_out", "suction")
    b.refr("pump_hot", "valve_hot", "hot_sink_outlet", "hot_loop", "discharge", "in")
    b.refr("valve_hot", "condenser", "cond_inlet", "hot_loop", "out", "refrigerant_in")
    b.refr("condenser", "valve_makeup", "cond_outlet", "makeup", "refrigerant_out", "in")
    b.refr("valve_makeup", "evaporator", "makeup_inlet", "makeup", "out", "refrigerant_in")
    b.power([("compressor_1", "W_comp_1_W"), ("pump_cold", "W_pump_1_W"), ("pump_hot", "W_pump_2_W")], at=(5, 2))
    return b.build()


def build_open_ejector_evap_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any:
    """Graphe du cycle ouvert avec éjecteur côté évaporateur (SERENADE fig. 10)."""
    b = builder_cls("open_ejector_evap", params)
    b.node("sep2", "separator", "Evaporator sep2", 2, 5)
    b.node("pump_cold", "pump", "Cold loop pump", 1, 6, editable=("P_cold_loop_Pa", "eta_pump_cold"))
    b.node("evaporator", "evaporator", "Cold load (evap)", 3, 6, editable=("T_cold_return_K",))
    b.node("ejector", "ejector", "Evap ejector", 3, 3, editable=_EJECTOR_PARAMS)
    b.node("sep1", "separator", "Ejector sep1", 4, 3)
    b.node("valve_sep1", "expansion_valve", "Sep1 valve (eV2)", 3, 4)
    b.node("compressor_1", "compressor", "Compressor 1", 5, 2, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser vessel", 4, 0)
    b.node("valve_makeup", "expansion_valve", "Condensate valve (eV1)", 2, 2)
    b.node("pump_hot", "pump", "Hot loop pump", 2, 0, editable=("P_hot_loop_Pa", "eta_pump_hot"))
    b.node("valve_hot", "expansion_valve", "Hot loop valve", 3, 1, editable=("T_hot_return_K",))
    b.node("load", "load", "Cooling load", 2, 7)
    b.node("heat_sink", "heat_sink", "Heat sink", 5, 0)
    b.edge("load", "evaporator", "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")
    b.refr("sep2", "pump_cold", "evap_liquid_out", "cold_loop", "liquid_out", "suction")
    b.refr("pump_cold", "evaporator", "cold_pump_outlet", "cold_loop", "discharge", "refrigerant_in")
    b.refr("evaporator", "ejector", "cold_load_outlet", "cold_loop", "refrigerant_out", "suction")
    b.refr("sep2", "ejector", "evap_outlet", "suction", "vapour_out", "suction")
    b.refr("ejector", "sep1", "ejector_outlet", "ejector_total", "outlet", "inlet")
    b.refr("sep1", "compressor_1", "sep1_vapor_out", "vapor", "vapour_out", "suction")
    b.refr("sep1", "valve_sep1", "sep1_liquid_out", "sep1_liquid", "liquid_out", "in")
    b.refr("valve_sep1", "sep2", "sep1_return_inlet", "sep1_liquid", "out", "inlet")
    b.refr("compressor_1", "condenser", "comp1_discharge", "vapor", "discharge", "refrigerant_in")
    b.refr("condenser", "valve_makeup", "cond_outlet", "makeup", "refrigerant_out", "in")
    b.refr("valve_makeup", "sep2", "makeup_inlet", "makeup", "out", "inlet_2")
    b.refr("condenser", "pump_hot", "cond_outlet", "hot_loop", "refrigerant_out", "suction")
    b.refr("pump_hot", "valve_hot", "hot_sink_outlet", "hot_loop", "discharge", "in")
    b.refr("valve_hot", "condenser", "cond_inlet", "hot_loop", "out", "refrigerant_in")
    b.power([("compressor_1", "W_comp_1_W"), ("pump_cold", "W_pump_1_W"), ("pump_hot", "W_pump_2_W")], at=(6, 2))
    return b.build()


def build_open_ejector_evap_two_stage_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any:
    """Graphe du cycle ouvert éjecteur évaporateur + bi-étagé intercooler (SERENADE fig. 12)."""
    b = builder_cls("open_ejector_evap_two_stage", params)
    b.node("sep2", "separator", "Evaporator sep2", 2, 6)
    b.node("pump_cold", "pump", "Cold loop pump", 1, 7, editable=("P_cold_loop_Pa", "eta_pump_cold"))
    b.node("evaporator", "evaporator", "Cold load (evap)", 3, 7, editable=("T_cold_return_K",))
    b.node("ejector", "ejector", "Evap ejector", 3, 4, editable=_EJECTOR_PARAMS)
    b.node("sep1", "separator", "Ejector sep1", 4, 4)
    b.node("valve_sep1", "expansion_valve", "Sep1 valve (eV2)", 3, 5)
    b.node("compressor_1", "compressor", "Compressor 1", 5, 4, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("intercooler_1", "intercooler", "Intercooler 1", 5, 3, stage=1, editable=("P_int_Pa", "T_int_out_K", "T_sink_K"))
    b.node("compressor_2", "compressor", "Compressor 2", 5, 1, stage=2, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser vessel", 4, 0)
    b.node("valve_makeup", "expansion_valve", "Condensate valve (eV1)", 2, 2)
    b.node("pump_hot", "pump", "Hot loop pump", 2, 0, editable=("P_hot_loop_Pa", "eta_pump_hot"))
    b.node("valve_hot", "expansion_valve", "Hot loop valve", 3, 1, editable=("T_hot_return_K",))
    b.node("load", "load", "Cooling load", 2, 8)
    b.node("heat_sink", "heat_sink", "Heat sink", 6, 0)
    b.edge("load", "evaporator", "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")
    b.edge("intercooler_1", "heat_sink", "heat", "intercooler heat", "hot_out", "in", flow_key="Q_int_1_W")
    b.refr("sep2", "pump_cold", "evap_liquid_out", "cold_loop", "liquid_out", "suction")
    b.refr("pump_cold", "evaporator", "cold_pump_outlet", "cold_loop", "discharge", "refrigerant_in")
    b.refr("evaporator", "ejector", "cold_load_outlet", "cold_loop", "refrigerant_out", "suction")
    b.refr("sep2", "ejector", "evap_outlet", "suction", "vapour_out", "suction")
    b.refr("ejector", "sep1", "ejector_outlet", "ejector_total", "outlet", "inlet")
    b.refr("sep1", "compressor_1", "sep1_vapor_out", "vapor", "vapour_out", "suction")
    b.refr("sep1", "valve_sep1", "sep1_liquid_out", "sep1_liquid", "liquid_out", "in")
    b.refr("valve_sep1", "sep2", "sep1_return_inlet", "sep1_liquid", "out", "inlet")
    b.refr("compressor_1", "intercooler_1", "comp1_discharge", "vapor", "discharge", "refrigerant_in")
    b.refr("intercooler_1", "compressor_2", "intercooler1_outlet", "vapor", "refrigerant_out", "suction")
    b.refr("compressor_2", "condenser", "comp2_discharge", "vapor", "discharge", "refrigerant_in")
    b.refr("condenser", "valve_makeup", "cond_outlet", "makeup", "refrigerant_out", "in")
    b.refr("valve_makeup", "sep2", "makeup_inlet", "makeup", "out", "inlet_2")
    b.refr("condenser", "pump_hot", "cond_outlet", "hot_loop", "refrigerant_out", "suction")
    b.refr("pump_hot", "valve_hot", "hot_sink_outlet", "hot_loop", "discharge", "in")
    b.refr("valve_hot", "condenser", "cond_inlet", "hot_loop", "out", "refrigerant_in")
    b.power([("compressor_1", "W_comp_1_W"), ("compressor_2", "W_comp_2_W"), ("pump_cold", "W_pump_1_W"), ("pump_hot", "W_pump_2_W")], at=(6, 3))
    return b.build()


def build_open_ejector_evap_cond_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any:
    """Graphe du cycle ouvert avec éjecteurs évaporateur et condenseur (SERENADE fig. 11)."""
    b = builder_cls("open_ejector_evap_cond", params)
    b.node("sep2", "separator", "Evaporator sep2", 2, 5)
    b.node("pump_cold", "pump", "Cold loop pump", 1, 6, editable=("P_cold_loop_Pa", "eta_pump_cold"))
    b.node("evaporator", "evaporator", "Cold load (evap)", 3, 6, editable=("T_cold_return_K",))
    b.node("ejector_evap", "ejector", "Evap ejector", 3, 3, editable=_EJECTOR_PARAMS)
    b.node("sep1", "separator", "Ejector sep1", 4, 3)
    b.node("valve_sep1", "expansion_valve", "Sep1 valve (eV2)", 3, 4)
    b.node("compressor_1", "compressor", "Compressor 1", 5, 3, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("ejector_cond", "ejector", "Cond ejector", 5, 1, editable=_EJECTOR_PARAMS)
    b.node("condenser", "condenser", "Condenser vessel", 4, 0)
    b.node("valve_makeup", "expansion_valve", "Condensate valve (eV1)", 2, 2)
    b.node("pump_hot", "pump", "Hot loop pump", 2, 0, editable=("P_hot_loop_Pa", "eta_pump_hot"))
    b.node("valve_hot", "expansion_valve", "Hot loop valve", 3, 1, editable=("T_hot_return_K",))
    b.node("load", "load", "Cooling load", 2, 7)
    b.node("heat_sink", "heat_sink", "Heat sink", 5, 0)
    b.edge("load", "evaporator", "heat", "cooling load", "out", "hot_in", flow_key="Q_evap_W")
    b.edge("condenser", "heat_sink", "heat", "condenser heat", "hot_out", "in", flow_key="Q_cond_W")
    b.refr("sep2", "pump_cold", "evap_liquid_out", "cold_loop", "liquid_out", "suction")
    b.refr("pump_cold", "evaporator", "cold_pump_outlet", "cold_loop", "discharge", "refrigerant_in")
    b.refr("evaporator", "ejector_evap", "cold_load_outlet", "cold_loop", "refrigerant_out", "suction")
    b.refr("sep2", "ejector_evap", "evap_outlet", "suction", "vapour_out", "suction")
    b.refr("ejector_evap", "sep1", "ejector_outlet", "ejector_total", "outlet", "inlet")
    b.refr("sep1", "compressor_1", "sep1_vapor_out", "vapor", "vapour_out", "suction")
    b.refr("sep1", "valve_sep1", "sep1_liquid_out", "sep1_liquid", "liquid_out", "in")
    b.refr("valve_sep1", "sep2", "sep1_return_inlet", "sep1_liquid", "out", "inlet")
    b.refr("compressor_1", "ejector_cond", "comp1_discharge", "vapor", "discharge", "motive")
    b.refr("ejector_cond", "condenser", "cond_ejector_outlet", "vapor", "outlet", "refrigerant_in")
    b.refr("condenser", "valve_makeup", "cond_outlet", "makeup", "refrigerant_out", "in")
    b.refr("valve_makeup", "sep2", "makeup_inlet", "makeup", "out", "inlet_2")
    b.refr("condenser", "pump_hot", "cond_outlet", "hot_loop", "refrigerant_out", "suction")
    b.refr("pump_hot", "valve_hot", "hot_sink_outlet", "hot_loop", "discharge", "in")
    b.refr("valve_hot", "condenser", "cond_inlet", "hot_loop", "out", "refrigerant_in")
    b.power([("compressor_1", "W_comp_1_W"), ("pump_cold", "W_pump_1_W"), ("pump_hot", "W_pump_2_W")], at=(6, 4))
    return b.build()


def build_open_ejector_expansion_graph(builder_cls: type[Any], params: Mapping[str, float]) -> Any:
    """Graphe du cycle ouvert avec éjecteur en lieu et place du détendeur (SERENADE fig. 13)."""
    b = builder_cls("open_ejector_expansion", params)
    b.node("evaporator", "evaporator", "Evaporator vessel", 2, 5)
    b.node("ejector", "ejector", "Expansion ejector", 3, 4, editable=_EJECTOR_PARAMS)
    b.node("separator", "separator", "Separator", 4, 4)
    b.node("compressor_1", "compressor", "Compressor 1", 4, 2, stage=1, editable=_COMPRESSOR_PARAMS)
    b.node("condenser", "condenser", "Condenser vessel", 3, 0)
    b.node("pump_cold", "pump", "Cold loop pump", 1, 6, editable=("P_cold_loop_Pa", "eta_pump_cold"))
    b.node("valve_cold", "expansion_valve", "Cold loop valve", 3, 6, editable=("T_cold_return_K",))
    b.node("pump_hot", "pump", "Hot loop pump", 1, 0, editable=("P_hot_loop_Pa", "eta_pump_hot"))
    b.node("valve_hot", "expansion_valve", "Hot loop valve", 2, 1, editable=("T_hot_return_K",))
    b.utilities("evaporator", "condenser", load_xy=(0, 5), sink_xy=(4, 0))
    b.refr("evaporator", "ejector", "evap_outlet", "vapor", "refrigerant_out", "suction")
    b.refr("condenser", "ejector", "cond_outlet", "motive", "refrigerant_out", "motive")
    b.refr("ejector", "separator", "ejector_outlet", "total", "outlet", "inlet")
    b.refr("separator", "compressor_1", "sep_vapor_out", "motive", "vapour_out", "suction")
    b.refr("separator", "evaporator", "sep_liquid_out", "vapor", "liquid_out", "refrigerant_in")
    b.refr("compressor_1", "condenser", "comp1_discharge", "motive", "discharge", "refrigerant_in")
    b.refr("evaporator", "pump_cold", "evap_liquid_out", "cold_loop", "refrigerant_out", "suction")
    b.refr("pump_cold", "valve_cold", "cold_load_outlet", "cold_loop", "discharge", "in")
    b.refr("valve_cold", "evaporator", "evap_inlet", "cold_loop", "out", "refrigerant_in")
    b.refr("condenser", "pump_hot", "cond_outlet", "hot_loop", "refrigerant_out", "suction")
    b.refr("pump_hot", "valve_hot", "hot_sink_outlet", "hot_loop", "discharge", "in")
    b.refr("valve_hot", "condenser", "cond_inlet", "hot_loop", "out", "refrigerant_in")
    b.power([("compressor_1", "W_comp_1_W"), ("pump_cold", "W_pump_1_W"), ("pump_hot", "W_pump_2_W")], at=(5, 2))
    return b.build()


def open_graph_builders(builder_cls: type[Any]) -> dict[str, Callable[[Mapping[str, float]], Any]]:
    """Retourne la table des builders de graphes des cycles ouverts."""
    return {
        "open_base": lambda p: build_open_base_graph(builder_cls, p),
        "open_ejector_evap": lambda p: build_open_ejector_evap_graph(builder_cls, p),
        "open_ejector_evap_cond": lambda p: build_open_ejector_evap_cond_graph(builder_cls, p),
        "open_ejector_evap_two_stage": lambda p: build_open_ejector_evap_two_stage_graph(builder_cls, p),
        "open_ejector_expansion": lambda p: build_open_ejector_expansion_graph(builder_cls, p),
    }
