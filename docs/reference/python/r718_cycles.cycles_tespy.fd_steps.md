# r718_cycles.cycles_tespy.fd_steps

Module : `backend/r718_cycles/cycles_tespy/fd_steps.py`

<!-- GENERATED:begin -->
## `def set_mass_flow_fd_step(network: Network, d: float = MASS_FLOW_FD_STEP) -> None`

Écrit le pas de différences finies ``m.d`` sur toutes les connexions.

Appliquer le réglage commun du paquet ``cycles_tespy`` à un
réseau déjà assemblé : chaque connexion voit son conteneur
``m`` recevoir le pas ``d`` avant la première résolution, de
sorte que toutes les constructions de réseau du dépôt partagent
le même pas de Jacobienne pour les débits.

**Entrées (unités)**

| Nom | Unité | Description |
|---|---|---|
| network | Network TESPy | réseau dont ``network.conns`` est renseigné (connexions déjà ajoutées) ; |
| d | 1, défaut ``MASS_FLOW_FD_STEP`` = 1e-7 | pas absolu en kg/s écrit dans ``m.d``. |

**Sorties (unités)**

```text
Aucune sortie : mutation sur place des conteneurs ``m``.
```

**Équations**

```text
Sans objet : aucun résidu n'est évalué ni modifié.
```

**Hypothèses**

Toutes les connexions du réseau exposent un conteneur ``m`` de
type paramètre de connexion TESPy (cas de tout réseau ajouté
avec ``add_conns``).

**Limites**

Ne s'applique pas aux pas de pression ni d'enthalpie ; ne
change pas les valeurs initiales ni les tolérances du solveur.

**Statuts**

Sans objet : la fonction ne renvoie ni statut ni nombre.

**Références**

``r718_cycles.cycles_tespy.fd_steps`` (module) ; diagnostic
d'inversion mesuré sur TESPy 0.12.4.
<!-- GENERATED:end -->
