# Modèle compresseur : rendement isentropique constant (`constant_isentropic_efficiency`)

- **Identifiant** : `constant_isentropic_efficiency` (index `0`, modèle par défaut)
- **Sélecteur** : `compressor_model = 0`
- **Implémentation** : `backend/r718_cycles/components/compressor_models.py` (délègue à `components/compressor.py::compress`)
- **Statut de validation** : **non validé** (voir `docs/validation.md`)

## Paramètres actifs

| Paramètre | Unité | Bornes | Requis | Dépendance |
|---|---|---|---|---|
| `eta_is` | `dimensionless` | `(0, 1]` | Oui (aucun défaut ; `# TODO: verify source`) | `compressor_model in [0]` |

## Équations

```text
h2s = h(P_ref, s1)
h2  = h1 + (h2s - h1) / eta_is
etat_refoulement = state(P_ref, h2)
```

## Hypothèses et limites

- Écoulement permanent adiabatique, sans perte de pression interne ni énergie cinétique/potentielle.
- Rendement isentropique constant indépendant du rapport de pression, du débit volumique et du nombre de Mach.
- Compression diphasique non modélisée en entrée.
