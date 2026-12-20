# r718_cycles.cycles.simple_stage

Module : `backend/r718_cycles/cycles/simple_stage.py`

<!-- GENERATED:begin -->
## `def run_simple_stage(conditions: Conditions, params: Mapping[str, float], backend: PropertyBackend | None = None) -> Result`

Exécute le cycle frigorifique à un seul étage.

Calcule les quatre états, le débit imposé par le duty frigorifique,
la puissance du compresseur et le COP électrique.

**Entrées (unités)**

```text
``conditions`` (T_evap_K, T_cond_K en K ; Q_evap_W en W ;
T_source_K optionnel) ; ``params`` : ``eta_is`` (1, requis, dans
(0, 1], sans défaut) ; ``backend`` optionnel (défaut : backend
CoolProp partagé).
```

**Sorties (unités)**

```text
``Result`` (SI) : COP (1, base électrique), puissance électrique (W),
duty condenseur (W), débit massique (kg/s), débit volumique aspiré
(m3/s), rapport de pression (1), température de refoulement (K),
quatre points d'état.
```

**Équations**

```text
États : 1 vapeur saturée (T_evap, x=1) ; 3 liquide saturé
(T_cond, x=0) ; 2 par le composant compresseur (h2 = h1 +
(h2s − h1)/eta_is à P_cond) ; 4 par détente isenthalpique
h4 = h3 à P_evap. Puis m = Q_evap/(h1 − h4), W = m·(h2 − h1),
COP = Q_evap/W, bilan Q_cond = Q_evap + W.
```

**Hypothèses**

Celles du module : sorties saturées, détendeur isenthalpique,
aucune perte de pression.

**Limites**

Un seul étage (refoulement très chaud aux forts rapports de
pression) ; rendement constant sans carte de compresseur ; pas de
surchauffe ni de sous-refroidissement imposés.

**Statuts**

``infeasible`` si eta_is manque ou est hors (0, 1], si
Q_evap <= 0, si T_cond <= T_evap, ou si l'effet frigorifique ou le
travail massique n'est pas positif ; ``out_of_domain`` si T_evap est
sous le point triple (273,16 K — garde explicite, CoolProp extrapole
en dessous) ou hors domaine backend. Les types faux lèvent
``TypeError`` (erreur de programmation).

**Références**

TODO: à compléter après vérification des sources (voir la docstring du module ; le modèle d'éjecteur n'intervient pas ici).
<!-- GENERATED:end -->
