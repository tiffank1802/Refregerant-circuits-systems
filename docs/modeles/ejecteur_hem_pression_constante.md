# Modèle éjecteur : HEM 1D à mélange à pression constante (`hem_constant_pressure`)

- **Identifiant** : `hem_constant_pressure` (index `0`, modèle par défaut)
- **Sélecteur** : `ejector_model = 0`
- **Implémentation** : `backend/r718_cycles/components/ejector_models.py` (délègue à `components/ejector.py`)
- **Statut de validation** : **non validé** (voir `docs/validation.md`)

## Paramètres actifs

| Paramètre | Unité | Bornes | Requis | Dépendance |
|---|---|---|---|---|
| `eta_nozzle` | `dimensionless` | `(0, 1]` | Oui (`# TODO: verify source`) | `ejector_model in [0]` |
| `eta_mix` | `dimensionless` | `(0, 1]` | Oui (`# TODO: verify source`) | `ejector_model in [0]` |
| `eta_diffuser` | `dimensionless` | `(0, 1]` | Oui (`# TODO: verify source`) | `ejector_model in [0]` |

## Équations

Reprend intégralement les équations **(E1)–(E12)** (point de fonctionnement) et **(E13)–(E16)** (sections géométriques) décrites dans `docs/ejector_model.md`.

## Hypothèses et limites

- Modèle d'équilibre homogène (HEM) : condensation et détente flash hors équilibre non modélisées.
- Aspiration au repos (`u_s = 0`, (E5)), mélange à pression constante `P_s`, sortie diffuseur à l'arrêt (E12).
- Aucun nombre de Mach diphasique, pas de choc normal explicite, pas de blocage sonique du flux secondaire ni de fonctionnement hors design.
