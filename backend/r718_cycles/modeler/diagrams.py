"""Données de diagrammes thermodynamiques (p-h, T-s) pour un fluide pur.

Le module calcule les familles de courbes des diagrammes de
réfrigération — cloche de saturation, titres, isobares, isothermes,
isentropes, isenthalpes, isochores — exclusivement via le protocole
``PropertyBackend`` de ``r718_cycles.props`` (aucun appel CoolProp
direct ici). Chaque point hors domaine est simplement omis : les
lignes sont rendues en segments contigus, jamais extrapolés.

Les plages par défaut dérivent des températures triple/critique du
fluide ; un domaine explicite (zoom du Studio) peut les resserrer.
Les coordonnées sont renvoyées en unités SI (p [Pa], h [J/kg],
s [J/(kg K)], T [K]) ; la conversion d'affichage appartient au client.
"""

from __future__ import annotations

import math
from typing import Any

from r718_cycles.props import PropertyDomainError, backend_for_fluid

FAMILIES = ("dome", "quality", "isobars", "isotherms", "isentropes", "isenthalps", "isochores")

_FAMILY_LABELS = {
    "dome": "Saturation dome",
    "quality": "Quality lines",
    "isobars": "Isobars",
    "isotherms": "Isotherms",
    "isentropes": "Isentropes",
    "isenthalps": "Isenthalps",
    "isochores": "Isochores",
}

_QUALITIES = (0.1, 0.2, 0.4, 0.6, 0.8, 0.9)


def _linspace(lo: float, hi: float, n: int) -> list[float]:
    if n <= 1:
        return [lo]
    return [lo + (hi - lo) * i / (n - 1) for i in range(n)]


def _logspace(lo: float, hi: float, n: int) -> list[float]:
    return [math.exp(math.log(lo) + (math.log(hi) - math.log(lo)) * i / max(1, n - 1)) for i in range(n)]


def _format_value(value: float, digits: int = 3) -> str:
    return f"{value:.{digits}g}"


def _pressure_label(p_pa: float) -> str:
    if p_pa >= 1e6:
        return f"p = {_format_value(p_pa / 1e6, 2)} MPa"
    if p_pa >= 1e3:
        return f"p = {_format_value(p_pa / 1e3, 2)} kPa"
    return f"p = {_format_value(p_pa, 2)} Pa"


class _DiagramBuilder:
    """Assemble les familles de courbes d'un diagramme pour un backend donné."""

    def __init__(self, backend: Any, diagram: str, n_points: int, domain: dict[str, Any]) -> None:
        self.backend = backend
        self.diagram = diagram
        self.n = n_points
        t_crit = backend.critical_temperature()
        t_trip = backend.triple_point_temperature()
        t_lo = float(domain.get("t_lo_k") or (t_trip + 2.0))
        t_hi = float(domain.get("t_hi_k") or (t_crit - 4.0))
        if not (t_trip < t_lo < t_hi < t_crit):
            t_lo, t_hi = t_trip + 2.0, t_crit - 4.0
        self.t_lo, self.t_hi = t_lo, t_hi
        p_lo_sat = backend.saturation_pressure(t_lo)
        p_hi_sat = backend.saturation_pressure(t_hi)
        self.p_lo = float(domain.get("p_lo_pa") or p_lo_sat)
        self.p_hi = float(domain.get("p_hi_pa") or p_hi_sat)
        if not (0.0 < self.p_lo < self.p_hi):
            self.p_lo, self.p_hi = p_lo_sat, p_hi_sat

    def _xy(self, key1: str, value1: float, key2: str, value2: float) -> tuple[float, float] | None:
        """Point (x, y) du diagramme depuis une paire valide, None hors domaine."""
        try:
            state = self.backend.state(key1, value1, key2, value2)
        except PropertyDomainError:
            return None
        # Écarte les états physiquement valides mais hors échelle du graphe
        # (surchauffe extrême des balayages à basse pression).
        if not (self.t_lo - 40.0 <= state.T_K <= self.t_hi + 80.0):
            return None
        if self.diagram == "ph":
            return state.P_Pa, state.h_J_per_kg
        return state.s_J_per_kgK, state.T_K

    def _line(self, pairs: list[tuple[str, float, str, float]]) -> list[list[list[float]]]:
        """Polyligne en segments contigus (les échecs brisent la ligne)."""
        segments: list[list[list[float]]] = []
        current: list[list[float]] = []
        for key1, value1, key2, value2 in pairs:
            point = self._xy(key1, value1, key2, value2)
            if point is None:
                if len(current) >= 2:
                    segments.append(current)
                current = []
                continue
            current.append([point[0], point[1]])
        if len(current) >= 2:
            segments.append(current)
        return segments

    def dome(self) -> dict[str, Any]:
        temps = _linspace(self.t_lo, self.t_hi, max(self.n, 48))
        liquid = [("T", t, "Q", 0.0) for t in temps]
        vapor = [("T", t, "Q", 1.0) for t in temps]
        return {"label": _FAMILY_LABELS["dome"], "lines": [
            {"key": "dome_liquid", "label": "Saturated liquid", "segments": self._line(liquid)},
            {"key": "dome_vapor", "label": "Saturated vapor", "segments": self._line(vapor)},
        ]}

    def quality(self) -> dict[str, Any]:
        pressures = _logspace(self.p_lo, self.p_hi, self.n)
        lines = []
        for x in _QUALITIES:
            pairs = [("P", p, "Q", x) for p in pressures]
            lines.append({"key": f"x_{x}", "label": f"x = {x:.2f}", "segments": self._line(pairs)})
        return {"label": _FAMILY_LABELS["quality"], "lines": lines}

    def isobars(self) -> dict[str, Any]:
        pressures = _logspace(self.p_lo, self.p_hi, 7)
        lines = []
        for p in pressures:
            try:
                t_sat = self.backend.saturation_temperature(p)
            except PropertyDomainError:
                continue
            t0 = max(self.t_lo, t_sat - 35.0)
            t1 = min(self.t_hi + 80.0, t_sat + 90.0)
            if t1 <= t0:
                continue
            pairs = [("P", p, "T", t) for t in _linspace(t0, t1, self.n)]
            lines.append({"key": f"p_{p:.6g}", "label": _pressure_label(p), "segments": self._line(pairs)})
        return {"label": _FAMILY_LABELS["isobars"], "lines": lines}

    def isotherms(self) -> dict[str, Any]:
        temps = _linspace(self.t_lo, self.t_hi, 7)
        pressures = _logspace(self.p_lo / 3.0, self.p_hi, self.n)
        lines = []
        for t in temps:
            pairs = [("P", p, "T", t) for p in pressures]
            label = f"T = {_format_value(t - 273.15, 3)} °C"
            lines.append({"key": f"T_{t:.4f}", "label": label, "segments": self._line(pairs)})
        return {"label": _FAMILY_LABELS["isotherms"], "lines": lines}

    def _sweep_reference(self, key: str, mapping: Any, values: list[float]) -> dict[str, Any]:
        """Lignes à propriété constante (s, h ou rho) balayant la pression."""
        pressures = _logspace(self.p_lo / 3.0, self.p_hi, self.n)
        lines = []
        for ref in values:
            pairs = [("P", p, key, ref) for p in pressures]
            lines.append({"key": f"{key}_{ref:.6g}", "label": mapping(ref), "segments": self._line(pairs)})
        return {"lines": lines}

    def _sat_vapor(self, key: str) -> tuple[list[float], list[float]]:
        temps = _linspace(self.t_lo, self.t_hi, 5)[1:-1] + [self.t_hi]
        values: list[float] = []
        labels: list[float] = []
        for t in temps:
            if key == "S":
                values.append(self.backend.state("T", t, "Q", 1.0).s_J_per_kgK)
            elif key == "H":
                values.append(self.backend.state("T", t, "Q", 1.0).h_J_per_kg)
            else:  # rho : de la vapeur saturée (basse) au liquide (haute)
                values.append(self.backend.state("T", t, "Q", 1.0).rho_kg_per_m3)
            labels.append(t)
        return values, labels

    def isentropes(self) -> dict[str, Any]:
        refs, _temps = self._sat_vapor("S")
        fam = self._sweep_reference("S", lambda s: f"s = {_format_value(s / 1000.0, 3)} kJ/kgK", refs)
        return {"label": _FAMILY_LABELS["isentropes"], "lines": fam["lines"]}

    def isenthalps(self) -> dict[str, Any]:
        refs, _temps = self._sat_vapor("H")
        fam = self._sweep_reference("H", lambda h: f"h = {_format_value(h / 1000.0, 3)} kJ/kg", refs)
        return {"label": _FAMILY_LABELS["isenthalps"], "lines": fam["lines"]}

    def isochores(self) -> dict[str, Any]:
        rho_lo = self.backend.state("T", self.t_hi, "Q", 1.0).rho_kg_per_m3
        rho_hi = self.backend.state("T", self.t_lo, "Q", 0.0).rho_kg_per_m3
        refs = _logspace(max(rho_lo, 1e-6), rho_hi, 7)
        fam = self._sweep_reference("D", lambda r: f"rho = {_format_value(r, 3)} kg/m3", refs)
        return {"label": _FAMILY_LABELS["isochores"], "lines": fam["lines"]}

    def build(self, families: list[str]) -> dict[str, Any]:
        methods = {
            "dome": self.dome,
            "quality": self.quality,
            "isobars": self.isobars,
            "isotherms": self.isotherms,
            "isentropes": self.isentropes,
            "isenthalps": self.isenthalps,
            "isochores": self.isochores,
        }
        return {name: methods[name]() for name in families if name in methods}


def diagram_data(fluid: str, diagram: str, families: list[str] | None = None, n_points: int = 48, domain: dict[str, Any] | None = None) -> dict[str, Any]:
    """Courbes des familles demandées pour le diagramme ``ph`` ou ``ts`` d'un fluide pur.

Rôle :
    Calculer, pour le fluide pur demandé, les polylignes des familles
    thermodynamiques utiles aux diagrammes p-h et T-s du Studio
    (cloche de saturation, titres, isobares, isothermes, isentropes,
    isenthalpes, isochores), en coordonnées SI, prêtes pour affichage
    et export.

Entrées (unités) :
    ``fluid`` (nom ou alias CoolProp) ; ``diagram`` (« ph » ou
    « ts ») ; ``families`` (sous-liste de ``FAMILIES``, défaut toutes) ;
    ``n_points`` (points par balayage, borné à [8, 200]) ;
    ``domain`` (optionnel : ``t_lo_k``, ``t_hi_k``, ``p_lo_pa``,
    ``p_hi_pa`` resserrant les plages par défaut du fluide).

Sorties (unités) :
    ``status`` (« ok » ou « error » avec ``reason``), ``fluid``
    canonique, ``families`` (chaque famille : libellé et lignes
    ``{key, label, segments}``, segments = listes imbriquées de
    couples [x, y] SI : p [Pa] et h [J/kg] pour « ph », s [J/(kg K)]
    et T [K] pour « ts »), ``critical_t_k`` et ``ranges`` utilisées.

Équations :
    Aucune en propre : chaque point est l'état du backend de
    propriétés sur la paire qui définit la famille (saturation
    (T, Q), titre (P, Q), isobare/isotherme (P, T), isentrope
    (P, S), isenthalpe (P, H), isochore (P, D)).

Hypothèses :
    Fluide pur CoolProp ; températures strictement entre les points
    triple et critique par défaut (sous-critique).

Limites :
    Les points hors domaine du backend — et les états valides mais
    très hors échelle du graphe (surchauffe extrême à basse pression)
    — sont omis (segments brisés, jamais extrapolés) ; aucun point
    d'état de cycle n'est calculé
    ici — la fenêtre des lignes peut donc manquer une partie du
    domaine transcritique, non couvert.

Statuts :
    « error » si le fluide est inconnu, le diagramme invalide ou les
    bornes incohérentes ; aucun nombre fabriqué dans ce cas.

Références :
    ``r718_cycles.props.backend_for_fluid`` (seul accès CoolProp).
"""
    if diagram not in ("ph", "ts"):
        return {"status": "error", "reason": f"unknown diagram {diagram!r} (expected 'ph' or 'ts')", "fluid": fluid, "diagram": diagram, "families": {}}
    try:
        backend = backend_for_fluid(fluid)
    except PropertyDomainError as exc:
        return {"status": "error", "reason": str(exc), "fluid": fluid, "diagram": diagram, "families": {}}
    requested = [f for f in (families or list(FAMILIES)) if f in FAMILIES]
    n = max(8, min(200, int(n_points or 48)))
    try:
        builder = _DiagramBuilder(backend, diagram, n, domain or {})
        families_data = builder.build(requested)
    except PropertyDomainError as exc:
        return {"status": "error", "reason": str(exc), "fluid": backend.fluid, "diagram": diagram, "families": {}}
    return {
        "status": "ok",
        "reason": None,
        "fluid": backend.fluid,
        "diagram": diagram,
        "families": families_data,
        "critical_t_k": backend.critical_temperature(),
        "ranges": {"t_lo_k": builder.t_lo, "t_hi_k": builder.t_hi, "p_lo_pa": builder.p_lo, "p_hi_pa": builder.p_hi},
    }


__all__ = ["FAMILIES", "diagram_data"]
