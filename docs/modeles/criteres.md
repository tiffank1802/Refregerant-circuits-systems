# Critères de comparaison

Les critères communs (`backend/r718_cycles/criteria/`) comparent des cycles de
bases de COP différentes sans jamais classer les COP entre eux
(`decisions/005-cop-basis.md`, `decisions/014-criteres-communs.md`). Ils ne
recalculent aucun cycle : ils lisent un `Result` et des `Conditions`.

## Paramètres requis (illustratifs)

`CriteriaParams` n'a **aucun défaut** : `T0_K`, les facteurs d'énergie primaire
(`primary_energy_per_electric`, `primary_energy_per_heat`), `tip_speed_m_per_s`
et `work_coefficient` (psi) sont fournis par l'appelant. Ce ne sont pas des
valeurs de littérature : l'API les marque `illustrative: true`, `source: null`
(`decisions/012-parametres-illustratifs.md`).

## Formules

Avec `Q_evap` la chaleur frigorifique des conditions [W] :

```text
exergie du froid     = Q_evap * (T0/T_evap − 1)          None si T0 <= T_evap
exergie électrique   = puissance électrique                [W]
exergie de chaleur   = Q_gen * (1 − T0/T_heat)             bornée à 0
rendement exergétique = exergie_froid / (électrique + chaleur)
énergie primaire     = P_el*pe_el + Q_gen*pe_heat          [W]
COP primaire         = Q_evap / énergie_primaire          None si nul
rapport de Carnot    = COP / (T_evap/(T_cond − T_evap))    base électrique
roues                = Σ_k ceil(w_k/(psi*u_tip²)) ; continu = Σ_k w_k/(psi*u_tip²)
Mach de pointe       = u_tip / a(entrée du premier compresseur)
aires éjecteur       = diagnostics / (Q_evap en kW)
```

`w_k` est le travail massique réel de l'étage k [J/kg], dérivé des points
d'état et des rôles par la carte des étages (`criteria/stage_map.py`) : chaque
topologie du registre `TOPOLOGIES` doit y avoir une entrée (testée). `T_heat`
est un paramètre explicite ou `T_gen_K` du résultat.

## Sorties et bases

`CriteriaResult` contient les valeurs (ou `None`), une raison pour chaque
`None`, les avertissements et la `cop_basis` recopiée. Les valeurs absolues
sont en W, le travail massique total en J/kg, la température de refoulement en
K ; les débits volumiques sont par kW de froid (m3/s par kW) et les aires
éjecteur en m2 par kW. Le rapport de Carnot n'est défini que pour une base
électrique ; les critères compresseur valent `None` sans compresseur.

## Hypothèses et limites

- La chaleur est supposée fournie de façon **isotherme** à `T_heat` : c'est
  optimiste, car le liquide est préchauffé jusqu'à `T_gen` par toute source
  réelle (limitation documentée, formule inchangée).
- À `pe_heat = 0` (chaleur gratuite), le COP primaire ne reflète que la pompe :
  un avertissement est émis et la décision se lit dans le seuil de
  rentabilité (`balayages.md`).
- Les paramètres illustratifs ci-dessus rendent exergie et énergie primaire
  dépendantes d'hypothèses non validées (voir `validation.md`).
