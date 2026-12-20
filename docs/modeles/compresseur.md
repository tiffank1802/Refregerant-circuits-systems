# Compresseur

Composant unique : compression adiabatique à rendement isentropique constant
(`backend/r718_cycles/components/compressor.py`).

## Équations

Pour un état d'aspiration `1` et une pression de refoulement `P_ref` :

```text
h2s = h(P_ref, s1)                fin isentropique jusqu'à P_ref
h2  = h1 + (h2s − h1) / eta_is    état réel de refoulement
w   = h2 − h1                    travail massique [J/kg]
```

`eta_is = (h2s − h1) / (h2 − h1)` est le rendement isentropique choisi par
l'appelant ; il n'existe **aucune valeur par défaut** (les valeurs des tests
sont des fixtures marquées `# TODO: verify source`).

## Hypothèses

- Écoulement permanent et adiabatique (aucune perte vers l'extérieur).
- Énergies cinétique et potentielle négligées dans le composant.
- Rendement isentropique constant au point de calcul (pas de carte de
  compresseur).
- Aucune perte de pression interne : les états sont évalués exactement aux
  pressions d'aspiration et de refoulement.

## Entrées et sorties

`compress(backend, suction, discharge_pressure_Pa, eta_is)` renvoie l'état
réel de refoulement à `discharge_pressure_Pa` (K, Pa, J/kg, J/(kg K), kg/m3,
titre 1 ou `None`). `specific_work_J_per_kg(suction, discharge)` renvoie
`h2 − h1` (positif en compression).

## Statuts

`ValueError` si `eta_is` est hors (0, 1] ou si la pression est non positive ou
non finie ; `TypeError` pour un type incorrect ; `PropertyDomainError` si un
état sort du domaine du backend. Ce sont des erreurs de programmation ou de
domaine, pas un résultat physique : les cycles les traduisent en statuts
(`infeasible`, `out_of_domain`).

## Limites

Rendement constant indépendant du point, aucun couplage géométrie/performance.
Le modèle de nombre de roues des critères est un simple décompte en `psi` et
`u_tip` imposés (`criteres.md`) : il n'est pas validé (voir `validation.md`).
