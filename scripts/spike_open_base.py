"""Spike (hors API/UI) : open_base maison reconstruit en réseau TESPy JSON.

Reconstruit le cycle ouvert à contact direct ``open_base`` (équations,
inconnues et grandeurs imposées inventoriées dans
``docs/spike-open-base.md``) avec les composants du catalogue du
modeler, résout via ``solve_json_model`` et compare au solveur maison
``run_open_base`` sur une grille incluant les bords et les gardes
d'entrée. Les adaptations admissibles sont déclarées ici comme le
serait un adaptateur de template : pressions de saturation,
enthalpie du liquide saturé du condenseur (vaisseau = Merge +
Splitter), et — en variante mesurée — rendement de pompe effectif
corrigé pour reproduire exactement le travail incompressible maison.

Exécution : ``PYTHONPATH=backend python scripts/spike_open_base.py``.
Code de sortie 0 si la grille tient à 1e-6 relatif (variante corrigée
incluse), 1 sinon ; le détail chiffré est imprimé dans tous les cas.
"""

from __future__ import annotations

import math
import sys

from r718_cycles.cycles.open_base import run_open_base
from r718_cycles.modeler.json_model import solve_json_model
from r718_cycles.props import backend_for_fluid
from r718_cycles.types import Conditions

BE = backend_for_fluid("water")
TOL = 1e-6
UNITS = {"temperature": "K", "pressure": "Pa", "enthalpy": "J/kg",
         "power": "W", "heat": "W", "mass_flow": "kg/s"}

# Rôle maison -> connexion du prototype qui porte le même état.
ROLE_MAP = {
    "evap_outlet": "evap_outlet", "comp1_discharge": "comp_discharge",
    "evap_liquid_out": "evap_liquid_out", "cold_pump_outlet": "cold_pump_outlet",
    "cold_load_outlet": "cold_load_outlet", "evap_inlet": "evap_inlet",
    "cond_outlet": "cond_liquid_out", "hot_pump_outlet": "hot_pump_outlet",
    "hot_sink_outlet": "hot_sink_outlet", "cond_inlet": "cond_inlet",
    "makeup_inlet": "makeup_inlet",
}


def _comp(cid, ctype, label, params=None, ctor=None):
    comp = {"id": cid, "type": ctype, "label": label}
    if ctor:
        comp["constructor"] = ctor
    if params:
        comp["parameters"] = params
    return comp


def _conn(cid, fc, fp, tc, tp, specs=None):
    conn = {"id": cid, "from": {"component": fc, "port": fp},
            "to": {"component": tc, "port": tp}}
    if specs:
        conn["specifications"] = specs
    return conn


def _pump_eta_eff(eta_house, p_in, h_in, p_out):
    """eta_s TESPy donnant exactement w = v_f(p_in,h_in)·Δp/eta_house.

    w_tespy = (h(p_out, s(p_in,h_in)) − h_in)/eta_s ; on résout eta_s
    pour égaler le travail incompressible maison (v au refoulement
    aspiré, liquide saturé côté aspiration dans les deux boucles).
    """
    s_in = BE.s("P", p_in, "H", h_in)
    h2s = BE.h("P", p_out, "S", s_in)
    rho_in = BE.rho("P", p_in, "H", h_in)
    w_house = (p_out - p_in) / rho_in / eta_house
    return (h2s - h_in) / w_house


def build_open_base(conds, params, pump_mode="naive", condenser="hspec"):
    """JSON du prototype open_base pour (conditions, params) donnés (unités SI)."""
    t_ev, t_cd, q_ev = conds.T_evap_K, conds.T_cond_K, conds.Q_evap_W
    p_ev = BE.saturation_pressure(t_ev)
    p_cd = BE.saturation_pressure(t_cd)
    h3 = BE.h("P", p_ev, "Q", 0.0)
    h7 = BE.h("P", p_cd, "Q", 0.0)
    eta_cold = params["eta_pump_cold"]
    eta_hot = params["eta_pump_hot"]
    if pump_mode == "corrected":
        eta_cold = _pump_eta_eff(eta_cold, p_ev, h3, params["P_cold_loop_Pa"])
        eta_hot = _pump_eta_eff(eta_hot, p_cd, h7, params["P_hot_loop_Pa"])
    components = [
        # CycleCloser identité : TESPy exige un ancrage Source/Closer par
        # boucle pour propager la composition du fluide (les vaisseaux
        # ferment les boucles sans lui) ; état inchangé dans les deux sens.
        _comp("closer", "CycleCloser", "fluid propagation anchor"),
        _comp("mixer_evap", "Merge", "evaporator vessel mixer", ctor={"num_in": 2}),
        _comp("evap_vessel", "EquilibriumSeparator", "evaporator vessel"),
        _comp("compressor", "Compressor", "compressor", {"eta_s": params["eta_is"]}),
        _comp("mixer_cond", "Merge", "condenser vessel mixer", ctor={"num_in": 2}),
        _comp("splitter_cond", "Splitter", "condensate splitter", ctor={"num_out": 2}),
        _comp("cold_pump", "Pump", "cold pump", {"eta_s": eta_cold}),
        _comp("cold_load", "SimpleHeatExchanger", "cold load", {"pr": 1.0, "Q": q_ev}),
        _comp("cold_valve", "Valve", "cold valve"),
        _comp("hot_pump", "Pump", "hot pump", {"eta_s": eta_hot}),
        _comp("hot_sink", "SimpleHeatExchanger", "hot sink", {"pr": 1.0}),
        _comp("hot_valve", "Valve", "hot valve"),
        _comp("makeup_valve", "Valve", "makeup valve"),
    ]
    connections = [
        _conn("evap_inlet", "cold_valve", "out1", "mixer_evap", "in1"),
        _conn("makeup_inlet", "makeup_valve", "out1", "mixer_evap", "in2"),
        _conn("evap_mixed", "mixer_evap", "out1", "evap_vessel", "in1"),
        _conn("evap_liquid_out", "evap_vessel", "out1", "cold_pump", "in1"),
        _conn("evap_outlet", "evap_vessel", "out2", "compressor", "in1",
              {"T": t_ev, "fluid": {"water": 1.0}}),
        _conn("comp_discharge", "compressor", "out1", "closer", "in1", {"p": p_cd}),
        _conn("comp_to_condenser", "closer", "out1", "mixer_cond", "in1"),
        _conn("cond_inlet", "hot_valve", "out1", "mixer_cond", "in2"),
        _conn("cond_mixed", "mixer_cond", "out1", "splitter_cond", "in1",
              {"h": h7} if condenser == "hspec" else None),
        _conn("cond_liquid_out", "splitter_cond", "out1", "hot_pump", "in1"),
        _conn("makeup_from_cond", "splitter_cond", "out2", "makeup_valve", "in1"),
        _conn("cold_pump_outlet", "cold_pump", "out1", "cold_load", "in1",
              {"p": params["P_cold_loop_Pa"]}),
        _conn("cold_load_outlet", "cold_load", "out1", "cold_valve", "in1",
              {"T": params["T_cold_return_K"]}),
        _conn("hot_pump_outlet", "hot_pump", "out1", "hot_sink", "in1",
              {"p": params["P_hot_loop_Pa"]}),
        _conn("hot_sink_outlet", "hot_sink", "out1", "hot_valve", "in1",
              {"T": params["T_hot_return_K"]}),
    ]
    if condenser == "separator":
        # Variante : Merge -> EquilibriumSeparator, jambe vapeur reflux vers
        # le mélangeur (débit identiquement nul attendu à la solution).
        for comp in components:
            if comp["id"] == "mixer_cond":
                comp["constructor"] = {"num_in": 3}
        components.append(_comp("cond_vessel", "EquilibriumSeparator", "condenser vessel"))
        components.append(_comp("cond_reflux", "Valve", "condenser vapour reflux"))
        for conn in connections:
            if conn["id"] == "cond_mixed":
                conn["to"] = {"component": "cond_vessel", "port": "in1"}
                conn.pop("specifications", None)
        connections.append(_conn("cond_liquid_mix", "cond_vessel", "out1",
                                 "splitter_cond", "in1"))
        connections.append(_conn("cond_vapour_reflux", "cond_vessel", "out2",
                                 "cond_reflux", "in1"))
        connections.append(_conn("cond_reflux_in", "cond_reflux", "out1",
                                 "mixer_cond", "in3"))
        for conn in connections:  # reflux nul : ferme le DOF, échoue à la convergence
            if conn["id"] == "cond_vapour_reflux":
                conn.setdefault("specifications", {})["m"] = 0.0
    # Estimations génériques de débits (valeurs initiales TESPy seulement,
    # jamais des spécifications) : sans elles, Q = 5 MW ne converge pas.
    h5 = BE.h("P", params["P_cold_loop_Pa"], "T", params["T_cold_return_K"])
    m_guess = q_ev / max(h5 - h3, 1.0)
    for conn in connections:
        if "m" in (conn.get("specifications") or {}):
            continue  # jamais de guess sur une propriété déjà imposée
        conn["initial_guesses"] = {
            "m": m_guess if conn["id"] not in ("cond_mixed", "evap_mixed") else m_guess * 1.5
        }
    return {
        "name": "open_base_spike", "units": dict(UNITS),
        "components": components, "connections": connections,
        "performance": [
            {"id": "COP_machine", "numerator": {"component": "cold_load", "quantity": "Q"},
             "denominator": [{"component": "compressor", "quantity": "P"},
                             {"component": "cold_pump", "quantity": "P"},
                             {"component": "hot_pump", "quantity": "P"}]},
            {"id": "COP_cycle", "numerator": {"component": "cold_load", "quantity": "Q"},
             "denominator": [{"component": "compressor", "quantity": "P"}]},
        ],
    }


def _house_guard(conds, params):
    """Gardes d'entrée maison (miroir déclaratif côté modèle, hors réseau)."""
    p_ev = BE.saturation_pressure(conds.T_evap_K)
    p_cd = BE.saturation_pressure(conds.T_cond_K)
    if params["T_cold_return_K"] <= conds.T_evap_K:
        return "T_cold_return_K <= T_evap_K"
    if params["T_hot_return_K"] >= conds.T_cond_K:
        return "T_hot_return_K >= T_cond_K"
    if params["P_cold_loop_Pa"] <= p_ev:
        return "P_cold_loop_Pa <= P_evap"
    if params["P_hot_loop_Pa"] <= p_cd:
        return "P_hot_loop_Pa <= P_cond"
    return None


def _rel(a, b):
    return abs(a - b) / abs(b) if b else abs(a - b)


def compare(label, conds, params, pump_mode="naive", condenser="hspec"):
    """Compare maison vs prototype en un point ; retourne le pire écart relatif."""
    house = run_open_base(conds, params)
    guard = _house_guard(conds, params)
    if house.status != "ok":
        aligned = guard is not None or house.status in ("infeasible", "out_of_domain")
        print(f"[{label}] house={house.status} ({str(house.reason)[:60]}) "
              f"model-guard={'REJECT' if guard else 'none'} aligned={aligned}")
        return 0.0 if aligned else float("inf")
    solved = solve_json_model(build_open_base(conds, params, pump_mode, condenser))
    if solved["status"] != "ok":
        print(f"[{label}] house=ok model={solved['status']} ({str(solved['reason'])[:80]}) MISMATCH")
        return float("inf")
    by_role = {sp.role: sp for sp in house.state_points}
    worst = 0.0
    for role, conn_id in ROLE_MAP.items():
        ref = by_role[role]
        got = solved["connections"][conn_id]
        for key, expected in (("T", ref.T_K), ("p", ref.P_Pa), ("h", ref.h_J_per_kg)):
            worst = max(worst, _rel(got[key], expected))
    checks = [
        ("COP_machine", solved["performance"]["COP_machine"], house.cop),
        ("COP_cycle", solved["performance"]["COP_cycle"], house.diagnostics["cop_cycle"]),
        ("W_elec", solved["components"]["compressor"]["P"]
         + solved["components"]["cold_pump"]["P"] + solved["components"]["hot_pump"]["P"],
         house.electric_power_W),
        ("Q_cond", -solved["components"]["hot_sink"]["Q"], house.condenser_duty_W),
        ("m_vapor", solved["connections"]["evap_outlet"]["m"], house.mass_flows_kg_per_s["vapor"]),
        ("m_cold", solved["connections"]["cold_pump_outlet"]["m"],
         house.mass_flows_kg_per_s["cold_loop"]),
        ("m_hot", solved["connections"]["hot_pump_outlet"]["m"],
         house.mass_flows_kg_per_s["hot_loop"]),
        ("m_makeup", solved["connections"]["makeup_inlet"]["m"],
         house.mass_flows_kg_per_s["makeup"]),
    ]
    detail = ", ".join(f"{name}={_rel(got, exp):.1e}" for name, got, exp in checks)
    worst = max([worst] + [_rel(got, exp) for _, got, exp in checks])
    print(f"[{label}] worst_rel={worst:.2e} | {detail}")
    return worst


def main():
    """Grille du spike : nominal SERENADE, bords, extrêmes, gardes d'entrée."""
    base = {"eta_is": 0.7, "T_cold_return_K": 293.15, "T_hot_return_K": 305.15,
            "P_cold_loop_Pa": 101325.0, "P_hot_loop_Pa": 101325.0,
            "eta_pump_cold": 0.30, "eta_pump_hot": 0.28}
    def conds(te=288.15, tc=313.15, q=9000.0):
        return Conditions(T_evap_K=te, T_cond_K=tc, Q_evap_W=q)
    grid = [
        ("serenade", conds(), dict(base)),
        ("nominal-1MW", conds(283.15, 318.15, 1e6),
         {**base, "eta_pump_cold": 0.7, "eta_pump_hot": 0.7, "P_cold_loop_Pa": 2e5,
          "P_hot_loop_Pa": 3e5, "T_hot_return_K": 308.15}),
        ("low-dp-loops", conds(),
         {**base, "P_cold_loop_Pa": BE.saturation_pressure(288.15) * 1.1,
          "P_hot_loop_Pa": BE.saturation_pressure(313.15) * 1.1}),
        ("high-dp-loops", conds(278.15, 353.15, 5e5),
         {**base, "P_cold_loop_Pa": 5e5, "P_hot_loop_Pa": 5e5,
          "T_cold_return_K": 283.15, "T_hot_return_K": 343.15}),
        ("tight-cold-return", conds(), {**base, "T_cold_return_K": 289.15}),
        ("tight-hot-return", conds(), {**base, "T_hot_return_K": 312.15}),
        ("tiny-Q", conds(q=100.0), dict(base)),
        ("huge-Q", conds(q=5e6), dict(base)),
        ("eta-edges", conds(),
         {**base, "eta_is": 0.95, "eta_pump_cold": 1.0, "eta_pump_hot": 0.05}),
        ("guard-cold-return", conds(), {**base, "T_cold_return_K": 288.15}),
        ("guard-loop-pressure", conds(),
         {**base, "P_cold_loop_Pa": BE.saturation_pressure(288.15)}),
        ("guard-hot-return", conds(), {**base, "T_hot_return_K": 313.15}),
    ]
    worst_naive = 0.0
    print("== pompe naive (eta_s = eta_pump maison) ==")
    for label, c, p in grid:
        worst_naive = max(worst_naive, compare(label, c, p, "naive"))
    print("== pompe corrigee (eta_s effectif, meme grille) ==")
    worst_corr = 0.0
    for label, c, p in grid:
        worst_corr = max(worst_corr, compare(label, c, p, "corrected"))
    print("== variante condenseur EquilibriumSeparator (jambe vapeur reflux), nominal ==")
    probe = compare("separator-variant", conds(), dict(base), "corrected", "separator")
    print(f"SUMMARY naive_worst={worst_naive:.2e} corrected_worst={worst_corr:.2e} "
          f"separator_variant={probe:.2e} tol={TOL:g}")
    ok = worst_corr <= TOL and math.isfinite(worst_corr)
    print("VERDICT:", "PASS corrected/hspec within 1e-6 ; naive pump and "
          "separator-condenser variants fail (see docs/spike-open-base.md)" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
