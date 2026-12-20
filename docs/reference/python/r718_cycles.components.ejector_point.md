# r718_cycles.components.ejector_point

Module : `backend/r718_cycles/components/ejector_point.py`

<!-- GENERATED:begin -->
## `class EjectorPoint`

Point de fonctionnement 1D d'un éjecteur (HEM).

Tient les états calculés (sortie de tuyère, mélange statique, sortie
du diffuseur), les vitesses et la pression de sortie d'un point de conception.

**Entrées (unités)**

```text
``status``/``reason``/``warnings`` ; ``h_motive_J_per_kg`` (J/kg),
``P_motive_Pa`` (Pa), ``s_motive_J_per_kgK`` (J/(kg K)),
``h_suction_J_per_kg`` (J/kg), ``P_suction_Pa`` (Pa), ``w`` (1).
```

**Sorties (unités)**

```text
``nozzle_exit_state``, ``mixed_state``, ``outlet_state`` (FluidState, SI) ;
``u_motive_m_per_s``, ``u_mix_m_per_s`` (m/s) ; ``x_nozzle_exit`` (1 ou None) ;
``h0_mix_J_per_kg``, ``h_mix_J_per_kg``, ``h_out_s_J_per_kg`` (J/kg) ;
``s_mix_J_per_kgK`` (J/(kg K)) ; ``P_out_Pa`` (Pa) ;
``diffuser_root_iterations`` (1).
```

**Équations**

```text
(E1)-(E12) de docs/ejector_model.md, calculées par ``_ejector_point_impl``.
```

**Hypothèses**

HEM, écoulement 1D permanent adiabatique, aspiration au repos (E5),
mélange à pression constante, sortie du diffuseur à l'arrêt (E12).

**Limites**

Aucun nombre de Mach (son diphasique non fiable dans CoolProp) ;
pas de choc ni de blocage de l'écoulement secondaire ; vitesses de
tuyère supérieures à 1000 m/s irréalistes en HEM.

**Statuts**

``ok`` si les états sont calculés ; ``infeasible``/``out_of_domain``
sinon, avec ``reason`` (les champs numériques sont alors None).

**Références**

TODO: à compléter après vérification des sources.

## `def ejector_point(backend: PropertyBackend, h_motive_J_per_kg: float, P_motive_Pa: float, h_suction_J_per_kg: float, P_suction_Pa: float, w: float, eta_nozzle: float, eta_mix: float, eta_diffuser: float) -> EjectorPoint`

Point éjecteur mémoïsé.

Calcule le point éjecteur (E1)-(E12) pour un taux d'entraînement ``w``
donné, avec mise en cache des appels identiques : le balayage en w
(40 points) est partagé entre tous les points de grille ayant les
mêmes états d'arrêt moteur/aspiré.

**Entrées (unités)**

```text
``backend`` : backend de propriétés (PropertyBackend) ;
``h_motive_J_per_kg`` (J/kg) et ``P_motive_Pa`` (Pa) : état d'arrêt
moteur ; ``h_suction_J_per_kg`` (J/kg) et ``P_suction_Pa`` (Pa) :
état d'arrêt aspiré ; ``w`` (1) : rapport débit aspiré/débit moteur ;
``eta_nozzle``, ``eta_mix``, ``eta_diffuser`` (1) : rendements
requis, sans défaut.
```

**Sorties (unités)**

```text
``EjectorPoint`` : ``status``/``reason``/``warnings`` ;
``nozzle_exit_state``, ``mixed_state``, ``outlet_state`` (états SI :
K, Pa, J/kg, J/(kg K), kg/m3, titre en 1 ou None) ;
``u_motive_m_per_s`` et ``u_mix_m_per_s`` (m/s) ; ``x_nozzle_exit``
(1 ou None) ; ``h0_mix_J_per_kg``, ``h_mix_J_per_kg``,
``h_out_s_J_per_kg`` (J/kg) ; ``s_mix_J_per_kgK`` (J/(kg K)) ;
``P_out_Pa`` (Pa) ; ``diffuser_root_iterations`` (1) ; champs
d'entrée recopiés (mêmes unités). Des appels répétés aux mêmes
entrées exactes renvoient le même objet immuable.
```

**Équations**

```text
(E1) entropie motrice ; (E2) détente isentropique ; (E3) enthalpie
réelle de sortie de tuyère ; (E4) vitesse de sortie ; (E5) aspiration
au repos ; (E6) quantité de mouvement du mélange ; (E7) énergie
totale du mélange ; (E8) enthalpie statique mélangée ; (E9) entropie
mélangée ; (E10) enthalpie de recompression partielle ; (E11) pression
de sortie par recherche de racine sur s(P, h) ; (E12) sortie à l'arrêt
h0_mix. Détail : docs/ejector_model.md.
```

**Hypothèses**

Équilibre homogène (HEM) ; écoulement 1D permanent adiabatique ;
tuyère adaptée à P_s ; mélange à pression constante avec u_s = 0 (E5) ;
rendements constants fournis par l'appelant ; sortie du diffuseur à
vitesse nulle (E12). Le cache (50000 entrées) ne change aucun résultat.

**Limites**

Condensation/flash hors équilibre non modélisés (vitesses de tuyère
~1000 m/s) ; aucun nombre de Mach (son diphasique non fiable) ;
pas de choc explicite ; pas de blocage de l'écoulement secondaire
(w algébrique) ; cache local au processus (perdu à l'arrêt).

**Statuts**

``infeasible`` si un rendement est hors (0, 1], si w < 0, si
P_m <= P_s, si la chute isentropique est <= 0, si h_mix < hf(P_s) (E8)
ou si le résidu en P_m dépasse la tolérance (E11) ;
``out_of_domain`` si un état sort du domaine du backend. Les types
faux lèvent ``TypeError``.

**Références**

TODO: à compléter après vérification des sources.
<!-- GENERATED:end -->
