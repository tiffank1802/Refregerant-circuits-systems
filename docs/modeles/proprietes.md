# Propriétés du fluide

Le cœur physique n'accède aux propriétés de l'eau (R718) que par une interface
unique, `PropertyBackend`, définie dans `backend/r718_cycles/props.py` : c'est
le seul module autorisé à importer CoolProp. Un backend IF97 ou tabulé pourra
la remplacer sans toucher aux cycles (voir `decisions/009-interface-proprietes.md`).

## Interface `PropertyBackend`

Toutes les méthodes prennent une **paire d'entrée valide** (`"P"`, `"T"`,
`"H"`, `"S"`, `"Q"`…) et ses deux valeurs ; les unités sont celles du contrat
(SI) : `T` en K, `P` en Pa, `h` en J/kg, `s` en J/(kg K), `rho` en kg/m3.

| Méthode | Entrée | Sortie | Unité |
|---|---|---|---|
| `state` | paire valide | état complet (`FluidState`) | SI |
| `h`, `s`, `p`, `T`, `rho` | paire valide | une propriété | J/kg, J/(kg K), Pa, K, kg/m3 |
| `quality` | paire valide | titre ou `None` | 1 |
| `saturation_pressure` | `T` | pression de saturation | Pa |
| `saturation_temperature` | `P` | température de saturation | K |
| `sound_speed` | paire valide (monophasique) | vitesse du son | m/s |
| `triple_point_temperature` | — | point triple de l'eau | K |
| `critical_temperature` | — | point critique de l'eau | K |

## Titre de vapeur

CoolProp renvoie une sentinelle (`Q = -1.0`) pour tout état monophasique,
vapeur surchauffée comme liquide sous-refroidi. Le titre n'a de sens que dans
le dôme de saturation : toute valeur hors [0, 1], sentinelle comprise, devient
`None`. Les états saturés demandés par une paire `TX`/`PX` conservent leur
`0.0`/`1.0` exact. Aucun nombre n'est inventé hors du dôme.

## Saturation et point triple

`saturation_pressure` **extrapole silencieusement** sous le point triple au
lieu de lever une erreur (constaté par sondage). Les cycles gardent donc
explicitement `T_evap_K` au-dessus du point triple et renvoient
`out_of_domain` en dessous (`decisions/002-statuts-et-raisons.md`).
`critical_temperature` borne les courbes de saturation côté haut.

## Erreurs et statuts

Chaque échec du backend (hors domaine, non-convergence, valeur non finie) est
enveloppé dans `PropertyDomainError`, avec les entrées fautives. Les cycles le
traduisent en `Result(status="out_of_domain")` avec une raison : jamais une
exception non contrôlée, jamais une valeur par défaut.

## Vitesse du son

`sound_speed` sert au nombre de Mach en entrée de compresseur. Les états
diphasiques sont refusés (la vitesse du son y dépend de la répartition des
phases) ; pour une vapeur saturée, appeler avec `(P, Q=1)` plutôt que `(P, T)`
au bord du dôme. Voir `ejector_model.md` pour les notations du modèle.

## Unités

Le contrat JSON et ses unités sont dans `contract.md` ; les conversions
d'affichage sont du ressort du client (`frontend/src/units.ts`).
