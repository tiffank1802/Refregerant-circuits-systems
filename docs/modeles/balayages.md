# Balayages, sélection et cartes

Couche `backend/r718_cycles/sweeps/` : c'est la seule (avec les scripts
d'exemple) autorisée à importer pandas. Un balayage se calcule **une fois**,
puis contraintes, sélection et seuil de rentabilité s'appliquent après coup,
pour réutiliser le même résultat.

## Pipeline

1. `default_variants` : variantes nommées (topologie + constructeur de
   paramètres selon `T_evap_K`, `T_cond_K`), rendements et fixtures d'éjecteur
   ou de pompe **requis**, jamais par défaut (`decisions/012-parametres-illustratifs.md`).
2. `run_sweep` : produit un DataFrame long (une ligne par variante et point de
   grille). Par point, `T0_K = T_cond_K − condenser_pinch_K` remplace le T0 des
   scénarios (documenté), et `free_cooling_possible` vaut `T0_K <= T_evap_K`
   (borne **optimiste** : un échangeur réel exige en plus un pincement).
   `T_cond_K <= T_evap_K + 1 K` donne une ligne `infeasible`, jamais une
   exception.
3. `apply_constraints` : bornes supérieures optionnelles. Une contrainte sur
   une grandeur compresseur (Mach, roues, volume aspiré) est **non
   applicable** (donc satisfaite) pour un cycle sans compresseur ; un critère
   absent (NaN) sous contrainte active est une violation
   (`"<champ>=unknown"`), jamais une satisfaction. `feasible` = statut ok et
   aucune violation.
4. `select_best` : meilleur faisable par point, avec parcimonie optionnelle.
5. `compute_breakeven` : valorise la chaleur.
6. `to_map` : matrices JSON servies par l'API (schéma `maps_schema.md`).

## Parcimonie

Parmi les candidats faisables dont la valeur est à `parsimony_tol` (relatif) du
meilleur, on choisit le plus simple selon `complexity_order` (défaut :
`has_heat_input`, `n_ejectors`, `n_compression_stages`, réordonnable). La
tolérance suit le sens d'optimisation : en minimisation, éligible si
`valeur <= meilleur + tol*|meilleur|`.

## Seuil de rentabilité

Par scénario (facteur électrique `pe_el`), la référence est la meilleure
variante électrique faisable au même point (énergie primaire minimale) :

```text
pe_heat_breakeven = (PE_ref − P_el*pe_el) / Q_gen
```

En dessous de ce seuil, la variante thermique/hybride gagne ; un seuil négatif
signifie qu'elle ne gagne jamais, même avec de la chaleur gratuite
(`wins_with_free_heat` le dit directement). Voir la section « Lecture des
cartes de sélection » de `validation.md`.

## Limites

- Les cartes dépendent de paramètres illustratifs (rendements, T0, facteurs
  d'énergie primaire, vitesse, coefficient de travail) et ne sont pas
  validées contre des données publiées.
- Un balayage complet est trop lent pour une requête HTTP : l'API sert des
  cartes précalculées par `scripts/build_maps.py`
  (`decisions/013-cartes-precalculees.md`).
