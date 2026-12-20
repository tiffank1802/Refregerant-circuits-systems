# r718_cycles.components.ejector_sections

Module : `backend/r718_cycles/components/ejector_sections.py`

<!-- GENERATED:begin -->
## `class EjectorSections`

Sections calculées pour un point éjecteur ``ok``.

Tient les aires du col, de la sortie de tuyère et du mélange, leurs
rapports, et le flux massique maximal G au col, au débit moteur demandé.

**Entrées (unités)**

```text
``status``/``reason``/``warnings`` ; les aires (m²) et rapports (1)
sont None sauf si ``status`` vaut ``ok``.
```

**Sorties (unités)**

```text
``throat_area_m2``, ``nozzle_exit_area_m2``, ``mixing_area_m2`` (m²) ;
``nozzle_exit_to_throat_ratio``, ``mixing_to_throat_ratio`` (1) ;
``G_max_kg_per_m2s`` (kg/(m² s)) ; ``P_throat_Pa`` (Pa) ;
``m_motive_kg_per_s`` (kg/s).
```

**Équations**

```text
(E13) flux massique isentropique et son maximum, (E14) aire du col,
(E15) aire de sortie de tuyère, (E16) aire de mélange — voir
docs/ejector_model.md §5.
```

**Hypothèses**

Col sur la détente isentropique HEM, sans eta_nozzle (choix documenté
en §5 du modèle) ; aires proportionnelles au débit moteur.

**Limites**

Le col isentropique est indicatif (le col réel est en amont de la
sortie, où les pertes existent déjà partiellement) ; aucun nombre de
Mach ; les sections sont des conséquences du point calculé et ne
contraignent pas w.

**Statuts**

``infeasible`` si le point n'est pas ``ok``, si le débit moteur est
<= 0, si le maximum de G n'est pas intérieur (E13) ou si G_max <= 0 ;
``out_of_domain`` si un état sort du domaine du backend.

**Références**

TODO: à compléter après vérification des sources.

## `def ejector_sections(backend: PropertyBackend, point: EjectorPoint, m_motive_kg_per_s: float) -> EjectorSections`

Calcule les sections d'un éjecteur pour un débit moteur donné.

Transforme un ``EjectorPoint`` (E1)-(E12) en aires (E13)-(E16).

**Entrées (unités)**

```text
``backend`` (PropertyBackend) ; ``point`` (EjectorPoint ok, états en
SI) ; ``m_motive_kg_per_s`` (kg/s) : débit moteur de dimensionnement.
```

**Sorties (unités)**

```text
``EjectorSections`` : aires en m², rapports en 1, ``G_max`` en
kg/(m² s), ``P_throat_Pa`` en Pa. Les aires sont proportionnelles à
``m_motive_kg_per_s``.
```

**Équations**

```text
(E13) G(P) = rho(P, s_m)·sqrt(2·(h_m − h(P, s_m))) et son maximum ;
(E14) A_col = m_m/G_max ; (E15) A_1 = m_m/(rho_1·u_1) ;
(E16) A_mix = (1+w)·m_m/(rho_mix·u_mix).
```

**Hypothèses**

Col isentropique HEM sans eta_nozzle ; sortie de tuyère sur l'état
réel (eta_nozzle appliqué via le point) ; mélange sur l'état statique.

**Limites**

Voir la classe : col indicatif, pas de Mach, sections non contraignantes.

**Statuts**

``infeasible`` si le point n'est pas ``ok``, si le débit est <= 0 ou
non fini, ou si le maximum de (E13) n'est pas intérieur ;
``out_of_domain`` si un appel backend échoue. Un type faux lève
``TypeError`` (erreur de programmation).

**Références**

TODO: à compléter après vérification des sources (voir docs/ejector_model.md, (E13)-(E16)).
<!-- GENERATED:end -->
